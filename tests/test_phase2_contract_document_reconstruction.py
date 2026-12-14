from datetime import date
from decimal import Decimal
from types import SimpleNamespace
import asyncio

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.dependencies import current_user
from app.models.entities import Role, AuditEvent
from app.routers import contract_reconstruction


class FakeReconstructionSession:
    def __init__(self, contract, records):
        self.contract = contract
        self.records = records
        self.added = []
        self.committed = False
        self.rolled_back = False

    async def scalar(self, statement):
        return self.contract

    async def scalars(self, statement):
        class EmptyRows:
            @staticmethod
            def all():
                return []

        return EmptyRows()

    async def get(self, model, key):
        return self.records.get((model.__name__, key))

    def add(self, item):
        self.added.append(item)

    async def commit(self):
        self.committed = True

    async def rollback(self):
        self.rolled_back = True


def test_reconstruction_endpoint_generates_audited_historical_pdf(monkeypatch, tmp_path):
    from app.models.entities import Contract, Property, User

    contract = SimpleNamespace(
        id=31, property_id=4, tenant_id=8, document_path=None,
        start_date=date(2026, 12, 1), end_date=date(2027, 11, 30),
        rent_amount=Decimal("1500000"), payment_day=5, grace_days=5,
        late_fee_enabled=False, late_fee_type="fixed", late_fee_value=Decimal("0"),
        document_generated_at=None,
    )
    prop = SimpleNamespace(id=4, owner_id=5, name="Apto 4", address="Calle 1")
    owner = SimpleNamespace(id=5, full_name="Propietario", email="o@test.com", phone=None, is_active=True, report_email=None, report_email_verified_at=None)
    tenant = SimpleNamespace(id=8, full_name="Inquilino", email="t@test.com", phone=None, is_active=True, report_email=None, report_email_verified_at=None)
    session = FakeReconstructionSession(
        contract,
        {("Property", 4): prop, ("User", 5): owner, ("User", 8): tenant},
    )
    actor = SimpleNamespace(id=1, role=Role.SUPER_ADMIN)

    monkeypatch.setattr(
        contract_reconstruction,
        "generate_contract_document",
        lambda *args, **kwargs: str(tmp_path / "reconstructed.pdf"),
    )
    app = FastAPI()
    app.include_router(contract_reconstruction.router)

    async def db_override():
        yield session

    async def user_override():
        return actor

    app.dependency_overrides[get_db] = db_override
    app.dependency_overrides[current_user] = user_override

    with TestClient(app) as client:
        response = client.post("/api/contracts/31/reconstruct-document")

    assert response.status_code == 200
    assert response.json()["document_available"] is True
    assert contract.document_path == str(tmp_path / "reconstructed.pdf")
    assert session.committed is True
    event = next(item for item in session.added if isinstance(item, AuditEvent))
    assert event.action == "contract.document_reconstructed"
    assert event.details["source"] == "current_database_records"
    assert event.details["historical_original"] is False
