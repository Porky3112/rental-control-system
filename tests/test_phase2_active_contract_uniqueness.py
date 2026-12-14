from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import importlib.util
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.models.entities import AuditEvent, Contract, Property, Role, User
from app.routers.admin import create_contract
from app.schemas import ContractCreate


class FakeSession:
    def __init__(self, property_row, tenant, owner, active_contract=None):
        self.property_row = property_row
        self.tenant = tenant
        self.owner = owner
        self.active_contract = active_contract
        self.scalar_calls = []
        self.added = []
        self.committed = False
        self.rolled_back = False
        self.refreshed = None
        self.flush_count = 0

    async def scalar(self, statement):
        self.scalar_calls.append(statement)
        # Match the production query order: locked property, locked tenant,
        # then the active-contract existence check.
        if len(self.scalar_calls) == 1:
            return self.property_row
        if len(self.scalar_calls) == 2:
            return self.tenant
        if len(self.scalar_calls) == 3:
            return self.active_contract
        raise AssertionError("Llamada scalar inesperada")

    async def scalars(self, statement):
        class EmptyRows:
            @staticmethod
            def all():
                return []

        return EmptyRows()

    async def get(self, model, identity):
        assert model is User
        if identity == self.tenant.id:
            return self.tenant
        if identity == self.owner.id:
            return self.owner
        raise AssertionError("Usuario inesperado")

    def add(self, value):
        self.added.append(value)

    async def flush(self):
        self.flush_count += 1
        for item in self.added:
            if isinstance(item, Contract):
                item.id = 901

    async def commit(self):
        self.committed = True

    async def refresh(self, value):
        self.refreshed = value

    async def rollback(self):
        self.rolled_back = True


def payload():
    return ContractCreate(
        property_id=4,
        tenant_id=8,
        start_date=date(2027, 1, 1),
        end_date=date(2027, 12, 31),
        rent_amount=Decimal("1500000.00"),
        payment_day=5,
    )


def actors():
    prop = SimpleNamespace(id=4, owner_id=5, is_active=True, name="Apartamento 401", address="Calle 10 # 20-30")
    tenant = SimpleNamespace(id=8, role=Role.TENANT, is_active=True, full_name="Inquilino Prueba", email="tenant@example.com", phone="3001234567", report_email=None, report_email_verified_at=None)
    owner = SimpleNamespace(id=5, role=Role.OWNER, is_active=True, full_name="Propietario Prueba", email="owner@example.com", phone="3007654321", report_email=None, report_email_verified_at=None)
    actor = SimpleNamespace(id=2)
    return prop, tenant, owner, actor


@pytest.mark.anyio
async def test_contract_creation_locks_property_and_succeeds_with_mandatory_pdf(monkeypatch, tmp_path):
    from app.routers import admin

    prop, tenant, owner, actor = actors()
    db = FakeSession(prop, tenant, owner)
    document = tmp_path / "contract.pdf"
    document.write_bytes(b"%PDF-test")
    monkeypatch.setattr(admin, "generate_contract_document", lambda *args: str(document))

    result = await create_contract(payload(), db, actor)

    assert result == {"id": 901}
    assert db.committed is True
    assert db.rolled_back is False
    assert db.flush_count == 1
    contract = next(item for item in db.added if isinstance(item, Contract))
    assert contract.document_path == str(document)
    assert contract.document_generated_at is not None
    actions = [item.action for item in db.added if isinstance(item, AuditEvent)]
    assert "contract.created" in actions
    assert "contract.document_generated" in actions
    property_lock_sql = str(db.scalar_calls[0].compile(dialect=postgresql.dialect()))
    tenant_lock_sql = str(db.scalar_calls[1].compile(dialect=postgresql.dialect()))
    assert "FOR UPDATE" in property_lock_sql
    assert "FOR UPDATE" in tenant_lock_sql


@pytest.mark.anyio
async def test_contract_creation_rolls_back_if_pdf_generation_fails(monkeypatch):
    from app.routers import admin

    prop, tenant, owner, actor = actors()
    db = FakeSession(prop, tenant, owner)

    def fail_generation(*args):
        raise RuntimeError("PDF generation failed")

    monkeypatch.setattr(admin, "generate_contract_document", fail_generation)
    with pytest.raises(RuntimeError, match="PDF generation failed"):
        await create_contract(payload(), db, actor)

    assert db.rolled_back is True
    assert db.committed is False


@pytest.mark.anyio
async def test_contract_creation_rejects_existing_active_contract_with_conflict(monkeypatch):
    from app.routers import admin

    prop, tenant, owner, actor = actors()
    db = FakeSession(prop, tenant, owner, active_contract=77)

    with pytest.raises(HTTPException) as error:
        await create_contract(payload(), db, actor)

    assert error.value.status_code == 409
    assert "contrato activo" in error.value.detail
    assert db.committed is False
    assert db.flush_count == 0
    assert db.added == []


@pytest.mark.anyio
async def test_contract_creation_rejects_inactive_property_before_checking_tenant():
    prop, tenant, owner, actor = actors()
    prop.is_active = False
    db = FakeSession(prop, tenant, owner)

    with pytest.raises(HTTPException) as error:
        await create_contract(payload(), db, actor)

    assert error.value.status_code == 409
    assert len(db.scalar_calls) == 1
    assert db.added == []


def load_migration():
    migration_path = (
        Path(__file__).resolve().parents[1]
        / "migrations"
        / "versions"
        / "c4a8e5d7f210_one_active_contract_per_property.py"
    )
    spec = importlib.util.spec_from_file_location("patch005_migration", migration_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DuplicateRows:
    def fetchall(self):
        return [SimpleNamespace(property_id=4, active_count=2)]


class FakeBind:
    def execute(self, statement):
        return DuplicateRows()


def test_migration_stops_without_creating_index_when_historical_duplicates_exist(monkeypatch):
    migration = load_migration()
    created = []
    monkeypatch.setattr(migration.op, "get_bind", lambda: FakeBind())
    monkeypatch.setattr(migration.op, "create_index", lambda *args, **kwargs: created.append(args))

    with pytest.raises(RuntimeError, match="duplicados históricos"):
        migration.upgrade()

    assert created == []
