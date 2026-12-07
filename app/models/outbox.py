from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import GenericBaseModel

EVENT_TYPE_LENGTH = 128


class Outbox(GenericBaseModel):
    """Transactional outbox: events are written together with business data."""

    __tablename__ = 'outbox'
    __table_args__ = (
        Index(
            'outbox_unpublished_idx',
            'created_at',
            postgresql_where=text('published_at IS NULL'),
        ),
    )

    event_type: Mapped[str] = mapped_column(String(EVENT_TYPE_LENGTH))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )
