from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import UserRole
from app.models.product import Product
from app.models.review import Review
from app.models.user import User
from app.schemas.review import ReviewCreate, ReviewUpdate
from app.services.pagination import paginate
from app.services.products import get_product_or_404


async def recalculate_rating(db: AsyncSession, product_id: int) -> None:
    average, count = (
        await db.execute(select(func.avg(Review.rating), func.count(Review.id)).where(Review.product_id == product_id))
    ).one()
    product = await db.get(Product, product_id)
    if product is None:
        return
    product.rating = round(float(average or 0.0), 2)
    product.rating_count = int(count or 0)
    await db.commit()


async def list_reviews(
    db: AsyncSession,
    *,
    product_id: int,
    page: int,
    size: int,
    rating: int | None = None,
    sort_order: str = "desc",
) -> tuple[list[Review], int]:
    await get_product_or_404(db, product_id)
    stmt = select(Review).options(selectinload(Review.user)).where(Review.product_id == product_id)
    if rating is not None:
        stmt = stmt.where(Review.rating == rating)
    ordering = Review.created_at.asc() if sort_order == "asc" else Review.created_at.desc()
    stmt = stmt.order_by(ordering, Review.id)
    return await paginate(db, stmt, page, size)


async def get_review_or_404(db: AsyncSession, review_id: int) -> Review:
    review = await db.scalar(select(Review).options(selectinload(Review.user)).where(Review.id == review_id))
    if review is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")
    return review


async def create_review(db: AsyncSession, user: User, product_id: int, data: ReviewCreate) -> Review:
    await get_product_or_404(db, product_id)
    existing = await db.scalar(select(Review).where(Review.user_id == user.id, Review.product_id == product_id))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Review already exists")
    review = Review(user_id=user.id, product_id=product_id, rating=data.rating, text=data.text)
    db.add(review)
    await db.commit()
    await recalculate_rating(db, product_id)
    await db.refresh(review)
    return await get_review_or_404(db, review.id)


async def update_review(db: AsyncSession, actor: User, review: Review, data: ReviewUpdate) -> Review:
    if review.user_id != actor.id and actor.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
    if data.rating is not None:
        review.rating = data.rating
    if data.text is not None:
        review.text = data.text
    await db.commit()
    await recalculate_rating(db, review.product_id)
    return await get_review_or_404(db, review.id)


async def delete_review(db: AsyncSession, actor: User, review: Review) -> None:
    if review.user_id != actor.id and actor.role != UserRole.ADMIN:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
    product_id = review.product_id
    await db.delete(review)
    await db.commit()
    await recalculate_rating(db, product_id)
