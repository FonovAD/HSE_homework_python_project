from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession, PageParams
from app.schemas.cart import CartItemAdd, CartItemRead, CartItemUpdate, CartPage
from app.services import cart as cart_service

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=CartPage)
async def get_cart(db: DbSession, user: CurrentUser, pagination: PageParams) -> dict:
    return await cart_service.get_cart(db, user, page=pagination.page, size=pagination.size)


@router.post("/items", response_model=CartItemRead, status_code=status.HTTP_201_CREATED)
async def add_item(data: CartItemAdd, db: DbSession, user: CurrentUser) -> CartItemRead:
    return await cart_service.add_item(db, user, data)


@router.patch("/items/{item_id}", response_model=CartItemRead)
async def update_item(item_id: int, data: CartItemUpdate, db: DbSession, user: CurrentUser) -> CartItemRead:
    return await cart_service.update_item(db, user, item_id, data)


@router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_item(item_id: int, db: DbSession, user: CurrentUser) -> Response:
    await cart_service.remove_item(db, user, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def clear_cart(db: DbSession, user: CurrentUser) -> Response:
    await cart_service.clear_cart(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
