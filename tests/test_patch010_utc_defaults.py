from datetime import timedelta

import pytest

from app.models.entities import AuditEvent, Notification, Payment, Property, User


@pytest.mark.parametrize("model", [User, Property, Payment, AuditEvent, Notification])
def test_created_at_default_is_timezone_aware_utc(model):
    default = model.__table__.c.created_at.default

    assert default is not None
    created_at = default.arg(None)
    assert created_at.tzinfo is not None
    assert created_at.utcoffset() == timedelta(0)
