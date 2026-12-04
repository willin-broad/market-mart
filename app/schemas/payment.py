from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel

from app.models.payment import TransactionStatus


class STKPushRequest(BaseModel):
    seller_id: int
    phone: str
    amount: str
    name: str
    email: str
    product_id: int


class TransactionOut(BaseModel):
    id: int
    buyer_id: int
    transaction_id: Optional[str]
    phone_number: str
    amount: Decimal
    mpesa_receipt_number: Optional[str]
    status: TransactionStatus
    description: Optional[str]
    transaction_date: Optional[datetime]
    date_created: datetime
    email: Optional[str]
    name: Optional[str]

    model_config = {"from_attributes": True}


class SellerAccountOut(BaseModel):
    id: int
    user_id: int
    balance: Decimal

    model_config = {"from_attributes": True}


class AccountDetailOut(BaseModel):
    name: str
    email: str
    balance: Decimal
    transactions: list[TransactionOut]
