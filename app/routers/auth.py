import logging
import secrets
from typing import Annotated, Optional

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.config import get_settings
from app.models.user import User
from app.schemas.user import (
    LoginRequest, RegisterRequest, PasswordResetRequest,
    PasswordResetConfirm, UserOut,
)
from app.services.auth import create_access_token, hash_password, verify_password
from app.services.email import send_password_reset_email
from app.dependencies import get_current_user

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])

# In-memory reset tokens (production: Redis/DB with TTL)
_reset_tokens: dict[str, int] = {}


def _user_out(user: User) -> dict:
    pic = None
    if user.profile and user.profile.profile_picture != "default-profile.png":
        pic = f"/media/{user.profile.profile_picture}"
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "profile_picture": pic,
        "is_active": user.is_active,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(400, "Email already registered")
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(400, "Username already taken")
    user = User(
        username=body.username,
        email=body.email,
        hashed_password=hash_password(body.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Registered: %s", user.username)
    return {"message": "Account created", "user": _user_out(user)}


@router.post("/login")
async def login(body: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user: Optional[User] = (
        db.query(User).filter(User.email == body.username).first()
        or db.query(User).filter(User.username == body.username).first()
    )
    if not user or not verify_password(body.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")

    token = create_access_token(user.id)
    response.set_cookie(
        "access_token", token,
        httponly=True, samesite="lax",
        secure=not get_settings().DEBUG,
        max_age=60 * 60 * 24,
    )
    logger.info("Login: %s", user.username)
    return {"message": "Logged in", "user": _user_out(user)}


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie("access_token")
    return {"message": "Logged out"}


@router.get("/me")
async def me(current_user: User = Depends(get_current_user)):
    return _user_out(current_user)


@router.post("/password-reset")
async def password_reset_request(body: PasswordResetRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == body.email).first()
    if user:
        token = secrets.token_urlsafe(32)
        _reset_tokens[token] = user.id
        from app.config import get_settings
        url = f"{get_settings().APP_BASE_URL}/#/reset/{user.id}/{token}"
        try:
            send_password_reset_email(user.email, url)
        except Exception:
            logger.warning("Could not send reset email to %s", body.email)
    # Always return same response to prevent enumeration
    return {"message": "If that email exists, a reset link has been sent"}


@router.post("/reset/{uid}/{token}")
async def password_reset_confirm(
    uid: int, token: str,
    body: PasswordResetConfirm,
    db: Session = Depends(get_db),
):
    if _reset_tokens.get(token) != uid:
        raise HTTPException(400, "Invalid or expired reset link")
    user = db.get(User, uid)
    if not user:
        raise HTTPException(404, "User not found")
    user.hashed_password = hash_password(body.new_password)
    db.commit()
    _reset_tokens.pop(token, None)
    logger.info("Password reset for user %s", uid)
    return {"message": "Password updated"}