from pydantic import ValidationError
import pytest

from app.schemas import PropertyStatusUpdate


def test_property_status_accepts_true_and_false():
    assert PropertyStatusUpdate(is_active=True).is_active is True
    assert PropertyStatusUpdate(is_active=False).is_active is False


def test_property_status_requires_boolean():
    with pytest.raises(ValidationError):
        PropertyStatusUpdate()
