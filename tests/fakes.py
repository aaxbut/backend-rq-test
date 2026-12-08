import uuid

from app.models.payment import Payment
from app.resources.enums import PaymentStatus
from app.services.webhook import WebhookDeliveryError


class FakeGateway:
    def __init__(self, *, accept: bool) -> None:
        self.accept = accept
        self.calls = 0

    async def charge(self, payment: Payment) -> bool:
        self.calls += 1
        return self.accept


class FakeWebhook:
    def __init__(self, *, fail: bool = False, retryable: bool = True) -> None:
        self.fail = fail
        self.retryable = retryable
        self.attempts = 0
        self.sent: list[tuple[uuid.UUID, PaymentStatus]] = []

    async def send(self, payment: Payment) -> None:
        self.attempts += 1
        if self.fail:
            message = 'receiver is down'
            raise WebhookDeliveryError(message, retryable=self.retryable)
        self.sent.append((payment.id, payment.status))
