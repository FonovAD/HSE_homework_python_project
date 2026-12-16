from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import CurrentUser, DbSession
from app.schemas.token import RefreshRequest, TokenPair
from app.schemas.user import PasswordChange, UserLogin, UserRead, UserRegister
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def register(data: UserRegister, db: DbSession) -> UserRead:
    return await auth_service.register(db, data)


@router.post("/login", response_model=TokenPair)
async def login(data: UserLogin, db: DbSession) -> TokenPair:
    user = await auth_service.authenticate(db, data.login, data.password)
    return await auth_service.issue_tokens(user)


@router.post("/token", response_model=TokenPair, include_in_schema=False)
async def login_form(
    db: DbSession,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> TokenPair:
    user = await auth_service.authenticate(db, form_data.username.strip().lower(), form_data.password)
    return await auth_service.issue_tokens(user)


@router.post("/refresh", response_model=TokenPair)
async def refresh(data: RefreshRequest, db: DbSession) -> TokenPair:
    return await auth_service.refresh_tokens(db, data.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshRequest) -> Response:
    await auth_service.logout(data.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
async def change_password(data: PasswordChange, db: DbSession, user: CurrentUser) -> Response:
    await auth_service.change_password(db, user, data)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserRead)
async def me(user: CurrentUser) -> UserRead:
    return user
