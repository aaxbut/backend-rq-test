import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import AliasChoices, AnyHttpUrl, Field

from app.resources.enums import Currency, PaymentStatus
from app.schemas.base import BaseRequestSchema, BaseResponseSchema


class PaymentCreateSchema(BaseRequestSchema):
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: Currency
    description: str = ''
    metadata: dict[str, Any] = Field(default_factory=dict)
    webhook_url: AnyHttpUrl

    def fingerprint_payload(self) -> dict[str, Any]:
        """Canonical body used to detect Idempotency-Key reuse with other data."""
        return {
            'amount': format(self.amount, '.2f'),
            'currency': self.currency.value,
            'description': self.description,
            'metadata': self.metadata,
            'webhook_url': str(self.webhook_url),
        }


class PaymentAcceptedSchema(BaseResponseSchema):
    payment_id: uuid.UUID = Field(validation_alias=AliasChoices('id', 'payment_id'))
    status: PaymentStatus
    created_at: datetime


class PaymentSchema(BaseResponseSchema):
    payment_id: uuid.UUID = Field(validation_alias=AliasChoices('id', 'payment_id'))
    amount: Decimal
    currency: Currency
    description: str
    # ORM attribute is ``metadata_`` (``metadata`` is SQLAlchemy's MetaData).
    metadata: dict[str, Any] = Field(
        validation_alias=AliasChoices('metadata_', 'metadata')
    )
    status: PaymentStatus
    idempotency_key: str
    webhook_url: str
    created_at: datetime
    processed_at: datetime | None = None
