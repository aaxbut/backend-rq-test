import uuid
from datetime import datetime

from sqlalchemy import DateTime, MetaData, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.sql.functions import GenericFunction

POSTGRES_NAMING_CONVENTION = {
    'ix': '%(column_0_label)s_idx',
    'uq': '%(table_name)s_%(column_0_name)s_key',
    'ck': '%(table_name)s_%(constraint_name)s_check',
    'fk': '%(table_name)s_%(column_0_name)s_fkey',
    'pk': '%(table_name)s_pkey',
}
metadata = MetaData(naming_convention=POSTGRES_NAMING_CONVENTION)


class Base(DeclarativeBase):
    metadata = metadata


class GenerateUUID(GenericFunction[uuid.UUID]):
    type = UUID()
    name = 'gen_random_uuid'
    identifier = 'gen_random_uuid'


class CreatableMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class GenericBaseModel(Base, CreatableMixin):
    __abstract__ = True
    id: Mapped[uuid.UUID] = mapped_column(
        UUID,
        primary_key=True,
        server_default=GenerateUUID(),
    )

    def __repr__(self) -> str:
        return f'<{self.__class__.__name__} id={self.id}>'
