import uuid
from collections.abc import Iterator

import pytest
from faststream import FastStream
from faststream.rabbit import RabbitBroker, TestRabbitBroker
from sqlalchemy.ext.asyncio import AsyncSession

from app import create_app
from app.core.config import EnvSecrets
from app.core.containers import container
from app.core.queue import PaymentsTopology
from app.models.payment import Payment
from app.repos.payment import PaymentRepo
from app.resources.enums import PaymentStatus
from app.services.gateway import PaymentGateway
from app.services.webhook import WebhookDeliveryError, WebhookSender
from tests.fakes import FakeGateway, FakeWebhook


@pytest.fixture(scope='module')
async def faststream_app() -> FastStream:
    return await create_app()


@pytest.fixture
def overrides(
    faststream_app: FastStream,
) -> Iterator[tuple[FakeGateway, FakeWebhook]]:
    gateway, webhook = FakeGateway(accept=True), FakeWebhook()
    fast = EnvSecrets(RETRY_BASE_DELAY_S=0)
    with (
        container.override.injectable(PaymentGateway, new=gateway),
        container.override.injectable(WebhookSender, new=webhook),
        container.override.injectable(EnvSecrets, new=fast),
    ):
        yield gateway, webhook


async def publish(payment: Payment) -> None:
    topology = await container.get(PaymentsTopology)
    rabbit = await container.get(RabbitBroker)
    async with TestRabbitBroker(rabbit) as broker:
        await broker.publish(
            {'payment_id': str(payment.id), 'client_id': str(payment.client_id)},
            exchange=topology.exchange,
            routing_key=topology.routing_key,
        )


async def test_event_is_consumed_and_payment_processed(
    faststream_app: FastStream,
    overrides: tuple[FakeGateway, FakeWebhook],
    session: AsyncSession,
    pending_payment: Payment,
) -> None:
    gateway, webhook = overrides

    await publish(pending_payment)

    stored = await PaymentRepo(session).get(pending_payment.id)
    assert stored is not None
    assert stored.status == PaymentStatus.SUCCEEDED
    assert gateway.calls == 1
    assert webhook.sent == [(pending_payment.id, PaymentStatus.SUCCEEDED)]


async def test_failing_webhook_is_retried_three_times_then_rejected(
    faststream_app: FastStream,
    overrides: tuple[FakeGateway, FakeWebhook],
    session: AsyncSession,
    pending_payment: Payment,
) -> None:
    gateway, webhook = overrides
    webhook.fail = True

    with pytest.raises(WebhookDeliveryError):
        await publish(pending_payment)

    # three attempts, the payment itself was charged only once
    assert webhook.attempts == EnvSecrets().MAX_ATTEMPTS
    assert gateway.calls == 1
    stored = await PaymentRepo(session).get(pending_payment.id)
    assert stored is not None
    assert stored.status == PaymentStatus.SUCCEEDED


async def test_unknown_payment_event_is_retried_then_rejected(
    faststream_app: FastStream,
    overrides: tuple[FakeGateway, FakeWebhook],
    pending_payment: Payment,
) -> None:
    _, webhook = overrides
    ghost = Payment(id=uuid.uuid4(), client_id=pending_payment.client_id)

    with pytest.raises(Exception, match='not found'):
        await publish(ghost)

    assert webhook.attempts == 0


async def test_final_webhook_refusal_is_rejected_without_retries(
    faststream_app: FastStream,
    overrides: tuple[FakeGateway, FakeWebhook],
    pending_payment: Payment,
) -> None:
    _, webhook = overrides
    webhook.fail, webhook.retryable = True, False  # e.g. the receiver answers 404

    with pytest.raises(WebhookDeliveryError):
        await publish(pending_payment)

    assert webhook.attempts == 1
