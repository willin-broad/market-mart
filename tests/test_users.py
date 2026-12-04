import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


class TestUserList:
    def test_user_list_requires_auth(self, anon_client: TestClient):
        r = anon_client.get("/api/users/")
        assert r.status_code == 401

    def test_user_list_returns_users(self, client: TestClient, test_user2):
        r = client.get("/api/users/")
        assert r.status_code == 200
        usernames = [u["username"] for u in r.json()["users"]]
        assert test_user2.username in usernames

    def test_user_search(self, client: TestClient, test_user2):
        r = client.get(f"/api/users/?q={test_user2.username[:4]}")
        assert r.status_code == 200
        assert any(u["username"] == test_user2.username for u in r.json()["users"])


class TestGetUser:
    def test_get_own_user(self, client: TestClient, test_user):
        r = client.get(f"/api/users/{test_user.username}")
        assert r.status_code == 200
        assert r.json()["username"] == test_user.username

    def test_get_other_user(self, client: TestClient, test_user2):
        r = client.get(f"/api/users/{test_user2.username}")
        assert r.status_code == 200
        assert r.json()["username"] == test_user2.username

    def test_get_nonexistent_user(self, client: TestClient):
        r = client.get("/api/users/ghostuser9999")
        assert r.status_code == 404


class TestMe:
    def test_me_returns_profile(self, client: TestClient, test_user):
        r = client.get("/api/users/me")
        assert r.status_code == 200
        assert r.json()["username"] == test_user.username

    def test_update_me(self, client: TestClient, db: Session):
        r = client.patch("/api/users/me", data={"name": "New Name"})
        assert r.status_code == 200
        assert r.json()["first_name"] == "New Name"


class TestFollowUnfollow:
    def test_follow_user(self, client: TestClient, test_user2):
        r = client.post(f"/api/users/{test_user2.username}/follow")
        assert r.status_code == 200
        assert r.json()["following"] is True

    def test_unfollow_user(self, client: TestClient, test_user2):
        # Follow first
        client.post(f"/api/users/{test_user2.username}/follow")
        # Then unfollow
        r = client.post(f"/api/users/{test_user2.username}/follow")
        assert r.status_code == 200
        assert r.json()["following"] is False

    def test_follow_nonexistent_user(self, client: TestClient):
        r = client.post("/api/users/ghostuser999/follow")
        assert r.status_code == 404


class TestMessages:
    def test_dm_user_list(self, client: TestClient, test_user2):
        r = client.get("/api/messages/users")
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_get_conversation(self, client: TestClient, test_user2):
        r = client.get(f"/api/messages/{test_user2.id}")
        assert r.status_code == 200
        data = r.json()
        assert "messages" in data
        assert "other_user" in data

    def test_send_message(self, client: TestClient, test_user2, db: Session):
        r = client.post("/api/messages/", data={
            "receiver_id": str(test_user2.id),
            "content": "Hello there!",
        })
        assert r.status_code == 200
        assert r.json()["content"] == "Hello there!"

    def test_send_to_nonexistent_user(self, client: TestClient):
        r = client.post("/api/messages/", data={
            "receiver_id": "999999",
            "content": "Hello",
        })
        assert r.status_code == 404
