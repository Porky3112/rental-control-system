"""Real HTTP/PostgreSQL coverage for declared payments and allocation."""

import asyncio
from datetime import datetime, timedelta, time, timezone
from decimal import Decimal
from email.message import EmailMessage
from hashlib import sha256
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import String, cast, delete, select

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models.entities import (
    AuditEvent, BankPaymentNotice, Contract, MonthlyObligation, OutboundEmail, Payment,
    PaymentAllocation, PaymentIntent, PaymentIntentAllocation, Property, Role, User,
)
from app.services.finance import process_bank_payment_notice, today_in_bogota
from app.services.imap_worker import parse_notification, sender_has_trusted_dmarc_pass


PASSWORD = "Phase3-Finance-Test-Password-71!"


def _run(coroutine):
    return asyncio.run(coroutine)


async def _seed(prefix):
    async with SessionLocal() as session:
        verified_at = datetime.now(timezone.utc)
        admin = User(email=f"{prefix}.admin@example.com", full_name="Finance Admin", password_hash=hash_password(PASSWORD), role=Role.SUPER_ADMIN, report_email=f"{prefix}.admin-reports@example.com", report_email_verified_at=verified_at)
        owner = User(email=f"{prefix}.owner@example.com", full_name="Finance Owner", password_hash=hash_password(PASSWORD), role=Role.OWNER, report_email=f"{prefix}.owner-reports@example.com", report_email_verified_at=verified_at)
        tenant = User(email=f"{prefix}.tenant@example.com", full_name="Finance Tenant", password_hash=hash_password(PASSWORD), role=Role.TENANT, report_email=f"{prefix}.tenant-reports@example.com", report_email_verified_at=verified_at)
        other = User(email=f"{prefix}.other@example.com", full_name="Other Tenant", password_hash=hash_password(PASSWORD), role=Role.TENANT)
        session.add_all([admin, owner, tenant, other])
        await session.flush()
        prop = Property(name=f"{prefix} Property", address="101 Finance Avenue", owner_id=owner.id)
        session.add(prop)
        await session.flush()
        today = today_in_bogota()
        contract = Contract(
            property_id=prop.id, tenant_id=tenant.id,
            start_date=today - timedelta(days=30), end_date=today + timedelta(days=180),
            rent_amount=Decimal("1000.00"), payment_day=max(1, today.day), active=True,
            grace_days=90,
            late_fee_enabled=True, late_fee_daily_rate=Decimal("0.10000"),
            payment_allocation_order="principal_first",
        )
        session.add(contract)
        await session.flush()
        obligation = MonthlyObligation(
            contract_id=contract.id, period_year=today.year, period_month=today.month,
            due_date=today - timedelta(days=1), amount=Decimal("1000.00"),
            details=[{"description": "Canon", "amount": "1000.00"}],
        )
        session.add(obligation)
        second_obligation = MonthlyObligation(
            contract_id=contract.id,
            period_year=today.year + (today.month == 12),
            period_month=(today.month % 12) + 1,
            due_date=today,
            amount=Decimal("500.00"),
            details=[{"description": "Abono complementario", "amount": "500.00"}],
        )
        session.add(second_obligation)
        await session.commit()
        return admin.email, owner.email, tenant.email, other.email, contract.id, [obligation.id, second_obligation.id], [admin.id, owner.id, tenant.id, other.id], prop.id


def _login(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_canonical_bank_notice_parser_extracts_only_reconciliation_fields():
    message = EmailMessage()
    message["From"] = "Verified Bank <verified-bank@example.com>"
    message.set_content("CONTRATO:77 IMPORTE:1234.56 REF:CA-UNIQUE-77 FECHA:2026-12-14T10:00:00-05:00")
    sender, parsed, error = parse_notification(message)
    assert sender == "verified-bank@example.com"
    assert parsed["contract_id"] == 77
    assert parsed["amount"] == Decimal("1234.56")
    assert parsed["reference"] == "CA-UNIQUE-77"
    assert parsed["paid_at"].utcoffset() is not None
    assert "body" not in parsed
    assert error == ""


def test_trusted_dmarc_result_requires_trusted_ingress_and_aligned_domain():
    message = EmailMessage()
    message["Authentication-Results"] = (
        "mx.bank.example; dkim=pass header.d=bank.example; "
        "dmarc=pass header.from=bank.example"
    )
    assert sender_has_trusted_dmarc_pass(
        message, "payments@bank.example", "mx.bank.example"
    )
    assert not sender_has_trusted_dmarc_pass(
        message, "payments@bank.example", "untrusted.example"
    )
    assert not sender_has_trusted_dmarc_pass(
        message, "payments@attacker.example", "mx.bank.example"
    )
    failed = EmailMessage()
    failed["Authentication-Results"] = (
        "mx.bank.example; dmarc=fail header.from=bank.example"
    )
    assert not sender_has_trusted_dmarc_pass(
        failed, "payments@bank.example", "mx.bank.example"
    )
    duplicate = EmailMessage()
    duplicate["Authentication-Results"] = (
        "mx.bank.example; dmarc=fail header.from=bank.example"
    )
    duplicate["Authentication-Results"] = (
        "mx.bank.example; dmarc=pass header.from=bank.example"
    )
    assert not sender_has_trusted_dmarc_pass(
        duplicate, "payments@bank.example", "mx.bank.example"
    )


async def _cleanup(contract_id, obligation_ids, user_ids, property_id, fingerprints, prefix):
    async with SessionLocal() as session:
        notices = select(cast(BankPaymentNotice.id, String)).where(BankPaymentNotice.fingerprint.in_(fingerprints))
        payments = select(cast(Payment.id, String)).where(Payment.contract_id == contract_id)
        audit_filter = AuditEvent.actor_id.in_(user_ids) | ((AuditEvent.entity_type == "bank_payment_notice") & AuditEvent.entity_id.in_(notices)) | ((AuditEvent.entity_type == "payment") & AuditEvent.entity_id.in_(payments))
        await session.execute(delete(AuditEvent).where(audit_filter))
        await session.execute(delete(OutboundEmail).where(OutboundEmail.recipient.like(f"{prefix}.%")))
        await session.execute(delete(BankPaymentNotice).where(BankPaymentNotice.fingerprint.in_(fingerprints)))
        await session.execute(delete(PaymentAllocation).where(PaymentAllocation.obligation_id.in_(obligation_ids)))
        intent_ids = select(PaymentIntent.id).where(PaymentIntent.contract_id == contract_id)
        await session.execute(delete(PaymentIntentAllocation).where(PaymentIntentAllocation.intent_id.in_(intent_ids)))
        await session.execute(delete(PaymentIntent).where(PaymentIntent.contract_id == contract_id))
        await session.execute(delete(Payment).where(Payment.contract_id == contract_id))
        await session.execute(delete(MonthlyObligation).where(MonthlyObligation.id.in_(obligation_ids)))
        await session.execute(delete(Contract).where(Contract.id == contract_id))
        await session.execute(delete(Property).where(Property.id == property_id))
        await session.execute(delete(User).where(User.email.like(f"{prefix}.%")))
        await session.commit()


def test_payment_declaration_exact_confirmation_and_pending_bank_notice(monkeypatch):
    monkeypatch.setattr(settings, "imap_allowed_senders", "verified-bank@example.com")
    monkeypatch.setattr(settings, "imap_trusted_authserv_id", "mx.google.com")
    client = TestClient(app)
    prefix = f"phase3-finance-{uuid4().hex}"
    admin_email, owner_email, tenant_email, other_email, contract_id, obligation_ids, user_ids, property_id = _run(_seed(prefix))
    obligation_id, second_obligation_id = obligation_ids
    monkeypatch.setattr("app.services.finance.generate_receipt", lambda *args, **kwargs: "isolated-test-receipt.pdf")
    fingerprint = sha256(f"{prefix}-untrusted".encode()).hexdigest()
    matched_fingerprint = sha256(f"{prefix}-matched".encode()).hexdigest()
    missing_reference_fingerprint = sha256(f"{prefix}-missing-reference".encode()).hexdigest()
    unauthenticated_fingerprint = sha256(f"{prefix}-unauthenticated".encode()).hexdigest()
    try:
        admin = _login(client, admin_email)
        tenant = _login(client, tenant_email)
        other = _login(client, other_email)
        obligations = client.get("/api/finance/obligations", headers=tenant)
        assert obligations.status_code == 200
        item = next(row for row in obligations.json() if row["id"] == obligation_id)
        assert Decimal(item["late_fee_accrued"]) == Decimal("1.00")
        assert Decimal(item["total_outstanding"]) == Decimal("1001.00")
        assert client.get("/api/finance/obligations", headers=other).json() == []

        payload = {"contract_id": contract_id, "allocations": [
            {"obligation_id": obligation_id, "amount": "1001.00"},
            {"obligation_id": second_obligation_id, "amount": "250.00"},
        ]}
        created = client.post("/api/finance/payment-intents", headers=tenant, json=payload)
        assert created.status_code == 200, created.text
        intent = created.json()
        assert intent["reference"].startswith("CA-")
        assert client.post("/api/finance/payment-intents", headers=other, json=payload).status_code == 404

        async def declaration_email():
            async with SessionLocal() as session:
                return await session.scalar(select(OutboundEmail).where(OutboundEmail.dedupe_key.like(f"payment-intent:{intent['id']}:%")))
        assert _run(declaration_email()).recipient == f"{prefix}.tenant-reports@example.com"

        paid_at = datetime.combine(today_in_bogota(), time(12), tzinfo=ZoneInfo("America/Bogota")).isoformat()
        _run(_record_missing_reference(missing_reference_fingerprint, contract_id, Decimal("1251.00"), paid_at))
        rejected_missing_reference = client.post(
            f"/api/finance/bank-notices/{_run(_notice_id(missing_reference_fingerprint))}/match",
            headers=admin,
            json={"intent_id": intent["id"]},
        )
        assert rejected_missing_reference.status_code == 409

        _run(_record_allowed(
            unauthenticated_fingerprint, contract_id, Decimal("1251.00"),
            intent["reference"], paid_at, sender_is_authenticated=False,
        ))
        async def stored_unauthenticated_notice():
            async with SessionLocal() as session:
                return await session.scalar(select(BankPaymentNotice).where(BankPaymentNotice.fingerprint == unauthenticated_fingerprint))
        unauthenticated_notice = _run(stored_unauthenticated_notice())
        assert unauthenticated_notice.status == "pending"
        assert "DMARC" in unauthenticated_notice.review_reason

        _run(_record_allowed(matched_fingerprint, contract_id, Decimal("1251.00"), intent["reference"], paid_at))
        async def matched_notice():
            async with SessionLocal() as session:
                return await session.scalar(select(BankPaymentNotice).where(BankPaymentNotice.fingerprint == matched_fingerprint))
        notice = _run(matched_notice())
        assert notice.status == "matched"
        payment_id = notice.payment_id

        async def payment_emails():
            async with SessionLocal() as session:
                return list((await session.scalars(select(OutboundEmail).where(OutboundEmail.dedupe_key.like(f"payment:{payment_id}:%")))).all())
        queued_payment_emails = _run(payment_emails())
        assert len(queued_payment_emails) == 3
        assert {row.recipient for row in queued_payment_emails} == {
            f"{prefix}.admin-reports@example.com",
            f"{prefix}.owner-reports@example.com",
            f"{prefix}.tenant-reports@example.com",
        }
        assert all(row.attachment_path == "isolated-test-receipt.pdf" for row in queued_payment_emails)

        second = client.post("/api/finance/payment-intents", headers=tenant, json={"contract_id":contract_id,"allocations":[{"obligation_id":second_obligation_id,"amount":"250.00"}]})
        assert second.status_code == 200, second.text
        confirmed = client.post(f"/api/finance/payment-intents/{second.json()['id']}/confirm", headers=admin, json={"paid_at": paid_at})
        assert confirmed.status_code == 200, confirmed.text
        manual_payment_id = confirmed.json()["id"]
        async def stored_allocations():
            async with SessionLocal() as session:
                return list((await session.scalars(select(PaymentAllocation).where(PaymentAllocation.payment_id == payment_id).order_by(PaymentAllocation.obligation_id))).all())
        allocations = _run(stored_allocations())
        assert [(row.amount, row.principal_amount, row.late_fee_amount) for row in allocations] == [
            (Decimal("1001.00"), Decimal("1000.00"), Decimal("1.00")),
            (Decimal("250.00"), Decimal("250.00"), Decimal("0.00")),
        ]
        async def stored_manual_allocation():
            async with SessionLocal() as session:
                return await session.scalar(select(PaymentAllocation).where(PaymentAllocation.payment_id == manual_payment_id))
        assert _run(stored_manual_allocation()).principal_amount == Decimal("250.00")

        _run(_record_untrusted(fingerprint))
        pending = client.get("/api/finance/bank-notices?status=pending", headers=admin)
        assert pending.status_code == 200
        notice = next(row for row in pending.json() if row["sender"] == f"untrusted-{fingerprint[-8:]}@example.com")
        assert notice["status"] == "pending"
        assert notice["subject"] == ""
        assert "private bank body" not in str(notice)
        assert client.get("/api/payments", headers=admin).status_code == 200
        assert "raw_notification" not in str(client.get("/api/payments", headers=admin).json())
    finally:
        _run(_cleanup(contract_id, obligation_ids, user_ids, property_id, [fingerprint, matched_fingerprint, missing_reference_fingerprint, unauthenticated_fingerprint], prefix))


async def _record_missing_reference(fingerprint, contract_id, amount, paid_at):
    async with SessionLocal() as session:
        session.add(BankPaymentNotice(
            fingerprint=fingerprint,
            sender="verified-bank@example.com",
            subject="",
            contract_id=contract_id,
            amount=amount,
            reference=None,
            paid_at=datetime.fromisoformat(paid_at),
            status="pending",
            review_reason="",
        ))
        await session.commit()


async def _notice_id(fingerprint):
    async with SessionLocal() as session:
        return await session.scalar(select(BankPaymentNotice.id).where(BankPaymentNotice.fingerprint == fingerprint))


async def _record_untrusted(fingerprint):
    async with SessionLocal() as session:
        return await process_bank_payment_notice(
            session, fingerprint=fingerprint, sender=f"untrusted-{fingerprint[-8:]}@example.com",
            subject="private bank body must not persist", sender_is_allowed=False,
            sender_is_authenticated=False,
            parsed=None, parse_error="Formato no reconocido",
        )


async def _record_allowed(fingerprint, contract_id, amount, reference, paid_at, sender_is_authenticated=True):
    from_value = "Verified Bank <verified-bank@example.com>"
    auth_status = "pass" if sender_is_authenticated else "fail"
    message = EmailMessage()
    message["From"] = from_value
    message["Authentication-Results"] = (
        f"mx.google.com; spf={auth_status} smtp.mailfrom=example.com; "
        f"dkim={auth_status} header.d=example.com; "
        f"dmarc={auth_status} header.from=example.com"
    )
    message.set_content(
        f"CONTRATO:{contract_id} IMPORTE:{amount} REF:{reference} FECHA:{paid_at}"
    )
    sender, parsed, parse_error = parse_notification(message)
    async with SessionLocal() as session:
        return await process_bank_payment_notice(
            session, fingerprint=fingerprint, sender=sender,
            subject="bank transfer test notice",
            sender_is_allowed=sender in settings.allowed_senders,
            sender_is_authenticated=sender_has_trusted_dmarc_pass(
                message, sender, settings.imap_trusted_authserv_id
            ),
            parsed=parsed,
            parse_error=parse_error,
        )
