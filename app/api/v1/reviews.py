from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.review import ReviewRead, ReviewUpdate
from app.services import reviews as reviews_service

router = APIRouter(prefix="/reviews", tags=["reviews"])


@router.patch("/{review_id}", response_model=ReviewRead)
async def update_review(review_id: int, data: ReviewUpdate, db: DbSession, user: CurrentUser) -> ReviewRead:
    review = await reviews_service.get_review_or_404(db, review_id)
    return await reviews_service.update_review(db, user, review, data)


@router.delete("/{review_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_review(review_id: int, db: DbSession, user: CurrentUser) -> Response:
    review = await reviews_service.get_review_or_404(db, review_id)
    await reviews_service.delete_review(db, user, review)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
