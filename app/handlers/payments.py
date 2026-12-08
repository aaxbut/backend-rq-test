import logging

from wireup import Injected, inject_from_container

from app.core.config import EnvSecrets
from app.core.containers import container
from app.core.retry import retry_async
from app.schemas.events import PaymentNewEvent
from app.services.processor import PaymentProcessor
from app.services.webhook import is_retryable


@inject_from_container(container, hide_annotated_names=True)
async def payment_new_handler(
    event: PaymentNewEvent,
    settings: Injected[EnvSecrets],
    logger: Injected[logging.Logger],
) -> None:
    """Handle ``payments.new``.

    After MAX_ATTEMPTS failures, or at once for a final refusal (e.g. webhook 4xx),
    the error bubbles up and the message is rejected (requeue=False) into the DLQ.
    """
    logger.info('Incoming payment event: %s', event.payment_id)

    async def attempt() -> None:
        # fresh scope (and DB session) per attempt
        async with container.enter_scope() as scope:
            processor = await scope.get(PaymentProcessor)
            await processor.process(event.payment_id)

    await retry_async(
        attempt,
        attempts=settings.MAX_ATTEMPTS,
        base_delay=settings.RETRY_BASE_DELAY_S,
        logger=logger,
        should_retry=is_retryable,
    )
