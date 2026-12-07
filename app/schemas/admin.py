import uuid
from datetime import datetime

from app.schemas.base import BaseResponseSchema
from app.schemas.payment import PaymentSchema


class ClientSchema(BaseResponseSchema):
    id: uuid.UUID
    name: str
    api_key_prefix: str
    is_active: bool
    created_at: datetime


class AdminPaymentSchema(PaymentSchema):
    client_id: uuid.UUID


class PageSchema[T](BaseResponseSchema):
    items: list[T]
    total: int
    limit: int
    offset: int


class OutboxStatsSchema(BaseResponseSchema):
    pending: int
    oldest_pending_at: datetime | None = None
