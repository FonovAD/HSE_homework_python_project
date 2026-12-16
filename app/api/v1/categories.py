from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentAdmin, DbSession, PageParams
from app.schemas.category import CategoryCreate, CategoryRead, CategoryUpdate, CategoryWithCount
from app.schemas.common import Page
from app.services import categories as categories_service

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=Page[CategoryWithCount])
async def list_categories(
    db: DbSession,
    pagination: PageParams,
    search: Annotated[str | None, Query(max_length=128)] = None,
) -> dict:
    return await categories_service.list_categories(db, page=pagination.page, size=pagination.size, search=search)


@router.get("/{category_id}", response_model=CategoryRead)
async def get_category(category_id: int, db: DbSession) -> CategoryRead:
    return await categories_service.get_category_or_404(db, category_id)


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category(data: CategoryCreate, db: DbSession, admin: CurrentAdmin) -> CategoryRead:
    return await categories_service.create_category(db, data)


@router.patch("/{category_id}", response_model=CategoryRead)
async def update_category(
    category_id: int,
    data: CategoryUpdate,
    db: DbSession,
    admin: CurrentAdmin,
) -> CategoryRead:
    category = await categories_service.get_category_or_404(db, category_id)
    return await categories_service.update_category(db, category, data)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(category_id: int, db: DbSession, admin: CurrentAdmin) -> Response:
    category = await categories_service.get_category_or_404(db, category_id)
    await categories_service.delete_category(db, category)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
