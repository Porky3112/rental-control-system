from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.routers.property_admin import IdentityUpdate


def test_identity_update_normalizes_type_and_number():
    data = IdentityUpdate(identity_type=" cc ", identity_number=" 123456789 ")
    assert data.identity_type == "CC"
    assert data.identity_number == "123456789"


@pytest.mark.parametrize("identity_type", ["", "DNI_INVALIDO", "cc-personal"])
def test_identity_update_rejects_unsupported_type(identity_type):
    with pytest.raises(ValidationError):
        IdentityUpdate(identity_type=identity_type, identity_number="123456")


def test_identity_update_rejects_short_number():
    with pytest.raises(ValidationError):
        IdentityUpdate(identity_type="CC", identity_number="12")
