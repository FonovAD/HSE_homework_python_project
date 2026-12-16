import logging
import time
from typing import Protocol

from redis.asyncio import Redis, from_url

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class ValueStore(Protocol):
    async def set(self, key: str, value: str, ex: int | None = None) -> None: ...

    async def get(self, key: str) -> str | None: ...

    async def delete(self, key: str) -> None: ...

    async def exists(self, key: str) -> bool: ...

    async def close(self) -> None: ...


class MemoryStore:
    def __init__(self) -> None:
        self._data: dict[str, tuple[str, float | None]] = {}

    def _purge(self) -> None:
        now = time.monotonic()
        expired = [key for key, (_, expires_at) in self._data.items() if expires_at is not None and expires_at <= now]
        for key in expired:
            self._data.pop(key, None)

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self._purge()
        expires_at = time.monotonic() + ex if ex else None
        self._data[key] = (value, expires_at)

    async def get(self, key: str) -> str | None:
        self._purge()
        entry = self._data.get(key)
        return entry[0] if entry else None

    async def delete(self, key: str) -> None:
        self._data.pop(key, None)

    async def exists(self, key: str) -> bool:
        return await self.get(key) is not None

    async def close(self) -> None:
        self._data.clear()


class RedisStore:
    def __init__(self, client: Redis) -> None:
        self._client = client

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        await self._client.set(key, value, ex=ex)

    async def get(self, key: str) -> str | None:
        return await self._client.get(key)

    async def delete(self, key: str) -> None:
        await self._client.delete(key)

    async def exists(self, key: str) -> bool:
        return bool(await self._client.exists(key))

    async def close(self) -> None:
        await self._client.aclose()


_store: ValueStore = MemoryStore()


def get_store() -> ValueStore:
    return _store


async def init_store() -> ValueStore:
    global _store
    settings = get_settings()
    if settings.redis_enabled:
        try:
            client = from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            await client.ping()
            _store = RedisStore(client)
            logger.info("redis store enabled")
            return _store
        except Exception as error:
            logger.warning("redis is unavailable, in-memory store is used: %s", error)
    _store = MemoryStore()
    return _store


async def close_store() -> None:
    await _store.close()


def reset_store() -> None:
    global _store
    _store = MemoryStore()
