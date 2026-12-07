from typing import Annotated, Literal

from pydantic import Field
from pydantic_settings import BaseSettings
from wireup import injectable

from app.resources.regexps import semver_re

type CookieSameSite = Literal['lax', 'strict', 'none']

type LoggingLevel = Literal[
    'CRITICAL',
    'FATAL',
    'ERROR',
    'WARNING',
    'WARN',
    'INFO',
    'DEBUG',
    'NOTSET',
]


@injectable
class EnvSecrets(BaseSettings):
    class Config:
        env_file = '.env'

    SERVICE_NAME: str = 'payments-service'
    APP_TITLE: str = 'Payments Service'
    DEBUG: bool = False
    ENV: str = 'dev'
    VERSION: Annotated[str, Field(pattern=semver_re)] = '0.1.0'

    DB_DSN: str = 'postgresql+asyncpg://user:password@localhost/database'
    RABBITMQ_DSN: str = 'amqp://payments:payments@localhost:5672/payments'
    RABBITMQ_DEFAULT_PASS: str = 'payments'
    RABBITMQ_DEFAULT_USER: str = 'payments'
    RABBITMQ_DEFAULT_VHOST: str = 'payments'

    # Admin API: empty value disables the admin endpoints
    ADMIN_API_KEY: str = ''

    # RabbitMQ topology
    PAYMENTS_EXCHANGE: str = 'payments'
    PAYMENTS_NEW_QUEUE: str = 'payments.new'
    PAYMENTS_NEW_ROUTING_KEY: str = 'payments.new'
    PAYMENTS_DLX: str = 'payments.dlx'
    PAYMENTS_DLQ: str = 'payments.dlq'

    # Processing / webhook
    GATEWAY_MIN_DELAY_S: float = 2.0
    GATEWAY_MAX_DELAY_S: float = 5.0
    GATEWAY_SUCCESS_RATE: float = 0.9
    MAX_ATTEMPTS: int = 3
    RETRY_BASE_DELAY_S: float = 1.0
    WEBHOOK_TIMEOUT_S: float = 5.0
    OUTBOX_POLL_INTERVAL_S: float = 1.0
    OUTBOX_BATCH_SIZE: int = 50

    PG_POOL_SIZE: int = 10
    PG_MAX_OVERFLOW: int = 5
    PG_POOL_RECYCLE: int = 1800

    LOGGING_LEVEL: LoggingLevel = 'INFO'
    LOGGING_FORMAT: str = '[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s'
