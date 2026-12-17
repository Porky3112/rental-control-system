"""Expense lifecycle against the protected database and optional real browser."""

import asyncio
import os
import socket
import threading
import time
from io import BytesIO
from uuid import uuid4

import uvicorn
from fastapi.testclient import TestClient
from reportlab.pdfgen.canvas import Canvas
from sqlalchemy import delete, select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.main import app
from app.models.entities import AuditEvent, Property, PropertyExpense, Role, User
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
        await db.flush()
        result = prop.id, [(u.id, u.email) for u in users]
        await db.commit()
        return result


async def cleanup(prop, users):
    async with SessionLocal() as db:
        ids = [uid for uid, _ in users]
        await db.execute(delete(AuditEvent).where(AuditEvent.actor_id.in_(ids)))
        await db.execute(delete(PropertyExpense).where(PropertyExpense.property_id == prop))
        await db.execute(delete(Property).where(Property.id == prop))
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
                    page.select_option("#expense-property", str(prop), timeout=15000)
                    return page

                admin = login(0)
                admin.click("#expense-new")
                admin.fill("#expense-form [name=concept]", "Pintura")
                admin.fill("#expense-form [name=amount]", "32000.25")
                admin.set_input_files("#expense-form [name=receipt]",
                                      {"name": "test.pdf", "mimeType": "application/pdf", "buffer": pdf})
                admin.click("#expense-form [type=submit]")
                expect(admin.locator("#expense-list")).to_contain_text("Pintura")
                expect(admin.locator("#expense-total")).to_contain_text("32.000,25")
                owner = login(1)
                expect(owner.locator("#expense-new")).to_be_hidden()
                expect(owner.locator("#expense-list button")).to_have_count(0)
                with owner.expect_download(timeout=10000) as download:
                    owner.locator("#expense-list a").first.click()
                assert download.value.path().read_bytes() == pdf
                admin.on("dialog", lambda dialog: dialog.accept("Registro duplicado"))
                admin.locator("#expense-list button").first.click()
                expect(admin.locator("#expense-list")).to_contain_text("Registro duplicado")
                expect(admin.locator("#expense-total")).to_contain_text("0,00")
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
        period = f"?year={today.year}&month={today.month}"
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
        if os.getenv("PHASE6_EDGE") == "1":
            check_edge(prop, users, password, pdf)
    finally:
        asyncio.run(cleanup(prop, users))
