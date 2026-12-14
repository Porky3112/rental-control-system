"""Real HTTP, idempotency, role scope, and PostgreSQL coverage for monthly obligations."""

import asyncio
from datetime import date
from decimal import Decimal
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models.entities import AuditEvent, ChargeConcept, Contract, ContractCharge, MonthlyObligation, Property, Role, User


PASSWORD = "Phase2-Obligation-Test-Password-71!"


def _run(coroutine):
    return asyncio.run(coroutine)


async def _seed(prefix):
    async with SessionLocal() as session:
        admin = User(email=f"{prefix}.admin@example.com", full_name="Obligation Admin", password_hash=hash_password(PASSWORD), role=Role.SUPER_ADMIN)
        owner = User(email=f"{prefix}.owner@example.com", full_name="Obligation Owner", password_hash=hash_password(PASSWORD), role=Role.OWNER)
        tenant = User(email=f"{prefix}.tenant@example.com", full_name="Obligation Tenant", password_hash=hash_password(PASSWORD), role=Role.TENANT)
        stranger = User(email=f"{prefix}.stranger@example.com", full_name="Obligation Stranger", password_hash=hash_password(PASSWORD), role=Role.TENANT)
        session.add_all([admin, owner, tenant, stranger])
        await session.flush()
        prop = Property(name=f"{prefix} Home", address="100 Obligation Avenue", owner_id=owner.id)
        concept = ChargeConcept(name=f"{prefix} Parking", description="One time parking charge")
        session.add_all([prop, concept])
        await session.flush()
        contract = Contract(
            property_id=prop.id,
            tenant_id=tenant.id,
            start_date=date(2026, 11, 15),
            end_date=date(2027, 1, 10),
            rent_amount=Decimal("1500000.00"),
            payment_day=5,
            proration_mode="by_days",
        )
        session.add(contract)
        await session.flush()
        session.add_all([
            ContractCharge(contract_id=contract.id, concept_id=concept.id, amount=Decimal("85000.00"), recurring=True, enabled=True),
            ContractCharge(contract_id=contract.id, concept_id=concept.id, amount=Decimal("20000.00"), recurring=False, enabled=True, charge_date=date(2026, 11, 20)),
        ])
        await session.commit()
        return admin.email, owner.email, tenant.email, stranger.email, contract.id


def _login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _stored_obligation(contract_id, year, month):
    async with SessionLocal() as session:
        return await session.scalar(select(MonthlyObligation).where(
            MonthlyObligation.contract_id == contract_id,
            MonthlyObligation.period_year == year,
            MonthlyObligation.period_month == month,
        ))


async def _cleanup(prefix, contract_id):
    async with SessionLocal() as session:
        user_ids = select(User.id).where(User.email.like(f"{prefix}.%"))
        await session.execute(AuditEvent.__table__.delete().where(AuditEvent.actor_id.in_(user_ids)))
        await session.execute(MonthlyObligation.__table__.delete().where(MonthlyObligation.contract_id == contract_id))
        await session.execute(ContractCharge.__table__.delete().where(ContractCharge.contract_id == contract_id))
        await session.execute(Contract.__table__.delete().where(Contract.id == contract_id))
        await session.execute(Property.__table__.delete().where(Property.name.startswith(prefix)))
        await session.execute(ChargeConcept.__table__.delete().where(ChargeConcept.name.startswith(prefix)))
        await session.execute(User.__table__.delete().where(User.email.like(f"{prefix}.%")))
        await session.commit()


def test_monthly_obligations_are_idempotent_prorated_and_scoped_to_related_roles():
    client = TestClient(app)
    prefix = f"phase2-obligations-{uuid4().hex}"
    admin_email, owner_email, tenant_email, stranger_email, contract_id = _run(_seed(prefix))
    admin = _login(client, admin_email)
    owner = _login(client, owner_email)
    tenant = _login(client, tenant_email)
    stranger = _login(client, stranger_email)

    november = {"year": 2026, "month": 11}
    first = client.post("/api/obligations/generate", headers=admin, json=november)
    second = client.post("/api/obligations/generate", headers=admin, json=november)
    assert first.status_code == second.status_code == 200
    assert first.json()["created"] >= 1
    assert second.json()["created"] == 0
    assert client.post("/api/obligations/generate", headers=tenant, json={"year": 2026, "month": 12}).status_code == 403

    december = client.post("/api/obligations/generate", headers=admin, json={"year": 2026, "month": 12})
    assert december.status_code == 200 and december.json()["created"] >= 1
    december_row = _run(_stored_obligation(contract_id, 2026, 12))
    assert december_row.amount == Decimal("1585000.00")
    assert december_row.due_date == date(2026, 12, 5)

    stored = _run(_stored_obligation(contract_id, 2026, 11))
    assert stored is not None
    assert stored.amount == Decimal("865333.33")
    assert stored.due_date == date(2026, 11, 15)
    assert len(stored.details) == 3
    for headers in (admin, owner, tenant):
        rows = client.get("/api/obligations", headers=headers)
        assert rows.status_code == 200
        november_row = next(row for row in rows.json() if row["contract_id"] == contract_id and row["month"] == 11)
        assert november_row["amount"] == "865333.33"
    assert client.get("/api/obligations", headers=stranger).json() == []

    _run(_cleanup(prefix, contract_id))
