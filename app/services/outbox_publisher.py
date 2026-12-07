import asyncio
import contextlib
import logging
from datetime import UTC, datetime

from faststream.rabbit import RabbitBroker
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from wireup import injectable

from app.core.config import EnvSecrets
from app.core.queue import PaymentsTopology
from app.repos.outbox import OutboxRepo

STOP_TIMEOUT_S = 10.0


@injectable
class OutboxPublisher:
    """Relays committed outbox rows to RabbitMQ (at-least-once, SKIP LOCKED safe)."""

    def __init__(
        self,
        broker: RabbitBroker,
        topology: PaymentsTopology,
        session_maker: async_sessionmaker[AsyncSession],
        settings: EnvSecrets,
        logger: logging.Logger,
    ) -> None:
        self._broker = broker
        self._topology = topology
        self._session_maker = session_maker
        self._batch = settings.OUTBOX_BATCH_SIZE
        self._interval = settings.OUTBOX_POLL_INTERVAL_S
        self._logger = logger
        self._task: asyncio.Task[None] | None = None
        self._stopping = asyncio.Event()

    def start(self) -> None:
        self._stopping.clear()
        self._task = asyncio.create_task(self._run(), name='outbox-publisher')

    async def stop(self) -> None:
        """Let the current batch finish (so its marks are committed), then stop."""
        task, self._task = self._task, None
        if task is None:
            return
        self._stopping.set()
        try:
            await asyncio.wait_for(task, timeout=STOP_TIMEOUT_S)
        except TimeoutError:
            self._logger.warning('Outbox publisher did not stop in time; cancelled')

    async def publish_batch(self) -> int:
        """Publish one batch; returns the number of events relayed."""
        published = 0
        async with self._session_maker() as session:
            rows = await OutboxRepo(session).lock_unpublished(self._batch)
            try:
                for row in rows:
                    await self._broker.publish(
                        row.payload,
                        exchange=self._topology.exchange,
                        routing_key=self._topology.routing_key,
                        persist=True,
                        message_id=str(row.id),
                        message_type=row.event_type,
                    )
                    row.published_at = datetime.now(UTC)
                    published += 1
            finally:
                # keep marks for what was relayed even if a later publish failed
                await session.commit()
        return published

    async def _run(self) -> None:
        self._logger.info('Outbox publisher started')
        while not self._stopping.is_set():
            try:
                count = await self.publish_batch()
            except Exception:
                self._logger.exception('Outbox publish failed')
                count = 0
            if count < self._batch:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(self._stopping.wait(), timeout=self._interval)
        self._logger.info('Outbox publisher stopped')
