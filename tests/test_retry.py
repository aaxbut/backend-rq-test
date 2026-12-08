import logging

import pytest

from app.core.retry import retry_async


class Flaky:
    def __init__(self, failures: int) -> None:
        self.failures = failures
        self.calls = 0

    async def __call__(self) -> str:
        self.calls += 1
        if self.calls <= self.failures:
            message = f'boom {self.calls}'
            raise RuntimeError(message)
        return 'done'


@pytest.fixture
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    recorded: list[float] = []

    async def fake_sleep(delay: float) -> None:  # noqa: RUF029
        recorded.append(delay)

    monkeypatch.setattr('app.core.retry.asyncio.sleep', fake_sleep)
    return recorded


async def test_succeeds_after_transient_failures_with_exponential_backoff(
    sleeps: list[float], logger: logging.Logger
) -> None:
    func = Flaky(failures=2)

    result = await retry_async(func, attempts=3, base_delay=1.0, logger=logger)

    assert result == 'done'
    assert func.calls == 3  # noqa: PLR2004
    assert sleeps == [1.0, 2.0]


async def test_raises_last_error_after_exhausting_attempts(
    sleeps: list[float], logger: logging.Logger
) -> None:
    func = Flaky(failures=10)

    with pytest.raises(RuntimeError, match='boom 3'):
        await retry_async(func, attempts=3, base_delay=1.0, logger=logger)

    assert func.calls == 3  # noqa: PLR2004
    assert sleeps == [1.0, 2.0]


async def test_no_retry_on_first_success(
    sleeps: list[float], logger: logging.Logger
) -> None:
    func = Flaky(failures=0)

    await retry_async(func, attempts=3, base_delay=1.0, logger=logger)

    assert func.calls == 1
    assert sleeps == []


async def test_final_error_stops_immediately_without_waiting(
    sleeps: list[float], logger: logging.Logger
) -> None:
    func = Flaky(failures=10)

    with pytest.raises(RuntimeError, match='boom 1'):
        await retry_async(
            func,
            attempts=3,
            base_delay=1.0,
            logger=logger,
            should_retry=lambda exc: False,
        )

    assert func.calls == 1
    assert sleeps == []
