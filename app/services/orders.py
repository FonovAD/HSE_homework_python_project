from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart import CartItem
from app.models.enums import OrderStatus, UserRole
from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User
from app.schemas.order import OrderCreate
from app.services.pagination import paginate

ALLOWED_TRANSITIONS = {
    OrderStatus.CREATED: {OrderStatus.PAID, OrderStatus.CANCELLED},
    OrderStatus.PAID: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},
    OrderStatus.SHIPPED: {OrderStatus.DELIVERED},
    OrderStatus.DELIVERED: set(),
    OrderStatus.CANCELLED: set(),
}


def _query():
    return select(Order).options(selectinload(Order.items))


async def get_order_or_404(db: AsyncSession, order_id: int) -> Order:
    order = await db.scalar(_query().where(Order.id == order_id))
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


async def get_order_for_user(db: AsyncSession, user: User, order_id: int) -> Order:
    order = await get_order_or_404(db, order_id)
    if order.user_id != user.id and user.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")
    return order


async def create_order(db: AsyncSession, user: User, data: OrderCreate) -> Order:
    cart_items = list(
        (
            await db.scalars(
                select(CartItem)
                .options(selectinload(CartItem.product))
                .where(CartItem.user_id == user.id)
                .order_by(CartItem.id)
            )
        ).all()
    )
    if not cart_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cart is empty")
    for item in cart_items:
        if item.product is None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Product is unavailable")
        if item.quantity > item.product.stock:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Not enough stock for product {item.product.name}",
            )
    total = round(sum(item.product.price * item.quantity for item in cart_items), 2)
    order = Order(
        user_id=user.id,
        status=OrderStatus.CREATED,
        total=total,
        full_name=data.full_name,
        phone=data.phone,
        address=data.address,
        comment=data.comment,
    )
    db.add(order)
    await db.flush()
    for item in cart_items:
        db.add(
            OrderItem(
                order_id=order.id,
                product_id=item.product_id,
                product_name=item.product.name,
                price=item.product.price,
                quantity=item.quantity,
            )
        )
        await db.execute(
            Product.__table__.update()
            .where(Product.id == item.product_id)
            .values(stock=item.product.stock - item.quantity)
        )
        await db.delete(item)
    await db.commit()
    return await get_order_or_404(db, order.id)


async def list_orders(
    db: AsyncSession,
    *,
    user: User,
    page: int,
    size: int,
    status_filter: OrderStatus | None = None,
    all_users: bool = False,
) -> tuple[list[Order], int]:
    stmt = _query()
    if not all_users:
        stmt = stmt.where(Order.user_id == user.id)
    if status_filter is not None:
        stmt = stmt.where(Order.status == status_filter)
    stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())
    return await paginate(db, stmt, page, size)


async def list_user_orders(
    db: AsyncSession,
    *,
    user_id: int,
    page: int,
    size: int,
    status_filter: OrderStatus | None = None,
) -> tuple[list[Order], int]:
    stmt = _query().where(Order.user_id == user_id)
    if status_filter is not None:
        stmt = stmt.where(Order.status == status_filter)
    stmt = stmt.order_by(Order.created_at.desc(), Order.id.desc())
    return await paginate(db, stmt, page, size)


async def _restore_stock(db: AsyncSession, order: Order) -> None:
    for item in order.items:
        if item.product_id is None:
            continue
        product = await db.get(Product, item.product_id)
        if product is not None:
            product.stock += item.quantity


async def cancel_order(db: AsyncSession, user: User, order: Order) -> Order:
    if order.status not in (OrderStatus.CREATED, OrderStatus.PAID):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order cannot be cancelled")
    await _restore_stock(db, order)
    order.status = OrderStatus.CANCELLED
    await db.commit()
    return await get_order_or_404(db, order.id)


async def update_status(db: AsyncSession, order: Order, new_status: OrderStatus) -> Order:
    if new_status == order.status:
        return order
    if new_status not in ALLOWED_TRANSITIONS[order.status]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot change status from {order.status.value} to {new_status.value}",
        )
    if new_status == OrderStatus.CANCELLED:
        await _restore_stock(db, order)
    order.status = new_status
    await db.commit()
    return await get_order_or_404(db, order.id)
