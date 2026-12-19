from types import SimpleNamespace

import pytest

from app.models.entities import Role
from app.routers.property_admin import _mask_identity, _user_payload


def test_identity_mask_never_exposes_full_number():
    assert _mask_identity("1234567890") == "***7890"
    assert _mask_identity(None) is None


def test_user_payload_contains_only_masked_identity():
    user = SimpleNamespace(
        id=7, full_name="Ana", email="ana@example.com", phone=None,
        role=Role.OWNER, is_active=True, identity_type="CC",
        identity_number="1234567890", created_at=None,
    )
    payload = _user_payload(user)
    assert payload["identity_number_masked"] == "***7890"
    assert "identity_number" not in payload
    assert "1234567890" not in repr(payload)


def test_user_payload_marks_missing_identity_without_leaking_value():
    user = SimpleNamespace(
        id=8, full_name="Luis", email="luis@example.com", phone=None,
        role=Role.TENANT, is_active=True, identity_type=None,
        identity_number=None, created_at=None,
    )
    payload = _user_payload(user)
    assert payload["has_identity"] is False
    assert payload["identity_number_masked"] is None


from pydantic import ValidationError
from app.schemas import UserCreate


def test_user_create_requires_identity_type_and_number_together():
    with pytest.raises(ValidationError):
        UserCreate(whatsapp="+573000000001", email="ana@example.com", full_name="Ana Test",
                   password="SecurePassword123", role=Role.OWNER,
                   identity_type="CC")


def test_user_create_rejects_identity_for_admin_roles():
    with pytest.raises(ValidationError):
        UserCreate(whatsapp="+573000000001", email="admin@example.com", full_name="Admin Test",
                   password="SecurePassword123", role=Role.ADMIN,
                   identity_type="CC", identity_number="123456789")


from app.routers.contracts import _safe_audit_details


def test_legacy_contract_audit_paths_are_removed_recursively():
    details = {
        "document_path": "C:/private/contracts/1.pdf",
        "versions": [
            {"previous_document_path": "C:/private/contracts/0.pdf",
             "document_available": True}
        ],
        "rent": "1500000",
    }
    safe = _safe_audit_details(details)
    assert safe == {
        "versions": [{"document_available": True}],
        "rent": "1500000",
    }
    assert "C:/private" not in repr(safe)
