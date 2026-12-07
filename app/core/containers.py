import logging
from collections.abc import AsyncIterator

from httpx import AsyncClient, Timeout
from wireup import create_async_container, injectable

from app.core.config import EnvSecrets
from app.core.db import db_session, make_engine, make_session_maker
from app.core.logging import setup_logger
from app.core.queue import payments_topology, rabbit_broker
from app.repos.client import ClientRepo
from app.repos.payment import PaymentRepo
from app.services.admin import AdminService
from app.services.client import ClientService
from app.services.gateway import EmulatedGateway
from app.services.outbox_publisher import OutboxPublisher
from app.services.payment import PaymentService
from app.services.processor import PaymentProcessor
from app.services.webhook import WebhookSender


@injectable
def settings() -> EnvSecrets:
    return EnvSecrets()


@injectable
def logger() -> logging.Logger:
    return setup_logger(__name__, settings=settings())


@injectable
def http_timeout(settings: EnvSecrets) -> Timeout:
    return Timeout(timeout=settings.WEBHOOK_TIMEOUT_S)


@injectable(lifetime='scoped')
async def http_client(http_timeout: Timeout) -> AsyncIterator[AsyncClient]:
    async with AsyncClient(timeout=http_timeout) as client:
        yield client


container = create_async_container(
    injectables=[
        settings,
        http_timeout,
        http_client,
        logger,
        make_engine,
        make_session_maker,
        rabbit_broker,
        payments_topology,
        db_session,
        ClientRepo,
        PaymentRepo,
        ClientService,
        PaymentService,
        AdminService,
        EmulatedGateway,
        WebhookSender,
        PaymentProcessor,
        OutboxPublisher,
    ]
)
