import uuid
from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import EnvSecrets
from app.core.containers import container
from app.models.outbox import Outbox
from app.models.payment import Payment
from app.resources.enums import PaymentStatus
from tests.conftest import ADMIN_KEY, PAYMENT_BODY, register

ADMIN = {'X-Admin-Key': ADMIN_KEY}
PAY = '/api/v1/payments'
A = '/api/v1/admin'


def pay_headers(key: str, idem: str) -> dict[str, str]:
    return {'X-API-Key': key, 'Idempotency-Key': idem}


async def client_id_of(http: AsyncClient, name: str) -> str:
    page = (await http.get(f'{A}/clients', headers=ADMIN)).json()
    return str(next(c['id'] for c in page['items'] if c['name'] == name))


# --- admin auth -------------------------------------------------------------


@pytest.mark.parametrize(
    ('method', 'path'),
    [
        ('GET', f'{A}/clients'),
        ('GET', f'{A}/payments'),
        ('GET', f'{A}/outbox'),
        ('POST', f'{A}/clients/{uuid.uuid4()}/deactivate'),
        ('POST', f'{A}/clients/{uuid.uuid4()}/activate'),
        ('POST', f'{A}/clients/{uuid.uuid4()}/rotate-key'),
    ],
)
async def test_admin_endpoints_require_admin_key(
    http: AsyncClient, method: str, path: str
) -> None:
    missing = await http.request(method, path)
    wrong = await http.request(method, path, headers={'X-Admin-Key': 'nope'})

    assert missing.status_code == wrong.status_code == 401  # noqa: PLR2004


async def test_client_api_key_does_not_grant_admin_access(
    http: AsyncClient, api_key: str
) -> None:
    response = await http.get(f'{A}/clients', headers={'X-Admin-Key': api_key})
    assert response.status_code == 401  # noqa: PLR2004


async def test_admin_api_is_disabled_without_configured_key(http: AsyncClient) -> None:
    with container.override.injectable(EnvSecrets, new=EnvSecrets(ADMIN_API_KEY='')):
        response = await http.get(f'{A}/clients', headers={'X-Admin-Key': ''})
        guess = await http.get(f'{A}/clients', headers={'X-Admin-Key': 'anything'})

    assert response.status_code == guess.status_code == 401  # noqa: PLR2004


# --- clients ----------------------------------------------------------------


async def test_list_clients_is_paginated_and_hides_keys(http: AsyncClient) -> None:
    keys = [await register(http, f'c{i}') for i in range(3)]

    page = (await http.get(f'{A}/clients?limit=2', headers=ADMIN)).json()
    rest = (await http.get(f'{A}/clients?limit=2&offset=2', headers=ADMIN)).json()

    assert (page['total'], page['limit'], page['offset']) == (3, 2, 0)
    assert len(page['items']) == 2  # noqa: PLR2004
    assert len(rest['items']) == 1
    assert {'id', 'name', 'api_key_prefix', 'is_active', 'created_at'} == page['items'][
        0
    ].keys()
    dumped = str(page) + str(rest)
    assert not any(key in dumped for key in keys)


@pytest.mark.parametrize('query', ['limit=0', 'limit=101', 'offset=-1'])
async def test_pagination_bounds_are_validated(http: AsyncClient, query: str) -> None:
    response = await http.get(f'{A}/clients?{query}', headers=ADMIN)
    assert response.status_code == 422  # noqa: PLR2004


async def test_deactivate_blocks_client_and_activate_restores_it(
    http: AsyncClient,
) -> None:
    key = await register(http, 'acme')
    cid = await client_id_of(http, 'acme')

    off = await http.post(f'{A}/clients/{cid}/deactivate', headers=ADMIN)
    blocked = await http.post(PAY, json=PAYMENT_BODY, headers=pay_headers(key, 'k'))
    on = await http.post(f'{A}/clients/{cid}/activate', headers=ADMIN)
    allowed = await http.post(PAY, json=PAYMENT_BODY, headers=pay_headers(key, 'k'))

    assert off.json()['is_active'] is False
    assert blocked.status_code == 401  # noqa: PLR2004
    assert on.json()['is_active'] is True
    assert allowed.status_code == 202  # noqa: PLR2004


async def test_rotate_key_replaces_the_old_key(http: AsyncClient) -> None:
    old = await register(http, 'acme')
    cid = await client_id_of(http, 'acme')

    rotated = await http.post(f'{A}/clients/{cid}/rotate-key', headers=ADMIN)
    new = rotated.json()['api_key']

    assert rotated.status_code == 200  # noqa: PLR2004
    assert new != old
    with_old = await http.post(PAY, json=PAYMENT_BODY, headers=pay_headers(old, 'k'))
    with_new = await http.post(PAY, json=PAYMENT_BODY, headers=pay_headers(new, 'k'))
    assert with_old.status_code == 401  # noqa: PLR2004
    assert with_new.status_code == 202  # noqa: PLR2004
    listed = (await http.get(f'{A}/clients', headers=ADMIN)).json()['items'][0]
    assert listed['api_key_prefix'] == new[:12]


@pytest.mark.parametrize('action', ['activate', 'deactivate', 'rotate-key'])
async def test_unknown_client_is_404(http: AsyncClient, action: str) -> None:
    response = await http.post(f'{A}/clients/{uuid.uuid4()}/{action}', headers=ADMIN)
    assert response.status_code == 404  # noqa: PLR2004


# --- payments ---------------------------------------------------------------


async def seed_payments(http: AsyncClient) -> tuple[str, str]:
    """Two clients, three payments; returns (acme_id, beta_id)."""
    acme, beta = await register(http, 'acme'), await register(http, 'beta')
    for idem in ('a1', 'a2'):
        await http.post(PAY, json=PAYMENT_BODY, headers=pay_headers(acme, idem))
    await http.post(PAY, json=PAYMENT_BODY, headers=pay_headers(beta, 'b1'))
    return await client_id_of(http, 'acme'), await client_id_of(http, 'beta')


async def test_list_payments_returns_all_clients_newest_first(http: AsyncClient) -> None:
    acme_id, beta_id = await seed_payments(http)

    page = (await http.get(f'{A}/payments', headers=ADMIN)).json()

    assert page['total'] == 3  # noqa: PLR2004
    assert {p['client_id'] for p in page['items']} == {acme_id, beta_id}
    created = [p['created_at'] for p in page['items']]
    assert created == sorted(created, reverse=True)


async def test_list_payments_filters(http: AsyncClient, session: AsyncSession) -> None:
    acme_id, _ = await seed_payments(http)
    await session.execute(
        update(Payment)
        .where(Payment.idempotency_key == 'a1')
        .values(status=PaymentStatus.FAILED)
    )
    await session.commit()

    by_client = (
        await http.get(f'{A}/payments?client_id={acme_id}', headers=ADMIN)
    ).json()
    by_status = (await http.get(f'{A}/payments?status=failed', headers=ADMIN)).json()
    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    after = await http.get(
        f'{A}/payments', params={'created_from': future}, headers=ADMIN
    )
    before = await http.get(f'{A}/payments', params={'created_to': future}, headers=ADMIN)

    assert by_client['total'] == 2  # noqa: PLR2004
    assert [p['idempotency_key'] for p in by_status['items']] == ['a1']
    assert after.json()['total'] == 0
    assert before.json()['total'] == 3  # noqa: PLR2004


async def test_list_payments_pagination_and_bad_status(http: AsyncClient) -> None:
    await seed_payments(http)

    first = (await http.get(f'{A}/payments?limit=2', headers=ADMIN)).json()
    second = (await http.get(f'{A}/payments?limit=2&offset=2', headers=ADMIN)).json()
    bad = await http.get(f'{A}/payments?status=lost', headers=ADMIN)

    assert (len(first['items']), len(second['items']), first['total']) == (2, 1, 3)
    assert {p['payment_id'] for p in first['items']}.isdisjoint({
        p['payment_id'] for p in second['items']
    })
    assert bad.status_code == 422  # noqa: PLR2004


# --- outbox -----------------------------------------------------------------


async def test_outbox_stats(http: AsyncClient, session: AsyncSession) -> None:
    empty = (await http.get(f'{A}/outbox', headers=ADMIN)).json()
    assert empty == {'pending': 0, 'oldest_pending_at': None}

    await seed_payments(http)
    pending = (await http.get(f'{A}/outbox', headers=ADMIN)).json()
    assert pending['pending'] == 3  # noqa: PLR2004
    assert pending['oldest_pending_at'] is not None

    await session.execute(update(Outbox).values(published_at=datetime.now(UTC)))
    await session.commit()
    done = (await http.get(f'{A}/outbox', headers=ADMIN)).json()
    assert done == {'pending': 0, 'oldest_pending_at': None}
