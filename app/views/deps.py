import secrets
from typing import Annotated

from fastapi import Header
from wireup import Injected
from wireup.integration.fastapi import inject

from app.core.config import EnvSecrets
from app.models.client import Client
from app.resources.exceptions import AuthenticationError
from app.services.client import ClientService


@inject
async def current_client(
    service: Injected[ClientService],
    x_api_key: Annotated[str | None, Header(alias='X-API-Key')] = None,
) -> Client:
    return await service.authenticate(x_api_key)


INVALID_ADMIN_KEY = 'Invalid or missing admin key'


@inject
async def require_admin(  # noqa: RUF029
    settings: Injected[EnvSecrets],
    x_admin_key: Annotated[str | None, Header(alias='X-Admin-Key')] = None,
) -> None:
    """Static admin token. An empty ``ADMIN_API_KEY`` disables the admin API."""
    expected = settings.ADMIN_API_KEY
    if not expected or not x_admin_key:
        raise AuthenticationError(INVALID_ADMIN_KEY)
    if not secrets.compare_digest(x_admin_key.encode(), expected.encode()):
        raise AuthenticationError(INVALID_ADMIN_KEY)
