from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text

from app.core.config import settings
from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models.entities import Role, User
from app.routers import admin, auth, contracts, payments, property_admin, contract_reconstruction, obligations, finance
from app.routers import expenses, files, bank_qr
from app.services.scheduler import start_scheduler, stop_scheduler
from app.services.whatsapp import stop as stop_whatsapp


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Schema lifecycle belongs exclusively to Alembic. The application must
    # never create or alter tables implicitly during startup.
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.receipt_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.contract_dir).mkdir(parents=True, exist_ok=True)

    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))

    async with SessionLocal() as db:
        existing = await db.scalar(
            select(User).where(User.email == settings.bootstrap_admin_email.lower())
        )
        if existing is None:
            db.add(
                User(
                    email=settings.bootstrap_admin_email.lower(),
                    full_name="Administrador principal",
                    password_hash=hash_password(settings.bootstrap_admin_password.get_secret_value()),
                    role=Role.SUPER_ADMIN,
                )
            )
            await db.commit()

    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()
        stop_whatsapp()
        await engine.dispose()


app = FastAPI(title=settings.app_name, version="1.1.2", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(contracts.router)
app.include_router(contract_reconstruction.router)
app.include_router(obligations.router)
app.include_router(property_admin.router)
app.include_router(payments.router)
app.include_router(finance.router)
app.include_router(expenses.router)
app.include_router(files.router)
app.include_router(bank_qr.router)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/", include_in_schema=False)
async def home():
    return FileResponse("app/static/index.html")


@app.get("/health")
async def health():
    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "ok"}
