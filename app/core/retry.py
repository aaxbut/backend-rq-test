import asyncio
import logging
from collections.abc import Awaitable, Callable


async def retry_async[T](
    func: Callable[[], Awaitable[T]],
    *,
    attempts: int,
    base_delay: float,
    logger: logging.Logger,
) -> T:
    """Run ``func`` up to ``attempts`` times, backing off ``base * 2**n`` between tries.

    The last error is re-raised once attempts are exhausted.
    """
    attempt = 1
    while True:
        try:
            return await func()
        except Exception as exc:
            if attempt >= attempts:
                logger.error('Giving up after %d attempts: %s', attempt, exc)  # noqa: TRY400
                raise
            delay = base_delay * 2 ** (attempt - 1)
            logger.warning(
                'Attempt %d/%d failed: %s. Retry in %.1fs', attempt, attempts, exc, delay
            )
            await asyncio.sleep(delay)
            attempt += 1
