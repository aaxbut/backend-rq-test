import logging
import uuid
from collections.abc import AsyncIterator, Iterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import EnvSecrets
from app.core.containers import container
from app.fast_api_main import app
from app.models.client import Client
from app.models.payment import Payment
from app.resources.enums import Currency, PaymentStatus

PAYMENT_BODY = {
    'amount': '10.50',
    'currency': 'USD',
    'description': 'order #1',
    'metadata': {'order_id': 1},
    'webhook_url': 'http://hook.test/cb',
}


@pytest.fixture(scope='session')
async def engine() -> AsyncIterator[AsyncEngine]:
    eng = create_async_engine(EnvSecrets().DB_DSN)
    yield eng
    await eng.dispose()


@pytest.fixture(scope='session')
def session_maker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest.fixture(autouse=True)
async def _clean_db(engine: AsyncEngine) -> None:
    async with engine.begin() as conn:
        await conn.execute(text('TRUNCATE payments, outbox, clients CASCADE'))


@pytest.fixture
async def session(
    session_maker: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    async with session_maker() as s:
        yield s


@pytest.fixture
def logger() -> logging.Logger:
    return logging.getLogger('tests')


@pytest.fixture
async def http() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url='http://test'
    ) as client:
        yield client


async def register(http: AsyncClient, name: str = 'acme') -> str:
    response = await http.post('/api/v1/clients', json={'name': name})
    assert response.status_code == 201  # noqa: PLR2004
    return str(response.json()['api_key'])


@pytest.fixture
async def api_key(http: AsyncClient) -> str:
    return await register(http)


@pytest.fixture
async def db_client(session: AsyncSession) -> Client:
    client = Client(
        name='db-client', api_key_hash=uuid.uuid4().hex * 2, api_key_prefix='pk_test'
    )
    session.add(client)
    await session.commit()
    return client


@pytest.fixture
async def pending_payment(session: AsyncSession, db_client: Client) -> Payment:
    payment = Payment(
        client_id=db_client.id,
        amount='5.00',
        currency=Currency.EUR,
        description='',
        metadata_={},
        status=PaymentStatus.PENDING,
        idempotency_key=uuid.uuid4().hex,
        request_hash='h',
        webhook_url='http://hook.test/cb',
    )
    session.add(payment)
    await session.commit()
    return payment


ADMIN_KEY = 'test-admin-key'


@pytest.fixture(autouse=True)
def _admin_key() -> Iterator[None]:
    """Run the app with a known admin token (the real settings singleton)."""
    with container.override.injectable(
        EnvSecrets, new=EnvSecrets(ADMIN_API_KEY=ADMIN_KEY)
    ):
        yield
