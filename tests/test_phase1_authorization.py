import pytest
from sqlalchemy.dialects import postgresql

from app.models.entities import Role, User
from app.services.payment_access import payment_visibility_statement


def test_owner_payment_query_is_scoped_to_owned_properties():
    owner = User(id=42, email="owner@example.com", full_name="Owner", password_hash="x", role=Role.OWNER)
    statement = payment_visibility_statement(owner)
    compiled = str(statement.compile(dialect=postgresql.dialect()))

    assert "JOIN contracts" in compiled
    assert "JOIN properties" in compiled
    assert "properties.owner_id = %(owner_id_1)s" in compiled
    assert statement._limit_clause.value == 200


@pytest.mark.parametrize("role", [Role.SUPER_ADMIN, Role.ADMIN])
def test_admin_payment_query_remains_global(role):
    admin = User(id=1, email="admin@example.com", full_name="Admin", password_hash="x", role=role)
    statement = payment_visibility_statement(admin)
    compiled = str(statement.compile(dialect=postgresql.dialect()))

    assert "JOIN contracts" not in compiled
    assert "JOIN properties" not in compiled
    assert "ORDER BY payments.paid_at DESC" in compiled


def test_tenant_payment_query_is_scoped_to_own_contracts():
    tenant = User(id=7, email="tenant@example.com", full_name="Tenant", password_hash="x", role=Role.TENANT)
    statement = payment_visibility_statement(tenant)
    compiled = str(statement.compile(dialect=postgresql.dialect()))

    assert "JOIN contracts" in compiled
    assert "contracts.tenant_id = %(tenant_id_1)s" in compiled
    assert statement._limit_clause.value == 200
