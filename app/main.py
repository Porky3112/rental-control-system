from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from sqlalchemy import select
from app.core.config import settings
from app.core.database import engine, SessionLocal
from app.core.security import hash_password
from app.models.entities import Base, User, Role
from app.routers import auth, admin, payments
from app.services.scheduler import start_scheduler, stop_scheduler

@asynccontextmanager
async def lifespan(app:FastAPI):
    Path(settings.upload_dir).mkdir(parents=True,exist_ok=True); Path(settings.receipt_dir).mkdir(parents=True,exist_ok=True)
    # Convenient local bootstrap. In production, change credentials immediately.
    async with engine.begin() as conn: await conn.run_sync(Base.metadata.create_all)
    async with SessionLocal() as db:
        existing=await db.scalar(select(User).where(User.email==settings.bootstrap_admin_email))
        if not existing:
            db.add(User(email=settings.bootstrap_admin_email,full_name="Administrador principal",password_hash=hash_password(settings.bootstrap_admin_password),role=Role.SUPER_ADMIN)); await db.commit()
    start_scheduler(); yield; stop_scheduler(); await engine.dispose()
app=FastAPI(title=settings.app_name,version="1.0.0",lifespan=lifespan)
app.include_router(auth.router); app.include_router(admin.router); app.include_router(payments.router)
app.mount("/static",StaticFiles(directory="app/static"),name="static")
@app.get("/",include_in_schema=False)
async def home(): return FileResponse("app/static/index.html")
@app.get("/health")
async def health(): return {"status":"ok"}
