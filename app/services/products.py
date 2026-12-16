from fastapi import HTTPException, status
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart import CartItem
from app.models.history import ViewHistory
from app.models.order import OrderItem
from app.models.product import Product
from app.models.review import Review
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.categories import get_category_or_404
from app.services.pagination import paginate

SORT_COLUMNS = {
    "created_at": Product.created_at,
    "price": Product.price,
    "rating": Product.rating,
    "name": Product.name,
}


def _base_query():
    return select(Product).options(selectinload(Product.category))


async def get_product_or_404(db: AsyncSession, product_id: int) -> Product:
    product = await db.scalar(_base_query().where(Product.id == product_id))
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return product


async def list_products(
    db: AsyncSession,
    *,
    page: int,
    size: int,
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    min_rating: float | None = None,
    search: str | None = None,
    in_stock: bool | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> tuple[list[Product], int]:
    stmt = _base_query()
    conditions = []
    if category_id is not None:
        conditions.append(Product.category_id == category_id)
    if min_price is not None:
        conditions.append(Product.price >= min_price)
    if max_price is not None:
        conditions.append(Product.price <= max_price)
    if min_rating is not None:
        conditions.append(Product.rating >= min_rating)
    if search:
        pattern = f"%{search.strip().lower()}%"
        conditions.append(or_(func.lower(Product.name).like(pattern), func.lower(Product.description).like(pattern)))
    if in_stock is True:
        conditions.append(Product.stock > 0)
    if in_stock is False:
        conditions.append(Product.stock == 0)
    if conditions:
        stmt = stmt.where(*conditions)
    column = SORT_COLUMNS.get(sort_by, Product.created_at)
    ordering = column.asc() if sort_order == "asc" else column.desc()
    stmt = stmt.order_by(ordering, Product.id)
    return await paginate(db, stmt, page, size)


async def create_product(db: AsyncSession, data: ProductCreate) -> Product:
    await get_category_or_404(db, data.category_id)
    product = Product(
        name=data.name,
        description=data.description,
        price=data.price,
        category_id=data.category_id,
        stock=data.stock,
        image_url=data.image_url,
    )
    db.add(product)
    await db.commit()
    return await get_product_or_404(db, product.id)


async def update_product(db: AsyncSession, product: Product, data: ProductUpdate) -> Product:
    product_id = product.id
    if data.category_id is not None:
        await get_category_or_404(db, data.category_id)
        product.category_id = data.category_id
    if data.name is not None:
        product.name = data.name
    if data.description is not None:
        product.description = data.description
    if data.price is not None:
        product.price = data.price
    if data.stock is not None:
        product.stock = data.stock
    if data.image_url is not None:
        product.image_url = data.image_url
    await db.commit()
    db.expunge(product)
    return await get_product_or_404(db, product_id)


async def delete_product(db: AsyncSession, product: Product) -> None:
    await db.execute(update(OrderItem).where(OrderItem.product_id == product.id).values(product_id=None))
    await db.execute(Review.__table__.delete().where(Review.product_id == product.id))
    await db.execute(CartItem.__table__.delete().where(CartItem.product_id == product.id))
    await db.execute(ViewHistory.__table__.delete().where(ViewHistory.product_id == product.id))
    await db.delete(product)
    await db.commit()
