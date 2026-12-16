from tests.env import TEST_DATABASE_URL

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.security import hash_password
from app.core.store import reset_store
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import Category, Product, User, UserRole


@pytest_asyncio.fixture
async def session_factory():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)
    yield factory
    await engine.dispose()


@pytest_asyncio.fixture(autouse=True)
async def clean_store():
    reset_store()
    yield
    reset_store()


@pytest_asyncio.fixture
async def client(session_factory):
    async def override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as async_client:
        yield async_client
    app.dependency_overrides.clear()


@pytest_asyncio.fixture
async def make_user(session_factory):
    async def factory(
        login: str = "buyer",
        password: str = "password123",
        role: UserRole = UserRole.USER,
        email: str | None = None,
        is_active: bool = True,
    ) -> User:
        async with session_factory() as session:
            user = User(
                first_name=login.capitalize(),
                last_name="Tester",
                login=login,
                email=email or f"{login}@example.com",
                hashed_password=hash_password(password),
                role=role,
                is_active=is_active,
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
            return user

    return factory


@pytest_asyncio.fixture
async def auth_headers(client, make_user):
    async def factory(
        login: str = "buyer",
        password: str = "password123",
        role: UserRole = UserRole.USER,
        create_user: bool = True,
    ) -> dict:
        if create_user:
            await make_user(login=login, password=password, role=role)
        response = await client.post("/api/v1/auth/login", json={"login": login, "password": password})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return factory


@pytest_asyncio.fixture
async def catalog(session_factory):
    async with session_factory() as session:
        electronics = Category(name="Electronics", description="Devices")
        books = Category(name="Books", description="Paper books")
        session.add_all([electronics, books])
        await session.flush()
        products = {
            "phone": Product(
                name="Nova Phone",
                description="Flagship phone",
                price=1000.0,
                rating=4.5,
                rating_count=10,
                stock=5,
                category_id=electronics.id,
            ),
            "laptop": Product(
                name="Air Laptop",
                description="Light laptop",
                price=3000.0,
                rating=4.8,
                rating_count=8,
                stock=3,
                category_id=electronics.id,
            ),
            "tablet": Product(
                name="Slate Tablet",
                description="Tablet device",
                price=1500.0,
                rating=4.0,
                rating_count=5,
                stock=2,
                category_id=electronics.id,
            ),
            "python_book": Product(
                name="Python Book",
                description="Python guide",
                price=500.0,
                rating=4.9,
                rating_count=20,
                stock=10,
                category_id=books.id,
            ),
            "algo_book": Product(
                name="Algo Book",
                description="Algorithms guide",
                price=800.0,
                rating=4.2,
                rating_count=4,
                stock=0,
                category_id=books.id,
            ),
        }
        session.add_all(list(products.values()))
        await session.commit()
        result = {
            "categories": {"electronics": electronics.id, "books": books.id},
            "products": {name: product.id for name, product in products.items()},
        }
        for name, product in products.items():
            result[f"{name}_id"] = product.id
        return result


@pytest.fixture
def order_payload():
    return {
        "full_name": "Ivan Petrov",
        "phone": "+7 (900) 123-45-67",
        "address": "Moscow, Tverskaya street, 1",
        "comment": "Please call before delivery",
    }
