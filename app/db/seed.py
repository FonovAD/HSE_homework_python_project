from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.security import hash_password
from app.models.category import Category
from app.models.enums import UserRole
from app.models.product import Product
from app.models.promo import Promo
from app.models.user import User

CATEGORIES = [
    ("Электроника", "Смартфоны, ноутбуки и аксессуары"),
    ("Книги", "Художественная и техническая литература"),
    ("Одежда", "Мужская и женская одежда"),
    ("Дом и кухня", "Товары для дома и повседневного использования"),
]

PRODUCTS = [
    ("Смартфон Nova X", "Флагманский смартфон с OLED-экраном", 89990.0, "Электроника", 4.7, 12),
    ("Ноутбук Air 14", "Лёгкий ноутбук для работы и учёбы", 124990.0, "Электроника", 4.5, 8),
    ("Наушники SoundPro", "Беспроводные наушники с шумоподавлением", 15990.0, "Электроника", 4.3, 25),
    ("Python для профессионалов", "Практическое руководство по Python", 2490.0, "Книги", 4.8, 40),
    ("Алгоритмы и структуры данных", "Классический учебник по алгоритмам", 3190.0, "Книги", 4.6, 30),
    ("Футболка Basic", "Хлопковая футболка свободного кроя", 1290.0, "Одежда", 4.1, 100),
    ("Джинсы Denim Classic", "Классические джинсы прямого кроя", 5490.0, "Одежда", 4.0, 50),
    ("Кофемашина Barista", "Автоматическая кофемашина для дома", 45990.0, "Дом и кухня", 4.4, 15),
    ("Набор кастрюль Chef", "Набор из пяти кастрюль с антипригарным покрытием", 12990.0, "Дом и кухня", 4.2, 20),
]

PROMOS = [
    ("Скидки на электронику", "Скидка 15% на смартфоны и ноутбуки", 15, True),
    ("Книжная неделя", "Скидка 10% на все книги", 10, True),
    ("Новогодняя распродажа", "Скидка 20% на товары для дома", 20, True),
]


async def seed_data(db: AsyncSession) -> None:
    settings = get_settings()
    if not settings.seed_on_startup:
        return
    users_count = int(await db.scalar(select(func.count()).select_from(User)) or 0)
    if users_count == 0:
        db.add(
            User(
                first_name="Admin",
                last_name="Shop",
                login=settings.seed_admin_login,
                email=settings.seed_admin_email,
                hashed_password=hash_password(settings.seed_admin_password),
                role=UserRole.ADMIN,
            )
        )
        db.add(
            User(
                first_name="Ivan",
                last_name="Petrov",
                login=settings.seed_user_login,
                email=settings.seed_user_email,
                hashed_password=hash_password(settings.seed_user_password),
                role=UserRole.USER,
            )
        )
        await db.flush()
    categories_count = int(await db.scalar(select(func.count()).select_from(Category)) or 0)
    if categories_count == 0:
        categories: dict[str, Category] = {}
        for name, description in CATEGORIES:
            category = Category(name=name, description=description)
            db.add(category)
            categories[name] = category
        await db.flush()
        for name, description, price, category_name, rating, stock in PRODUCTS:
            db.add(
                Product(
                    name=name,
                    description=description,
                    price=price,
                    category_id=categories[category_name].id,
                    rating=rating,
                    rating_count=10,
                    stock=stock,
                )
            )
    promos_count = int(await db.scalar(select(func.count()).select_from(Promo)) or 0)
    if promos_count == 0:
        for title, description, discount, is_active in PROMOS:
            db.add(Promo(title=title, description=description, discount_percent=discount, is_active=is_active))
    await db.commit()
