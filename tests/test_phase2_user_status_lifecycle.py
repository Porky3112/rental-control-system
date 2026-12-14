from collections import deque
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.core.database import get_db
from app.dependencies import current_user
from app.models.entities import AuditEvent, Role
from app.routers import property_admin as property_admin_router


class FakeSession:
    """Sesión aislada: no abre conexiones ni modifica PostgreSQL."""

    def __init__(self, scalar_results):
        self.scalar_results = deque(scalar_results)
        self.statements = []
        self.added = []
        self.commits = 0
        self.refreshes = 0
        self.deletes = []

    async def scalar(self, statement):
        self.statements.append(statement)
        if not self.scalar_results:
            raise AssertionError("Consulta scalar inesperada: faltan resultados simulados")
        return self.scalar_results.popleft()

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.commits += 1

    async def refresh(self, obj):
        self.refreshes += 1

    def delete(self, obj):
        self.deletes.append(obj)


def make_client(actor, session):
    app = FastAPI()
    app.include_router(property_admin_router.router)

    async def override_db():
        yield session

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[current_user] = lambda: actor
    return TestClient(app)


def make_user(user_id=20, role=Role.OWNER, active=True):
    return SimpleNamespace(id=user_id, role=role, is_active=active)


def make_admin(user_id=1, role=Role.ADMIN):
    return make_user(user_id=user_id, role=role)


def change_status(actor, target_id, session, active=False):
    return make_client(actor, session).patch(
        f"/api/users/{target_id}/status", json={"is_active": active}
    )


def test_admin_cannot_deactivate_own_account():
    actor = make_admin()
    session = FakeSession([actor])
    response = change_status(actor, actor.id, session)
    assert response.status_code == 409
    assert session.commits == 0
    assert session.added == []


def test_admin_cannot_change_administrative_account():
    actor = make_admin()
    target = make_user(user_id=2, role=Role.SUPER_ADMIN)
    session = FakeSession([target])
    response = change_status(actor, target.id, session)
    assert response.status_code == 403
    assert target.is_active is True
    assert session.commits == 0
    assert session.added == []


def test_owner_with_active_property_cannot_be_deactivated():
    actor = make_admin(role=Role.SUPER_ADMIN)
    owner = make_user()
    # El endpoint consulta tanto propiedades como contratos antes de decidir.
    session = FakeSession([owner, 101, None])
    response = change_status(actor, owner.id, session)
    assert response.status_code == 409
    assert owner.is_active is True
    assert session.commits == 0
    assert session.added == []
    assert len(session.statements) == 3
    property_query = str(session.statements[1].compile(dialect=postgresql.dialect()))
    contract_query = str(session.statements[2].compile(dialect=postgresql.dialect()))
    assert "properties.is_active" in property_query
    assert "contracts.active" in contract_query


def test_owner_with_active_contract_cannot_be_deactivated():
    actor = make_admin(role=Role.SUPER_ADMIN)
    owner = make_user()
    session = FakeSession([owner, None, 202])
    response = change_status(actor, owner.id, session)
    assert response.status_code == 409
    assert owner.is_active is True
    assert session.commits == 0
    assert session.added == []
    assert len(session.statements) == 3
    query = str(session.statements[2].compile(dialect=postgresql.dialect()))
    assert "contracts.active" in query


def test_tenant_with_active_contract_cannot_be_deactivated():
    actor = make_admin(role=Role.SUPER_ADMIN)
    tenant = make_user(role=Role.TENANT)
    session = FakeSession([tenant, 303])
    response = change_status(actor, tenant.id, session)
    assert response.status_code == 409
    assert tenant.is_active is True
    assert session.commits == 0
    assert session.added == []
    assert len(session.statements) == 2
    query = str(session.statements[1].compile(dialect=postgresql.dialect()))
    assert "contracts.active" in query


def test_owner_without_active_relationships_can_be_deactivated_and_reactivated():
    actor = make_admin(role=Role.SUPER_ADMIN)
    owner = make_user()
    session = FakeSession([owner, None, None])
    response = change_status(actor, owner.id, session, active=False)
    assert response.status_code == 200
    assert response.json() == {"id": owner.id, "is_active": False}
    assert owner.is_active is False
    assert session.commits == 1
    assert session.refreshes == 1
    assert len(session.added) == 1
    event = session.added[0]
    assert isinstance(event, AuditEvent)
    assert event.actor_id == actor.id
    assert event.entity_type == "user"
    assert event.entity_id == str(owner.id)
    assert event.action == "user.deactivated"
    assert event.details == {"before": True, "after": False}
    assert session.deletes == []

    reactivation_session = FakeSession([owner])
    response = change_status(actor, owner.id, reactivation_session, active=True)
    assert response.status_code == 200
    assert response.json() == {"id": owner.id, "is_active": True}
    assert owner.is_active is True
    assert reactivation_session.commits == 1
    assert reactivation_session.refreshes == 1
    assert len(reactivation_session.added) == 1
    event = reactivation_session.added[0]
    assert isinstance(event, AuditEvent)
    assert event.action == "user.activated"
    assert event.details == {"before": False, "after": True}
    assert reactivation_session.deletes == []


def test_status_endpoint_locks_target_user_row():
    actor = make_admin(role=Role.SUPER_ADMIN)
    owner = make_user()
    session = FakeSession([owner, None, None])
    response = change_status(actor, owner.id, session, active=False)
    assert response.status_code == 200
    query = str(session.statements[0].compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in query
