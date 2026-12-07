import logging

import httpx
from wireup import injectable

from app.models.payment import Payment
from app.schemas.payment import PaymentSchema


class WebhookDeliveryError(Exception):
    """Webhook receiver did not acknowledge the notification."""


@injectable(lifetime='scoped')
class WebhookSender:
    def __init__(self, client: httpx.AsyncClient, logger: logging.Logger) -> None:
        self._client = client
        self._logger = logger

    async def send(self, payment: Payment) -> None:
        body = PaymentSchema.model_validate(payment).model_dump(mode='json')
        try:
            response = await self._client.post(payment.webhook_url, json=body)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            message = f'Webhook to {payment.webhook_url} failed: {exc!r}'
            raise WebhookDeliveryError(message) from exc
        self._logger.info('Webhook delivered for payment %s', payment.id)
