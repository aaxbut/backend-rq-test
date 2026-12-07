import asyncio
import random
from typing import Protocol

from wireup import injectable

from app.core.config import EnvSecrets
from app.models.payment import Payment


class PaymentGateway(Protocol):
    async def charge(self, payment: Payment) -> bool:
        """Return ``True`` if the external gateway accepted the payment."""
        ...


@injectable(as_type=PaymentGateway)
class EmulatedGateway:
    """Fake gateway: sleeps 2-5 s, succeeds 90% of the time (configurable)."""

    def __init__(self, settings: EnvSecrets) -> None:
        self._min = settings.GATEWAY_MIN_DELAY_S
        self._max = settings.GATEWAY_MAX_DELAY_S
        self._success_rate = settings.GATEWAY_SUCCESS_RATE

    async def charge(self, payment: Payment) -> bool:
        await asyncio.sleep(random.uniform(self._min, self._max))
        return random.random() < self._success_rate
