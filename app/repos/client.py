import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from wireup import injectable

from app.models.client import Client


@injectable(lifetime='scoped')
class ClientRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, *, name: str, api_key_hash: str, api_key_prefix: str) -> Client:
        client = Client(
            name=name, api_key_hash=api_key_hash, api_key_prefix=api_key_prefix
        )
        self._session.add(client)
        await self._session.flush()
        await self._session.refresh(client)
        return client

    async def get_by_key_hash(self, api_key_hash: str) -> Client | None:
        stmt = select(Client).where(Client.api_key_hash == api_key_hash)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get(self, client_id: uuid.UUID) -> Client | None:
        result = await self._session.execute(select(Client).where(Client.id == client_id))
        return result.scalar_one_or_none()

    async def list_page(self, limit: int, offset: int) -> tuple[Sequence[Client], int]:
        total = await self._session.scalar(select(func.count()).select_from(Client))
        stmt = (
            select(Client)
            .order_by(Client.created_at.desc(), Client.id)
            .limit(limit)
            .offset(offset)
        )
        result = await self._session.execute(stmt)
        return result.scalars().all(), int(total or 0)
