from faststream import FastStream
from faststream.rabbit import RabbitBroker
from faststream.specification import AsyncAPI

from app.core.containers import container


async def create_app() -> FastStream:
    broker = await container.get(RabbitBroker)
    return FastStream(broker, specification=AsyncAPI())
