import enum
from datetime import datetime

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, Enum as SAEnum,
    ForeignKey, Integer, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _pk():
    return BigInteger().with_variant(Integer, "sqlite")


class ReviewRole(str, enum.Enum):
    buyer = "buyer"    # buyer reviewing seller
    seller = "seller"  # seller reviewing buyer


class Review(Base):
    """
    Review lifecycle:
    - Created after a successful Transaction (status=Success).
    - One review per (reviewer_id, product_id, role) — prevents duplicates.
    - transaction_id ties review to specific purchase to prevent fake reviews.
    - reviewer_id   = the person writing the review
    - reviewee_id   = the person being reviewed
    """
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("reviewer_id", "product_id", "role", name="uq_review_per_purchase"),
        CheckConstraint("stars >= 1 AND stars <= 5", name="ck_stars_range"),
    )

    id: Mapped[int] = mapped_column(_pk(), primary_key=True, index=True)
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewee_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    # Ties review to a specific verified purchase to prevent fake reviews
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id", ondelete="SET NULL"), nullable=True)
    role: Mapped[ReviewRole] = mapped_column(SAEnum(ReviewRole), nullable=False)
    stars: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    # JSON array of /media/... image paths (stored as plain text CSV for SQLite compat)
    image_paths: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    reviewer: Mapped["User"] = relationship("User", foreign_keys=[reviewer_id])
    reviewee: Mapped["User"] = relationship("User", foreign_keys=[reviewee_id])
    product: Mapped["Product"] = relationship("Product")


from app.models.user import User            # noqa: E402, F401
from app.models.marketplace import Product  # noqa: E402, F401
