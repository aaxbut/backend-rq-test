from faststream.rabbit import Channel, RabbitBroker
from faststream.rabbit.fastapi import RabbitRouter
from wireup import injectable

from app.core.config import EnvSecrets


@injectable
def rabbit_broker(settings: 'EnvSecrets') -> RabbitBroker:
    return RabbitBroker(settings.RABBITMQ_DSN, default_channel=Channel(prefetch_count=10))



@injectable
def rabbit_router(settings: 'EnvSecrets') -> RabbitRouter:
    return RabbitRouter(settings.RABBITMQ_DSN, default_channel=Channel(prefetch_count=10))
