import logging

from sqlalchemy.ext.asyncio import AsyncSession
from wireup import injectable

from app.core.security import generate_api_key, hash_api_key
from app.models.client import Client
from app.repos.client import ClientRepo
from app.resources.exceptions import AuthenticationError
from app.schemas.client import ClientCreatedSchema

INVALID_API_KEY = 'Invalid or missing API key'


@injectable(lifetime='scoped')
class ClientService:
    def __init__(
        self, repo: ClientRepo, session: AsyncSession, logger: logging.Logger
    ) -> None:
        self._repo = repo
        self._session = session
        self._logger = logger

    async def register(self, name: str) -> ClientCreatedSchema:
        plain, key_hash, prefix = generate_api_key()
        client = await self._repo.add(
            name=name, api_key_hash=key_hash, api_key_prefix=prefix
        )
        await self._session.commit()
        self._logger.info('Client registered: %s (%s...)', client.id, prefix)
        return ClientCreatedSchema(
            client_id=client.id,
            name=client.name,
            api_key=plain,
            created_at=client.created_at,
        )

    async def authenticate(self, api_key: str | None) -> Client:
        if not api_key:
            raise AuthenticationError(INVALID_API_KEY)
        client = await self._repo.get_by_key_hash(hash_api_key(api_key))
        if client is None or not client.is_active:
            raise AuthenticationError(INVALID_API_KEY)
        return client
