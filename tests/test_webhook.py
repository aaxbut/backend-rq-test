import json
import logging

import httpx
import pytest

from app.models.payment import Payment
from app.services.webhook import WebhookDeliveryError, WebhookSender, is_retryable


def sender(
    handler: httpx.MockTransport, logger: logging.Logger
) -> tuple[WebhookSender, httpx.AsyncClient]:
    client = httpx.AsyncClient(transport=handler)
    return WebhookSender(client, logger), client


async def test_posts_payment_json_to_webhook_url(
    pending_payment: Payment, logger: logging.Logger
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(204)

    webhook, client = sender(httpx.MockTransport(handler), logger)
    async with client:
        await webhook.send(pending_payment)

    request = seen[0]
    assert str(request.url) == pending_payment.webhook_url
    body = json.loads(request.content)
    assert body['payment_id'] == str(pending_payment.id)
    assert body['status'] == 'pending'
    assert body['amount'] == '5.00'
    assert body['currency'] == 'EUR'


RETRYABLE = [408, 429, 500, 502, 503, 504]
FINAL = [301, 400, 401, 403, 404, 410, 422]


@pytest.mark.parametrize(
    ('status_code', 'retryable'),
    [(code, True) for code in RETRYABLE] + [(code, False) for code in FINAL],
)
async def test_non_2xx_is_a_delivery_error_classified_by_status(
    pending_payment: Payment,
    logger: logging.Logger,
    status_code: int,
    retryable: bool,  # noqa: FBT001
) -> None:
    webhook, client = sender(
        httpx.MockTransport(lambda _: httpx.Response(status_code)), logger
    )

    async with client:
        with pytest.raises(WebhookDeliveryError) as info:
            await webhook.send(pending_payment)

    assert info.value.retryable is retryable
    assert is_retryable(info.value) is retryable


@pytest.mark.parametrize('status_code', [200, 201, 202, 204])
async def test_any_2xx_is_success(
    pending_payment: Payment, logger: logging.Logger, status_code: int
) -> None:
    webhook, client = sender(
        httpx.MockTransport(lambda _: httpx.Response(status_code)), logger
    )

    async with client:
        await webhook.send(pending_payment)


@pytest.mark.parametrize(
    'error', [httpx.ConnectError, httpx.ReadTimeout, httpx.ConnectTimeout]
)
async def test_network_errors_and_timeouts_are_retryable(
    pending_payment: Payment,
    logger: logging.Logger,
    error: type[httpx.TransportError],
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        message = 'boom'
        raise error(message, request=request)

    webhook, client = sender(httpx.MockTransport(handler), logger)

    async with client:
        with pytest.raises(WebhookDeliveryError) as info:
            await webhook.send(pending_payment)

    assert info.value.retryable is True


async def test_non_transport_http_errors_are_final(
    pending_payment: Payment, logger: logging.Logger
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        message = 'bad payload'
        raise httpx.DecodingError(message, request=request)

    webhook, client = sender(httpx.MockTransport(handler), logger)

    async with client:
        with pytest.raises(WebhookDeliveryError) as info:
            await webhook.send(pending_payment)

    assert info.value.retryable is False


def test_other_exceptions_stay_retryable() -> None:
    assert is_retryable(RuntimeError('db down')) is True
