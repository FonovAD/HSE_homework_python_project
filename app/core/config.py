from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Online Shop API"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"

    database_url: str = "sqlite+aiosqlite:///./data/shop.db"
    sql_echo: bool = False

    secret_key: str = "change-me-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    redis_url: str = "redis://localhost:6379/0"
    redis_enabled: bool = True
    promo_cache_ttl: int = 60

    default_page_size: int = 20
    max_page_size: int = 100

    seed_on_startup: bool = True
    seed_admin_login: str = "admin"
    seed_admin_password: str = "admin12345"
    seed_admin_email: str = "admin@shop.local"
    seed_user_login: str = "user"
    seed_user_password: str = "user12345"
    seed_user_email: str = "user@shop.local"

    cors_origins: str = "*"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
