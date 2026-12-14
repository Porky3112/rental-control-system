"""HTTP and PostgreSQL coverage for Phase 2 charge concepts and contract charges."""

import asyncio
from datetime import date
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models.entities import AuditEvent, ChargeConcept, Contract, ContractCharge, Property, Role, User


PASSWORD = "Phase2-Integration-Test-Password-71!"


def _run(coroutine):
    return asyncio.run(coroutine)


async def _seed(prefix):
    async with SessionLocal() as session:
        admin = User(email=f"{prefix}.admin@example.com", full_name="Phase 2 Admin", password_hash=hash_password(PASSWORD), role=Role.SUPER_ADMIN)
        owner = User(email=f"{prefix}.owner@example.com", full_name="Phase 2 Owner", password_hash=hash_password(PASSWORD), role=Role.OWNER)
        tenant = User(email=f"{prefix}.tenant@example.com", full_name="Phase 2 Tenant", password_hash=hash_password(PASSWORD), role=Role.TENANT)
        stranger = User(email=f"{prefix}.stranger@example.com", full_name="Phase 2 Stranger", password_hash=hash_password(PASSWORD), role=Role.TENANT)
        session.add_all([admin, owner, tenant, stranger])
        await session.flush()
        prop = Property(name=f"{prefix} Home", address="100 Integration Avenue", owner_id=owner.id)
        session.add(prop)
        await session.flush()
        contract = Contract(property_id=prop.id, tenant_id=tenant.id, start_date=date(2026, 1, 1), end_date=date(2027, 1, 1), rent_amount=Decimal("1500000.00"), payment_day=5)
        session.add(contract)
        await session.commit()
        return admin.email, owner.email, tenant.email, stranger.email, contract.id


async def _stored_charge(contract_id):
    async with SessionLocal() as session:
        return await session.scalar(select(ContractCharge).where(ContractCharge.contract_id == contract_id))


def _login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_charge_concepts_and_contract_charges_have_http_persistence_and_role_scoping():
    client = TestClient(app)
    prefix = f"phase2-charges-{uuid4().hex}"
    admin_email, owner_email, tenant_email, stranger_email, contract_id = _run(_seed(prefix))
    admin = _login(client, admin_email)
    owner = _login(client, owner_email)
    tenant = _login(client, tenant_email)
    stranger = _login(client, stranger_email)

    created = client.post("/api/charge-concepts", headers=admin, json={"name": f"{prefix} Administración", "description": "Cargo mensual del edificio"})
    assert created.status_code == 200
    concept = created.json()
    assert concept["active"] is True
    assert client.get("/api/charge-concepts", headers=admin).status_code == 200
    assert client.get("/api/charge-concepts", headers=tenant).status_code == 403

    assigned = client.post(f"/api/contracts/{contract_id}/charges", headers=admin, json={"concept_id": concept["id"], "amount": "85000.00", "recurring": True, "enabled": True})
    assert assigned.status_code == 200
    assert assigned.json()["amount"] == "85000.00"
    for headers in (admin, owner, tenant):
        listed = client.get(f"/api/contracts/{contract_id}/charges", headers=headers)
        assert listed.status_code == 200
        assert listed.json()[0]["concept_name"] == concept["name"]
    assert client.get(f"/api/contracts/{contract_id}/charges", headers=stranger).status_code == 404

    disabled = client.patch(f"/api/contracts/{contract_id}/charges/{assigned.json()['id']}", headers=admin, json={"concept_id": concept["id"], "amount": "85000.00", "recurring": True, "enabled": False})
    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False
    stored = _run(_stored_charge(contract_id))
    assert stored is not None and stored.enabled is False
    assert client.patch(f"/api/contracts/{contract_id}/charges/{stored.id}", headers=tenant, json={"concept_id": concept["id"], "amount": "1.00", "recurring": True, "enabled": True}).status_code == 403

    _run(_delete_records(prefix, concept["id"], contract_id))


async def _delete_records(prefix, concept_id, contract_id):
    async with SessionLocal() as session:
        user_ids = select(User.id).where(User.email.like(f"{prefix}.%"))
        await session.execute(AuditEvent.__table__.delete().where(AuditEvent.actor_id.in_(user_ids)))
        await session.execute(ContractCharge.__table__.delete().where(ContractCharge.contract_id == contract_id))
        await session.execute(Contract.__table__.delete().where(Contract.id == contract_id))
        await session.execute(Property.__table__.delete().where(Property.name.startswith(prefix)))
        await session.execute(ChargeConcept.__table__.delete().where(ChargeConcept.id == concept_id))
        await session.execute(User.__table__.delete().where(User.email.like(f"{prefix}.%")))
        await session.commit()
