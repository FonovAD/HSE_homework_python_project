from fastapi import HTTPException, status
from sqlalchemy import Select, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.user import UserRegister, UserUpdate
from app.services.pagination import paginate


async def get_user_by_id(db: AsyncSession, user_id: int) -> User | None:
    return await db.get(User, user_id)


async def get_user_by_login(db: AsyncSession, login: str) -> User | None:
    return await db.scalar(select(User).where(func.lower(User.login) == login.lower()))


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(func.lower(User.email) == email.lower()))


async def get_user_or_404(db: AsyncSession, user_id: int) -> User:
    user = await get_user_by_id(db, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


async def create_user(db: AsyncSession, data: UserRegister, role: UserRole = UserRole.USER) -> User:
    if await get_user_by_login(db, data.login) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Login is already taken")
    if await get_user_by_email(db, data.email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        login=data.login,
        email=data.email,
        hashed_password=hash_password(data.password),
        role=role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


def _users_query(search: str | None, role: UserRole | None) -> Select:
    stmt = select(User)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(User.login).like(pattern),
                func.lower(User.email).like(pattern),
                func.lower(User.first_name).like(pattern),
                func.lower(User.last_name).like(pattern),
            )
        )
    if role is not None:
        stmt = stmt.where(User.role == role)
    return stmt.order_by(User.id)


async def list_users(
    db: AsyncSession,
    *,
    page: int,
    size: int,
    search: str | None = None,
    role: UserRole | None = None,
) -> tuple[list[User], int]:
    return await paginate(db, _users_query(search, role), page, size)


async def update_user(db: AsyncSession, user: User, data: UserUpdate) -> User:
    if data.email is not None and data.email.lower() != user.email.lower():
        existing = await get_user_by_email(db, data.email)
        if existing is not None and existing.id != user.id:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")
        user.email = data.email
    if data.first_name is not None:
        user.first_name = data.first_name
    if data.last_name is not None:
        user.last_name = data.last_name
    if data.is_active is not None:
        user.is_active = data.is_active
    await db.commit()
    await db.refresh(user)
    return user


async def set_user_role(db: AsyncSession, actor: User, user: User, role: UserRole) -> User:
    if actor.id == user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot change own role")
    user.role = role
    await db.commit()
    await db.refresh(user)
    return user
