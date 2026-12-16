from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.category import CategoryRead

SortField = Literal["created_at", "price", "rating", "name"]
SortOrder = Literal["asc", "desc"]


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    price: float = Field(gt=0, le=10_000_000)
    category_id: int = Field(gt=0)
    stock: int = Field(default=0, ge=0, le=1_000_000)
    image_url: str | None = Field(default=None, max_length=512)


class ProductUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=5000)
    price: float | None = Field(default=None, gt=0, le=10_000_000)
    category_id: int | None = Field(default=None, gt=0)
    stock: int | None = Field(default=None, ge=0, le=1_000_000)
    image_url: str | None = Field(default=None, max_length=512)


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    price: float
    rating: float
    rating_count: int
    stock: int
    image_url: str | None
    category_id: int
    category: CategoryRead | None
    created_at: datetime
    updated_at: datetime


class ProductShort(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: float
    rating: float
    image_url: str | None


class RecommendationRead(ProductShort):
    reason: str
