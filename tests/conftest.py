"""Protect every pytest process before test modules import the application."""

import os

from app.core.test_db_safety import require_patch009_test_database


if os.environ.get("PATCH009_TEST_MODE") != "1":
    raise RuntimeError(
        "pytest is locked to PATCH 009's isolated database. "
        "Run scripts/run_patch009_integration.ps1."
    )

require_patch009_test_database(os.environ.get("DATABASE_URL"))
