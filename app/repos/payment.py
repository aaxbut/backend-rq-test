import uuid
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from wireup import injectable

from app.models.outbox import Outbox
from app.models.payment import Payment
from app.resources.enums import PaymentStatus


@injectable(lifetime='scoped')
class PaymentRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_for_client(
        self, client_id: uuid.UUID, payment_id: uuid.UUID
    ) -> Payment | None:
        stmt = select(Payment).where(
            Payment.client_id == client_id, Payment.id == payment_id
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_idempotency_key(
        self, client_id: uuid.UUID, key: str
    ) -> Payment | None:
        stmt = select(Payment).where(
            Payment.client_id == client_id, Payment.idempotency_key == key
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def insert_if_absent(self, values: dict[str, Any]) -> Payment | None:
        """Insert atomically; ``None`` means the (client, key) pair already exists."""
        stmt = (
            insert(Payment)
            .values(**values)
            .on_conflict_do_nothing(index_elements=['client_id', 'idempotency_key'])
            .returning(Payment)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    def add_outbox(self, event_type: str, payload: dict[str, Any]) -> None:
        self._session.add(Outbox(event_type=event_type, payload=payload))

    async def get(self, payment_id: uuid.UUID) -> Payment | None:
        stmt = (
            select(Payment)
            .where(Payment.id == payment_id)
            .execution_options(populate_existing=True)
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def finalize(self, payment_id: uuid.UUID, status: PaymentStatus) -> bool:
        """Compare-and-set ``pending -> status``; ``False`` if someone else did it."""
        stmt = (
            update(Payment)
            .where(Payment.id == payment_id, Payment.status == PaymentStatus.PENDING)
            .values(status=status, processed_at=datetime.now(UTC))
            .returning(Payment.id)
        )
        result = await self._session.execute(stmt)
        return result.first() is not None

    async def list_page(
        self,
        *,
        client_id: uuid.UUID | None,
        status: PaymentStatus | None,
        created_from: datetime | None,
        created_to: datetime | None,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[Payment], int]:
        conditions = []
        if client_id is not None:
            conditions.append(Payment.client_id == client_id)
        if status is not None:
            conditions.append(Payment.status == status)
        if created_from is not None:
            conditions.append(Payment.created_at >= created_from)
        if created_to is not None:
            conditions.append(Payment.created_at < created_to)

        total = await self._session.scalar(
            select(func.count()).select_from(Payment).where(*conditions)
        )
        stmt = (
            select(Payment)
            .where(*conditions)
            .order_by(Payment.created_at.desc(), Payment.id)
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return result.scalars().all(), int(total or 0)
