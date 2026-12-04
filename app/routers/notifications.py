import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_login
from app.models.notification import Notification
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/notifications", tags=["notifications"])

PAGE_SIZE = 30


def _notif_dict(n: Notification) -> dict:
    return {
        "id": n.id,
        "type": n.type.value,
        "title": n.title,
        "body": n.body,
        "link": n.link,
        "is_read": n.is_read,
        "created_at": n.created_at.isoformat(),
    }


@router.get("/unread-count")
async def unread_count(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    count = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False,  # noqa: E712
    ).count()
    return {"count": count}


@router.get("/")
async def list_notifications(
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):#Return notifications for current user ,unread first, then by recency.
    query = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.is_read.asc(), Notification.created_at.desc())
    )
    total = query.count()
    notifs = query.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return {
        "notifications": [_notif_dict(n) for n in notifs],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
    }


@router.post("/{notif_id}/read")
async def mark_read(
    notif_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    n = db.get(Notification, notif_id)
    if not n or n.user_id != current_user.id:
        return {"message": "Not found"}
    n.is_read = True
    db.commit()
    return {"message": "Marked as read"}


@router.post("/read-all")
async def mark_all_read(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.is_read == False,  # noqa: E712
    ).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read"}
