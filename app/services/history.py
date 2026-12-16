from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.history import ViewHistory
from app.models.user import User, utcnow
from app.services.pagination import paginate


async def record_view(db: AsyncSession, user_id: int, product_id: int) -> None:
    entry = await db.scalar(
        select(ViewHistory).where(ViewHistory.user_id == user_id, ViewHistory.product_id == product_id)
    )
    if entry is None:
        db.add(ViewHistory(user_id=user_id, product_id=product_id))
    else:
        entry.view_count += 1
        entry.viewed_at = utcnow()
    await db.commit()


async def list_history(db: AsyncSession, user: User, *, page: int, size: int) -> tuple[list[ViewHistory], int]:
    stmt = (
        select(ViewHistory)
        .options(selectinload(ViewHistory.product))
        .where(ViewHistory.user_id == user.id)
        .order_by(ViewHistory.viewed_at.desc(), ViewHistory.id.desc())
    )
    return await paginate(db, stmt, page, size)


async def clear_history(db: AsyncSession, user: User) -> None:
    await db.execute(delete(ViewHistory).where(ViewHistory.user_id == user.id))
    await db.commit()
