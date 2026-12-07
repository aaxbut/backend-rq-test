import uuid

from app.schemas.base import BaseRequestSchema


class PaymentNewEvent(BaseRequestSchema):
    payment_id: uuid.UUID
    client_id: uuid.UUID
