import os
import pytest
from typing import Generator

# Set test env vars before any app imports
os.environ["DATABASE_URL"] = "sqlite:///./test_market.db"
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-32chars!"
os.environ["APP_BASE_URL"] = "http://testserver"
os.environ["ALLOWED_HOSTS"] = '["localhost", "127.0.0.1", "testserver"]'
os.environ["MPESA_CONSUMER_KEY"] = "test-ck"
os.environ["MPESA_CONSUMER_SECRET"] = "test-cs"
os.environ["MPESA_SHORTCODE"] = "174379"
os.environ["MPESA_PASSKEY"] = "test-passkey"
os.environ["MPESA_CALLBACK_TOKEN"] = "test-cb-token"
os.environ["EMAIL_HOST_USER"] = "test@example.com"
os.environ["EMAIL_HOST_PASSWORD"] = "test-email-pass"

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.dependencies import get_current_user, require_login
from app.services.auth import hash_password

TEST_DB_URL = "sqlite:///./test_market.db"
_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
_SessionFactory = sessionmaker(autocommit=False, autoflush=False, bind=_engine)


@pytest.fixture(autouse=True)
def _reset_db():
    """Drop and recreate all tables before every test for full isolation."""
    import app.models  # ensure all models are registered
    Base.metadata.drop_all(bind=_engine)
    Base.metadata.create_all(bind=_engine)
    yield
    Base.metadata.drop_all(bind=_engine)


@pytest.fixture()
def db(_reset_db) -> Generator[Session, None, None]:
    session = _SessionFactory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def test_user(db: Session):
    """Standard active user."""
    from app.models.user import User
    user = User(
        username="testuser",
        email="testuser@example.com",
        hashed_password=hash_password("testpass123"),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def test_user2(db: Session):
    """A second user for follow/DM tests."""
    from app.models.user import User
    user = User(
        username="otheruser",
        email="other@example.com",
        hashed_password=hash_password("testpass123"),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def client(db: Session, test_user):
    from app.main import app

    def _db():
        yield db

    def _auth():
        return test_user

    app.dependency_overrides[get_db] = _db
    app.dependency_overrides[get_current_user] = _auth
    app.dependency_overrides[require_login] = _auth

    with TestClient(app, raise_server_exceptions=True) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture()
def anon_client(db: Session):
    from app.main import app

    def _db():
        yield db

    app.dependency_overrides[get_db] = _db

    with TestClient(app, raise_server_exceptions=False) as c:
        yield c

    app.dependency_overrides.clear()
