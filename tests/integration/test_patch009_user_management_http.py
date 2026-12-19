"""Real HTTP and PostgreSQL persistence coverage for PATCH 009 user management."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.main import app
from app.models.entities import AuditEvent, Contract, Property, Role, User


PASSWORD = "Patch009-Test-Password-71!"


def _run(coroutine):
    return asyncio.run(coroutine)


async def _seed_admins(prefix: str):
    async with SessionLocal() as session:
        super_admin = User(
            email=f"{prefix}.super@example.com",
            full_name="PATCH009 Super Admin",
            password_hash=hash_password(PASSWORD),
            role=Role.SUPER_ADMIN,
        )
        admin = User(
            email=f"{prefix}.admin@example.com",
            full_name="PATCH009 Admin",
            password_hash=hash_password(PASSWORD),
            role=Role.ADMIN,
        )
        session.add_all([super_admin, admin])
        await session.commit()
        await session.refresh(super_admin)
        await session.refresh(admin)
        return super_admin.id, super_admin.email, admin.id, admin.email


async def _find_user(email: str):
    async with SessionLocal() as session:
        return await session.scalar(select(User).where(User.email == email))


async def _find_audits(entity_id: int):
    async with SessionLocal() as session:
        return list(
            (
                await session.scalars(
                    select(AuditEvent)
                    .where(AuditEvent.entity_type == "user", AuditEvent.entity_id == str(entity_id))
                    .order_by(AuditEvent.id)
                )
            ).all()
        )


async def _seed_relationships(owner_id: int, tenant_id: int, prefix: str):
    async with SessionLocal() as session:
        blocked_property = Property(
            name=f"{prefix} active property",
            address="100 Integration Test Avenue",
            owner_id=owner_id,
            is_active=True,
        )
        history_property = Property(
            name=f"{prefix} historical property",
            address="200 Integration Test Avenue",
            owner_id=owner_id,
            is_active=False,
        )
        active_contract_property = Property(
            name=f"{prefix} contract property",
            address="300 Integration Test Avenue",
            owner_id=owner_id,
            is_active=False,
        )
        tenant_contract_property = Property(
            name=f"{prefix} tenant property",
            address="400 Integration Test Avenue",
            owner_id=owner_id,
            is_active=False,
        )
        session.add_all(
            [blocked_property, history_property, active_contract_property, tenant_contract_property]
        )
        await session.flush()
        historical_contract = Contract(
            property_id=history_property.id,
            tenant_id=tenant_id,
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
            rent_amount=Decimal("1000.00"),
            active=False,
        )
        owner_active_contract = Contract(
            property_id=active_contract_property.id,
            tenant_id=tenant_id,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("1100.00"),
            active=True,
        )
        tenant_active_contract = Contract(
            property_id=tenant_contract_property.id,
            tenant_id=tenant_id,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            rent_amount=Decimal("1200.00"),
            active=True,
        )
        session.add_all([historical_contract, owner_active_contract, tenant_active_contract])
        await session.commit()
        return {
            "active_property_id": blocked_property.id,
            "history_property_id": history_property.id,
            "history_contract_id": historical_contract.id,
            "owner_active_contract_id": owner_active_contract.id,
            "tenant_active_contract_id": tenant_active_contract.id,
        }


async def _verify_history(property_id: int, contract_id: int):
    async with SessionLocal() as session:
        return await session.get(Property, property_id), await session.get(Contract, contract_id)


@pytest.fixture
def client():
    # Do not enter the TestClient context: app startup seeds a bootstrap account
    # and starts the scheduler. HTTP requests still exercise the real ASGI app.
    return TestClient(app)


@pytest.fixture
def identities(client):
    prefix = f"patch009-{uuid4().hex}"
    super_id, super_email, admin_id, admin_email = _run(_seed_admins(prefix))
    super_login = client.post(
        "/api/auth/login", json={"email": super_email, "password": PASSWORD}
    )
    admin_login = client.post(
        "/api/auth/login", json={"email": admin_email, "password": PASSWORD}
    )
    assert super_login.status_code == admin_login.status_code == 200
    return {
        "prefix": prefix,
        "super_id": super_id,
        "admin_id": admin_id,
        "super": {"Authorization": f"Bearer {super_login.json()['access_token']}"},
        "admin": {"Authorization": f"Bearer {admin_login.json()['access_token']}"},
    }


def _create(client, headers, prefix, role, **extra):
    response = client.post(
        "/api/users",
        headers=headers,
        json={
            "email": f"{prefix}.{role}.example@example.com",
            "full_name": f"PATCH009 {role.title()}",
            "password": PASSWORD, "whatsapp": "+573000000001",
            "role": role,
            **extra,
        },
    )
    return response


def test_authenticated_creation_permissions_filters_and_listing(client, identities, monkeypatch, tmp_path):
    from app.core.config import settings
    monkeypatch.setattr(settings, "contract_dir", str(tmp_path))
    prefix = identities["prefix"]
    super_headers = identities["super"]
    admin_headers = identities["admin"]

    config = client.get("/api/installation", headers=admin_headers).json()
    assert client.put("/api/installation", headers=admin_headers, data={
        "name": config["name"], "sender": "sender@example.com", "inbox": "bank@example.com"
    }).status_code == 200
    assert client.get("/api/installation", headers=super_headers).json()["sender"] == "sender@example.com"
    assert client.put("/api/installation", headers=admin_headers, data={"name": "Other"}).status_code == 403
    assert client.post("/api/installation/whatsapp/pair", headers=admin_headers).status_code == 403
    created_by_super = {}
    assert _create(client, super_headers, prefix, "tenant", whatsapp=None).status_code == 422
    for role in ("owner", "tenant", "admin", "super_admin"):
        response = _create(client, super_headers, f"{prefix}.{role}", role)
        assert response.status_code == 200, response.text
        created_by_super[role] = response.json()

    for role in ("owner", "tenant"):
        response = _create(client, admin_headers, f"{prefix}.admin.{role}", role)
        assert response.status_code == 200, response.text
        created_by_super[f"admin_{role}"] = response.json()
    assert _create(client, admin_headers, prefix, "admin").status_code == 403
    assert _create(client, admin_headers, prefix, "super_admin").status_code == 403

    # ADMIN can update managed users but cannot edit administrative accounts.
    admin_edit = client.put(
        f"/api/users/{created_by_super['admin_owner']['id']}",
        headers=admin_headers,
        json={
            "full_name": "PATCH009 Admin Edited Owner",
            "email": created_by_super["admin_owner"]["email"],
            "phone": "+57 300 222 3344",
        },
    )
    assert admin_edit.status_code == 200, admin_edit.text
    for protected_id in (identities["admin_id"], identities["super_id"]):
        response = client.put(
            f"/api/users/{protected_id}",
            headers=admin_headers,
            json={"full_name": "Blocked Edit", "email": f"blocked-{protected_id}@example.com", "phone": None},
        )
        assert response.status_code == 403

    visible_to_admin = client.get("/api/users", headers=admin_headers)
    assert visible_to_admin.status_code == 200
    assert all(row["role"] in {"owner", "tenant"} for row in visible_to_admin.json())
    assert client.get("/api/users?role=admin", headers=admin_headers).status_code == 403
    assert client.get("/api/users?role=super_admin", headers=admin_headers).status_code == 403
    assert client.get("/api/users?status=invalid", headers=super_headers).status_code == 422

    visible_to_super = client.get("/api/users?status=active", headers=super_headers)
    assert visible_to_super.status_code == 200
    assert {"admin", "super_admin", "owner", "tenant"}.issubset(
        {row["role"] for row in visible_to_super.json()}
    )
    assert client.get("/api/users").status_code == 401

    owner_login = client.post(
        "/api/auth/login",
        json={"email": created_by_super["owner"]["email"], "password": PASSWORD},
    )
    tenant_login = client.post(
        "/api/auth/login",
        json={"email": created_by_super["tenant"]["email"], "password": PASSWORD},
    )
    assert owner_login.status_code == tenant_login.status_code == 200
    for login in (owner_login, tenant_login):
        response = client.get(
            "/api/users",
            headers={"Authorization": f"Bearer {login.json()['access_token']}"},
        )
        assert response.status_code == 403


def test_contact_identity_duplicates_masking_and_audit_persist(client, identities):
    prefix = identities["prefix"]
    headers = identities["super"]
    first_identity_number = f"{uuid4().int % 10**12:012d}"
    second_identity_number = f"{uuid4().int % 10**12:012d}"
    first = _create(
        client,
        headers,
        f"{prefix}.first",
        "owner",
        identity_type="CC",
        identity_number=first_identity_number,
    )
    second = _create(client, headers, f"{prefix}.second", "tenant")
    assert first.status_code == second.status_code == 200
    first_id = first.json()["id"]
    second_id = second.json()["id"]

    duplicate_email_create = client.post(
        "/api/users",
        headers=headers,
        json={
            "email": first.json()["email"],
            "full_name": "Duplicate Email Owner",
            "password": PASSWORD, "whatsapp": "+573000000001",
            "role": "owner",
        },
    )
    assert duplicate_email_create.status_code == 409
    duplicate_identity_create = _create(
        client,
        headers,
        f"{prefix}.duplicate.identity",
        "tenant",
        identity_type="CC",
        identity_number=first_identity_number,
    )
    assert duplicate_identity_create.status_code == 409
    assert _run(_find_user(f"{prefix}.duplicate.identity.tenant.example@example.com")) is None

    duplicate_email = client.put(
        f"/api/users/{second_id}",
        headers=headers,
        json={"full_name": "Duplicate", "email": first.json()["email"], "phone": None},
    )
    assert duplicate_email.status_code == 409
    second_after_email_conflict = _run(_find_user(second.json()["email"]))
    assert second_after_email_conflict.full_name == "PATCH009 Tenant"
    assert second_after_email_conflict.email == second.json()["email"]

    updated = client.put(
        f"/api/users/{first_id}",
        headers=headers,
        json={"full_name": "PATCH009 Updated Owner", "email": first.json()["email"], "phone": "+57 300 000 0000"},
    )
    assert updated.status_code == 200
    assert updated.json()["full_name"] == "PATCH009 Updated Owner"

    identity = client.patch(
        f"/api/users/{second_id}/identity",
        headers=headers,
        json={"identity_type": "cc", "identity_number": f" {second_identity_number} "},
    )
    assert identity.status_code == 200
    assert identity.json()["identity_number_masked"] == f"***{second_identity_number[-4:]}"
    assert second_identity_number not in identity.text
    duplicate_identity = client.patch(
        f"/api/users/{second_id}/identity",
        headers=headers,
        json={"identity_type": "CC", "identity_number": first_identity_number},
    )
    assert duplicate_identity.status_code == 409
    assert _run(_find_user(second.json()["email"])).identity_number == second_identity_number
    assert client.patch(
        f"/api/users/{second_id}/identity",
        headers=headers,
        json={"identity_type": "DNI_INVALID", "identity_number": "123456"},
    ).status_code == 422

    listed = client.get(f"/api/users?role=tenant", headers=headers)
    row = next(item for item in listed.json() if item["id"] == second_id)
    assert row["identity_number_masked"] == f"***{second_identity_number[-4:]}"
    assert "identity_number" not in row

    persisted = _run(_find_user(first.json()["email"]))
    assert persisted.full_name == "PATCH009 Updated Owner"
    assert persisted.phone == "+57 300 000 0000"
    assert _run(_find_user(second.json()["email"])).identity_number == second_identity_number
    actions = [event.action for event in _run(_find_audits(first_id))]
    assert actions == ["user.created", "user.updated"]
    first_audit = _run(_find_audits(first_id))
    assert first_audit[0].details["identity_number_masked"] == f"***{first_identity_number[-4:]}"
    assert first_identity_number not in repr(first_audit[0].details)
    second_audit = _run(_find_audits(second_id))
    assert [event.action for event in second_audit] == ["user.created", "user.identity_updated"]
    assert second_identity_number not in repr(second_audit[-1].details)


def test_status_self_protection_role_scope_and_persistence(client, identities):
    headers = identities["super"]
    admin_headers = identities["admin"]
    target = _create(client, headers, f"{identities['prefix']}.status", "tenant")
    assert target.status_code == 200
    user_id = target.json()["id"]

    assert client.patch(
        f"/api/users/{identities['super_id']}/status",
        headers=headers,
        json={"is_active": False},
    ).status_code == 409
    admin_target = _create(client, headers, f"{identities['prefix']}.staff", "admin")
    assert admin_target.status_code == 200
    assert client.patch(
        f"/api/users/{admin_target.json()['id']}/status",
        headers=admin_headers,
        json={"is_active": False},
    ).status_code == 403

    deactivated = client.patch(
        f"/api/users/{user_id}/status", headers=headers, json={"is_active": False}
    )
    assert deactivated.status_code == 200
    assert _run(_find_user(target.json()["email"])).is_active is False
    inactive_rows = client.get("/api/users?status=inactive", headers=headers)
    assert inactive_rows.status_code == 200
    assert any(row["id"] == user_id for row in inactive_rows.json())
    active_rows = client.get("/api/users?role=tenant&status=active", headers=headers)
    assert active_rows.status_code == 200
    assert all(row["is_active"] for row in active_rows.json())
    rejected_login = client.post(
        "/api/auth/login",
        json={"email": target.json()["email"], "password": PASSWORD},
    )
    assert rejected_login.status_code == 401

    reactivated = client.patch(
        f"/api/users/{user_id}/status", headers=headers, json={"is_active": True}
    )
    assert reactivated.status_code == 200
    assert _run(_find_user(target.json()["email"])).is_active is True
    assert [event.action for event in _run(_find_audits(user_id))] == [
        "user.created",
        "user.deactivated",
        "user.activated",
    ]


def test_active_relationship_blocks_and_inactive_history_is_retained(client, identities):
    prefix = identities["prefix"]
    headers = identities["super"]
    owner_response = _create(client, headers, f"{prefix}.rel.owner", "owner")
    tenant_response = _create(client, headers, f"{prefix}.rel.tenant", "tenant")
    owner_id, tenant_id = owner_response.json()["id"], tenant_response.json()["id"]
    rows = _run(_seed_relationships(owner_id, tenant_id, prefix))

    assert client.patch(
        f"/api/users/{owner_id}/status", headers=headers, json={"is_active": False}
    ).status_code == 409  # active property
    # Deactivate that property in the isolated integration database to reach
    # the separate active-contract guard while preserving its historical row.
    async def deactivate_test_property():
        async with SessionLocal() as session:
            prop = await session.get(Property, rows["active_property_id"])
            prop.is_active = False
            await session.commit()

    _run(deactivate_test_property())
    assert client.patch(
        f"/api/users/{owner_id}/status", headers=headers, json={"is_active": False}
    ).status_code == 409  # active contract belonging to owner
    assert client.patch(
        f"/api/users/{tenant_id}/status", headers=headers, json={"is_active": False}
    ).status_code == 409  # active contract belonging to tenant

    async def deactivate_test_contracts():
        async with SessionLocal() as session:
            for contract_id in (rows["owner_active_contract_id"], rows["tenant_active_contract_id"]):
                contract = await session.get(Contract, contract_id)
                contract.active = False
            await session.commit()

    _run(deactivate_test_contracts())
    assert client.patch(
        f"/api/users/{owner_id}/status", headers=headers, json={"is_active": False}
    ).status_code == 200
    assert client.patch(
        f"/api/users/{tenant_id}/status", headers=headers, json={"is_active": False}
    ).status_code == 200
    history_property, history_contract = _run(
        _verify_history(rows["history_property_id"], rows["history_contract_id"])
    )
    assert history_property is not None and history_contract is not None
    assert history_property.owner_id == owner_id
    assert history_contract.tenant_id == tenant_id


def test_concurrent_duplicate_email_is_rejected_and_rolled_back(client, identities):
    email = f"{identities['prefix']}.concurrent@example.com"
    headers = identities["super"]
    select_barrier = Barrier(2)

    def is_duplicate_email_select(statement, parameters):
        return (
            statement.lstrip().upper().startswith("SELECT")
            and "FROM USERS" in statement.upper()
            and email in repr(parameters)
        )

    def before_duplicate_lookup(connection, cursor, statement, parameters, context, executemany):
        if is_duplicate_email_select(statement, parameters):
            select_barrier.wait(timeout=10)

    def after_duplicate_lookup(connection, cursor, statement, parameters, context, executemany):
        if is_duplicate_email_select(statement, parameters):
            # Both preflight lookups must finish before either request can insert.
            select_barrier.wait(timeout=10)

    sync_engine = engine.sync_engine
    event.listen(sync_engine, "before_cursor_execute", before_duplicate_lookup)
    event.listen(sync_engine, "after_cursor_execute", after_duplicate_lookup)
    payload = {
        "email": email,
        "full_name": "PATCH009 Concurrent Owner",
        "password": PASSWORD, "whatsapp": "+573000000001",
        "role": "owner",
    }

    def create_user():
        # Separate clients avoid sharing TestClient transport state across threads.
        return TestClient(app).post("/api/users", headers=headers, json=payload)

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(executor.map(lambda _: create_user(), range(2)))
    finally:
        event.remove(sync_engine, "before_cursor_execute", before_duplicate_lookup)
        event.remove(sync_engine, "after_cursor_execute", after_duplicate_lookup)

    assert sorted(response.status_code for response in responses) == [200, 409]
    persisted = _run(_find_user(email))
    assert persisted is not None
    events = _run(_find_audits(persisted.id))
    assert [item.action for item in events] == ["user.created"]
