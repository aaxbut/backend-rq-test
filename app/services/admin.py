import logging
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession
from wireup import injectable

from app.core.security import generate_api_key
from app.models.client import Client
from app.repos.client import ClientRepo
from app.repos.outbox import OutboxRepo
from app.repos.payment import PaymentRepo
from app.resources.enums import PaymentStatus
from app.resources.exceptions import NotFoundError
from app.schemas.admin import (
    AdminPaymentSchema,
    ClientSchema,
    OutboxStatsSchema,
    PageSchema,
)
from app.schemas.client import ClientCreatedSchema

CLIENT_NOT_FOUND = 'Client not found'


@injectable(lifetime='scoped')
class AdminService:
    def __init__(
        self,
        clients: ClientRepo,
        payments: PaymentRepo,
        session: AsyncSession,
        logger: logging.Logger,
    ) -> None:
        self._clients = clients
        self._payments = payments
        self._session = session
        self._logger = logger

    async def list_clients(self, limit: int, offset: int) -> PageSchema[ClientSchema]:
        items, total = await self._clients.list_page(limit, offset)
        return PageSchema[ClientSchema](
            items=[ClientSchema.model_validate(c) for c in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def set_active(self, client_id: uuid.UUID, *, active: bool) -> ClientSchema:
        client = await self._get_client(client_id)
        client.is_active = active
        await self._session.commit()
        self._logger.info('Client %s active=%s', client.id, active)
        return ClientSchema.model_validate(client)

    async def rotate_key(self, client_id: uuid.UUID) -> ClientCreatedSchema:
        """Issue a new key; the old one stops working immediately."""
        client = await self._get_client(client_id)
        plain, key_hash, prefix = generate_api_key()
        client.api_key_hash = key_hash
        client.api_key_prefix = prefix
        await self._session.commit()
        self._logger.info('API key rotated for client %s (%s...)', client.id, prefix)
        return ClientCreatedSchema(
            client_id=client.id,
            name=client.name,
            api_key=plain,
            created_at=client.created_at,
        )

    async def list_payments(
        self,
        *,
        client_id: uuid.UUID | None,
        status: PaymentStatus | None,
        created_from: datetime | None,
        created_to: datetime | None,
        limit: int,
        offset: int,
    ) -> PageSchema[AdminPaymentSchema]:
        items, total = await self._payments.list_page(
            client_id=client_id,
            status=status,
            created_from=created_from,
            created_to=created_to,
            limit=limit,
            offset=offset,
        )
        return PageSchema[AdminPaymentSchema](
            items=[AdminPaymentSchema.model_validate(p) for p in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def outbox_stats(self) -> OutboxStatsSchema:
        pending, oldest = await OutboxRepo(self._session).pending_stats()
        return OutboxStatsSchema(pending=pending, oldest_pending_at=oldest)

    async def _get_client(self, client_id: uuid.UUID) -> Client:
        client = await self._clients.get(client_id)
        if client is None:
            raise NotFoundError(CLIENT_NOT_FOUND, entity_id=client_id)
        return client
