import json
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.store import get_store
from app.models.promo import Promo
from app.schemas.promo import PromoCreate, PromoRead, PromoUpdate
from app.services.pagination import paginate

PROMO_CACHE_KEY = "promos:active"


def _active_conditions(now: datetime):
    return (
        Promo.is_active.is_(True),
        or_(Promo.starts_at.is_(None), Promo.starts_at <= now),
        or_(Promo.ends_at.is_(None), Promo.ends_at >= now),
    )


async def _invalidate_cache() -> None:
    await get_store().delete(PROMO_CACHE_KEY)


def _read_list(promos: list[Promo]) -> list[PromoRead]:
    return [PromoRead.model_validate(promo) for promo in promos]


async def list_active_promos(db: AsyncSession, *, page: int, size: int) -> dict:
    settings = get_settings()
    store = get_store()
    cached = await store.get(PROMO_CACHE_KEY)
    promos: list[PromoRead]
    if cached is not None:
        promos = [PromoRead.model_validate(item) for item in json.loads(cached)]
    else:
        rows = list(
            (
                await db.scalars(
                    select(Promo).where(*_active_conditions(datetime.now(timezone.utc))).order_by(Promo.id)
                )
            ).all()
        )
        promos = _read_list(rows)
        payload = json.dumps([promo.model_dump(mode="json") for promo in promos])
        await store.set(PROMO_CACHE_KEY, payload, ex=settings.promo_cache_ttl)
    total = len(promos)
    start = (page - 1) * size
    end = start + size
    items = promos[start:end]
    pages = (total + size - 1) // size if size else 0
    return {"items": items, "total": total, "page": page, "size": size, "pages": pages}


async def list_promos(
    db: AsyncSession,
    *,
    page: int,
    size: int,
    include_inactive: bool = False,
) -> tuple[list[Promo], int]:
    stmt = select(Promo)
    if not include_inactive:
        stmt = stmt.where(Promo.is_active.is_(True))
    stmt = stmt.order_by(Promo.id)
    return await paginate(db, stmt, page, size)


async def get_promo_or_404(db: AsyncSession, promo_id: int) -> Promo:
    promo = await db.get(Promo, promo_id)
    if promo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Promo not found")
    return promo


async def create_promo(db: AsyncSession, data: PromoCreate) -> Promo:
    promo = Promo(**data.model_dump())
    db.add(promo)
    await db.commit()
    await db.refresh(promo)
    await _invalidate_cache()
    return promo


async def update_promo(db: AsyncSession, promo: Promo, data: PromoUpdate) -> Promo:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(promo, field, value)
    if promo.starts_at and promo.ends_at and promo.ends_at <= promo.starts_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="ends_at must be greater than starts_at")
    await db.commit()
    await db.refresh(promo)
    await _invalidate_cache()
    return promo


async def delete_promo(db: AsyncSession, promo: Promo) -> None:
    await db.delete(promo)
    await db.commit()
    await _invalidate_cache()
