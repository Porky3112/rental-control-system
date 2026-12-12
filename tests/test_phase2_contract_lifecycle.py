from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.models.entities import AuditEvent, Contract
from app.routers.contracts import terminate_contract, update_contract
from app.schemas import ContractTermination, ContractUpdate


class FakeSession:
    def __init__(self, contract):
        self.contract = contract
        self.scalar_calls = 0
        self.added = []
        self.committed = False
        self.refreshed = None

    async def scalar(self, statement):
        self.scalar_calls += 1
        if self.scalar_calls == 1:
            return self.contract
        return self.contract.property_id

    def add(self, item):
        self.added.append(item)

    async def commit(self):
        self.committed = True

    async def refresh(self, item):
        self.refreshed = item



def make_contract(active=True):
    return Contract(
        id=91,
        property_id=4,
        tenant_id=8,
        start_date=date(2027, 1, 1),
        end_date=date(2027, 12, 31),
        rent_amount=Decimal("1500000.00"),
        payment_day=5,
        grace_days=3,
        late_fee_enabled=False,
        late_fee_type="fixed",
        late_fee_value=Decimal("0.00"),
        active=active,
    )


def test_contract_update_changes_terms_and_audits_before_after():
    contract = make_contract()
    db = FakeSession(contract)
    actor = SimpleNamespace(id=2)
    data = ContractUpdate(rent_amount=Decimal("1650000.00"), payment_day=10)

    result = pytest.run(asyncio=True) if False else None
    import asyncio
    response = asyncio.run(update_contract(91, data, db, actor))

    assert response["rent_amount"] == "1650000.00"
    assert response["payment_day"] == 10
    assert db.committed is True
    audit = next(item for item in db.added if isinstance(item, AuditEvent))
    assert audit.action == "contract.updated"
    assert audit.details["before"]["rent_amount"] == "1500000.00"
    assert audit.details["after"]["rent_amount"] == "1650000.00"


def test_contract_update_rejects_end_date_before_start_date():
    contract = make_contract()
    db = FakeSession(contract)
    data = ContractUpdate(end_date=date(2026, 12, 31))
    import asyncio
    with pytest.raises(HTTPException) as error:
        asyncio.run(update_contract(91, data, db, SimpleNamespace(id=2)))
    assert error.value.status_code == 422
    assert db.committed is False


def test_contract_update_rejects_terminated_contract():
    db = FakeSession(make_contract(active=False))
    import asyncio
    with pytest.raises(HTTPException) as error:
        asyncio.run(update_contract(91, ContractUpdate(payment_day=12), db, SimpleNamespace(id=2)))
    assert error.value.status_code == 409


def test_contract_termination_records_date_reason_and_audit():
    contract = make_contract()
    db = FakeSession(contract)
    actor = SimpleNamespace(id=2)
    import asyncio
    response = asyncio.run(terminate_contract(91, ContractTermination(reason="Acuerdo entre las partes"), db, actor))

    assert response["active"] is False
    assert response["termination_reason"] == "Acuerdo entre las partes"
    assert datetime.fromisoformat(response["terminated_at"]).tzinfo is not None
    assert contract.terminated_at is not None
    assert contract.active is False
    assert db.committed is True
    audit = next(item for item in db.added if isinstance(item, AuditEvent))
    assert audit.action == "contract.terminated"
    assert audit.details["after"]["reason"] == "Acuerdo entre las partes"


def test_contract_termination_rejects_already_terminated_contract():
    db = FakeSession(make_contract(active=False))
    import asyncio
    with pytest.raises(HTTPException) as error:
        asyncio.run(terminate_contract(91, ContractTermination(reason="Acuerdo entre las partes"), db, SimpleNamespace(id=2)))
    assert error.value.status_code == 409
    assert db.committed is False


def test_contract_update_schema_rejects_empty_or_null_updates():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ContractUpdate()
    with pytest.raises(ValidationError):
        ContractUpdate(payment_day=None)


def test_termination_reason_is_required_and_normalized():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ContractTermination(reason="  no  ")
    assert ContractTermination(reason="  Acuerdo formal  ").reason == "Acuerdo formal"
