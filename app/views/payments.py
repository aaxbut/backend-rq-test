import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, status
from wireup import Injected

from app.models.client import Client
from app.schemas.payment import (
    PaymentAcceptedSchema,
    PaymentCreateSchema,
    PaymentSchema,
)
from app.services.payment import PaymentService
from app.views.deps import current_client

router = APIRouter(prefix='/payments', tags=['Payments'])

IdempotencyKey = Annotated[
    str, Header(alias='Idempotency-Key', min_length=1, max_length=255)
]


@router.post('', status_code=status.HTTP_202_ACCEPTED, name='post:payment')
async def create_payment(
    data: PaymentCreateSchema,
    idempotency_key: IdempotencyKey,
    client: Annotated[Client, Depends(current_client)],
    service: Injected[PaymentService],
) -> PaymentAcceptedSchema:
    payment = await service.create(client.id, idempotency_key, data)
    return PaymentAcceptedSchema.model_validate(payment)


@router.get('/{payment_id}', name='get:payment')
async def get_payment(
    payment_id: uuid.UUID,
    client: Annotated[Client, Depends(current_client)],
    service: Injected[PaymentService],
) -> PaymentSchema:
    return PaymentSchema.model_validate(await service.get(client.id, payment_id))
