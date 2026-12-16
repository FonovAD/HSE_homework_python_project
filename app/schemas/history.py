from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.product import ProductShort


class ViewHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    view_count: int
    viewed_at: datetime
    product: ProductShort
