import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user, require_login
from app.models.user import Follow, Message, Profile, User, UserBlock
from app.services import uploads
from app.services.notification import notify_new_message, notify_follow

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/users", tags=["users"])

PAGE_SIZE = 20


def _pic(profile: Optional[Profile]) -> Optional[str]:
    if profile and profile.profile_picture and profile.profile_picture != "default-profile.png":
        return f"/media/{profile.profile_picture}"
    return None


def _user_dict(u: User, current_user_id: Optional[int] = None, db=None) -> dict:
    following_ids = set()
    blocked_ids = set()
    if current_user_id and db:
        following_ids = {f.following_id for f in db.query(Follow).filter(Follow.follower_id == current_user_id).all()}
        blocked_ids = {b.blocked_id for b in db.query(UserBlock).filter(UserBlock.blocker_id == current_user_id).all()}
    return {
        "id": u.id,
        "username": u.username,
        "email": u.email,
        "first_name": u.first_name,
        "bio": u.bio,
        "location": u.location,
        "profile_picture": _pic(u.profile),
        "followers_count": len(u.followers),
        "following_count": len(u.following),
        "is_following": u.id in following_ids,
        "is_blocked": u.id in blocked_ids,
        "is_online": u.is_online,
        "last_seen": u.last_seen.isoformat() if u.last_seen else None,
        "joined_date": u.created_at.isoformat() if u.created_at else None,
        "is_admin": u.is_admin,
    }


@router.get("/")
async def user_list(
    q: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if q:
        query = query.filter(User.username.ilike(f"%{q}%"))
    total = query.count()
    users = query.order_by(User.created_at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return {
        "users": [_user_dict(u, current_user.id, db) for u in users],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
    }


@router.get("/me")
async def get_me(current_user: User = Depends(require_login), db: Session = Depends(get_db)):
    return _user_dict(current_user, current_user.id, db)


@router.patch("/me")
async def update_me(
    name: Optional[str] = Form(None),
    email: Optional[str] = Form(None),
    bio: Optional[str] = Form(None),
    location: Optional[str] = Form(None),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    if name:
        current_user.first_name = name
    if email:
        current_user.email = email
    if bio is not None:
        current_user.bio = bio
    if location is not None:
        current_user.location = location
    db.commit()
    db.refresh(current_user)
    return _user_dict(current_user, current_user.id, db)


@router.post("/me/avatar")
async def upload_avatar(
    profile_picture: UploadFile = File(...),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    filename = await uploads.save_image(profile_picture, "profile_pictures")
    profile = current_user.profile
    if profile:
        profile.profile_picture = filename
    else:
        db.add(Profile(user_id=current_user.id, profile_picture=filename))
    db.commit()
    return {"profile_picture": f"/media/{filename}"}


@router.get("/{username}")
async def get_user(
    username: str,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(404, "User not found")
    return _user_dict(user, current_user.id, db)


@router.post("/{username}/follow")
async def toggle_follow(
    username: str,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.username == username).first()
    if not target:
        raise HTTPException(404, "User not found")
    existing = db.query(Follow).filter(
        Follow.follower_id == current_user.id,
        Follow.following_id == target.id,
    ).first()
    if existing:
        db.delete(existing)
        db.commit()
        return {"following": False, "message": "Unfollowed"}
    db.add(Follow(follower_id=current_user.id, following_id=target.id))
    db.commit()
    notify_follow(db, target.id, current_user.username)
    return {"following": True, "message": "Followed"}


@router.post("/{username}/block")
async def toggle_block(
    username: str,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.username == username).first()
    if not target:
        raise HTTPException(404, "User not found")
    existing = db.query(UserBlock).filter(
        UserBlock.blocker_id == current_user.id,
        UserBlock.blocked_id == target.id,
    ).first()
    if existing:
        db.delete(existing)
        db.commit()
        return {"blocked": False, "message": "User unblocked"}
    db.add(UserBlock(blocker_id=current_user.id, blocked_id=target.id))
    db.commit()
    return {"blocked": True, "message": "User blocked"}


@router.get("/me/blocked")
async def list_blocked(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    blocks = db.query(UserBlock).filter(UserBlock.blocker_id == current_user.id).all()
    blocked_users = [db.get(User, b.blocked_id) for b in blocks]
    return [{"id": u.id, "username": u.username} for u in blocked_users if u]


# ── Messages ──────────────────────────────────────────────────────────────

messages_router = APIRouter(prefix="/api/messages", tags=["messages"])


@messages_router.get("/users")
async def dm_user_list(
    q: Optional[str] = Query(None),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    query = db.query(User).filter(User.id != current_user.id)
    if q:
        query = query.filter(User.username.ilike(f"%{q}%"))
    return [
        {
            "id": u.id,
            "username": u.username,
            "profile_picture": _pic(u.profile),
            "is_online": u.is_online,
            "last_seen": u.last_seen.isoformat() if u.last_seen else None,
        }
        for u in query.all()
    ]


@messages_router.get("/{user_id}")
async def get_conversation(
    user_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    other = db.get(User, user_id)
    if not other:
        raise HTTPException(404, "User not found")

    msgs = (
        db.query(Message)
        .filter(or_(
            (Message.sender_id == current_user.id) & (Message.receiver_id == user_id),
            (Message.sender_id == user_id) & (Message.receiver_id == current_user.id),
        ))
        .order_by(Message.timestamp)
        .all()
    )

    # Mark received messages as read
    for m in msgs:
        if m.receiver_id == current_user.id and not m.is_read:
            m.is_read = True
            m.read_at = datetime.utcnow()
    db.commit()

    return {
        "other_user": {
            "id": other.id,
            "username": other.username,
            "profile_picture": _pic(other.profile),
            "is_online": other.is_online,
        },
        "messages": [
            {
                "id": m.id,
                "sender_id": m.sender_id,
                "content": m.content,
                "timestamp": m.timestamp.isoformat(),
                "is_read": m.is_read,
            }
            for m in msgs
        ],
    }


@messages_router.post("/")
async def send_message(
    receiver_id: int = Form(...),
    content: str = Form(...),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    receiver = db.get(User, receiver_id)
    if not receiver:
        raise HTTPException(404, "Receiver not found")

    # Block check — don't allow messaging if blocked
    blocked = db.query(UserBlock).filter(
        UserBlock.blocker_id == receiver_id,
        UserBlock.blocked_id == current_user.id,
    ).first()
    if blocked:
        raise HTTPException(403, "You cannot message this user")

    msg = Message(sender_id=current_user.id, receiver_id=receiver_id, content=content)
    db.add(msg)
    db.commit()
    db.refresh(msg)

    notify_new_message(db, receiver_id, current_user.username)

    return {
        "id": msg.id,
        "sender_id": msg.sender_id,
        "content": msg.content,
        "timestamp": msg.timestamp.isoformat(),
        "is_read": msg.is_read,
    }

# messages_router is registered as a top-level router in main.py
