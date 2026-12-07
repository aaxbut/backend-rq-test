import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession
from wireup import injectable

from app.core.security import request_fingerprint
from app.models.payment import Payment
from app.repos.payment import PaymentRepo
from app.resources.enums import PaymentStatus
from app.resources.exceptions import AlreadyExistsError, NotFoundError
from app.schemas.payment import PaymentCreateSchema

PAYMENT_NEW_EVENT = 'payments.new'
IDEMPOTENCY_CONFLICT = 'Idempotency-Key was already used with a different request body'
PAYMENT_NOT_FOUND = 'Payment not found'


@injectable(lifetime='scoped')
class PaymentService:
    def __init__(
        self, repo: PaymentRepo, session: AsyncSession, logger: logging.Logger
    ) -> None:
        self._repo = repo
        self._session = session
        self._logger = logger

    async def create(
        self,
        client_id: uuid.UUID,
        idempotency_key: str,
        data: PaymentCreateSchema,
    ) -> Payment:
        """Create a payment and its outbox event atomically; replay-safe."""
        fingerprint = request_fingerprint(data.fingerprint_payload())

        existing = await self._repo.get_by_idempotency_key(client_id, idempotency_key)
        if existing is not None:
            return self._replay(existing, fingerprint)

        payment = await self._repo.insert_if_absent({
            'client_id': client_id,
            'amount': data.amount,
            'currency': data.currency,
            'description': data.description,
            'metadata_': data.metadata,
            'status': PaymentStatus.PENDING,
            'idempotency_key': idempotency_key,
            'request_hash': fingerprint,
            'webhook_url': str(data.webhook_url),
        })
        if payment is None:  # lost a race with a concurrent identical request
            await self._session.rollback()
            winner = await self._repo.get_by_idempotency_key(client_id, idempotency_key)
            if winner is None:  # pragma: no cover - cannot happen after a conflict
                raise NotFoundError(PAYMENT_NOT_FOUND)
            return self._replay(winner, fingerprint)

        self._repo.add_outbox(
            PAYMENT_NEW_EVENT,
            {'payment_id': str(payment.id), 'client_id': str(client_id)},
        )
        await self._session.commit()
        self._logger.info('Payment %s accepted for client %s', payment.id, client_id)
        return payment

    async def get(self, client_id: uuid.UUID, payment_id: uuid.UUID) -> Payment:
        payment = await self._repo.get_for_client(client_id, payment_id)
        if payment is None:
            raise NotFoundError(PAYMENT_NOT_FOUND, entity_id=payment_id)
        return payment

    @staticmethod
    def _replay(payment: Payment, fingerprint: str) -> Payment:
        if payment.request_hash != fingerprint:
            raise AlreadyExistsError(IDEMPOTENCY_CONFLICT)
        return payment
