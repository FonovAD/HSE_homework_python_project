from math import ceil
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    size: int
    pages: int


def page_payload(items: list, total: int, page: int, size: int) -> dict:
    pages = ceil(total / size) if size else 0
    return {"items": items, "total": total, "page": page, "size": size, "pages": pages}


class Message(BaseModel):
    detail: str
