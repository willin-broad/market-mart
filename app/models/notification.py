import enum
from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _pk():
    return BigInteger().with_variant(Integer, "sqlite")


class NotificationType(str, enum.Enum):
    new_message = "new_message"
    offer_accepted = "offer_accepted"
    offer_rejected = "offer_rejected"
    payment_received = "payment_received"
    listing_sold = "listing_sold"
    review_received = "review_received"
    follow = "follow"
    report_resolved = "report_resolved"
    system = "system"


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(_pk(), primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type: Mapped[NotificationType] = mapped_column(SAEnum(NotificationType), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str | None] = mapped_column(String(500), nullable=True)  # SPA route, e.g. "#/messages/5"
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    user: Mapped["User"] = relationship("User")


from app.models.user import User  # noqa: E402, F401
