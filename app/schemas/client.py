import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.base import BaseRequestSchema, BaseResponseSchema


class ClientCreateSchema(BaseRequestSchema):
    name: str = Field(min_length=1, max_length=255)


class ClientCreatedSchema(BaseResponseSchema):
    client_id: uuid.UUID
    name: str
    api_key: str = Field(description='Shown once. Store it safely.')
    created_at: datetime
