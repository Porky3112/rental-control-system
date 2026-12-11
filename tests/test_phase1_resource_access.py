import pytest
from fastapi import HTTPException
from sqlalchemy.dialects import postgresql

from app.models.entities import Role, User
from app.services.resource_access import property_visibility_statement, contract_visibility_statement


def user(role, user_id=5):
    return User(id=user_id, email=f"{role.value}@example.com", full_name="Test", password_hash="x", role=role)


def sql(statement):
    return str(statement.compile(dialect=postgresql.dialect()))


def test_owner_property_query_is_scoped_to_owner():
    statement = property_visibility_statement(user(Role.OWNER, 5))
    compiled = sql(statement)
    assert "properties.owner_id = %(owner_id_1)s" in compiled
    assert statement._limit_clause.value == 200


def test_admin_property_query_is_global():
    for role in (Role.SUPER_ADMIN, Role.ADMIN):
        assert "WHERE" not in sql(property_visibility_statement(user(role, 1)))


def test_tenant_cannot_list_properties():
    with pytest.raises(HTTPException) as exc:
        property_visibility_statement(user(Role.TENANT, 8))
    assert exc.value.status_code == 403


def test_owner_contract_query_is_scoped_through_property():
    compiled = sql(contract_visibility_statement(user(Role.OWNER, 5)))
    assert "JOIN properties" in compiled
    assert "properties.owner_id = %(owner_id_1)s" in compiled


def test_tenant_contract_query_is_scoped_to_tenant():
    compiled = sql(contract_visibility_statement(user(Role.TENANT, 8)))
    assert "contracts.tenant_id = %(tenant_id_1)s" in compiled


@pytest.mark.parametrize("role", [Role.SUPER_ADMIN, Role.ADMIN])
def test_admin_contract_query_is_global(role):
    assert "JOIN properties" not in sql(contract_visibility_statement(user(role, 1)))


def test_contract_queries_are_limited():
    assert contract_visibility_statement(user(Role.OWNER))._limit_clause.value == 200
