from sqlalchemy import Boolean, String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import GenericBaseModel

CLIENT_NAME_LENGTH = 255
API_KEY_HASH_LENGTH = 64  # hex sha256
API_KEY_PREFIX_LENGTH = 12


class Client(GenericBaseModel):
    """API consumer. The plain API key is shown once; only its hash is stored."""

    __tablename__ = 'clients'

    name: Mapped[str] = mapped_column(String(CLIENT_NAME_LENGTH))
    api_key_hash: Mapped[str] = mapped_column(String(API_KEY_HASH_LENGTH), unique=True)
    api_key_prefix: Mapped[str] = mapped_column(String(API_KEY_PREFIX_LENGTH))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
