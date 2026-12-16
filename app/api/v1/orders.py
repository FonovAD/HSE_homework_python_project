from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentAdmin, CurrentUser, DbSession, PageParams
from app.models.enums import OrderStatus
from app.schemas.common import Page, page_payload
from app.schemas.order import OrderCreate, OrderRead, OrderStatusUpdate
from app.services import orders as orders_service

router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
async def create_order(data: OrderCreate, db: DbSession, user: CurrentUser) -> OrderRead:
    return await orders_service.create_order(db, user, data)


@router.get("", response_model=Page[OrderRead])
async def list_my_orders(
    db: DbSession,
    user: CurrentUser,
    pagination: PageParams,
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
) -> dict:
    items, total = await orders_service.list_orders(
        db,
        user=user,
        page=pagination.page,
        size=pagination.size,
        status_filter=status_filter,
    )
    return page_payload(items, total, pagination.page, pagination.size)


@router.get("/admin/all", response_model=Page[OrderRead])
async def list_all_orders(
    db: DbSession,
    admin: CurrentAdmin,
    pagination: PageParams,
    status_filter: Annotated[OrderStatus | None, Query(alias="status")] = None,
    user_id: Annotated[int | None, Query(gt=0)] = None,
) -> dict:
    if user_id is not None:
        items, total = await orders_service.list_user_orders(
            db,
            user_id=user_id,
            page=pagination.page,
            size=pagination.size,
            status_filter=status_filter,
        )
    else:
        items, total = await orders_service.list_orders(
            db,
            user=admin,
            page=pagination.page,
            size=pagination.size,
            status_filter=status_filter,
            all_users=True,
        )
    return page_payload(items, total, pagination.page, pagination.size)


@router.get("/{order_id}", response_model=OrderRead)
async def get_order(order_id: int, db: DbSession, user: CurrentUser) -> OrderRead:
    return await orders_service.get_order_for_user(db, user, order_id)


@router.post("/{order_id}/cancel", response_model=OrderRead)
async def cancel_order(order_id: int, db: DbSession, user: CurrentUser) -> OrderRead:
    order = await orders_service.get_order_for_user(db, user, order_id)
    return await orders_service.cancel_order(db, user, order)


@router.patch("/{order_id}/status", response_model=OrderRead)
async def update_order_status(
    order_id: int,
    data: OrderStatusUpdate,
    db: DbSession,
    admin: CurrentAdmin,
) -> OrderRead:
    order = await orders_service.get_order_or_404(db, order_id)
    return await orders_service.update_status(db, order, data.status)
