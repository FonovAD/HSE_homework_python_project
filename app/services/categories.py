from fastapi import HTTPException, status
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.category import Category
from app.models.product import Product
from app.schemas.category import CategoryCreate, CategoryUpdate, CategoryWithCount
from app.schemas.common import page_payload


def _normalize_name(name: str) -> str:
    return " ".join(name.split())


async def _get_by_name(db: AsyncSession, name: str, exclude_id: int | None = None) -> Category | None:
    stmt = select(Category).where(func.lower(Category.name) == name.lower())
    if exclude_id is not None:
        stmt = stmt.where(Category.id != exclude_id)
    return await db.scalar(stmt)


async def get_category_or_404(db: AsyncSession, category_id: int) -> Category:
    category = await db.get(Category, category_id)
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return category


async def _with_counts(db: AsyncSession, stmt: Select, page: int, size: int) -> dict:
    count_stmt = select(func.count()).select_from(stmt.order_by(None).subquery())
    total = int(await db.scalar(count_stmt) or 0)
    stmt = stmt.offset((page - 1) * size).limit(size)
    rows = (await db.execute(stmt)).all()
    items = []
    for category, products_count in rows:
        item = CategoryWithCount.model_validate(category)
        item.products_count = int(products_count)
        items.append(item)
    return page_payload(items, total, page, size)


async def list_categories(
    db: AsyncSession,
    *,
    page: int,
    size: int,
    search: str | None = None,
) -> dict:
    stmt = (
        select(Category, func.count(Product.id))
        .outerjoin(Product, Product.category_id == Category.id)
        .group_by(Category.id)
        .order_by(Category.name)
    )
    if search:
        stmt = stmt.where(func.lower(Category.name).like(f"%{search.strip().lower()}%"))
    return await _with_counts(db, stmt, page, size)


async def create_category(db: AsyncSession, data: CategoryCreate) -> Category:
    name = _normalize_name(data.name)
    if await _get_by_name(db, name) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category already exists")
    category = Category(name=name, description=data.description)
    db.add(category)
    await db.commit()
    await db.refresh(category)
    return category


async def update_category(db: AsyncSession, category: Category, data: CategoryUpdate) -> Category:
    if data.name is not None:
        name = _normalize_name(data.name)
        if await _get_by_name(db, name, exclude_id=category.id) is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Category already exists")
        category.name = name
    if data.description is not None:
        category.description = data.description
    await db.commit()
    await db.refresh(category)
    return category


async def delete_category(db: AsyncSession, category: Category) -> None:
    products_count = int(
        await db.scalar(select(func.count()).select_from(Product).where(Product.category_id == category.id)) or 0
    )
    if products_count:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Category contains products and cannot be deleted",
        )
    await db.delete(category)
    await db.commit()


async def count_categories(db: AsyncSession) -> int:
    return int(await db.scalar(select(func.count()).select_from(Category)) or 0)
