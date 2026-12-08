import asyncio
import logging
from collections.abc import Awaitable, Callable


async def retry_async[T](
    func: Callable[[], Awaitable[T]],
    *,
    attempts: int,
    base_delay: float,
    logger: logging.Logger,
    should_retry: Callable[[Exception], bool] = lambda _: True,
) -> T:
    """Run ``func`` up to ``attempts`` times, backing off ``base * 2**n`` between tries.

    The last error is re-raised once attempts are exhausted, or immediately when
    ``should_retry`` says the error is final.
    """
    attempt = 1
    while True:
        try:
            return await func()
        except Exception as exc:
            if attempt >= attempts or not should_retry(exc):
                logger.error('Giving up after %d attempt(s): %s', attempt, exc)  # noqa: TRY400
                raise
            delay = base_delay * 2 ** (attempt - 1)
            logger.warning(
                'Attempt %d/%d failed: %s. Retry in %.1fs', attempt, attempts, exc, delay
            )
            await asyncio.sleep(delay)
            attempt += 1
