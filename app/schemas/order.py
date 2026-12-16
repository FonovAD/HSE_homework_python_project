from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import OrderStatus


class OrderCreate(BaseModel):
    full_name: str = Field(min_length=2, max_length=128)
    phone: str = Field(min_length=5, max_length=32, pattern=r"^[0-9+\-() ]+$")
    address: str = Field(min_length=5, max_length=1000)
    comment: str | None = Field(default=None, max_length=1000)


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int | None
    product_name: str
    price: float
    quantity: int


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    status: OrderStatus
    total: float
    full_name: str
    phone: str
    address: str
    comment: str | None
    created_at: datetime
    items: list[OrderItemRead]


class OrderStatusUpdate(BaseModel):
    status: OrderStatus
