from dataclasses import dataclass

from faststream.rabbit import (
    Channel,
    ExchangeType,
    RabbitBroker,
    RabbitExchange,
    RabbitQueue,
)
from wireup import injectable

from app.core.config import EnvSecrets


@dataclass(frozen=True, slots=True)
class PaymentsTopology:
    """RabbitMQ layout: ``payments`` -> ``payments.new``; rejects go to the DLX/DLQ."""

    exchange: RabbitExchange
    routing_key: str
    queue: RabbitQueue
    dlx: RabbitExchange
    dlq: RabbitQueue


@injectable
def rabbit_broker(settings: EnvSecrets) -> RabbitBroker:
    return RabbitBroker(settings.RABBITMQ_DSN, default_channel=Channel(prefetch_count=10))


@injectable
def payments_topology(settings: EnvSecrets) -> PaymentsTopology:
    return PaymentsTopology(
        exchange=RabbitExchange(
            settings.PAYMENTS_EXCHANGE, type=ExchangeType.DIRECT, durable=True
        ),
        routing_key=settings.PAYMENTS_NEW_ROUTING_KEY,
        queue=RabbitQueue(
            settings.PAYMENTS_NEW_QUEUE,
            durable=True,
            routing_key=settings.PAYMENTS_NEW_ROUTING_KEY,
            arguments={
                'x-dead-letter-exchange': settings.PAYMENTS_DLX,
                'x-dead-letter-routing-key': settings.PAYMENTS_DLQ,
            },
        ),
        dlx=RabbitExchange(settings.PAYMENTS_DLX, type=ExchangeType.DIRECT, durable=True),
        dlq=RabbitQueue(
            settings.PAYMENTS_DLQ, durable=True, routing_key=settings.PAYMENTS_DLQ
        ),
    )


async def declare_dead_letter_topology(
    broker: RabbitBroker, topology: PaymentsTopology
) -> None:
    """Declare DLX + DLQ and bind them (the main queue is declared by its subscriber)."""
    dlx = await broker.declare_exchange(topology.dlx)
    dlq = await broker.declare_queue(topology.dlq)
    await dlq.bind(dlx, routing_key=topology.dlq.routing())
