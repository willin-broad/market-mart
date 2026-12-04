import io
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _make_post(db: Session, user_id: int, description: str = "Test post") -> "Post":
    from app.models.post import Post
    post = Post(description=description, image="posts/test.jpg", user_id=user_id)
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


class TestFeed:
    def test_feed_requires_auth(self, anon_client: TestClient):
        r = anon_client.get("/api/posts/")
        assert r.status_code == 401

    def test_feed_returns_posts(self, client: TestClient, db: Session, test_user):
        _make_post(db, test_user.id, "Unique content XYZ")
        r = client.get("/api/posts/")
        assert r.status_code == 200
        assert isinstance(r.json(), list)
        descriptions = [p["description"] for p in r.json()]
        assert "Unique content XYZ" in descriptions


class TestCreatePost:
    def test_create_post(self, client: TestClient, db: Session, test_user):
        fake_image = io.BytesIO(b"fake-image-bytes")
        r = client.post("/api/posts/", data={"description": "My new post"},
                        files={"image": ("test.jpg", fake_image, "image/jpeg")})
        assert r.status_code == 201
        assert r.json()["description"] == "My new post"

    def test_create_post_unauthenticated(self, anon_client: TestClient):
        fake_image = io.BytesIO(b"fake-image-bytes")
        r = anon_client.post("/api/posts/", data={"description": "Sneaky"},
                             files={"image": ("test.jpg", fake_image, "image/jpeg")})
        assert r.status_code == 401


class TestGetPost:
    def test_get_post(self, client: TestClient, db: Session, test_user):
        post = _make_post(db, test_user.id)
        r = client.get(f"/api/posts/{post.id}")
        assert r.status_code == 200
        assert r.json()["id"] == post.id

    def test_get_nonexistent_post(self, client: TestClient):
        r = client.get("/api/posts/999999")
        assert r.status_code == 404


class TestUpdatePost:
    def test_update_own_post(self, client: TestClient, db: Session, test_user):
        post = _make_post(db, test_user.id)
        r = client.patch(f"/api/posts/{post.id}", data={"description": "Updated"})
        assert r.status_code == 200
        assert r.json()["description"] == "Updated"

    def test_update_other_post_forbidden(self, client: TestClient, db: Session, test_user2):
        post = _make_post(db, test_user2.id)
        r = client.patch(f"/api/posts/{post.id}", data={"description": "Hack"})
        assert r.status_code == 403


class TestDeletePost:
    def test_delete_own_post(self, client: TestClient, db: Session, test_user):
        post = _make_post(db, test_user.id)
        r = client.delete(f"/api/posts/{post.id}")
        assert r.status_code == 200
        assert r.json()["message"] == "Post deleted"

    def test_delete_other_post_forbidden(self, client: TestClient, db: Session, test_user2):
        post = _make_post(db, test_user2.id)
        r = client.delete(f"/api/posts/{post.id}")
        assert r.status_code == 403


class TestLikeDislike:
    def test_like_post(self, client: TestClient, db: Session, test_user):
        post = _make_post(db, test_user.id)
        r = client.post(f"/api/posts/{post.id}/like")
        assert r.status_code == 200
        assert r.json()["liked"] is True

    def test_like_toggle(self, client: TestClient, db: Session, test_user):
        post = _make_post(db, test_user.id)
        r1 = client.post(f"/api/posts/{post.id}/like")
        assert r1.json()["liked"] is True
        r2 = client.post(f"/api/posts/{post.id}/like")
        assert r2.json()["liked"] is False

    def test_dislike_post(self, client: TestClient, db: Session, test_user):
        post = _make_post(db, test_user.id)
        r = client.post(f"/api/posts/{post.id}/dislike")
        assert r.status_code == 200
        assert r.json()["disliked"] is True

    def test_like_nonexistent_post(self, client: TestClient):
        r = client.post("/api/posts/999999/like")
        assert r.status_code == 404


class TestComments:
    def test_add_comment(self, client: TestClient, db: Session, test_user):
        post = _make_post(db, test_user.id)
        r = client.post(f"/api/posts/{post.id}/comments", data={"text": "Great post!"})
        assert r.status_code == 201
        assert r.json()["text"] == "Great post!"

    def test_get_comments(self, client: TestClient, db: Session, test_user):
        post = _make_post(db, test_user.id)
        client.post(f"/api/posts/{post.id}/comments", data={"text": "First comment"})
        r = client.get(f"/api/posts/{post.id}/comments")
        assert r.status_code == 200
        assert any(c["text"] == "First comment" for c in r.json())

    def test_comment_nonexistent_post(self, client: TestClient):
        r = client.post("/api/posts/999999/comments", data={"text": "Hello"})
        assert r.status_code == 404
