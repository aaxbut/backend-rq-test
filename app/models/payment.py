import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import GenericBaseModel
from app.resources.enums import Currency, PaymentStatus

IDEMPOTENCY_KEY_LENGTH = 255
WEBHOOK_URL_LENGTH = 2048
REQUEST_HASH_LENGTH = 64  # hex sha256 of the canonical request body


class Payment(GenericBaseModel):
    __tablename__ = 'payments'
    __table_args__ = (
        CheckConstraint('amount > 0', name='amount_positive'),
        UniqueConstraint(
            'client_id',
            'idempotency_key',
            name='payments_client_id_idempotency_key_key',
        ),
        Index('payments_status_idx', 'status'),
    )

    client_id: Mapped[uuid.UUID] = mapped_column(UUID, ForeignKey('clients.id'))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[Currency] = mapped_column(
        Enum(
            Currency,
            native_enum=False,
            length=3,
            create_constraint=True,
            name='currency',
            values_callable=lambda enum: [member.value for member in enum],
        ),
    )
    description: Mapped[str] = mapped_column(Text, default='')
    metadata_: Mapped[dict[str, Any]] = mapped_column(
        'metadata', JSONB, default=dict, server_default='{}'
    )
    status: Mapped[PaymentStatus] = mapped_column(
        Enum(
            PaymentStatus,
            native_enum=False,
            length=16,
            create_constraint=True,
            name='status',
            values_callable=lambda enum: [member.value for member in enum],
        ),
        default=PaymentStatus.PENDING,
        server_default=PaymentStatus.PENDING.value,
    )
    idempotency_key: Mapped[str] = mapped_column(String(IDEMPOTENCY_KEY_LENGTH))
    request_hash: Mapped[str] = mapped_column(String(REQUEST_HASH_LENGTH))
    webhook_url: Mapped[str] = mapped_column(String(WEBHOOK_URL_LENGTH))
    processed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )
