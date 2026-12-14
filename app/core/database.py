from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.pool import NullPool
from app.core.config import settings
from app.core.test_db_safety import reject_original_local_database, require_patch009_test_database
import os

engine_options = {"pool_pre_ping": True}
# The local production-like database is protected even when a caller forgets to
# enable test mode. Test and local web scripts must provide the isolated URL.
reject_original_local_database(settings.database_url)
if os.environ.get("PATCH009_TEST_MODE") == "1":
    # This check runs before engine creation, so .env cannot redirect test code
    # to the original local database.
    require_patch009_test_database(os.environ.get("DATABASE_URL"))
    # TestClient and synchronous fixtures may use separate event loops on
    # Windows. Avoid retaining asyncpg connections across those loops.
    engine_options["poolclass"] = NullPool

engine = create_async_engine(settings.database_url, **engine_options)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

async def get_db():
    async with SessionLocal() as session:
        yield session
