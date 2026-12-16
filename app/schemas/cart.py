from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import Page
from app.schemas.product import ProductRead


class CartItemAdd(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(default=1, ge=1, le=99)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)


class CartItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    quantity: int
    added_at: datetime
    product: ProductRead
    subtotal: float


class CartPage(Page[CartItemRead]):
    total_quantity: int
    total_price: float
