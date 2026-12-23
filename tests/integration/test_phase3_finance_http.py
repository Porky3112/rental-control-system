"""Real HTTP/PostgreSQL coverage for declared payments and allocation."""

import asyncio
import os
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
    AuditEvent, BankPaymentNotice, Contract, ImapWorkerStatus, MonthlyObligation, OutboundEmail, Payment,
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
        await session.execute(delete(OutboundEmail).where(
            OutboundEmail.dedupe_key.startswith("wa:"),
            OutboundEmail.dedupe_key.endswith(f":user:{user_ids[2]}")))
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


def _browser_login(browser, client, email):
    def forward(route):
        request = route.request
        if not request.url.startswith("http://testserver/"):
            route.abort()
            return
        response = client.request(
            request.method, request.url, content=request.post_data_buffer,
            headers={k: v for k, v in request.headers.items() if k in ("authorization", "content-type")},
        )
        route.fulfill(status=response.status_code, body=response.content,
                      content_type=response.headers.get("content-type", "text/plain"))

    page = browser.new_page()
    page.route("**/*", forward)
    page.goto("http://testserver/")
    page.fill("#email", email)
    page.fill("#password", PASSWORD)
    page.locator("#login-form button").first.click()
    return page


def _check_portfolio_in_edge(client, email, property_id, contract_id, reference):
    """Forward browser requests to the actual FastAPI app and isolated PostgreSQL."""
    from playwright.sync_api import expect, sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="msedge")
        page = _browser_login(browser, client, email)
        expect(page.locator("#stats .stat")).to_have_count(3, timeout=15000)
        page.click('[aria-controls="obligation-module"]')
        contract = page.locator("#obligations-list form").filter(has_text=f"Contrato #{contract_id}").first
        expect(contract).to_be_visible()
        expect(contract).to_contain_text("Saldo: $ 0")
        page.click('[aria-controls="finance-review-module"]')
        expect(page.locator("#finance-processing-status")).to_contain_text("Procesamiento automático")
        page.select_option("#bank-notice-filter", "matched")
        notice = page.locator("#finance-review-list article").filter(has_text=reference).first
        expect(notice.get_by_text("Descargar recibo PDF")).to_be_visible()
        page.click('[aria-controls="portfolio-module"]')
        row = page.locator("#portfolio-results tbody tr").filter(has_text=f"(#{property_id})")
        expect(row).to_be_visible(timeout=15000)
        expect(row.locator("td").last).to_contain_text("0,00")
        page.fill("#portfolio-month", "2099-01")
        expect(page.locator("#portfolio-status")).to_contain_text("No hay obligaciones")
        page.click("#logout")
        expect(page.locator("#login")).to_be_visible()
        browser.close()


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
        failed_email_id = _run(_seed_failed_receipt_email(prefix))
        queued_email_ids = _run(_seed_email_delivery_states(prefix))
        processing = client.get("/api/finance/processing-status", headers=admin)
        assert processing.status_code == 200
        assert {"imap_enabled", "imap_configured", "imap_polling", "imap_status", "last_run_at", "notices", "emails"} <= processing.json().keys()
        assert processing.json()["imap_polling"] is False
        assert processing.json()["imap_status"] == "paused_test_mode"
        assert client.get("/api/finance/processing-status", headers=tenant).status_code == 403
        failures = client.get("/api/finance/email-deliveries?status=failed", headers=admin)
        assert failures.status_code == 200
        failed_email = next(row for row in failures.json() if row["id"] == failed_email_id)
        assert {"body", "attachment_path"}.isdisjoint(failed_email)
        assert client.get("/api/finance/email-deliveries?status=failed", headers=tenant).status_code == 403
        for status, expected_id in queued_email_ids.items():
            response = client.get(f"/api/finance/email-deliveries?status={status}", headers=admin)
            assert response.status_code == 200
            row = next(item for item in response.json() if item["id"] == expected_id)
            assert row["status"] == status
            assert {"body", "attachment_path"}.isdisjoint(row)
        assert client.get("/api/finance/email-deliveries?status=unknown", headers=admin).status_code == 422
        retried = client.post(f"/api/finance/email-deliveries/{failed_email_id}/retry", headers=admin)
        assert retried.status_code == 200 and retried.json()["status"] == "pending"
        async def stored_retry():
            async with SessionLocal() as session:
                return await session.get(OutboundEmail, failed_email_id)
        retry_row = _run(stored_retry())
        assert retry_row.attempts == 0 and retry_row.last_error is None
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
        summary = "/api/finance/monthly-summary"
        period = {"year": item["year"], "month": item["month"]}
        assert client.get(summary, params=period, headers=tenant).status_code == 403
        assert client.get(summary, params={**period, "month": 13}, headers=admin).status_code == 422

        def portfolio():
            response = client.get(summary, params=period, headers=admin)
            assert response.status_code == 200
            data = response.json()
            for key, total in data["totals"].items():
                assert Decimal(total) == sum(Decimal(row[key]) for row in data["properties"])
            return next(row for row in data["properties"] if row["property_id"] == property_id)

        pending = portfolio()
        assert pending["paid"] == "0.00" and pending["outstanding"] == "1001.00"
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
        settled = portfolio()
        assert settled["billed"] == "1000.00" and settled["fees"] == "1.00"
        assert settled["paid"] == "1001.00" and settled["outstanding"] == "0.00"
        if os.getenv("PHASE5_EDGE") == "1":
            _check_portfolio_in_edge(client, admin_email, property_id, contract_id, intent["reference"])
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
        matched_history = client.get("/api/finance/bank-notices?status=matched", headers=admin)
        assert matched_history.status_code == 200
        matched_row = next(row for row in matched_history.json() if row["id"] == _run(_notice_id(matched_fingerprint)))
        assert matched_row["payment_id"] == payment_id
        assert matched_row["intent_id"] == intent["id"]
        rejected_response = client.post(
            f"/api/finance/bank-notices/{notice['id']}/reject",
            headers=admin,
            json={"reason": "Aviso de prueba no autorizado"},
        )
        assert rejected_response.status_code == 200
        rejected_history = client.get("/api/finance/bank-notices?status=rejected", headers=admin)
        assert any(row["id"] == notice["id"] for row in rejected_history.json())
        assert client.get("/api/payments", headers=admin).status_code == 200
        assert "raw_notification" not in str(client.get("/api/payments", headers=admin).json())
    finally:
        _run(_cleanup(contract_id, obligation_ids, user_ids, property_id, [fingerprint, matched_fingerprint, missing_reference_fingerprint, unauthenticated_fingerprint], prefix))


def test_confirmed_payment_receipt_is_downloadable_only_by_related_roles(monkeypatch, tmp_path):
    client = TestClient(app)
    prefix = f"phase4-receipt-{uuid4().hex}"
    admin_email, owner_email, tenant_email, other_email, contract_id, obligation_ids, user_ids, property_id = _run(_seed(prefix))
    monkeypatch.setattr(settings, "receipt_dir", str(tmp_path))
    try:
        admin = _login(client, admin_email)
        owner = _login(client, owner_email)
        tenant = _login(client, tenant_email)
        other = _login(client, other_email)
        intent = client.post(
            "/api/finance/payment-intents",
            headers=tenant,
            json={"contract_id": contract_id, "allocations": [{"obligation_id": obligation_ids[0], "amount": "500.00"}]},
        )
        assert intent.status_code == 200, intent.text
        confirmed = client.post(
            f"/api/finance/payment-intents/{intent.json()['id']}/confirm",
            headers=admin,
            json={"paid_at": datetime.now(timezone.utc).isoformat()},
        )
        assert confirmed.status_code == 200, confirmed.text
        payment_id = confirmed.json()["id"]
        async def end_contract():
            async with SessionLocal() as session:
                contract = await session.get(Contract, contract_id)
                contract.active = False
                await session.commit()
        _run(end_contract())
        tenant_payments = client.get("/api/payments", headers=tenant)
        assert tenant_payments.status_code == 200
        assert [row["id"] for row in tenant_payments.json()] == [payment_id]
        assert tenant_payments.json()[0]["receipt"] == f"/api/payments/{payment_id}/receipt"
        assert client.get("/api/payments", headers=other).json() == []
        receipt_path = f"/api/payments/{payment_id}/receipt"
        for role_headers in (admin, owner, tenant):
            response = client.get(receipt_path, headers=role_headers)
            assert response.status_code == 200
            assert response.headers["content-type"] == "application/pdf"
            assert response.content.startswith(b"%PDF-")
        assert client.get(receipt_path, headers=other).status_code == 403
        assert client.get(receipt_path).status_code == 401
        assert (tmp_path / f"recibo-{payment_id}.pdf").is_file()
    finally:
        _run(_cleanup(contract_id, obligation_ids, user_ids, property_id, [], prefix))


def test_imap_poll_retries_unacknowledged_message_and_persists_worker_status(monkeypatch):
    import app.services.imap_worker as worker
    from email.message import EmailMessage

    message = EmailMessage()
    message["From"] = "verified-bank@example.com"
    message.set_content("CONTRATO:77 IMPORTE:20.00 REF:CA-77 FECHA:2026-12-14T10:00:00-05:00")
    raw = message.as_bytes()
    mailbox = {"raw": raw, "seen": False}
    calls = []

    class TestImapService:
        def login(self, *_): return "OK", [b"authenticated"]
        def select(self, *_): return "OK", [b"1"]
        def uid(self, command, *args):
            if command == "search":
                assert args == (None, "UNSEEN")
                return "OK", [b"7" if not mailbox["seen"] else b""]
            if command == "fetch":
                message_id, query = args
                assert message_id == b"7" and "BODY.PEEK[]" in query
                return "OK", [(b"7 (BODY[]", mailbox["raw"]), b")"]
            if command == "store":
                message_id, operation, flags = args
                assert message_id == b"7" and operation == "+FLAGS" and r"\Seen" in flags
                mailbox["seen"] = True
                return "OK", [b"stored"]
            raise AssertionError(f"Unexpected IMAP UID command: {command}")
        def logout(self): return "BYE", [b"logged out"]

    async def persist(*_args, **_kwargs):
        calls.append("processing")
        if len(calls) == 1:
            raise RuntimeError("synthetic test failure")
        assert (await snapshot())["last_error"] == "RuntimeError"
        return {"status": "pending", "notice_id": 1}

    async def snapshot():
        async with SessionLocal() as session:
            row = await session.get(ImapWorkerStatus, 1)
            if row is None:
                return None
            return {name: getattr(row, name) for name in ("last_run_at", "last_success_at", "last_error", "processed_last_run")}

    previous = _run(snapshot())

    monkeypatch.setattr(settings, "imap_host", "imap.test.invalid")
    monkeypatch.setattr(settings, "imap_username", "worker-test")
    monkeypatch.setattr(settings, "imap_password", type(settings.imap_password)("test-only-password"))
    monkeypatch.setattr(settings, "imap_trusted_authserv_id", "")
    monkeypatch.setattr(settings, "imap_allowed_senders", "verified-bank@example.com")
    monkeypatch.setattr(worker.imaplib, "IMAP4_SSL", lambda *_args, **_kwargs: TestImapService())
    monkeypatch.setattr(worker, "process_bank_payment_notice", persist)
    try:
        _run(worker.process_unseen())
        failed = _run(snapshot())
        assert not mailbox["seen"]
        assert failed["last_error"] == "RuntimeError"
        _run(worker.process_unseen())
        succeeded = _run(snapshot())
        assert mailbox["seen"]
        assert len(calls) == 2
        assert succeeded["last_error"] is None
        assert succeeded["last_success_at"] is not None
        assert succeeded["processed_last_run"] == 1
        _run(worker.process_unseen())
        assert len(calls) == 2
    finally:
        async def restore():
            async with SessionLocal() as session:
                row = await session.get(ImapWorkerStatus, 1)
                if previous is None:
                    if row is not None:
                        await session.delete(row)
                else:
                    if row is None:
                        row = ImapWorkerStatus(id=1, processed_last_run=0)
                        session.add(row)
                    for key, value in previous.items():
                        setattr(row, key, value)
                await session.commit()
        _run(restore())


def test_imap_uid_search_and_fetch_failures_are_reported_without_acknowledgement(monkeypatch):
    import app.services.imap_worker as worker

    monkeypatch.setattr(settings, "imap_host", "imap.test.invalid")
    monkeypatch.setattr(settings, "imap_username", "worker-test")
    monkeypatch.setattr(settings, "imap_password", type(settings.imap_password)("test-only-password"))
    monkeypatch.setattr(settings, "imap_allowed_senders", "verified-bank@example.com")
    recorded = []

    async def record_state(**changes):
        recorded.append(changes)

    monkeypatch.setattr(worker, "_record_worker_state", record_state)
    for failed_command in ("search", "fetch"):
        calls = []

        class FailingImapService:
            def login(self, *_): return "OK", [b"authenticated"]
            def select(self, *_): return "OK", [b"1"]
            def uid(self, command, *args):
                calls.append(command)
                if command == failed_command:
                    return "NO", [b"synthetic failure"]
                if command == "search": return "OK", [b"7"]
                raise AssertionError(f"Unexpected IMAP UID command after {failed_command}: {command}")
            def logout(self): return "BYE", [b"logged out"]

        monkeypatch.setattr(worker.imaplib, "IMAP4_SSL", lambda *_args, **_kwargs: FailingImapService())
        _run(worker.process_unseen())
        assert recorded[-1]["last_error"] == "RuntimeError"
        assert "store" not in calls


def test_scheduler_configures_periodic_imap_polling(monkeypatch):
    import app.services.scheduler as scheduler_module

    class FakeScheduler:
        running = False
        def __init__(self): self.jobs = []
        def add_job(self, function, **options): self.jobs.append((function, options))
        def get_jobs(self): return self.jobs
        def start(self): self.running = True
        def shutdown(self, wait=False): self.running = False

    fake_scheduler = FakeScheduler()
    monkeypatch.setattr(scheduler_module, "scheduler", fake_scheduler)
    monkeypatch.setattr(scheduler_module, "installed", lambda: False)
    monkeypatch.delenv("PATCH009_TEST_MODE", raising=False)
    monkeypatch.setattr(settings, "imap_host", "imap.test.invalid")
    monkeypatch.setattr(settings, "imap_username", "worker-test")
    monkeypatch.setattr(settings, "imap_password", type(settings.imap_password)("test-only-password"))
    monkeypatch.setattr(settings, "imap_allowed_senders", "verified-bank@example.com")
    monkeypatch.setattr(settings, "email_smtp_host", "")

    scheduler_module.start_scheduler()
    assert fake_scheduler.running
    assert len(fake_scheduler.jobs) == 1
    function, job = fake_scheduler.jobs[0]
    assert function.__name__ == "process_unseen"
    assert job["id"] == "imap-payments"
    assert job["trigger"] == "interval"
    assert job["seconds"] == settings.imap_poll_seconds
    assert job["max_instances"] == 1 and job["coalesce"] is True


async def _seed_failed_receipt_email(prefix):
    async with SessionLocal() as session:
        row = OutboundEmail(
            recipient=f"{prefix}.failed@example.com",
            subject="Recibo PDF de prueba",
            body="contenido sensible de prueba",
            attachment_path="local/private/receipt.pdf",
            dedupe_key=f"{prefix}:failed-email",
            status="failed",
            attempts=5,
            last_error="SMTPAuthenticationError",
        )
        session.add(row)
        await session.commit()
        return row.id


async def _seed_email_delivery_states(prefix):
    async with SessionLocal() as session:
        rows = [
            OutboundEmail(recipient=f"{prefix}.pending@example.com", subject="Recibo en cola", body="", dedupe_key=f"{prefix}:pending", status="pending"),
            OutboundEmail(recipient=f"{prefix}.sending@example.com", subject="Recibo en envío", body="", dedupe_key=f"{prefix}:sending", status="sending"),
            OutboundEmail(recipient=f"{prefix}.sent@example.com", subject="Recibo enviado", body="", dedupe_key=f"{prefix}:sent", status="sent", sent_at=datetime.now(timezone.utc)),
        ]
        session.add_all(rows)
        await session.commit()
        return {row.status: row.id for row in rows}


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



def test_channel_to_registered_receipt(monkeypatch, tmp_path):
    import base64
    from concurrent.futures import ThreadPoolExecutor
    from unittest.mock import MagicMock
    from app.models.entities import PaymentChannel
    from app.services import imap_worker, email_notifications
    from io import BytesIO
    from PIL import Image
    from reportlab.graphics.barcode.qrencoder import QRCode
    qr = QRCode(3, 1)
    qr.addData("DEMO - NO REALIZAR TRANSFERENCIAS")
    qr.make()
    n = qr.getModuleCount()
    img = Image.new("1", (n+8, n+8), 1)
    for y in range(n):
        for x in range(n):
            if qr.isDark(y, x):
                img.putpixel((x+4, y+4), 0)
    buf = BytesIO()
    img.resize(((n+8)*10, (n+8)*10), Image.Resampling.NEAREST).save(buf, "PNG")
    png = buf.getvalue()

    prefix = "channel-" + uuid4().hex
    client = TestClient(app)
    admin_email, owner_email, tenant_email, _, cid, obligations, user_ids, prop = _run(_seed(prefix))
    fingerprints = []
    monkeypatch.setattr(settings, "receipt_dir", str(tmp_path))
    monkeypatch.setattr(settings, "email_from_address", "admin@example.com")
    monkeypatch.setattr(settings, "imap_username", "admin@example.com")
    monkeypatch.setattr(settings, "imap_host", "mail.invalid")
    monkeypatch.setattr(settings, "imap_password", type(settings.imap_password)("test-only"))
    monkeypatch.setattr(settings, "imap_allowed_senders", "verified-bank@example.com")
    monkeypatch.setattr(settings, "imap_trusted_authserv_id", "mx.google.com")
    destination = "@DEMO-TEST"
    data = dict(name=prefix, destination=destination, instructions="Solo prueba",
                qr_image="data:image/png;base64," + base64.b64encode(png).decode())

    def mismatch():
        intent = client.get("/api/finance/payment-intents", headers=tenant).json()[0]
        fingerprint = sha256(prefix.encode()).hexdigest()
        fingerprints.append(fingerprint)
        _run(_record_allowed(fingerprint, cid, Decimal("2.00"), intent["reference"],
                             datetime.now(timezone.utc).isoformat()))
        assert client.get("/api/payments", headers=tenant).json() == []
        return _run(_notice_id(fingerprint))

    def reject(notice_id):
        response = client.post(f"/api/finance/bank-notices/{notice_id}/reject", headers=admin,
                               json={"reason": "Importe incorrecto"})
        assert response.status_code == 200
        assert client.get("/api/payments", headers=tenant).json() == []

        async def reports():
            async with SessionLocal() as session:
                return list(await session.scalars(select(OutboundEmail).where(
                    OutboundEmail.dedupe_key.like(f"unconfirmed:{notice_id}:%"))))
        reports_sent = _run(reports())
        assert len(reports_sent) == 2
        assert all(row.recipient == f"{prefix}.tenant-reports@example.com" and not row.attachment_path
                   for row in reports_sent)

    def reconcile():
        intent = client.get("/api/finance/payment-intents", headers=tenant).json()[0]
        assert intent["status"] == "pending"
        mail = EmailMessage()
        mail["From"] = "verified-bank@example.com"
        mail["Authentication-Results"] = "mx.google.com; dmarc=pass header.from=example.com"
        mail.set_content(f"CONTRATO:{cid} IMPORTE:{intent['amount']} REF:{intent['reference']} "
                         f"FECHA:{datetime.now(timezone.utc).isoformat()}")
        raw = mail.as_bytes()
        fingerprints.append(sha256(raw).hexdigest())
        mailbox = MagicMock()
        monkeypatch.setattr(imap_worker, "_open_unseen", lambda: (mailbox, [(b"1", raw)]))
        monkeypatch.setattr(imap_worker, "_mark_seen", mailbox.mark_seen)
        _run(imap_worker.process_unseen())
        mailbox.mark_seen.assert_called_once()
        _run(imap_worker.process_unseen())

    def browser_flow():
        from playwright.sync_api import expect, sync_playwright
        with sync_playwright() as pw, ThreadPoolExecutor(max_workers=1) as pool:
            browser = pw.chromium.launch(channel="msedge")
            manager = _browser_login(browser, client, admin_email)
            manager.click('[aria-controls="report-email-module"]')
            expect(manager.locator("#bank-qr-status")).to_contain_text("pendiente de habilitación")
            manager.click("#channel-new")
            manager.fill("#channel-form [name=name]", prefix)
            manager.fill("#channel-form [name=destination]", destination)
            manager.set_input_files("#channel-form [name=qr]",
                                    {"name": "demo.png", "mimeType": "image/png", "buffer": png})
            expect(manager.locator("#channel-preview")).to_be_visible()
            manager.click("#channel-form [type=submit]")
            expect(manager.locator("#channel-list")).to_contain_text(prefix)
            payer = _browser_login(browser, client, tenant_email)
            payer.click('[aria-controls="pay-module"]')
            method = payer.locator("#tenant-channels article").filter(has_text=prefix)
            expect(method).to_contain_text(destination)
            expect(method.locator("img")).to_be_visible()
            assert method.locator("img").evaluate("img => img.naturalWidth") > 0
            payer.click("#pay-choose")
            payer.locator('#obligations-list input[type="checkbox"]').first.check()
            payer.locator("#obligations-list button[type=submit]").first.click()
            expect(payer.locator("#pay-references")).to_contain_text("Pendiente de confirmación")
            notice_id = pool.submit(mismatch).result()
            payer.click("#pay-refresh")
            expect(payer.locator("#pay-references")).to_contain_text("Aviso en revisión")
            pool.submit(reject, notice_id).result()
            payer.click("#pay-refresh")
            expect(payer.locator("#pay-references")).to_contain_text("Aviso descartado")
            pool.submit(reconcile).result()
            payer.click("#pay-refresh")
            expect(payer.locator("#pay-references")).to_contain_text("Pago registrado en la plataforma")
            expect(payer.locator("#pay-references a")).to_be_visible()
            browser.close()

    async def cleanup_channel():
        async with SessionLocal() as db:
            await db.execute(delete(PaymentChannel).where(PaymentChannel.name == prefix))
            await db.commit()

    async def messages(payment_id):
        async with SessionLocal() as db:
            return list(await db.scalars(select(OutboundEmail).where(
                OutboundEmail.dedupe_key.like(f"payment:{payment_id}:%"))))

    try:
        admin, tenant, owner = (_login(client, account) for account in (admin_email, tenant_email, owner_email))
        path = "/api/payment-channels"
        for headers in (tenant, owner):
            assert client.post(path, headers=headers, json=data).status_code == 403
            assert client.get(path + "?include_inactive=true", headers=headers).status_code == 403
        assert client.post(path, headers=admin, json={**data, "qr_image": "invalid"}).status_code == 422
        if os.getenv("CHANNELS_EDGE") == "1":
            browser_flow()
        else:
            assert client.post(path, headers=admin, json=data).status_code == 200
            created = client.post("/api/finance/payment-intents", headers=tenant, json={
                "contract_id": cid, "allocations": [{"obligation_id": obligations[0], "amount": "100.00"}]})
            assert created.status_code == 200
            reject(mismatch())
            reconcile()
        channel = next(x for x in client.get(path, headers=tenant).json() if x["name"] == prefix)
        assert channel["qr_image"] == data["qr_image"] and channel["destination"] == destination
        edit = f"{path}/{channel['id']}"
        assert client.put(edit, headers=tenant, json=data).status_code == 403
        assert client.put(edit, headers=admin, json={**data, "active": False}).status_code == 200
        assert all(x["name"] != prefix for x in client.get(path, headers=tenant).json())
        payments = client.get("/api/payments", headers=tenant).json()
        assert len(payments) == 1 and payments[0]["source"] == "imap"
        payment = payments[0]
        receipt = client.get(payment["receipt"], headers=owner).content
        assert receipt.startswith(b"%PDF")
        smtp = MagicMock()
        monkeypatch.setattr(email_notifications.smtplib, "SMTP", lambda *a, **kw: smtp)
        monkeypatch.setattr(settings, "email_smtp_use_ssl", False)
        for row in _run(messages(payment["id"])):
            email_notifications._deliver(row)
        sent = [call.args[0] for call in smtp.send_message.call_args_list]
        assert len(sent) == 3
        assert {str(m["To"]) for m in sent} == {
            f"{prefix}.{role}-reports@example.com" for role in ("tenant", "owner", "admin")}
        for message in sent:
            assert message["From"] == settings.imap_username
            assert "en la plataforma" in message.get_body().get_content()
            assert next(message.iter_attachments()).get_payload(decode=True) == receipt
    finally:
        _run(cleanup_channel())
        _run(_cleanup(cid, obligations, user_ids, prop, fingerprints, prefix))

def test_collection_calendar_and_new_obligation_terms(monkeypatch):
    from datetime import date
    from app.models.entities import AlertRule
    from app.services.collection import collect
    from app.services.finance import obligation_balance

    prefix = "calendar-" + uuid4().hex
    client = TestClient(app)
    admin_email, _, tenant_email, _, cid, ids, user_ids, prop = _run(_seed(prefix))
    admin, tenant = _login(client, admin_email), _login(client, tenant_email)

    async def prepare():
        async with SessionLocal() as db:
            c = await db.get(Contract, cid)
            c.start_date, c.end_date, c.payment_day = date(2032, 1, 1), date(2032, 12, 31), 5
            for oid in ids:
                row = await db.get(MonthlyObligation, oid)
                row.fee_rate = Decimal("0")
            await db.commit()

    async def cycle(day):
        async with SessionLocal() as db:
            await collect(db, day, contract_id=cid)
            return list(await db.scalars(select(OutboundEmail).where(
                OutboundEmail.dedupe_key.like(f"collection:{cid}:%")).order_by(OutboundEmail.id)))

    async def check_terms():
        async with SessionLocal() as db:
            row = await db.scalar(select(MonthlyObligation).where(
                MonthlyObligation.contract_id == cid, MonthlyObligation.period_year == 2032,
                MonthlyObligation.period_month == 1))
            assert row.fee_grace_days == 2 and row.fee_rate == Decimal("0.10")
            for day, fee in [(7, 0), (8, 1), (9, 2)]:
                balance = await obligation_balance(db, row, as_of=date(2032, 1, day))
                assert balance["late_fee_accrued"] == fee

    async def settle_before_dispatch(email_id):
        from app.services.collection import notice_is_current
        async with SessionLocal() as db:
            mail = await db.get(OutboundEmail, email_id)
            assert await notice_is_current(db, mail)
            obligation = await db.scalar(select(MonthlyObligation).where(
                MonthlyObligation.contract_id == cid, MonthlyObligation.period_year == 2032,
                MonthlyObligation.period_month == 1))
            payment = Payment(contract_id=cid, amount=Decimal("1003.00"), reference=prefix,
                              external_id=prefix, paid_at=datetime(2032, 1, 10, 15, tzinfo=timezone.utc))
            db.add(payment)
            await db.flush()
            db.add(PaymentAllocation(payment_id=payment.id, obligation_id=obligation.id,
                                     amount=payment.amount, principal_amount=Decimal("1000.00"),
                                     late_fee_amount=Decimal("3.00")))
            await db.flush()
            assert not await notice_is_current(db, mail)
            await db.commit()

    async def cleanup():
        async with SessionLocal() as db:
            await db.execute(delete(AlertRule).where(AlertRule.name == prefix))
            all_ids = list(await db.scalars(select(MonthlyObligation.id).where(MonthlyObligation.contract_id == cid)))
            await db.execute(delete(AuditEvent).where(AuditEvent.entity_type == "monthly_obligation",
                                                      AuditEvent.entity_id.in_([str(i) for i in all_ids])))
            await db.commit()
        await _cleanup(cid, all_ids, user_ids, prop, [], prefix)

    try:
        _run(prepare())
        rule = {"name": prefix, "days_offset": -3, "channels": ["email"]}
        assert client.post("/api/alert-rules", headers=tenant, json=rule).status_code == 403
        if os.getenv("COLLECTION_EDGE") == "1":
            from playwright.sync_api import expect, sync_playwright
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="msedge")
                page = _browser_login(browser, client, admin_email)
                page.click('[aria-controls="report-email-module"]')
                page.click("#rule-new")
                page.fill("#rule-form [name=name]", prefix)
                page.fill("#rule-form [name=days]", "3")
                page.check("#rule-form [value=whatsapp]")
                page.click("#rule-form [type=submit]")
                expect(page.locator("#rules article").filter(has_text=prefix)).to_contain_text("3 días antes")
                expect(page.locator("#rules article").filter(has_text=prefix)).to_contain_text("Correo, WhatsApp")
                page.click('[aria-controls="contract-module"]')
                card = page.locator("#contracts-list article").filter(has_text=prefix).first
                card.get_by_text("Editar", exact=True).click()
                page.fill("#contract-grace", "2")
                expect(page.locator("#fee-preview")).to_contain_text("día 3")
                page.click("#contract-form [type=submit]")
                expect(page.locator("#contract-editor")).to_be_hidden()
                expect(card).to_contain_text("Gracia efectiva: 2")
                page.click('[aria-controls="obligation-module"]')
                expect(page.locator("#obligations-list form").filter(has_text=prefix)).to_contain_text("Saldo acumulado")
                browser.close()
        else:
            assert client.post("/api/alert-rules", headers=admin, json=rule).status_code == 200
            assert client.put(f"/api/contracts/{cid}", headers=admin, json={"grace_days": 2}).status_code == 200
        rules = client.get("/api/alert-rules", headers=admin).json()
        rid = next(row["id"] for row in rules if row["name"] == prefix)
        assert not _run(cycle(date(2032, 1, 1)))
        for _ in range(2):
            queued = _run(cycle(date(2032, 1, 2)))
            assert len(queued) == 1 and queued[0].recipient == f"{prefix}.tenant-reports@example.com"
            assert "2500.00 COP" in queued[0].body
        assert client.put(f"/api/alert-rules/{rid}", headers=admin, json={
            **rule, "on_fee_start": True, "days_offset": 0, "repeat_every_days": 2}).status_code == 200
        assert len(_run(cycle(date(2032, 1, 7)))) == 1
        assert len(_run(cycle(date(2032, 1, 8)))) == 2
        queued = _run(cycle(date(2032, 1, 10)))
        assert len(queued) == 3
        monkeypatch.setattr("app.services.collection.today_in_bogota", lambda: date(2032, 1, 10))
        _run(settle_before_dispatch(queued[-1].id))
        assert len(_run(cycle(date(2032, 1, 12)))) == 3
        assert client.put(f"/api/contracts/{cid}", headers=admin, json={"late_fee_enabled": False}).status_code == 200
        _run(check_terms())
        _run(cycle(date(2032, 2, 5)))
        rows = client.get("/api/finance/obligations", headers=tenant).json()
        feb = next(row for row in rows if row["year"] == 2032 and row["month"] == 2)
        assert Decimal(feb["fee_rate"]) == 0
    finally:
        _run(cleanup())


def test_polish_workflows(tmp_path, monkeypatch):
    from io import BytesIO
    from pypdf import PdfWriter
    monkeypatch.setattr(settings, "contract_dir", str(tmp_path))
    monkeypatch.setattr(settings, "receipt_dir", str(tmp_path))
    client = TestClient(app)
    prefix = "polish-" + uuid4().hex
    admin, owner, tenant, other, cid, obs, users, pid = _run(_seed(prefix))
    try:
        manager = _login(client, admin)
        reader = _login(client, owner)
        renter = _login(client, tenant)
        setup = "/api/installation"
        assert client.get(setup, headers=renter).status_code == 403
        assert client.post(setup + "/whatsapp/pair", headers=renter).status_code == 403
        delivery = "/api/auth/me/delivery"
        assert client.put(delivery, headers=renter, json={"channel": "sms"}).status_code == 422
        assert client.put(delivery, headers=renter, json={"channel": "whatsapp"}).status_code == 409
        number = "+573001112222"
        contact = {"email": tenant, "full_name": "Finance Tenant", "phone": "6015555555", "whatsapp": number}
        assert client.put(f"/api/users/{users[2]}", json=contact, headers=manager).status_code == 200
        assert client.put(delivery, headers=renter, json={"channel": "both", "whatsapp": number}).status_code == 200
        assert client.get("/api/auth/me", headers=renter).json()["delivery_preference"] == "both"
        assert client.post("/api/alert-rules", headers=manager, json={
            "channels":["sms"], "days_offset":0, "name":"Test"}).status_code == 422
        assert client.put(setup, headers=manager, data={"name": "Prueba", "whatsapp": "+573001234567",
                          "sender": "avisos@example.com", "inbox": "pagos@example.com"}).status_code == 200
        assert client.get("/api/brand").json()["name"] == "Prueba"
        assert client.get(setup, headers=manager).json()["inbox"] == "pagos@example.com"
        signed = f"/api/contracts/{cid}/signed"
        pdf = PdfWriter()
        pdf.add_blank_page(width=300, height=400)
        buffer = BytesIO()
        pdf.write(buffer)
        files = {"file": ("firmado.pdf", buffer.getvalue(), "application/pdf")}
        assert client.post(signed, headers=reader, files=files).status_code == 403
        assert client.post(signed, headers=manager, files=files).status_code == 200
        assert client.get(signed, headers=reader).content == buffer.getvalue()
        assert client.get(signed, headers=renter).status_code == 403
        from reportlab.pdfgen.canvas import Canvas
        from pypdf import PdfReader
        form_pdf = BytesIO()
        canvas = Canvas(form_pdf)
        canvas.acroForm.textfield(name="inquilino", x=30, y=200)
        canvas.showPage()
        canvas.save()
        template = "/api/contract-template"
        form_files = {"file": ("modelo.pdf", form_pdf.getvalue(), "application/pdf")}
        assert client.put(template, headers=renter, files=form_files).status_code == 403
        assert client.put(template, headers=manager, files=form_files).status_code == 200
        signing = client.get(f"/api/contracts/{cid}/for-signing", headers=reader)
        assert PdfReader(BytesIO(signing.content)).get_fields()["inquilino"]["/V"] == "Finance Tenant"
        assert client.get(signed, headers=reader).content == buffer.getvalue()
        assert client.put(template + "?restore=true", headers=manager).json() == {"custom": False}
        concepts = "/api/charge-concepts"
        concept = client.post(concepts, headers=manager, json={"name": prefix}).json()
        item = concepts + "/" + str(concept["id"])
        assert client.delete(item, headers=renter).status_code == 403
        assert client.delete(item, headers=manager).status_code == 200
        endpoint = "/api/finance/manual-payment"
        data = {"declaration": {"contract_id": cid, "allocations": [{"obligation_id": obs[0], "amount": "1000.00"}]},
                "confirmation": {"paid_at": datetime.now(timezone.utc).isoformat()}}
        assert client.post(endpoint, headers=renter, json=data).status_code == 403
        import json
        fields = {key: json.dumps(value) for key, value in data.items()}
        invalid = {"files": ("pago.pdf", b"invalid", "application/pdf")}
        for actor, code in ((renter, 403), (manager, 422)):
            assert client.post(endpoint + "/with-proofs", headers=actor, data=fields, files=invalid).status_code == code
        result = client.post(endpoint, headers=manager, json=data)
        assert result.status_code == 200, result.text
        assert client.get(result.json()["receipt"], headers=renter).content.startswith(b"%PDF")

        async def pending_receipts():
            async with SessionLocal() as db:
                return set((await db.scalars(select(OutboundEmail.recipient).where(
                    OutboundEmail.dedupe_key.endswith(f":user:{users[2]}"),
                    OutboundEmail.attachment_path.is_not(None)
                ))).all())
        assert _run(pending_receipts()) == {number, f"{prefix}.tenant-reports@example.com"}
        assert client.post(endpoint, headers=manager, json=data).status_code == 409
        intent = client.get("/api/finance/payment-intents", headers=renter).json()[0]
        target = f"/api/proofs/intent/{intent['id']}"
        proofs = [("files", files["file"]), ("files", form_files["file"])]
        assert client.post(target, headers=_login(client, other), files=proofs).status_code == 404
        assert client.post(target, headers=renter, files=proofs).json() == {"count": 2}
        payment_target = "/api/proofs/payment/" + str(result.json()["id"])
        saved = client.get(payment_target, headers=manager).json()
        assert len(saved) == 2
        assert client.get(payment_target + "/" + str(saved[0]["id"]), headers=manager).content == buffer.getvalue()
        assert client.get(target, headers=reader).status_code == 403
        period = today_in_bogota().strftime("%Y-%m")
        url = f"/api/finance/comparison?start={period}&end={period}&ids={pid}"
        assert client.get(url, headers=renter).status_code == 403
        assert Decimal(client.get(url, headers=reader).json()[0]["income"]) == 1000
        if os.getenv("POLISH_EDGE") == "1":
            from playwright.sync_api import expect, sync_playwright
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="msedge")
                page = _browser_login(browser, client, admin)
                expect(page.locator("#property-module #overview")).to_be_visible(timeout=15000)
                page.click('[aria-controls="portfolio-module"]')
                sizes = page.locator(".portfolio-filters input").evaluate_all(
                    "els => els.map(e => [e.offsetWidth, e.offsetHeight, e.offsetTop])")
                assert len(sizes) == 3 and all(abs(a-b) <= 1 for size in sizes for a,b in zip(size, sizes[0]))
                page.select_option("#portfolio-properties", str(pid))
                page.click("#portfolio-compare")
                page.fill("#portfolio-search", prefix)
                assert page.locator("#portfolio-results").evaluate("e => e.scrollWidth <= e.clientWidth")
                expect(page.locator("#portfolio-results tbody tr")).to_have_count(1)
                page.click('[aria-controls="finance-review-module"]')
                page.fill("#manual-search", prefix)
                upload = {"name":"pago.pdf", "mimeType":"application/pdf", "buffer":buffer.getvalue()}
                page.set_input_files("#manual-files", [upload, upload])
                page.select_option("#manual-id", str(obs[1]))
                page.fill("#manual-date", datetime.now().strftime("%Y-%m-%dT%H:%M"))
                page.once("dialog", lambda dialog: dialog.accept())
                page.click("#manual button")
                expect(page.locator("#manual-result")).to_contain_text("Pago registrado", timeout=15000)
                page.click("#manual-result summary")
                expect(page.locator("#manual-result .proof-list button")).to_have_count(2)
                page.click('[aria-controls="expenses"]')
                page.select_option("#expense-property", str(pid))
                page.fill("#cash-from", "2026-11")
                page.fill("#cash-to", "2026-12")
                expect(page.locator("#comparison")).to_contain_text(prefix)
                page.click('[aria-controls="report-email-module"]')
                expect(page.locator("#company-form [name=name]")).to_have_value("Prueba")
                page.set_input_files("#template-form input", upload)
                page.once("dialog", lambda dialog: dialog.accept())
                page.click("#template-form button")
                expect(page.locator("#template-current")).to_contain_text("empresa")
                page.click("#wa-panel summary")
                page.click("#wa-pair")
                expect(page.locator("#wa-state")).to_contain_text("pausada")
                page.click('[aria-controls="user-module"]')
                controls = page.locator(".user-filters input, .user-filters select")
                for width in (390, 1280):
                    page.set_viewport_size({"width": width, "height": 800})
                    sizes = controls.evaluate_all("els => els.map(e => [e.offsetWidth,e.offsetHeight,e.offsetTop])")
                    assert len(sizes) == 3 and all(abs(w-sizes[0][0]) <= 1 and h == 44 for w,h,_ in sizes)
                    assert len({top for _,_,top in sizes}) == (1 if width > 760 else 3)
                page.click("#new-user")
                expect(page.locator("#user-phone")).to_be_visible()
                expect(page.locator("#user-whatsapp")).to_have_attribute("required", "")
                page.click('[aria-controls="report-email-module"]')
                expect(page.locator("#rule-new")).to_be_visible()
                page.click('[aria-controls="contract-module"]')
                expect(page.locator("#contracts-list article").filter(has_text=prefix).first).to_contain_text("Descargar firmado")
                visitor = _browser_login(browser, client, tenant)
                expect(visitor.locator("#tenant-module")).to_be_visible()
                expect(visitor.locator('[aria-controls="contract-module"]')).to_be_hidden()
                visitor.click('[aria-controls="report-email-module"]')
                expect(visitor.locator("#company")).to_be_hidden()
                expect(visitor.locator("#delivery-channel")).to_have_value("both")
                visitor.select_option("#delivery-channel", "whatsapp")
                visitor.click("#delivery-choice button")
                expect(visitor.locator("#delivery-status")).to_contain_text("Preferencia guardada")
                expect(visitor.locator("#profile-name")).to_have_text("Finance Tenant")
                expect(visitor.locator("#profile-role")).to_have_text("Inquilino")
                expect(visitor.locator("#profile-email")).to_have_text(tenant)
                expect(visitor.locator("#profile-date")).not_to_have_text("Sin fecha registrada")
                expect(visitor.locator("#my-profile input, #my-profile [contenteditable]")).to_have_count(0)
                browser.close()
    finally:
        _run(_cleanup(cid, obs, users, pid, [], prefix))


def test_bank_qr_boundary(tmp_path, monkeypatch):
    from app.routers.bank_qr import bank_adapter, digest, IssuedQR, SettledCredit
    from fastapi import HTTPException
    import base64
    from io import BytesIO
    from PIL import Image
    monkeypatch.setattr(settings, "receipt_dir", str(tmp_path))
    prefix = "qr-" + uuid4().hex
    admin, owner, tenant, other, cid, obs, users, pid = _run(_seed(prefix))
    client = TestClient(app)
    url = "/api/finance/bancolombia"
    hook = url + "/notification"
    fingerprints = [digest(prefix, tx) for tx in ("wrong", "ok")]
    try:
        renter = _login(client, tenant)
        body = {"contract_id": cid, "allocations": [{"obligation_id": obs[0], "amount": "500.00"}]}
        intent = client.post("/api/finance/payment-intents", headers=renter, json=body).json()
        pending = "/api/finance/payment-intents?status=pending"
        assert "document_suffix" not in client.get(pending, headers=renter).json()[0]
        listed = client.get(pending, headers=_login(client, admin)).json()
        assert next(row for row in listed if row["id"] == intent["id"])["tenant_name"] == "Finance Tenant"
        endpoint = url + "/intents/" + str(intent["id"]) + "/qr"
        assert client.post(endpoint, headers=renter).status_code == 503
        assert client.post(hook, json={"status": "paid"}).status_code == 503
        pixel = BytesIO()
        Image.new("RGB", (2, 2)).save(pixel, "PNG")

        class Fixture:
            merchant = prefix
            tx = "wrong"

            async def issue(self, reference, amount):
                assert amount == 500 and reference == intent["reference"]
                return IssuedQR(reference=reference, amount=amount, currency="COP", merchant=prefix,
                                operation=prefix, expires=datetime.now(timezone.utc) + timedelta(minutes=15),
                                png=base64.b64encode(pixel.getvalue()).decode())

            async def verify_credit(self, request):
                if not request.headers.get("X-Fixture"):
                    raise HTTPException(403)
                return SettledCredit(reference=intent["reference"], merchant=prefix, transaction=self.tx,
                                     operation=prefix, amount=499 if self.tx == "wrong" else 500,
                                     currency="COP", paid_at=datetime.now(timezone.utc))

        bank = Fixture()
        app.dependency_overrides[bank_adapter] = lambda: bank
        assert client.post(endpoint, headers=_login(client, other)).status_code == 404
        assert client.post(endpoint, headers=renter).status_code == 200
        assert client.post(hook).status_code == 403
        headers = {"X-Fixture": "1"}
        assert client.post(hook, headers=headers).json()["status"] == "pending"
        assert client.get("/api/payments", headers=renter).json() == []
        bank.tx = "ok"
        for _ in range(2):
            assert client.post(hook, headers=headers).json()["status"] == "matched"
        payments = client.get("/api/payments", headers=renter).json()
        assert len(payments) == 1 and payments[0]["source"] == "bancolombia_qr"
        assert client.get(payments[0]["receipt"], headers=renter).content.startswith(b"%PDF")
        assert client.post(endpoint, headers=renter).status_code == 409
    finally:
        app.dependency_overrides.pop(bank_adapter, None)
        _run(_cleanup(cid, obs, users, pid, fingerprints, prefix))
