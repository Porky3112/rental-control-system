import pytest
from pydantic import ValidationError

from app.schemas import PropertyUpdate


def test_property_update_accepts_partial_changes():
    data = PropertyUpdate(name="  Casa Central  ")
    assert data.model_dump(exclude_unset=True) == {"name": "Casa Central"}


def test_property_update_accepts_owner_and_nullable_description():
    data = PropertyUpdate(owner_id=12, description=None)
    assert data.model_dump(exclude_unset=True) == {"owner_id": 12, "description": None}


@pytest.mark.parametrize("payload", [{}, {"name": None}, {"address": None}, {"owner_id": None}])
def test_property_update_rejects_empty_or_null_required_fields(payload):
    with pytest.raises(ValidationError):
        PropertyUpdate(**payload)


@pytest.mark.parametrize("payload", [{"name": " "}, {"name": "A"}, {"address": "123"}])
def test_property_update_rejects_invalid_text(payload):
    with pytest.raises(ValidationError):
        PropertyUpdate(**payload)


def test_property_update_rejects_non_positive_owner():
    with pytest.raises(ValidationError):
        PropertyUpdate(owner_id=0)
