from fastapi import APIRouter, status
from wireup import Injected

from app.schemas.client import ClientCreatedSchema, ClientCreateSchema
from app.services.client import ClientService

router = APIRouter(prefix='/clients', tags=['Clients'])


@router.post('', status_code=status.HTTP_201_CREATED, name='post:client')
async def register_client(
    data: ClientCreateSchema, service: Injected[ClientService]
) -> ClientCreatedSchema:
    """Register a client and receive an API key (shown only once)."""
    return await service.register(data.name)
