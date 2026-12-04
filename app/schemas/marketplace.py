from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator


class ProductOut(BaseModel):
    id: int
    product_name: str
    price: Decimal
    product_description: str
    product_image: Optional[str]
    user_id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ProductCreate(BaseModel):
    product_name: str
    price: Decimal
    product_description: str

    @field_validator("price")
    @classmethod
    def price_positive(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("Price must be greater than zero")
        return v


class ProductUpdate(BaseModel):
    product_name: Optional[str] = None
    product_description: Optional[str] = None
    price: Optional[Decimal] = None
