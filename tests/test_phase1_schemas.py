from datetime import datetime
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas import ContractCreate, PaymentCreate, UserCreate
from app.models.entities import Role


def test_user_email_is_normalized():
    data = UserCreate(
        email="  PERSON@Example.com ",
        full_name=" Persona Ejemplo ",
        password="Strong-password-123!",
        role=Role.TENANT, whatsapp="+573000000001",
    )
    assert data.email == "person@example.com"
    assert data.full_name == "Persona Ejemplo"


def test_contract_rejects_invalid_dates():
    with pytest.raises(ValidationError):
        ContractCreate(
            property_id=1,
            tenant_id=2,
            start_date="2026-12-10",
            end_date="2026-12-10",
            rent_amount=Decimal("1000000"),
            payment_day=5,
        )


def test_contract_rejects_invalid_late_fee_type():
    with pytest.raises(ValidationError):
        ContractCreate(
            property_id=1,
            tenant_id=2,
            start_date="2026-01-01",
            end_date="2026-12-31",
            rent_amount=Decimal("1000000"),
            payment_day=5,
            late_fee_type="random",
        )


def test_payment_requires_timezone():
    with pytest.raises(ValidationError):
        PaymentCreate(
            contract_id=1,
            amount=Decimal("100000"),
            paid_at=datetime(2026, 12, 10, 10, 0),
            reference="ABC-123",
        )
