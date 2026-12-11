from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.core.security import decode_token
from app.dependencies import oauth2_scheme
from app.routers import auth


class FakeSession:
    def __init__(self, user):
        self.user = user
        self.last_statement = None

    async def scalar(self, statement):
        self.last_statement = statement
        return self.user


@pytest.fixture

def auth_client(monkeypatch):
    user = SimpleNamespace(
        id=73,
        email="admin@example.com",
        is_active=True,
        password_hash="test-hash",
    )
    session = FakeSession(user)
    app = FastAPI()
    app.include_router(auth.router)

    async def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(auth, "verify_password", lambda password, hashed: password == "Correct-password-123!")
    with TestClient(app) as client:
        yield client, user, session
    app.dependency_overrides.clear()


def test_json_login_remains_available_and_uses_email_password(auth_client):
    client, user, session = auth_client
    response = client.post(
        "/api/auth/login",
        json={"email": " ADMIN@example.com ", "password": "Correct-password-123!"},
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert decode_token(response.json()["access_token"]) == str(user.id)
    assert "admin@example.com" in session.last_statement.compile().params.values()


def test_swagger_oauth2_token_accepts_username_and_password_form(auth_client):
    client, user, _ = auth_client
    response = client.post(
        "/api/auth/token",
        data={"username": "ADMIN@example.com", "password": "Correct-password-123!"},
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert decode_token(response.json()["access_token"]) == str(user.id)


def test_both_login_methods_reject_invalid_credentials(auth_client, monkeypatch):
    client, _, _ = auth_client
    monkeypatch.setattr(auth, "verify_password", lambda password, hashed: False)

    json_response = client.post(
        "/api/auth/login",
        json={"email": "admin@example.com", "password": "wrong-password"},
    )
    form_response = client.post(
        "/api/auth/token",
        data={"username": "admin@example.com", "password": "wrong-password"},
    )

    assert json_response.status_code == 401
    assert form_response.status_code == 401
    assert json_response.headers["www-authenticate"] == "Bearer"
    assert form_response.headers["www-authenticate"] == "Bearer"


def test_swagger_oauth2_scheme_points_to_token_endpoint():
    assert oauth2_scheme.model.flows.password.tokenUrl == "/api/auth/token"
