from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentAdmin, CurrentUser, CurrentUserOptional, DbSession, PageParams
from app.schemas.common import Page, page_payload
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate, SortField, SortOrder
from app.schemas.review import ReviewCreate, ReviewRead
from app.services import history as history_service
from app.services import products as products_service
from app.services import reviews as reviews_service

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=Page[ProductRead])
async def list_products(
    db: DbSession,
    pagination: PageParams,
    category_id: Annotated[int | None, Query(gt=0)] = None,
    min_price: Annotated[float | None, Query(ge=0)] = None,
    max_price: Annotated[float | None, Query(ge=0)] = None,
    min_rating: Annotated[float | None, Query(ge=0, le=5)] = None,
    search: Annotated[str | None, Query(max_length=255)] = None,
    in_stock: bool | None = None,
    sort_by: SortField = "created_at",
    sort_order: SortOrder = "desc",
) -> dict:
    items, total = await products_service.list_products(
        db,
        page=pagination.page,
        size=pagination.size,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        min_rating=min_rating,
        search=search,
        in_stock=in_stock,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return page_payload(items, total, pagination.page, pagination.size)


@router.get("/{product_id}", response_model=ProductRead)
async def get_product(product_id: int, db: DbSession, current_user: CurrentUserOptional) -> ProductRead:
    product = await products_service.get_product_or_404(db, product_id)
    if current_user is not None:
        await history_service.record_view(db, current_user.id, product.id)
    return product


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED)
async def create_product(data: ProductCreate, db: DbSession, admin: CurrentAdmin) -> ProductRead:
    return await products_service.create_product(db, data)


@router.patch("/{product_id}", response_model=ProductRead)
async def update_product(
    product_id: int,
    data: ProductUpdate,
    db: DbSession,
    admin: CurrentAdmin,
) -> ProductRead:
    product = await products_service.get_product_or_404(db, product_id)
    return await products_service.update_product(db, product, data)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_product(product_id: int, db: DbSession, admin: CurrentAdmin) -> Response:
    product = await products_service.get_product_or_404(db, product_id)
    await products_service.delete_product(db, product)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{product_id}/reviews", response_model=Page[ReviewRead])
async def list_reviews(
    product_id: int,
    db: DbSession,
    pagination: PageParams,
    rating: Annotated[int | None, Query(ge=1, le=5)] = None,
    sort_order: SortOrder = "desc",
) -> dict:
    items, total = await reviews_service.list_reviews(
        db,
        product_id=product_id,
        page=pagination.page,
        size=pagination.size,
        rating=rating,
        sort_order=sort_order,
    )
    return page_payload(items, total, pagination.page, pagination.size)


@router.post("/{product_id}/reviews", response_model=ReviewRead, status_code=status.HTTP_201_CREATED)
async def create_review(product_id: int, data: ReviewCreate, db: DbSession, user: CurrentUser) -> ReviewRead:
    return await reviews_service.create_review(db, user, product_id, data)
