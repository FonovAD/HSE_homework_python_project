from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart import CartItem
from app.models.product import Product
from app.models.user import User
from app.schemas.cart import CartItemAdd, CartItemRead, CartItemUpdate
from app.schemas.product import ProductRead
from app.services.pagination import paginate
from app.services.products import get_product_or_404

MAX_QUANTITY = 99


def _to_read(item: CartItem) -> CartItemRead:
    return CartItemRead(
        id=item.id,
        quantity=item.quantity,
        added_at=item.added_at,
        product=ProductRead.model_validate(item.product),
        subtotal=round(item.product.price * item.quantity, 2),
    )


async def get_cart_item_or_404(db: AsyncSession, user: User, item_id: int) -> CartItem:
    item = await db.scalar(
        select(CartItem)
        .options(selectinload(CartItem.product))
        .where(CartItem.id == item_id, CartItem.user_id == user.id)
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found")
    return item


async def get_cart(db: AsyncSession, user: User, *, page: int, size: int) -> dict:
    stmt = (
        select(CartItem)
        .options(selectinload(CartItem.product))
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.id)
    )
    items, total = await paginate(db, stmt, page, size)
    totals = (
        await db.execute(
            select(
                func.coalesce(func.sum(CartItem.quantity), 0),
                func.coalesce(func.sum(Product.price * CartItem.quantity), 0.0),
            )
            .select_from(CartItem)
            .join(Product, Product.id == CartItem.product_id)
            .where(CartItem.user_id == user.id)
        )
    ).one()
    return {
        "items": [_to_read(item) for item in items],
        "total": total,
        "page": page,
        "size": size,
        "pages": (total + size - 1) // size if size else 0,
        "total_quantity": int(totals[0] or 0),
        "total_price": round(float(totals[1] or 0.0), 2),
    }


async def add_item(db: AsyncSession, user: User, data: CartItemAdd) -> CartItemRead:
    product = await get_product_or_404(db, data.product_id)
    if product.stock <= 0:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Product is out of stock")
    item = await db.scalar(select(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == product.id))
    if item is None:
        if data.quantity > product.stock:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Not enough product stock")
        item = CartItem(user_id=user.id, product_id=product.id, quantity=data.quantity)
        db.add(item)
    else:
        new_quantity = item.quantity + data.quantity
        if new_quantity > product.stock or new_quantity > MAX_QUANTITY:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Not enough product stock")
        item.quantity = new_quantity
    await db.commit()
    return _to_read(await get_cart_item_or_404(db, user, item.id))


async def update_item(db: AsyncSession, user: User, item_id: int, data: CartItemUpdate) -> CartItemRead:
    item = await get_cart_item_or_404(db, user, item_id)
    if data.quantity > item.product.stock:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Not enough product stock")
    item.quantity = data.quantity
    await db.commit()
    return _to_read(await get_cart_item_or_404(db, user, item_id))


async def remove_item(db: AsyncSession, user: User, item_id: int) -> None:
    item = await get_cart_item_or_404(db, user, item_id)
    await db.delete(item)
    await db.commit()


async def clear_cart(db: AsyncSession, user: User) -> None:
    await db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    await db.commit()
