from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentAdmin, DbSession, PageParams
from app.models.enums import UserRole
from app.schemas.common import Page, page_payload
from app.schemas.user import UserRead, UserRoleUpdate, UserUpdate
from app.services import users as users_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("", response_model=Page[UserRead])
async def list_users(
    db: DbSession,
    admin: CurrentAdmin,
    pagination: PageParams,
    search: Annotated[str | None, Query(max_length=255)] = None,
    role: UserRole | None = None,
) -> dict:
    items, total = await users_service.list_users(
        db,
        page=pagination.page,
        size=pagination.size,
        search=search,
        role=role,
    )
    return page_payload(items, total, pagination.page, pagination.size)


@router.get("/{user_id}", response_model=UserRead)
async def get_user(user_id: int, db: DbSession, admin: CurrentAdmin) -> UserRead:
    return await users_service.get_user_or_404(db, user_id)


@router.patch("/{user_id}", response_model=UserRead)
async def update_user(user_id: int, data: UserUpdate, db: DbSession, admin: CurrentAdmin) -> UserRead:
    user = await users_service.get_user_or_404(db, user_id)
    return await users_service.update_user(db, user, data)


@router.patch("/{user_id}/role", response_model=UserRead)
async def update_user_role(
    user_id: int,
    data: UserRoleUpdate,
    db: DbSession,
    admin: CurrentAdmin,
) -> UserRead:
    user = await users_service.get_user_or_404(db, user_id)
    return await users_service.set_user_role(db, admin, user, data.role)
