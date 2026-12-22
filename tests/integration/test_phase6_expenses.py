"""Expense lifecycle and monthly cash flow against PostgreSQL and optional Edge."""

import asyncio
import csv
import os
import socket
import threading
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO
from uuid import uuid4

import uvicorn
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models.entities import AuditEvent, Contract, Payment, PaymentStatus, Property, PropertyExpense, Role, User
from app.services.finance import today_in_bogota


async def seed(prefix, password):
    async with SessionLocal() as db:
        hashed = hash_password(password)
        users = [User(email=f"{prefix}-{i}@example.com", full_name=f"Expense user {i}",
                      role=role, password_hash=hashed)
                 for i, role in enumerate((Role.ADMIN, Role.OWNER, Role.OWNER, Role.TENANT))]
        db.add_all(users)
        await db.flush()
        prop = Property(name=prefix, address="Calle de prueba", owner_id=users[1].id)
        db.add(prop)
        db.add_all([Property(name=f"Edificio {prefix} {i:02}", address="Calle de prueba",
                             owner_id=users[1].id) for i in range(11)])
        await db.flush()
        result = prop.id, [(u.id, u.email) for u in users]
        await db.commit()
        return result


async def seed_cash_flow(prop, tenant_id, today):
    start = today.replace(day=1)
    # 05:00 UTC is the first instant of the month in Bogotá.
    boundary = datetime(start.year, start.month, 1, 5, tzinfo=timezone.utc)
    async with SessionLocal() as db:
        contract = Contract(property_id=prop, tenant_id=tenant_id, rent_amount=Decimal("50000.75"),
                            start_date=start - timedelta(days=60), end_date=today + timedelta(days=60))
        db.add(contract)
        await db.flush()
        for instant, status in [(boundary, PaymentStatus.PAID),
                                (boundary - timedelta(seconds=1), PaymentStatus.PAID),
                                (boundary, PaymentStatus.REJECTED)]:
            db.add(Payment(contract_id=contract.id, amount=contract.rent_amount, paid_at=instant,
                           reference=uuid4().hex, external_id=uuid4().hex, status=status))
        await db.commit()


async def cleanup(prop, users):
    async with SessionLocal() as db:
        ids = [uid for uid, _ in users]
        await db.execute(delete(AuditEvent).where(AuditEvent.actor_id.in_(ids)))
        await db.execute(delete(PropertyExpense).where(PropertyExpense.property_id == prop))
        contracts = select(Contract.id).where(Contract.property_id == prop)
        await db.execute(delete(Payment).where(Payment.contract_id.in_(contracts)))
        await db.execute(delete(Contract).where(Contract.property_id == prop))
        await db.execute(delete(Property).where(Property.owner_id == users[1][0]))
        await db.execute(delete(User).where(User.id.in_(ids)))
        await db.commit()


async def audit(expense_id):
    async with SessionLocal() as db:
        return list((await db.scalars(select(AuditEvent.action).where(
            AuditEvent.entity_type == "property_expense", AuditEvent.entity_id == str(expense_id)
        ).order_by(AuditEvent.id))).all())


def check_edge(prop, users, password, pdf):
    from playwright.sync_api import expect, sync_playwright

    server = uvicorn.Server(uvicorn.Config(app, lifespan="off", log_level="error"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        url = f"http://127.0.0.1:{sock.getsockname()[1]}"
        worker = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            assert server.started
            with sync_playwright() as pw:
                browser = pw.chromium.launch(channel="msedge")

                def login(index):
                    page = browser.new_page()
                    page.route("**/*", lambda route: route.continue_()
                               if route.request.url.startswith(url + "/") else route.abort())
                    page.goto(url)
                    page.fill("#email", users[index][1])
                    page.fill("#password", password)
                    page.locator("#login-form button").first.click()
                    expect(page.locator("#overview")).to_be_visible()
                    if index != 3:
                        page.click('[aria-controls="expenses"]', timeout=15000)
                        page.select_option("#expense-property", str(prop), timeout=15000)
                    return page

                admin = login(0)
                banner = admin.locator("#app > nav")
                assert banner.bounding_box()["y"] == 0
                assert "radial-gradient" in banner.evaluate("e => getComputedStyle(e).backgroundImage")
                ids = admin.locator("#expense-property option").evaluate_all(
                    "els => els.slice(1, 3).map(e => e.value)")
                assert len(ids) == 2
                admin.select_option("#expense-property", ids)
                admin.click("#cash-refresh")
                expect(admin.locator("#comparison tbody tr")).to_have_count(2)
                admin.select_option("#expense-property", "")
                admin.click("#cash-refresh")
                expect(admin.locator("#comparison tbody tr")).to_have_count(
                    admin.locator("#expense-property option").count() - 1)
                admin.select_option("#expense-property", str(prop))
                admin.click('[aria-controls="property-module"]')
                expect(admin.locator("#expenses")).to_be_hidden()
                prefix = users[0][1].split("-")[0]
                admin.fill("#property-search", f"Edificio {prefix}")
                expect(admin.locator(".property-entry")).to_have_count(10)
                admin.click("#property-next")
                expect(admin.locator(".property-entry")).to_have_count(1)
                admin.click(".property-entry summary")
                expect(admin.locator(".property-detail")).to_contain_text("Editar")
                admin.fill("#property-search", prefix)
                expect(admin.locator("#property-prev")).to_be_disabled()
                admin.fill("#property-search", "Expense user 3")
                admin.locator(".property-entry summary").filter(has_text=prefix).first.click()
                expect(admin.locator(".property-detail")).to_contain_text("Inquilino: Expense user 3")
                admin.locator(".property-detail").get_by_text("Editar").click()
                admin.fill("#property-area_m2", "78.5")
                admin.fill("#property-bedrooms", "3")
                admin.click("#property-form [type=submit]")
                expect(admin.locator("#property-editor")).to_be_hidden()
                admin.locator(".property-entry summary").filter(has_text=prefix).first.click()
                expect(admin.locator(".property-detail")).to_contain_text("78,5 m²")
                admin.click('[aria-controls="contract-module"]')
                expect(admin.locator("#contracts-list")).to_contain_text(prefix)
                admin.click('[aria-controls="expenses"]')
                admin.click("#expense-new")
                admin.fill("#expense-form [name=concept]", "Pintura")
                admin.fill("#expense-form [name=amount]", "32000.25")
                admin.set_input_files("#expense-form [name=receipt]",
                                      {"name": "test.pdf", "mimeType": "application/pdf", "buffer": pdf})
                admin.click("#expense-form [type=submit]")
                expect(admin.locator("#expense-list")).to_contain_text("Pintura")
                expect(admin.locator("#expense-total")).to_contain_text("32.000,25")
                owner = login(1)
                expect(owner.locator("#cash-stats .stat").last).to_contain_text("18.000,50")
                expect(owner.locator("#cash-detail tbody tr")).to_have_count(2)
                with owner.expect_download(timeout=10000) as export:
                    owner.click("#cash-export")
                with export.value.path().open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.reader(stream, delimiter=";"))
                assert rows[0][3] == str(prop)
                assert rows[-2][4:] == ["50000,75", "32000,25"]
                assert rows[-1][4] == "18000,50"
                assert any(row[3] == "Pintura" and row[5] == "32000,25" for row in rows)
                expect(owner.locator("#app > nav header")).to_be_visible()
                assert owner.locator(".brand-mark").bounding_box()["width"] >= 60
                owner.fill("#cash-from", "2099-01")
                owner.fill("#cash-to", "2099-02")
                expect(owner.locator("#comparison tbody tr")).to_have_count(2)
                owner.locator("#comparison button").first.click()
                expect(owner.locator("#monthly-title")).to_contain_text("2099-01")
                owner.fill("#cash-to", "2099-01")
                expect(owner.locator("#cash-status")).to_contain_text("Sin movimientos")
                for selector in ("#cash-from", "#cash-to"):
                    owner.fill(selector, today_in_bogota().strftime("%Y-%m"))
                expect(owner.locator("#expense-new")).to_be_hidden()
                expect(owner.locator("#expense-list button")).to_have_count(0)
                with owner.expect_download(timeout=10000) as download:
                    owner.locator("#expense-list a").first.click()
                assert download.value.path().read_bytes() == pdf
                admin.on("dialog", lambda dialog: dialog.accept("Registro duplicado"))
                admin.locator("#expense-list button").first.click()
                expect(admin.locator("#expense-list")).to_contain_text("Registro duplicado")
                expect(admin.locator("#expense-total")).to_contain_text("0,00")
                expect(admin.locator("#cash-stats .stat").last).to_contain_text("50.000,75")
                owner.set_viewport_size({"width": 390, "height": 844})
                owner.select_option("#module-select", "property-module")
                expect(owner.locator("#property-module")).to_be_visible()
                owner.locator(".property-entry summary").first.click()
                expect(owner.locator(".property-detail")).to_be_visible()
                expect(owner.locator(".property-detail button")).to_have_count(0)
                assert owner.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                tenant = login(3)
                tenant.click('[aria-controls="tenant-module"]')
                expect(tenant.locator("#tenant-module")).to_be_visible()
                expect(tenant.locator('[aria-controls="expenses"]')).to_be_hidden()
                expect(tenant.locator('[aria-controls="property-module"]')).to_be_hidden()
                browser.close()
        finally:
            server.should_exit = True
            worker.join(timeout=5)


def test_expense_lifecycle():
    password = uuid4().hex
    prop, users = asyncio.run(seed(uuid4().hex, password))
    try:
        client = TestClient(app)

        def login(user):
            response = client.post("/api/auth/login", json={"email": user[1], "password": password})
            assert response.status_code == 200
            return {"Authorization": "Bearer " + response.json()["access_token"]}

        admin, owner, other, tenant = map(login, users)
        path = f"/api/properties/{prop}/expenses"
        today = today_in_bogota()
        asyncio.run(seed_cash_flow(prop, users[3][0], today))
        url = f"/api/properties/{prop}"
        assert client.put(url, headers=admin, json={"features": {"area_m2": -1}}).status_code == 422
        assert client.put(url, headers=admin, json={"features": {"parking": 0}}).status_code == 200
        details = client.get(url, headers=owner).json()
        assert details["tenant"]["name"] == "Expense user 3" and details["features"]["parking"] == 0
        assert client.get(url, headers=other).status_code == 404
        cash = f"/api/finance/properties/{prop}/cash-flow"
        period = f"?year={today.year}&month={today.month}"
        assert client.get(cash + period, headers=tenant).status_code == 403
        assert client.get(cash + period, headers=other).status_code == 404
        previous = today.replace(day=1) - timedelta(days=1)
        prior = client.get(cash + f"?year={previous.year}&month={previous.month}", headers=owner).json()
        assert prior["income"] == "50000.75" and prior["items"][0]["day"] == previous.isoformat()
        data = dict(concept="Agua", amount="120.55", paid_on=today.isoformat())
        buffer = BytesIO()
        canvas = Canvas(buffer)
        canvas.drawString(50, 50, "Prueba")
        canvas.save()
        pdf = buffer.getvalue()
        assert client.post(path, headers=owner, data=data).status_code == 403
        assert client.get(path + period, headers=tenant).status_code == 403
        assert client.get(path + period, headers=other).status_code == 404
        assert client.post(path, headers=admin, data={**data, "amount": "-1"}).status_code == 422
        assert client.post(path, headers=admin, data=data, files={"receipt": ("a.pdf", b"bad")}).status_code == 422
        created = client.post(path, headers=admin, data=data, files={"receipt": ("a.pdf", pdf)})
        assert created.status_code == 201, created.text
        expense_id = created.json()["id"]
        item = f"{path}/{expense_id}"
        assert client.get(path + period, headers=owner).json()["total"] == "120.55"
        report = client.get(cash + period, headers=admin).json()
        assert report["income"] == "50000.75" and report["expense"] == "120.55"
        assert report["net"] == "49880.20" and len(report["items"]) == 2
        assert client.get(path + "?year=2099&month=1", headers=admin).json()["items"] == []
        assert client.get(item + "/receipt", headers=owner).content == pdf
        assert client.get(item + "/receipt", headers=other).status_code == 404
        reason = {"reason": "Corrección"}
        assert client.post(item + "/void", headers=owner, data=reason).status_code == 403
        assert client.post(item + "/void", headers=admin, data=reason).status_code == 200
        assert client.post(item + "/void", headers=admin, data=reason).status_code == 409
        summary = client.get(path + period, headers=owner).json()
        assert summary["total"] == "0.00" and summary["items"][0]["void_reason"] == "Corrección"
        assert asyncio.run(audit(expense_id)) == ["expense.created", "expense.voided"]
        assert client.get(cash + period, headers=owner).json()["net"] == "50000.75"
        if os.getenv("PHASE6_EDGE") == "1" or os.getenv("PHASE7_EDGE") == "1":
            check_edge(prop, users, password, pdf)
    finally:
        asyncio.run(cleanup(prop, users))
