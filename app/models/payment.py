from datetime import datetime
from decimal import Decimal
import enum

from sqlalchemy import (
    BigInteger, DateTime, Enum as SAEnum, ForeignKey,
    Integer, Numeric, String, Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _pk():
    return BigInteger().with_variant(Integer, "sqlite")


class TransactionStatus(str, enum.Enum):
    pending = "Pending"
    success = "Success"
    failed = "Failed"
    cancelled = "Cancelled"


class EscrowStatus(str, enum.Enum):
    #Full M-Pesa escrow (holding at telco level) requires a separate Daraja sub-ledger integration

    held = "Held" #payment confirmed, funds not yet released to seller
    released = "Released" #seller marked item delivered; funds credited to seller balance
    refunded = "Refunded" #admin issued refund 
    na = "N/A"  #incompleted transactions


class SellerAccount(Base):
    __tablename__ = "seller_accounts"

    id: Mapped[int] = mapped_column(_pk(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))

    user: Mapped["User"] = relationship("User", back_populates="seller_account")
    transactions: Mapped[list["Transaction"]] = relationship("Transaction", back_populates="seller", cascade="all, delete-orphan")


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(_pk(), primary_key=True)
    buyer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    seller_id: Mapped[int] = mapped_column(ForeignKey("seller_accounts.id", ondelete="CASCADE"), nullable=False)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    transaction_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True, unique=True, index=True)
    phone_number: Mapped[str] = mapped_column(String(15), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    mpesa_receipt_number: Mapped[str | None] = mapped_column(String(50), nullable=True, unique=True)
    status: Mapped[TransactionStatus] = mapped_column(
        SAEnum(TransactionStatus), default=TransactionStatus.pending
    )
    escrow_status: Mapped[EscrowStatus] = mapped_column(
        SAEnum(EscrowStatus), default=EscrowStatus.na
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    transaction_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    date_created: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    email: Mapped[str | None] = mapped_column(String(254), nullable=True)
    name: Mapped[str | None] = mapped_column(String(100), nullable=True)

    seller: Mapped["SellerAccount"] = relationship("SellerAccount", back_populates="transactions")
    buyer: Mapped["User"] = relationship("User", foreign_keys=[buyer_id])
    product: Mapped["Product"] = relationship("Product", back_populates="transactions")

    def update_balance(self, db) -> None:
        # Deprecated compatibility method: financial state changes are handled atomically by payment workflows.
        if self.status == TransactionStatus.success:
            self.escrow_status = EscrowStatus.held

    def release_escrow(self, db) -> None:
        if self.status != TransactionStatus.success:
            raise ValueError("Only successful transactions can release escrow")
        if self.escrow_status != EscrowStatus.held:
            raise ValueError("Escrow is not held")
        self.seller.balance += self.amount
        self.escrow_status = EscrowStatus.released


class PaymentCallbackEvent(Base):
    __tablename__ = "payment_callback_events"

    id: Mapped[int] = mapped_column(_pk(), primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False, index=True)
    checkout_request_id: Mapped[str] = mapped_column(String(100), nullable=False)
    event_key: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    result_code: Mapped[int] = mapped_column(Integer, nullable=False)
    result_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    mpesa_receipt_number: Mapped[str | None] = mapped_column(String(50), nullable=True)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Wallet(Base):
    # Buyer wallet — receives refund credits.
    # Balance can be applied toward future purchases(implement at checkout).
    __tablename__ = "wallets"

    id: Mapped[int] = mapped_column(_pk(), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))

    user: Mapped["User"] = relationship("User")
    credits: Mapped[list["WalletCredit"]] = relationship("WalletCredit", back_populates="wallet", cascade="all, delete-orphan")


class WalletCredit(Base):
    #Individual credit entry in buyer wallet (refunds, promotions).
    __tablename__ = "wallet_credits"

    id: Mapped[int] = mapped_column(_pk(), primary_key=True)
    wallet_id: Mapped[int] = mapped_column(ForeignKey("wallets.id", ondelete="CASCADE"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    reason: Mapped[str] = mapped_column(String(300), nullable=False)
    transaction_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    wallet: Mapped["Wallet"] = relationship("Wallet", back_populates="credits")


from app.models.user import User  # noqa: E402, F401
from app.models.marketplace import Product  # noqa: E402, F401
