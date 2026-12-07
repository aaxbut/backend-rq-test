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
    API_ROOT_PATH: str = ''
    OPENAPI_URL: str = '/openapi.json'

    DB_DSN: str = 'postgresql+asyncpg://user:password@localhost/database'
    RABBITMQ_DSN: str = 'amqp://parse_worker:parse-worker@localhost:5672/parse-worker'
    RABBITMQ_DEFAULT_PASS: str = 'parse-worker'
    RABBITMQ_DEFAULT_USER: str = 'parse_worker'
    RABBITMQ_DEFAULT_VHOST: str = 'parse-worker'

    PG_POOL_SIZE: int = 10
    PG_MAX_OVERFLOW: int = 5
    PG_POOL_RECYCLE: int = 1800

    ENABLE_DOCS: bool = True

    LOGGING_LEVEL: LoggingLevel = 'INFO'
    LOGGING_FORMAT: str = '[%(asctime)s] [%(levelname)s] [%(name)s]: %(message)s'

    @property
    def openapi_url(self) -> str:
        return self.API_ROOT_PATH + self.OPENAPI_URL

    @property
    def api_root_path_non_empty(self) -> str:
        return self.API_ROOT_PATH or '/'
