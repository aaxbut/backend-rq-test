import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from wireup import Injected

from app.resources.enums import PaymentStatus
from app.schemas.admin import (
    AdminPaymentSchema,
    ClientSchema,
    OutboxStatsSchema,
    PageSchema,
)
from app.schemas.client import ClientCreatedSchema
from app.services.admin import AdminService
from app.views.deps import require_admin

MAX_PAGE_SIZE = 100

router = APIRouter(prefix='/admin', tags=['Admin'], dependencies=[Depends(require_admin)])

Limit = Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)]
Offset = Annotated[int, Query(ge=0)]


@router.get('/clients', name='admin:list-clients')
async def list_clients(
    service: Injected[AdminService], limit: Limit = 20, offset: Offset = 0
) -> PageSchema[ClientSchema]:
    return await service.list_clients(limit, offset)


@router.post('/clients/{client_id}/deactivate', name='admin:deactivate-client')
async def deactivate_client(
    client_id: uuid.UUID, service: Injected[AdminService]
) -> ClientSchema:
    return await service.set_active(client_id, active=False)


@router.post('/clients/{client_id}/activate', name='admin:activate-client')
async def activate_client(
    client_id: uuid.UUID, service: Injected[AdminService]
) -> ClientSchema:
    return await service.set_active(client_id, active=True)


@router.post('/clients/{client_id}/rotate-key', name='admin:rotate-key')
async def rotate_key(
    client_id: uuid.UUID, service: Injected[AdminService]
) -> ClientCreatedSchema:
    """Issue a new API key (shown once); the previous key stops working."""
    return await service.rotate_key(client_id)


@router.get('/payments', name='admin:list-payments')
async def list_payments(
    service: Injected[AdminService],
    client_id: uuid.UUID | None = None,
    status: PaymentStatus | None = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> PageSchema[AdminPaymentSchema]:
    return await service.list_payments(
        client_id=client_id,
        status=status,
        created_from=created_from,
        created_to=created_to,
        limit=limit,
        offset=offset,
    )


@router.get('/outbox', name='admin:outbox-stats')
async def outbox_stats(service: Injected[AdminService]) -> OutboxStatsSchema:
    """Unpublished outbox events: a growing number means the publisher is stuck."""
    return await service.outbox_stats()
