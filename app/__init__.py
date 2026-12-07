from faststream import AckPolicy, FastStream
from faststream.rabbit import RabbitBroker
from faststream.specification import AsyncAPI

from app.core.containers import container
from app.core.queue import PaymentsTopology, declare_dead_letter_topology
from app.handlers.payments import payment_new_handler
from app.services.outbox_publisher import OutboxPublisher


async def create_app() -> FastStream:
    broker = await container.get(RabbitBroker)
    topology = await container.get(PaymentsTopology)
    publisher = await container.get(OutboxPublisher)

    # REJECT_ON_ERROR -> requeue=False, so exhausted messages go to the DLX/DLQ.
    broker.subscriber(
        topology.queue, topology.exchange, ack_policy=AckPolicy.REJECT_ON_ERROR
    )(payment_new_handler)

    app = FastStream(broker, specification=AsyncAPI())

    @app.after_startup
    async def _start_outbox() -> None:
        await declare_dead_letter_topology(broker, topology)
        publisher.start()

    @app.on_shutdown
    async def _stop_outbox() -> None:
        await publisher.stop()
        await container.close()

    return app
