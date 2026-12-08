import logging
from http import HTTPStatus

import httpx
from wireup import injectable

from app.models.payment import Payment
from app.schemas.payment import PaymentSchema

#: Client errors that are transient; every other 4xx (and 3xx) is a final refusal.
RETRYABLE_CLIENT_STATUSES = frozenset({
    HTTPStatus.REQUEST_TIMEOUT,
    HTTPStatus.TOO_MANY_REQUESTS,
})


class WebhookDeliveryError(Exception):
    """Webhook receiver did not acknowledge the notification.

    ``retryable`` is ``False`` when repeating cannot help (400, 404, 410, ...).
    """

    def __init__(self, message: str, *, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


def is_retryable_status(status_code: int) -> bool:
    """5xx (receiver-side failure), 408 and 429 are worth another attempt."""
    return status_code >= HTTPStatus.INTERNAL_SERVER_ERROR or (
        status_code in RETRYABLE_CLIENT_STATUSES
    )


def is_retryable(exc: Exception) -> bool:
    """Retry policy for the whole processing step: only final refusals stop early."""
    return not isinstance(exc, WebhookDeliveryError) or exc.retryable


@injectable(lifetime='scoped')
class WebhookSender:
    def __init__(self, client: httpx.AsyncClient, logger: logging.Logger) -> None:
        self._client = client
        self._logger = logger

    async def send(self, payment: Payment) -> None:
        body = PaymentSchema.model_validate(payment).model_dump(mode='json')
        url = payment.webhook_url
        try:
            response = await self._client.post(url, json=body)
        except httpx.TransportError as exc:  # connect/read errors, timeouts
            message = f'Webhook to {url} failed: {exc!r}'
            raise WebhookDeliveryError(message) from exc
        except httpx.HTTPError as exc:
            message = f'Webhook to {url} failed: {exc!r}'
            raise WebhookDeliveryError(message, retryable=False) from exc

        if not response.is_success:
            message = f'Webhook to {url} answered {response.status_code}'
            raise WebhookDeliveryError(
                message, retryable=is_retryable_status(response.status_code)
            )
        self._logger.info('Webhook delivered for payment %s', payment.id)
