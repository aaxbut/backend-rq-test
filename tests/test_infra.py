import logging
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import EnvSecrets
from app.core.db import db_session
from app.core.logging import setup_logger
from app.core.queue import declare_dead_letter_topology, payments_topology
from app.resources.exc_handlers import exception_handlers
from app.resources.exceptions import AlreadyExistsError, NotFoundError


class FakeQueue:
    def __init__(self) -> None:
        self.bound: list[tuple[Any, str]] = []

    async def bind(self, exchange: Any, routing_key: str) -> None:
        self.bound.append((exchange, routing_key))


class FakeAdminBroker:
    def __init__(self) -> None:
        self.exchanges: list[Any] = []
        self.queue = FakeQueue()

    async def declare_exchange(self, exchange: Any) -> Any:
        self.exchanges.append(exchange)
        return exchange

    async def declare_queue(self, queue: Any) -> FakeQueue:
        return self.queue


async def test_dead_letter_exchange_and_queue_are_declared_and_bound() -> None:
    topology = payments_topology(EnvSecrets())
    broker = FakeAdminBroker()

    await declare_dead_letter_topology(broker, topology)  # type: ignore[arg-type]

    assert broker.exchanges == [topology.dlx]
    assert broker.queue.bound == [(topology.dlx, 'payments.dlq')]


async def test_error_handlers_map_domain_errors_to_http_codes() -> None:
    not_found = await exception_handlers[NotFoundError](None, NotFoundError('nope'))  # type: ignore[arg-type]
    conflict = await exception_handlers[AlreadyExistsError](None, AlreadyExistsError())  # type: ignore[arg-type]
    bare = await exception_handlers[NotFoundError](None, NotFoundError())  # type: ignore[arg-type]

    assert (not_found.status_code, conflict.status_code) == (404, 409)
    assert bare.body == b'{"detail":"Not Found"}'


async def test_db_session_rolls_back_and_reraises_on_error(
    session_maker: async_sessionmaker[AsyncSession], logger: logging.Logger
) -> None:
    gen = db_session(session_maker, logger)
    await anext(gen)

    with pytest.raises(RuntimeError):
        await gen.athrow(RuntimeError('boom'))  # type: ignore[attr-defined]


def test_logger_can_also_write_to_a_file(tmp_path: Path) -> None:
    target = tmp_path / 'app.log'
    log = setup_logger('tests.file', EnvSecrets(), log_level='INFO', log_file=str(target))

    log.info('hello file')
    for handler in log.handlers:
        handler.flush()

    assert 'hello file' in target.read_text()
