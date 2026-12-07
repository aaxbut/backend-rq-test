import json
import logging

import httpx
import pytest

from app.models.payment import Payment
from app.services.webhook import WebhookDeliveryError, WebhookSender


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


@pytest.mark.parametrize('status_code', [400, 404, 500, 503])
async def test_non_2xx_is_a_delivery_error(
    pending_payment: Payment, logger: logging.Logger, status_code: int
) -> None:
    webhook, client = sender(
        httpx.MockTransport(lambda _: httpx.Response(status_code)), logger
    )

    async with client:
        with pytest.raises(WebhookDeliveryError):
            await webhook.send(pending_payment)


async def test_network_error_is_a_delivery_error(
    pending_payment: Payment, logger: logging.Logger
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        message = 'connection refused'
        raise httpx.ConnectError(message, request=request)

    webhook, client = sender(httpx.MockTransport(handler), logger)

    async with client:
        with pytest.raises(WebhookDeliveryError):
            await webhook.send(pending_payment)
