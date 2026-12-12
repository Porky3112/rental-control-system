from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.core import config
from app.core.database import get_db
from app.dependencies import current_user
from app.models.entities import Role
from app.routers import contracts as contracts_router
from app.services.contract_documents import generate_contract_document, resolve_contract_document


def sample_records():
    contract = SimpleNamespace(
        id=123,
        start_date=date(2027, 1, 1),
        end_date=date(2027, 12, 31),
        rent_amount=Decimal("1500000.00"),
        payment_day=5,
        grace_days=3,
        late_fee_enabled=True,
        late_fee_type="percent",
        late_fee_value=Decimal("2.50"),
    )
    property_row = SimpleNamespace(name="Apartamento 401", address="Calle 10 # 20-30")
    owner = SimpleNamespace(full_name="Propietario Prueba", email="owner@example.com", phone="3007654321")
    tenant = SimpleNamespace(full_name="Inquilino Prueba", email="tenant@example.com", phone="3001234567")
    return contract, property_row, owner, tenant


def test_contract_pdf_is_generated_and_stored_inside_contract_directory(monkeypatch, tmp_path):
    monkeypatch.setattr(config.settings, "contract_dir", str(tmp_path))
    contract, property_row, owner, tenant = sample_records()

    stored_path = generate_contract_document(contract, property_row, owner, tenant)

    pdf_path = resolve_contract_document(stored_path)
    assert pdf_path.is_file()
    assert pdf_path.read_bytes().startswith(b"%PDF")
    assert pdf_path.parent.parent == tmp_path


def test_contract_document_resolver_rejects_path_outside_storage(monkeypatch, tmp_path):
    root = tmp_path / "contracts"
    root.mkdir()
    outside = tmp_path / "outside.pdf"
    outside.write_bytes(b"%PDF-test")
    monkeypatch.setattr(config.settings, "contract_dir", str(root))

    with pytest.raises(HTTPException) as error:
        resolve_contract_document(str(outside))

    assert error.value.status_code == 404


def test_contract_document_resolver_rejects_missing_file(monkeypatch, tmp_path):
    root = tmp_path / "contracts"
    root.mkdir()
    monkeypatch.setattr(config.settings, "contract_dir", str(root))

    with pytest.raises(HTTPException) as error:
        resolve_contract_document(str(root / "missing.pdf"))

    assert error.value.status_code == 404


class FakeDocumentSession:
    def __init__(self, contract):
        self.contract = contract
        self.statement = None

    async def scalar(self, statement):
        self.statement = statement
        return self.contract


def document_test_client(user, session):
    app = FastAPI()
    app.include_router(contracts_router.router)

    async def override_db():
        yield session

    async def override_user():
        return user

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[current_user] = override_user
    return TestClient(app)


@pytest.mark.parametrize(
    ("role", "user_id", "expected_filter"),
    [
        (Role.OWNER, 5, "properties.owner_id"),
        (Role.TENANT, 8, "contracts.tenant_id"),
    ],
)
def test_authorized_owner_or_tenant_can_download_contract_document(
    monkeypatch, tmp_path, role, user_id, expected_filter
):
    root = tmp_path / "contracts"
    document = root / "123" / "contract.pdf"
    document.parent.mkdir(parents=True)
    document.write_bytes(b"%PDF-test")
    monkeypatch.setattr(config.settings, "contract_dir", str(root))

    contract = SimpleNamespace(id=123, document_path=str(document))
    user = SimpleNamespace(id=user_id, role=role)
    session = FakeDocumentSession(contract)

    with document_test_client(user, session) as client:
        response = client.get("/api/contracts/123/document")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    compiled = str(session.statement.compile(dialect=postgresql.dialect()))
    assert expected_filter in compiled


def test_user_cannot_download_contract_outside_their_visibility(monkeypatch, tmp_path):
    root = tmp_path / "contracts"
    root.mkdir()
    monkeypatch.setattr(config.settings, "contract_dir", str(root))

    user = SimpleNamespace(id=5, role=Role.OWNER)
    session = FakeDocumentSession(None)

    with document_test_client(user, session) as client:
        response = client.get("/api/contracts/123/document")

    assert response.status_code == 404
    compiled = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "properties.owner_id" in compiled


def test_contract_without_document_returns_not_found(monkeypatch, tmp_path):
    root = tmp_path / "contracts"
    root.mkdir()
    monkeypatch.setattr(config.settings, "contract_dir", str(root))

    contract = SimpleNamespace(id=123, document_path=None)
    user = SimpleNamespace(id=8, role=Role.TENANT)
    session = FakeDocumentSession(contract)

    with document_test_client(user, session) as client:
        response = client.get("/api/contracts/123/document")

    assert response.status_code == 404
    compiled = str(session.statement.compile(dialect=postgresql.dialect()))
    assert "contracts.tenant_id" in compiled
