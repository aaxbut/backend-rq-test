import logging
import uuid

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.payment import Payment
from app.repos.payment import PaymentRepo
from app.resources.enums import PaymentStatus
from app.resources.exceptions import NotFoundError
from app.services.processor import PaymentProcessor
from app.services.webhook import WebhookDeliveryError
from tests.fakes import FakeGateway, FakeWebhook


def make_processor(
    session: AsyncSession,
    logger: logging.Logger,
    gateway: FakeGateway,
    webhook: FakeWebhook,
) -> PaymentProcessor:
    return PaymentProcessor(
        PaymentRepo(session),
        session,
        gateway,
        webhook,  # type: ignore[arg-type]
        logger,
    )


@pytest.mark.parametrize(
    ('accept', 'expected'),
    [(True, PaymentStatus.SUCCEEDED), (False, PaymentStatus.FAILED)],
)
async def test_process_sets_status_and_notifies(
    session: AsyncSession,
    logger: logging.Logger,
    pending_payment: Payment,
    *,
    accept: bool,
    expected: PaymentStatus,
) -> None:
    webhook = FakeWebhook()
    processor = make_processor(session, logger, FakeGateway(accept=accept), webhook)

    await processor.process(pending_payment.id)

    stored = await PaymentRepo(session).get(pending_payment.id)
    assert stored is not None
    assert stored.status == expected
    assert stored.processed_at is not None
    assert webhook.sent == [(pending_payment.id, expected)]


async def test_already_processed_payment_is_not_charged_again(
    session: AsyncSession, logger: logging.Logger, pending_payment: Payment
) -> None:
    gateway = FakeGateway(accept=True)
    webhook = FakeWebhook()
    processor = make_processor(session, logger, gateway, webhook)

    await processor.process(pending_payment.id)
    await processor.process(pending_payment.id)  # redelivery

    assert gateway.calls == 1
    assert len(webhook.sent) == 2  # noqa: PLR2004  (at-least-once notification)


async def test_webhook_failure_keeps_status_and_propagates(
    session: AsyncSession, logger: logging.Logger, pending_payment: Payment
) -> None:
    processor = make_processor(
        session, logger, FakeGateway(accept=True), FakeWebhook(fail=True)
    )

    with pytest.raises(WebhookDeliveryError):
        await processor.process(pending_payment.id)

    stored = await PaymentRepo(session).get(pending_payment.id)
    assert stored is not None
    assert stored.status == PaymentStatus.SUCCEEDED


async def test_unknown_payment_raises_not_found(
    session: AsyncSession, logger: logging.Logger
) -> None:
    processor = make_processor(session, logger, FakeGateway(accept=True), FakeWebhook())

    with pytest.raises(NotFoundError):
        await processor.process(uuid.uuid4())
