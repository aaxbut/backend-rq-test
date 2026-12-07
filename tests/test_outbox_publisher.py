import asyncio
import logging
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import EnvSecrets
from app.core.queue import payments_topology
from app.models.outbox import Outbox
from app.services.outbox_publisher import OutboxPublisher


class FakeBroker:
    def __init__(self, fail_on: int | None = None) -> None:
        self.published: list[dict[str, Any]] = []
        self.fail_on = fail_on

    async def publish(self, message: Any, **kwargs: Any) -> None:
        if self.fail_on is not None and len(self.published) == self.fail_on:
            error = 'broker unavailable'
            raise ConnectionError(error)
        self.published.append({'message': message, **kwargs})


def make_publisher(
    broker: FakeBroker,
    session_maker: async_sessionmaker[AsyncSession],
    logger: logging.Logger,
    settings: EnvSecrets | None = None,
) -> OutboxPublisher:
    settings = settings or EnvSecrets()
    return OutboxPublisher(
        broker,  # type: ignore[arg-type]
        payments_topology(settings),
        session_maker,
        settings,
        logger,
    )


async def add_events(session: AsyncSession, n: int) -> None:
    session.add_all(
        Outbox(event_type='payments.new', payload={'payment_id': str(i)})
        for i in range(n)
    )
    await session.commit()


async def test_publishes_pending_events_once(
    session: AsyncSession,
    session_maker: async_sessionmaker[AsyncSession],
    logger: logging.Logger,
) -> None:
    await add_events(session, 3)
    broker = FakeBroker()
    publisher = make_publisher(broker, session_maker, logger)

    assert await publisher.publish_batch() == 3  # noqa: PLR2004
    assert await publisher.publish_batch() == 0

    assert len(broker.published) == 3  # noqa: PLR2004
    assert all(
        p['routing_key'] == 'payments.new' and p['persist'] for p in broker.published
    )
    rows = (await session.execute(select(Outbox))).scalars().all()
    assert all(r.published_at is not None for r in rows)


async def test_failed_publish_keeps_remaining_events_for_retry(
    session: AsyncSession,
    session_maker: async_sessionmaker[AsyncSession],
    logger: logging.Logger,
) -> None:
    await add_events(session, 3)
    publisher = make_publisher(FakeBroker(fail_on=1), session_maker, logger)

    with pytest.raises(ConnectionError):
        await publisher.publish_batch()

    session.expire_all()
    rows = (await session.execute(select(Outbox))).scalars().all()
    # rows share one created_at, so only the counts are deterministic
    assert sum(r.published_at is not None for r in rows) == 1

    # broker recovered: only the unpublished ones are relayed
    healthy = FakeBroker()
    assert await make_publisher(healthy, session_maker, logger).publish_batch() == 2  # noqa: PLR2004


class FlakyBroker(FakeBroker):
    """Fails the very first publish, then behaves."""

    def __init__(self) -> None:
        super().__init__()
        self.attempts = 0
        self.all_published = asyncio.Event()

    async def publish(self, message: Any, **kwargs: Any) -> None:
        self.attempts += 1
        if self.attempts == 1:
            error = 'broker unavailable'
            raise ConnectionError(error)
        await super().publish(message, **kwargs)
        if len(self.published) == 2:  # noqa: PLR2004
            self.all_published.set()


async def test_background_loop_relays_events_and_survives_broker_errors(
    session: AsyncSession,
    session_maker: async_sessionmaker[AsyncSession],
    logger: logging.Logger,
) -> None:
    await add_events(session, 2)
    broker = FlakyBroker()
    publisher = make_publisher(
        broker, session_maker, logger, EnvSecrets(OUTBOX_POLL_INTERVAL_S=0.01)
    )

    publisher.start()
    try:
        await asyncio.wait_for(broker.all_published.wait(), timeout=3)
    finally:
        await publisher.stop()
        await publisher.stop()  # idempotent

    assert broker.attempts >= 3  # noqa: PLR2004  (1 failure + 2 events)
    session.expire_all()
    rows = (await session.execute(select(Outbox))).scalars().all()
    assert all(r.published_at is not None for r in rows)


async def test_batch_size_limits_one_publish_round(
    session: AsyncSession,
    session_maker: async_sessionmaker[AsyncSession],
    logger: logging.Logger,
) -> None:
    await add_events(session, 5)
    publisher = make_publisher(
        FakeBroker(), session_maker, logger, EnvSecrets(OUTBOX_BATCH_SIZE=2)
    )

    assert await publisher.publish_batch() == 2  # noqa: PLR2004
    assert await publisher.publish_batch() == 2  # noqa: PLR2004
    assert await publisher.publish_batch() == 1
