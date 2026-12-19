from datetime import datetime
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.core.database import get_db
from app.dependencies import current_user
from app.models.entities import Role
from app.routers import auth as auth_router
from app.routers import property_admin as property_admin_router


class FakeResult:
    def __init__(self, rows):
        self.rows = rows

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, rows=None):
        self.rows = rows or []
        self.statement = None

    async def scalars(self, statement):
        self.statement = statement
        return FakeResult(self.rows)


def make_client(user, session):
    app = FastAPI()
    app.include_router(auth_router.router)
    app.include_router(property_admin_router.router)

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[current_user] = lambda: user
    return TestClient(app)


def test_authenticated_profile_returns_role_and_identity():
    user = SimpleNamespace(
        id=12,
        email="admin@example.com",
        full_name="Admin Test",
        created_at=datetime(2026, 12, 18, 3),
        role=Role.ADMIN,
        is_active=True,
        report_email=None,
        report_email_verified_at=None,
    )
    client = make_client(user, FakeSession())

    response = client.get("/api/auth/me")

    assert response.status_code == 200
    assert response.json() == {
        "id": 12,
        "email": "admin@example.com",
        "full_name": "Admin Test",
        "whatsapp": None,
        "delivery_preference": "email",
        "joined_on": "2026-12-17",
        "role": "admin",
        "is_active": True,
        "report_email": None,
        "report_email_verified": False,
        "email_delivery_configured": auth_router.delivery_is_configured(),
    }


def test_owner_directory_returns_owner_fields_and_queries_only_owner_role():
    user = SimpleNamespace(id=1, role=Role.ADMIN)
    owners = [
        SimpleNamespace(id=5, full_name="Ana Propietaria", email="ana@example.com", is_active=True),
        SimpleNamespace(id=7, full_name="Luis Propietario", email="luis@example.com", is_active=False),
    ]
    session = FakeSession(owners)
    client = make_client(user, session)

    response = client.get("/api/users/owners")

    assert response.status_code == 200
    assert response.json() == [
        {"id": 5, "full_name": "Ana Propietaria", "email": "ana@example.com", "is_active": True, "identity_type": None, "identity_number_masked": None},
        {"id": 7, "full_name": "Luis Propietario", "email": "luis@example.com", "is_active": False, "identity_type": None, "identity_number_masked": None},
    ]
    compiled = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "users.role" in compiled
    assert "ORDER BY users.full_name" in compiled
    assert session.statement._limit_clause.value == 500


def test_owner_directory_is_restricted_to_administrators():
    user = SimpleNamespace(id=5, role=Role.OWNER)
    client = make_client(user, FakeSession())

    response = client.get("/api/users/owners")

    assert response.status_code == 403
