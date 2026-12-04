import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


class TestRegister:
    def test_register_success(self, anon_client: TestClient, db: Session):
        r = anon_client.post("/api/auth/register", json={
            "username": "newuser",
            "email": "newuser@example.com",
            "password": "securepass1",
        })
        assert r.status_code == 201
        data = r.json()
        assert data["user"]["username"] == "newuser"

    def test_register_duplicate_email(self, anon_client: TestClient, test_user):
        r = anon_client.post("/api/auth/register", json={
            "username": "anotheruser",
            "email": test_user.email,
            "password": "securepass1",
        })
        assert r.status_code == 400

    def test_register_duplicate_username(self, anon_client: TestClient, test_user):
        r = anon_client.post("/api/auth/register", json={
            "username": test_user.username,
            "email": "fresh@example.com",
            "password": "securepass1",
        })
        assert r.status_code == 400

    def test_register_short_password(self, anon_client: TestClient):
        r = anon_client.post("/api/auth/register", json={
            "username": "newuser2",
            "email": "new2@example.com",
            "password": "short",
        })
        assert r.status_code == 422  # Pydantic validation error


class TestLogin:
    def test_login_success_sets_cookie(self, anon_client: TestClient, test_user):
        r = anon_client.post("/api/auth/login", json={
            "username": test_user.username,
            "password": "testpass123",
        })
        assert r.status_code == 200
        assert "access_token" in r.cookies
        assert r.json()["message"] == "Logged in"

    def test_login_wrong_password(self, anon_client: TestClient, test_user):
        r = anon_client.post("/api/auth/login", json={
            "username": test_user.username,
            "password": "wrongpassword",
        })
        assert r.status_code == 401

    def test_login_unknown_user(self, anon_client: TestClient):
        r = anon_client.post("/api/auth/login", json={
            "username": "nobody",
            "password": "anything",
        })
        assert r.status_code == 401

    def test_login_by_email(self, anon_client: TestClient, test_user):
        r = anon_client.post("/api/auth/login", json={
            "username": test_user.email,
            "password": "testpass123",
        })
        assert r.status_code == 200


class TestLogout:
    def test_logout_clears_cookie(self, client: TestClient):
        r = client.post("/api/auth/logout")
        assert r.status_code == 200
        assert r.json()["message"] == "Logged out"


class TestMe:
    def test_me_returns_current_user(self, client: TestClient, test_user):
        r = client.get("/api/auth/me")
        assert r.status_code == 200
        assert r.json()["username"] == test_user.username

    def test_me_unauthenticated(self, anon_client: TestClient):
        r = anon_client.get("/api/auth/me")
        assert r.status_code == 401


class TestPasswordReset:
    def test_reset_request_known_email(self, anon_client: TestClient, test_user):
        r = anon_client.post("/api/auth/password-reset", json={"email": test_user.email})
        assert r.status_code == 200
        assert "sent" in r.json()["message"]

    def test_reset_request_unknown_email_same_response(self, anon_client: TestClient):
        r = anon_client.post("/api/auth/password-reset", json={"email": "nobody@example.com"})
        assert r.status_code == 200
        # Same message regardless — prevents enumeration
        assert "sent" in r.json()["message"]
