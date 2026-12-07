from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.outbox import Outbox


class OutboxRepo:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def lock_unpublished(self, limit: int) -> Sequence[Outbox]:
        """Oldest unpublished events; rows are locked, locked ones are skipped."""
        stmt = (
            select(Outbox)
            .where(Outbox.published_at.is_(None))
            .order_by(Outbox.created_at)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
        result = await self._session.execute(stmt)
        return result.scalars().all()

    async def pending_stats(self) -> tuple[int, datetime | None]:
        """Number of unpublished events and the creation time of the oldest one."""
        stmt = select(func.count(), func.min(Outbox.created_at)).where(
            Outbox.published_at.is_(None)
        )
        count, oldest = (await self._session.execute(stmt)).one()
        return int(count), oldest
