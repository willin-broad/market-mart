from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class PostOut(BaseModel):
    id: int
    description: str
    image: str
    user_id: int
    created_at: datetime
    likes_count: int = 0
    dislikes_count: int = 0
    comments_count: int = 0

    model_config = {"from_attributes": True}


class CommentOut(BaseModel):
    id: int
    post_id: int
    user_id: int
    text: str
    created_at: datetime

    model_config = {"from_attributes": True}


class CommentCreate(BaseModel):
    text: str
