"""Fail-closed URL checks for PATCH 009 test and migration workflows."""

from urllib.parse import unquote, urlsplit


TEST_DB_HOST = "127.0.0.1"
TEST_DB_PORT = 55432
TEST_DB_NAME = "alquileres_test"


class UnsafeDatabaseTarget(RuntimeError):
    """Raised when a test workflow is not pointed at the isolated database."""


def _target(database_url: str):
    if not database_url:
        return None
    try:
        parsed = urlsplit(database_url)
        host = parsed.hostname
        port = parsed.port
        database = unquote(parsed.path.lstrip("/"))
    except (TypeError, ValueError):
        return None
    return parsed.scheme, host, port, database


def require_patch009_test_database(database_url: str | None) -> None:
    """Require the one approved local PostgreSQL endpoint without echoing URL."""
    target = _target(database_url or "")
    if target is None:
        raise UnsafeDatabaseTarget(
            "PATCH 009 validation requires an explicit PostgreSQL test URL. "
            "Use scripts/run_patch009_integration.ps1."
        )
    scheme, host, port, database = target
    if (
        not scheme.startswith("postgresql")
        or host != TEST_DB_HOST
        or port != TEST_DB_PORT
        or database != TEST_DB_NAME
    ):
        raise UnsafeDatabaseTarget(
            "Database target rejected. PATCH 009 tests may use only "
            "127.0.0.1:55432/alquileres_test. Credentials are not displayed."
        )


def reject_original_local_database(database_url: str | None) -> None:
    """Block Alembic from targeting this project's protected local database."""
    target = _target(database_url or "")
    if target is None:
        return
    _, host, port, database = target
    if host in {"localhost", "127.0.0.1", "::1"} and port in {None, 5432} and database == "alquileres":
        raise UnsafeDatabaseTarget(
            "Refusing to connect to the protected original database "
            "from a local development or migration workflow."
        )
