from app.core.config import EnvSecrets
from app.core.queue import payments_topology


def test_main_queue_dead_letters_into_dlq() -> None:
    settings = EnvSecrets()
    topology = payments_topology(settings)

    assert topology.queue.name == 'payments.new'
    arguments = topology.queue.arguments or {}
    assert arguments['x-dead-letter-exchange'] == settings.PAYMENTS_DLX
    assert arguments['x-dead-letter-routing-key'] == settings.PAYMENTS_DLQ
    assert topology.dlx.name == settings.PAYMENTS_DLX
    assert topology.dlq.name == settings.PAYMENTS_DLQ
    assert topology.queue.durable
    assert topology.dlq.durable
