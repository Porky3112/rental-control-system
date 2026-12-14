import pytest

from app.core.test_db_safety import (
    UnsafeDatabaseTarget,
    reject_original_local_database,
    require_patch009_test_database,
)


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+asyncpg://user:secret@localhost:5432/alquileres",
        "postgresql+asyncpg://user:secret@127.0.0.1:5432/alquileres",
        "postgresql+asyncpg://user:secret@127.0.0.1:55432/other_db",
        "postgresql+asyncpg://user:secret@example.test:55432/alquileres_test",
        "not-a-database-url",
        None,
    ],
)
def test_test_database_guard_rejects_every_non_allowlisted_target(url):
    with pytest.raises(UnsafeDatabaseTarget):
        require_patch009_test_database(url)


def test_test_database_guard_accepts_only_the_isolated_target():
    require_patch009_test_database(
        "postgresql+asyncpg://user:secret@127.0.0.1:55432/alquileres_test"
    )


@pytest.mark.parametrize(
    "url",
    [
        "postgresql+asyncpg://user:secret@localhost:5432/alquileres",
        "postgresql+asyncpg://user:secret@127.0.0.1:5432/alquileres",
        "postgresql+asyncpg://user:secret@[::1]:5432/alquileres",
    ],
)
def test_alembic_guard_rejects_the_protected_original_target(url):
    with pytest.raises(UnsafeDatabaseTarget):
        reject_original_local_database(url)


def test_guard_errors_never_include_credentials():
    with pytest.raises(UnsafeDatabaseTarget) as error:
        require_patch009_test_database(
            "postgresql+asyncpg://private_user:private_password@localhost:5432/alquileres"
        )
    assert "private_user" not in str(error.value)
    assert "private_password" not in str(error.value)
