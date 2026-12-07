import logging
from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from wireup import injectable

from app.core.config import EnvSecrets


@injectable(lifetime='scoped')
async def db_session(
    session_maker: async_sessionmaker[AsyncSession],
    logger: logging.Logger,
) -> AsyncIterator[AsyncSession]:
    async with session_maker() as session:
        try:
            yield session
        except Exception as exc:
            await session.rollback()
            logger.warning('Exception caught. Roll DB changes back.: %s', exc)
            raise
        else:
            await session.commit()
            logger.debug('DB changes committed')


@injectable
def make_engine(settings: 'EnvSecrets') -> AsyncEngine:
    return create_async_engine(
        url=settings.DB_DSN,
        echo=settings.DEBUG,
        pool_size=settings.PG_POOL_SIZE,
        max_overflow=settings.PG_MAX_OVERFLOW,
    )


@injectable
def make_session_maker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
