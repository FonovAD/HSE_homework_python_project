import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import bcrypt
from jose import JWTError, jwt

from app.core.config import get_settings

BCRYPT_MAX_BYTES = 72


class TokenError(Exception):
    pass


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:BCRYPT_MAX_BYTES]


def hash_password(password: str) -> str:
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, hashed_password: str) -> bool:
    try:
        return bcrypt.checkpw(_password_bytes(password), hashed_password.encode("utf-8"))
    except ValueError:
        return False


def _encode(subject: str, token_type: str, expires_delta: timedelta, extra: dict[str, Any] | None = None) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.secret_key, algorithm=settings.algorithm)


def create_access_token(user_id: int, role: str) -> str:
    settings = get_settings()
    return _encode(
        subject=str(user_id),
        token_type="access",
        expires_delta=timedelta(minutes=settings.access_token_expire_minutes),
        extra={"role": role},
    )


def create_refresh_token(user_id: int) -> tuple[str, str, int]:
    settings = get_settings()
    expires_delta = timedelta(days=settings.refresh_token_expire_days)
    jti = uuid.uuid4().hex
    token = _encode(subject=str(user_id), token_type="refresh", expires_delta=expires_delta, extra={"jti": jti})
    return token, jti, int(expires_delta.total_seconds())


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
    except JWTError as error:
        raise TokenError("invalid token") from error
    if expected_type is not None and payload.get("type") != expected_type:
        raise TokenError("invalid token type")
    if not payload.get("sub"):
        raise TokenError("invalid token payload")
    return payload


def token_subject_id(payload: dict[str, Any]) -> int:
    try:
        return int(payload["sub"])
    except (KeyError, TypeError, ValueError) as error:
        raise TokenError("invalid token subject") from error
