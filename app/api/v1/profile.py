from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, DbSession, PageParams
from app.schemas.common import Page, page_payload
from app.schemas.history import ViewHistoryRead
from app.services import history as history_service

router = APIRouter(prefix="/me", tags=["profile"])


@router.get("/history", response_model=Page[ViewHistoryRead])
async def list_view_history(db: DbSession, user: CurrentUser, pagination: PageParams) -> dict:
    items, total = await history_service.list_history(db, user, page=pagination.page, size=pagination.size)
    return page_payload(items, total, pagination.page, pagination.size)


@router.delete("/history", status_code=status.HTTP_204_NO_CONTENT)
async def clear_view_history(db: DbSession, user: CurrentUser) -> Response:
    await history_service.clear_history(db, user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
