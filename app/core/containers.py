import logging

from httpx import AsyncClient, Timeout
from wireup import create_async_container, injectable

from app.core.config import EnvSecrets
from app.core.db import db_session, make_engine, make_session_maker
from app.core.logging import setup_logger
from app.core.queue import rabbit_broker, rabbit_router


@injectable
def settings() -> EnvSecrets:
    return EnvSecrets()


@injectable
def logger() -> logging.Logger:
    return setup_logger(__name__, settings=settings())


@injectable
def http_timeout() -> Timeout:
    return Timeout(timeout=60)


@injectable(lifetime='scoped')
def http_client(timeout: Timeout) -> AsyncClient:
    return AsyncClient(timeout=timeout)


container = create_async_container(
    injectables=[
        settings,
        http_timeout,
        http_client,
        logger,
        make_engine,
        make_session_maker,
        rabbit_broker,
        rabbit_router,
        db_session,
    ]
)
