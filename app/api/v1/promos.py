from fastapi import APIRouter, HTTPException, Response, status

from app.api.deps import CurrentAdmin, CurrentUserOptional, DbSession, PageParams
from app.models.enums import UserRole
from app.schemas.common import Page, page_payload
from app.schemas.promo import PromoCreate, PromoRead, PromoUpdate
from app.services import promos as promos_service

router = APIRouter(prefix="/promos", tags=["promos"])


@router.get("", response_model=Page[PromoRead])
async def list_promos(
    db: DbSession,
    pagination: PageParams,
    include_inactive: bool = False,
    current_user: CurrentUserOptional = None,
) -> dict:
    if include_inactive:
        if current_user is None or current_user.role != UserRole.ADMIN:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin permissions required")
        items, total = await promos_service.list_promos(
            db,
            page=pagination.page,
            size=pagination.size,
            include_inactive=True,
        )
        return page_payload(items, total, pagination.page, pagination.size)
    return await promos_service.list_active_promos(db, page=pagination.page, size=pagination.size)


@router.get("/{promo_id}", response_model=PromoRead)
async def get_promo(promo_id: int, db: DbSession) -> PromoRead:
    return await promos_service.get_promo_or_404(db, promo_id)


@router.post("", response_model=PromoRead, status_code=status.HTTP_201_CREATED)
async def create_promo(data: PromoCreate, db: DbSession, admin: CurrentAdmin) -> PromoRead:
    return await promos_service.create_promo(db, data)


@router.patch("/{promo_id}", response_model=PromoRead)
async def update_promo(promo_id: int, data: PromoUpdate, db: DbSession, admin: CurrentAdmin) -> PromoRead:
    promo = await promos_service.get_promo_or_404(db, promo_id)
    return await promos_service.update_promo(db, promo, data)


@router.delete("/{promo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_promo(promo_id: int, db: DbSession, admin: CurrentAdmin) -> Response:
    promo = await promos_service.get_promo_or_404(db, promo_id)
    await promos_service.delete_promo(db, promo)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
