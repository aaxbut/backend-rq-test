import pytest

from app.core.config import EnvSecrets
from app.models.payment import Payment
from app.services.gateway import EmulatedGateway


@pytest.mark.parametrize(('rate', 'expected'), [(1.0, True), (0.0, False)])
async def test_success_rate_controls_outcome(
    pending_payment: Payment,
    rate: float,
    expected: bool,  # noqa: FBT001
) -> None:
    gateway = EmulatedGateway(
        EnvSecrets(
            GATEWAY_MIN_DELAY_S=0, GATEWAY_MAX_DELAY_S=0, GATEWAY_SUCCESS_RATE=rate
        )
    )

    assert await gateway.charge(pending_payment) is expected


def test_default_delay_window_matches_the_spec() -> None:
    settings = EnvSecrets()

    assert (settings.GATEWAY_MIN_DELAY_S, settings.GATEWAY_MAX_DELAY_S) == (2.0, 5.0)
    assert pytest.approx(0.9) == settings.GATEWAY_SUCCESS_RATE
    assert settings.MAX_ATTEMPTS == 3  # noqa: PLR2004
