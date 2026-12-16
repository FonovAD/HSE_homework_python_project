from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.history import ViewHistory
from app.models.product import Product
from app.schemas.product import RecommendationRead

HISTORY_WINDOW = 50


async def _popular_products(db: AsyncSession, exclude_ids: set[int], limit: int) -> list[Product]:
    if limit <= 0:
        return []
    stmt = select(Product).options(selectinload(Product.category)).where(Product.stock > 0)
    if exclude_ids:
        stmt = stmt.where(Product.id.notin_(exclude_ids))
    stmt = stmt.order_by(Product.rating.desc(), Product.rating_count.desc(), Product.id).limit(limit)
    return list((await db.scalars(stmt)).all())


async def _viewed_products(db: AsyncSession, user_id: int) -> list[ViewHistory]:
    stmt = (
        select(ViewHistory)
        .options(selectinload(ViewHistory.product))
        .where(ViewHistory.user_id == user_id)
        .order_by(ViewHistory.viewed_at.desc())
        .limit(HISTORY_WINDOW)
    )
    return list((await db.scalars(stmt)).all())


async def recommend_for_user(db: AsyncSession, user_id: int, limit: int) -> list[RecommendationRead]:
    history = await _viewed_products(db, user_id)
    viewed_ids = {entry.product_id for entry in history}
    category_weights: dict[int, int] = {}
    for entry in history:
        if entry.product is not None:
            category_weights[entry.product.category_id] = (
                category_weights.get(entry.product.category_id, 0) + entry.view_count
            )
    recommendations: list[RecommendationRead] = []
    used_ids = set(viewed_ids)
    if category_weights:
        category_ids = [category_id for category_id, _ in sorted(category_weights.items(), key=lambda pair: -pair[1])]
        stmt = (
            select(Product)
            .options(selectinload(Product.category))
            .where(Product.category_id.in_(category_ids), Product.stock > 0, Product.id.notin_(viewed_ids))
            .order_by(Product.rating.desc(), Product.rating_count.desc(), Product.id)
            .limit(limit)
        )
        for product in (await db.scalars(stmt)).all():
            reason = (
                f"Вы смотрели товары в категории «{product.category.name}»"
                if product.category
                else "На основе истории просмотров"
            )
            recommendations.append(
                RecommendationRead(
                    id=product.id,
                    name=product.name,
                    price=product.price,
                    rating=product.rating,
                    image_url=product.image_url,
                    reason=reason,
                )
            )
            used_ids.add(product.id)
    if len(recommendations) < limit:
        fallback = await _popular_products(db, used_ids, limit - len(recommendations))
        for product in fallback:
            recommendations.append(
                RecommendationRead(
                    id=product.id,
                    name=product.name,
                    price=product.price,
                    rating=product.rating,
                    image_url=product.image_url,
                    reason="Популярный товар с высоким рейтингом",
                )
            )
    return recommendations
