import asyncio
import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_api_key
from app.models.client import Client
from app.models.outbox import Outbox
from app.models.payment import Payment
from app.repos.payment import PaymentRepo
from tests.conftest import PAYMENT_BODY, register

URL = '/api/v1/payments'


def headers(key: str, idem: str | None = 'k1') -> dict[str, str]:
    result = {'X-API-Key': key}
    if idem is not None:
        result['Idempotency-Key'] = idem
    return result


async def count(session: AsyncSession, model: type) -> int:
    return int(await session.scalar(select(func.count()).select_from(model)) or 0)


async def test_register_returns_key_and_stores_only_hash(
    http: AsyncClient, session: AsyncSession
) -> None:
    response = await http.post('/api/v1/clients', json={'name': 'acme'})
    body = response.json()

    assert response.status_code == 201  # noqa: PLR2004
    assert body['api_key'].startswith('pk_')
    client = (await session.execute(select(Client))).scalar_one()
    assert str(client.id) == body['client_id']
    assert client.api_key_hash == hash_api_key(body['api_key'])
    assert body['api_key'] not in {client.api_key_hash, client.api_key_prefix}


async def test_register_rejects_empty_name(http: AsyncClient) -> None:
    response = await http.post('/api/v1/clients', json={'name': ''})
    assert response.status_code == 422  # noqa: PLR2004


async def test_create_payment_accepted_and_outbox_written(
    http: AsyncClient, api_key: str, session: AsyncSession
) -> None:
    response = await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))

    assert response.status_code == 202  # noqa: PLR2004
    body = response.json()
    assert body['status'] == 'pending'
    assert {'payment_id', 'status', 'created_at'} <= body.keys()
    assert await count(session, Payment) == 1
    event = (await session.execute(select(Outbox))).scalar_one()
    assert event.event_type == 'payments.new'
    assert event.payload['payment_id'] == body['payment_id']
    assert event.published_at is None


async def test_missing_or_wrong_api_key_is_401(http: AsyncClient) -> None:
    no_key = await http.post(URL, json=PAYMENT_BODY, headers={'Idempotency-Key': 'k'})
    bad_key = await http.post(URL, json=PAYMENT_BODY, headers=headers('nope'))
    get = await http.get(f'{URL}/{uuid.uuid4()}')

    assert no_key.status_code == bad_key.status_code == get.status_code == 401  # noqa: PLR2004


async def test_missing_idempotency_key_is_422(http: AsyncClient, api_key: str) -> None:
    response = await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key, None))
    assert response.status_code == 422  # noqa: PLR2004


async def test_invalid_body_is_422(http: AsyncClient, api_key: str) -> None:
    for patch in (
        {'amount': '0'},
        {'amount': '-1'},
        {'amount': '1.005'},
        {'currency': 'GBP'},
        {'webhook_url': 'not-a-url'},
    ):
        response = await http.post(
            URL, json=PAYMENT_BODY | patch, headers=headers(api_key)
        )
        assert response.status_code == 422, patch  # noqa: PLR2004


async def test_replay_returns_same_payment_without_duplicates(
    http: AsyncClient, api_key: str, session: AsyncSession
) -> None:
    first = await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))
    # equivalent amount spelling must still count as the same request
    second = await http.post(
        URL, json=PAYMENT_BODY | {'amount': '10.5'}, headers=headers(api_key)
    )

    assert first.status_code == second.status_code == 202  # noqa: PLR2004
    assert first.json() == second.json()
    assert await count(session, Payment) == 1
    assert await count(session, Outbox) == 1


async def test_same_key_with_different_body_is_409(
    http: AsyncClient, api_key: str, session: AsyncSession
) -> None:
    await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))
    response = await http.post(
        URL, json=PAYMENT_BODY | {'amount': '99.00'}, headers=headers(api_key)
    )

    assert response.status_code == 409  # noqa: PLR2004
    assert await count(session, Payment) == 1


async def test_idempotency_key_is_scoped_per_client(
    http: AsyncClient, api_key: str, session: AsyncSession
) -> None:
    other = await register(http, 'other')
    a = await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))
    b = await http.post(URL, json=PAYMENT_BODY, headers=headers(other))

    assert a.json()['payment_id'] != b.json()['payment_id']
    assert await count(session, Payment) == 2  # noqa: PLR2004


async def test_concurrent_identical_requests_create_one_payment(
    http: AsyncClient, api_key: str, session: AsyncSession
) -> None:
    responses = await asyncio.gather(*[
        http.post(URL, json=PAYMENT_BODY, headers=headers(api_key, 'race'))
        for _ in range(8)
    ])

    assert {r.status_code for r in responses} == {202}
    assert len({r.json()['payment_id'] for r in responses}) == 1
    assert await count(session, Payment) == 1
    assert await count(session, Outbox) == 1


async def test_get_payment(http: AsyncClient, api_key: str) -> None:
    created = (await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))).json()
    response = await http.get(f'{URL}/{created["payment_id"]}', headers=headers(api_key))

    assert response.status_code == 200  # noqa: PLR2004
    body = response.json()
    assert body['amount'] == '10.50'
    assert body['currency'] == 'USD'
    assert body['metadata'] == {'order_id': 1}
    assert body['status'] == 'pending'
    assert body['processed_at'] is None


async def test_get_unknown_or_foreign_payment_is_404(
    http: AsyncClient, api_key: str
) -> None:
    created = (await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))).json()
    stranger = await register(http, 'stranger')

    unknown = await http.get(f'{URL}/{uuid.uuid4()}', headers=headers(api_key))
    foreign = await http.get(f'{URL}/{created["payment_id"]}', headers=headers(stranger))

    assert unknown.status_code == foreign.status_code == 404  # noqa: PLR2004


async def test_deactivated_client_is_rejected(
    http: AsyncClient, api_key: str, session: AsyncSession
) -> None:
    client = (await session.execute(select(Client))).scalar_one()
    client.is_active = False
    await session.commit()

    response = await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))

    assert response.status_code == 401  # noqa: PLR2004


async def test_malformed_payment_id_is_422(http: AsyncClient, api_key: str) -> None:
    response = await http.get(f'{URL}/not-a-uuid', headers=headers(api_key))
    assert response.status_code == 422  # noqa: PLR2004


async def test_lost_insert_race_falls_back_to_the_winner(
    http: AsyncClient,
    api_key: str,
    session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The pre-check misses (concurrent winner), the atomic INSERT catches it."""
    first = await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))
    original = PaymentRepo.get_by_idempotency_key
    calls = {'n': 0}

    async def blind_first_call(
        self: PaymentRepo, client_id: uuid.UUID, key: str
    ) -> Payment | None:
        calls['n'] += 1
        if calls['n'] == 1:
            return None
        return await original(self, client_id, key)

    monkeypatch.setattr(PaymentRepo, 'get_by_idempotency_key', blind_first_call)

    second = await http.post(URL, json=PAYMENT_BODY, headers=headers(api_key))
    conflict = await http.post(
        URL, json=PAYMENT_BODY | {'amount': '1.00'}, headers=headers(api_key)
    )
    calls['n'] = 0
    conflict = await http.post(
        URL, json=PAYMENT_BODY | {'amount': '1.00'}, headers=headers(api_key)
    )

    assert second.json() == first.json()
    assert conflict.status_code == 409  # noqa: PLR2004
    assert await count(session, Payment) == 1
    assert await count(session, Outbox) == 1
