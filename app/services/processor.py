import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from wireup import injectable

from app.models.payment import Payment
from app.repos.payment import PaymentRepo
from app.resources.enums import PaymentStatus
from app.resources.exceptions import NotFoundError
from app.services.gateway import PaymentGateway
from app.services.webhook import WebhookSender


@injectable(lifetime='scoped')
class PaymentProcessor:
    """Consumer use case: charge via gateway, persist the outcome, notify the client."""

    def __init__(
        self,
        repo: PaymentRepo,
        session: AsyncSession,
        gateway: PaymentGateway,
        webhook: WebhookSender,
        logger: logging.Logger,
    ) -> None:
        self._repo = repo
        self._session = session
        self._gateway = gateway
        self._webhook = webhook
        self._logger = logger

    async def process(self, payment_id: uuid.UUID) -> None:
        payment = await self._repo.get(payment_id)
        if payment is None:
            message = f'Payment {payment_id} not found'
            raise NotFoundError(message, entity_id=payment_id)

        if payment.status == PaymentStatus.PENDING:
            payment = await self._charge(payment)
        else:
            self._logger.info('Payment %s already %s', payment.id, payment.status)

        # At-least-once: a redelivery after a crash re-sends the webhook.
        await self._webhook.send(payment)

    async def _charge(self, payment: Payment) -> Payment:
        accepted = await self._gateway.charge(payment)
        status = PaymentStatus.SUCCEEDED if accepted else PaymentStatus.FAILED
        await self._repo.finalize(payment.id, status)
        await self._session.commit()
        self._logger.info('Payment %s -> %s', payment.id, status)
        refreshed = await self._repo.get(payment.id)
        if refreshed is None:  # pragma: no cover
            message = f'Payment {payment.id} vanished'
            raise NotFoundError(message, entity_id=payment.id)
        return refreshed
