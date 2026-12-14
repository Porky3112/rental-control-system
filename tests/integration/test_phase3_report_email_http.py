"""Authenticated report-email preferences and durable outbox HTTP coverage."""

import asyncio
import re
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models.entities import OutboundEmail, Role, User
from app.services.email_notifications import dispatch_pending_emails


PASSWORD = "Phase3-Report-Email-Test-Password-82!"


def _run(coroutine):
    return asyncio.run(coroutine)


async def _seed(prefix):
    async with SessionLocal() as session:
        admin = User(email=f"{prefix}.admin@example.com", full_name="Email Admin", password_hash=hash_password(PASSWORD), role=Role.ADMIN)
        owner = User(email=f"{prefix}.owner@example.com", full_name="Email Owner", password_hash=hash_password(PASSWORD), role=Role.OWNER)
        tenant = User(email=f"{prefix}.tenant@example.com", full_name="Email Tenant", password_hash=hash_password(PASSWORD), role=Role.TENANT)
        session.add_all([admin, owner, tenant])
        await session.commit()
        return admin.email, owner.email, tenant.email


async def _cleanup(prefix):
    async with SessionLocal() as session:
        await session.execute(delete(OutboundEmail).where(OutboundEmail.recipient.like(f"{prefix}.%")))
        await session.execute(delete(User).where(User.email.like(f"{prefix}.%@example.com")))
        await session.commit()


def _login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_user_verifies_report_email_and_outbox_dispatch_is_durable(monkeypatch):
    prefix = f"phase3-mail-{uuid4().hex}"
    admin_email, owner_email, tenant_email = _run(_seed(prefix))
    client = TestClient(app)
    old_recipient = f"{prefix}.old@gmail.com"
    recipient = f"{prefix}.reports@gmail.com"
    deliveries = []
    try:
        tenant_headers = _login(client, tenant_email)
        owner_headers = _login(client, owner_email)
        replaced = client.put(
            "/api/auth/me/report-email",
            headers=tenant_headers,
            json={"email": old_recipient},
        )
        assert replaced.status_code == 200, replaced.text
        response = client.put(
            "/api/auth/me/report-email",
            headers=tenant_headers,
            json={"email": recipient.upper()},
        )
        assert response.status_code == 200, response.text
        assert response.json()["report_email"] == recipient
        assert response.json()["verified"] is False

        async def pending_verification():
            async with SessionLocal() as session:
                return await session.scalar(
                    select(OutboundEmail).where(
                        OutboundEmail.recipient == recipient,
                        OutboundEmail.subject == "Confirma el correo para recibir reportes",
                    )
                )

        queued = _run(pending_verification())
        assert queued is not None and queued.status == "pending"

        async def replaced_verification_state():
            async with SessionLocal() as session:
                return await session.scalar(
                    select(OutboundEmail).where(OutboundEmail.recipient == old_recipient)
                )

        assert _run(replaced_verification_state()).status == "cancelled"
        token_match = re.search(r"#verify_report_email=([A-Za-z0-9_-]+)", queued.body)
        assert token_match
        token = token_match.group(1)

        verified = client.post("/api/auth/verify-report-email", json={"token": token})
        assert verified.status_code == 200
        assert verified.json() == {"verified": True}
        profile = client.get("/api/auth/me", headers=tenant_headers)
        assert profile.json()["report_email"] == recipient
        assert profile.json()["report_email_verified"] is True
        assert client.get("/api/auth/me", headers=owner_headers).json()["report_email"] is None
        assert client.post("/api/auth/verify-report-email", json={"token": token}).status_code == 400

        monkeypatch.setattr(settings, "email_smtp_host", "smtp.test.invalid")
        monkeypatch.setattr(settings, "email_smtp_username", "mailer@test.invalid")
        monkeypatch.setattr(settings, "email_smtp_password", type(settings.email_smtp_password)("test-only-password"))
        monkeypatch.setattr(settings, "email_from_address", "reports@test.invalid")
        monkeypatch.setattr(
            "app.services.email_notifications._deliver",
            lambda row: deliveries.append((row.recipient, row.subject)),
        )
        assert _run(dispatch_pending_emails(SessionLocal)) == 1
        assert deliveries == [(recipient, "Confirma el correo para recibir reportes")]

        async def delivered_state():
            async with SessionLocal() as session:
                return await session.scalar(select(OutboundEmail).where(OutboundEmail.recipient == recipient))

        sent = _run(delivered_state())
        assert sent.status == "sent"
        assert sent.sent_at is not None
        assert sent.body == ""
        assert sent.attachment_path is None
    finally:
        _run(_cleanup(prefix))
