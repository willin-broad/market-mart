"""Posts router — pure JSON: feed, CRUD, likes, dislikes, comments."""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_login
from app.models.post import Comment, Dislike, Like, Post
from app.models.user import User
from app.services import uploads

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/posts", tags=["posts"])



def _post_dict(post: Post, current_user_id: Optional[int] = None) -> dict:
    pic = None
    if post.user and post.user.profile and post.user.profile.profile_picture != "default-profile.png":
        pic = f"/media/{post.user.profile.profile_picture}"
    return {
        "id": post.id,
        "description": post.description,
        "image": f"/media/{post.image}" if post.image else None,
        "user_id": post.user_id,
        "author_username": post.user.username if post.user else "unknown",
        "author_avatar": pic,
        "created_at": post.created_at.isoformat() if post.created_at else None,
        "likes_count": len(post.likes),
        "dislikes_count": len(post.dislikes),
        "comments_count": len(post.comments),
        "liked_by_me": any(l.user_id == current_user_id for l in post.likes) if current_user_id else False,
        "disliked_by_me": any(d.user_id == current_user_id for d in post.dislikes) if current_user_id else False,
    }


@router.get("/")
async def feed(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    posts = db.query(Post).order_by(Post.created_at.desc()).all()
    return [_post_dict(p, current_user.id) for p in posts]


@router.post("/", status_code=201)
async def create_post(
    description: str = Form(...),
    image: UploadFile = File(...),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    filename = await uploads.save_image(image, "posts")
    post = Post(description=description, image=filename, user_id=current_user.id)
    db.add(post)
    db.commit()
    db.refresh(post)
    return _post_dict(post, current_user.id)


@router.get("/{post_id}")
async def get_post(
    post_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    return _post_dict(post, current_user.id)


@router.patch("/{post_id}")
async def update_post(
    post_id: int,
    description: str = Form(...),
    image: Optional[UploadFile] = File(None),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    if post.user_id != current_user.id:
        raise HTTPException(403, "Not your post")
    post.description = description
    if image and image.filename:
        filename = await uploads.save_image(image, "posts")
        post.image = filename
    db.commit()
    db.refresh(post)
    return _post_dict(post, current_user.id)


@router.delete("/{post_id}")
async def delete_post(
    post_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    if post.user_id != current_user.id:
        raise HTTPException(403, "Not your post")
    db.delete(post)
    db.commit()
    return {"message": "Post deleted"}


@router.post("/{post_id}/like")
async def toggle_like(
    post_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    existing = db.query(Like).filter(Like.post_id == post_id, Like.user_id == current_user.id).first()
    if existing:
        db.delete(existing)
        db.commit()
        db.refresh(post)
        return {"liked": False, "likes_count": len(post.likes)}
    db.add(Like(post_id=post_id, user_id=current_user.id))
    db.commit()
    db.refresh(post)
    return {"liked": True, "likes_count": len(post.likes)}


@router.post("/{post_id}/dislike")
async def toggle_dislike(
    post_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    existing = db.query(Dislike).filter(Dislike.post_id == post_id, Dislike.user_id == current_user.id).first()
    if existing:
        db.delete(existing)
        db.commit()
        return {"disliked": False}
    db.add(Dislike(post_id=post_id, user_id=current_user.id))
    db.commit()
    return {"disliked": True}


@router.get("/{post_id}/comments")
async def get_comments(
    post_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    return [
        {"id": c.id, "text": c.text, "user_id": c.user_id,
         "author": c.user.username if c.user else "unknown",
         "created_at": c.created_at.isoformat() if c.created_at else None}
        for c in post.comments
    ]


@router.post("/{post_id}/comments", status_code=201)
async def add_comment(
    post_id: int,
    text: str = Form(...),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found")
    c = Comment(post_id=post_id, user_id=current_user.id, text=text)
    db.add(c)
    db.commit()
    db.refresh(c)
    return {"id": c.id, "text": c.text, "author": current_user.username}
