from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import (
    TokenError,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    token_subject_id,
    verify_password,
)
from app.core.store import get_store
from app.models.user import User
from app.schemas.token import TokenPair
from app.schemas.user import PasswordChange, UserRegister
from app.services import users as users_service


def _refresh_key(jti: str) -> str:
    return f"refresh_token:{jti}"


async def register(db: AsyncSession, data: UserRegister) -> User:
    return await users_service.create_user(db, data)


async def authenticate(db: AsyncSession, login: str, password: str) -> User:
    user = await users_service.get_user_by_login(db, login)
    if user is None or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid login or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is blocked")
    return user


async def issue_tokens(user: User) -> TokenPair:
    settings = get_settings()
    access_token = create_access_token(user.id, user.role.value)
    refresh_token, jti, ttl = create_refresh_token(user.id)
    await get_store().set(_refresh_key(jti), str(user.id), ex=ttl)
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.access_token_expire_minutes * 60,
    )


def _decode_refresh(refresh_token: str) -> dict[str, Any]:
    try:
        return decode_token(refresh_token, expected_type="refresh")
    except TokenError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from error


async def refresh_tokens(db: AsyncSession, refresh_token: str) -> TokenPair:
    payload = _decode_refresh(refresh_token)
    jti = payload.get("jti")
    if not jti:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    key = _refresh_key(str(jti))
    stored_user_id = await get_store().get(key)
    if stored_user_id is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token is revoked")
    try:
        user_id = token_subject_id(payload)
    except TokenError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token") from error
    if str(user_id) != stored_user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    user = await users_service.get_user_by_id(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is unavailable")
    await get_store().delete(key)
    return await issue_tokens(user)


async def logout(refresh_token: str) -> None:
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except TokenError:
        return
    jti = payload.get("jti")
    if jti:
        await get_store().delete(_refresh_key(str(jti)))


async def change_password(db: AsyncSession, user: User, data: PasswordChange) -> None:
    if not verify_password(data.current_password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect")
    if data.current_password == data.new_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New password must differ from current")
    user.hashed_password = hash_password(data.new_password)
    await db.commit()
