import logging
from sqlalchemy.orm import Session

from app.models.notification import Notification, NotificationType

logger = logging.getLogger(__name__)


def create_notification(
    db: Session,
    user_id: int,
    type: NotificationType,
    title: str,
    body: str,
    link: str | None = None,
) -> Notification:
    try:
        n = Notification(user_id=user_id, type=type, title=title, body=body, link=link)
        db.add(n)
        db.commit()
        db.refresh(n)
        return n
    except Exception:
        logger.exception("Failed to create notification for user %s", user_id)
        db.rollback()


# Convenience wrappers for common events

def notify_new_message(db: Session, receiver_id: int, sender_username: str) -> None:
    create_notification(
        db, receiver_id,
        NotificationType.new_message,
        "New message",
        f"{sender_username} sent you a message.",
        link="#/messages",
    )


def notify_payment_received(db: Session, seller_user_id: int, amount: str, product_name: str) -> None:
    create_notification(
        db, seller_user_id,
        NotificationType.payment_received,
        "Payment received",
        f"You received KES {amount} for '{product_name}'.",
        link="#/payments",
    )


def notify_listing_sold(db: Session, seller_user_id: int, product_name: str) -> None:
    create_notification(
        db, seller_user_id,
        NotificationType.listing_sold,
        "Listing sold!",
        f"Your listing '{product_name}' has been purchased.",
        link="#/analytics/seller",
    )


def notify_review_received(db: Session, reviewee_id: int, reviewer_username: str, stars: int) -> None:
    create_notification(
        db, reviewee_id,
        NotificationType.review_received,
        "New review",
        f"{reviewer_username} gave you {stars} star{'s' if stars != 1 else ''}.",
        link="#/profile",
    )


def notify_follow(db: Session, followed_id: int, follower_username: str) -> None:
    create_notification(
        db, followed_id,
        NotificationType.follow,
        "New follower",
        f"{follower_username} started following you.",
        link=f"#/profile/{follower_username}",
    )