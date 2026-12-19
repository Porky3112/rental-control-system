import secrets
from typing import Literal
from pydantic import BaseModel
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.config import settings
from app.dependencies import current_user
from app.core.security import create_access_token, verify_password
from app.models.entities import OutboundEmail, User
from app.schemas import LoginIn, ReportEmailUpdate, ReportEmailVerify, TokenOut
from app.services.email_notifications import (
    delivery_is_configured,
    enqueue_email,
    verification_digest,
)

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


async def _authenticate_user(email: str, password: str, db: AsyncSession) -> User:
    """Validate credentials shared by the web JSON login and Swagger OAuth2 flow."""
    normalized_email = email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if (
        user is None
        or not user.is_active
        or not verify_password(password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/login", response_model=TokenOut)
async def login(data: LoginIn, db: AsyncSession = Depends(get_db)):
    """Application login: JSON body with email and password."""
    user = await _authenticate_user(data.email, data.password, db)
    return TokenOut(access_token=create_access_token(str(user.id)))


@router.post("/token", response_model=TokenOut)
async def swagger_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Swagger OAuth2 password flow: form fields username and password.

    The OAuth2 `username` field contains the user's email address. This endpoint
    deliberately shares the same credential validation and token creation as
    `/login`, so both entry points issue equivalent access tokens.
    """
    user = await _authenticate_user(form_data.username, form_data.password, db)
    return TokenOut(access_token=create_access_token(str(user.id)))


@router.get("/me")
async def get_current_user_profile(user: User = Depends(current_user)):
    """Return the minimum authenticated profile needed by the web interface."""
    created = user.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "whatsapp": getattr(user, "whatsapp", None),
        "delivery_preference": getattr(user, "delivery_preference", "email"),
        "joined_on": created.astimezone(ZoneInfo("America/Bogota")).date(),
        "role": user.role.value,
        "is_active": user.is_active,
        "report_email": user.report_email,
        "report_email_verified": bool(user.report_email_verified_at),
        "email_delivery_configured": delivery_is_configured(),
    }


@router.put("/me/report-email")
async def update_report_email(
    data: ReportEmailUpdate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    email_address = str(data.email).strip().lower()
    if user.report_email == email_address and user.report_email_verified_at:
        return {
            "report_email": email_address,
            "verified": True,
            "email_delivery_configured": delivery_is_configured(),
        }

    # Pending notifications addressed to the previous, unverified destination
    # must not be delivered after the user changes it.
    await db.execute(
        update(OutboundEmail)
        .where(
            OutboundEmail.status == "pending",
            or_(
                and_(~OutboundEmail.dedupe_key.startswith("wa:"), OutboundEmail.dedupe_key.like(f"%:user:{user.id}")),
                OutboundEmail.dedupe_key.like(f"report-email-verification:user:{user.id}:%"),
            ),
        )
        .values(status="cancelled")
    )
    token = secrets.token_urlsafe(32)
    user.report_email = email_address
    user.report_email_verified_at = None
    user.report_email_verification_hash = verification_digest(token)
    user.report_email_verification_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
    verify_url = f"{settings.public_base_url.rstrip('/')}/#verify_report_email={token}"
    await enqueue_email(
        db,
        recipient=email_address,
        subject="Confirma el correo para recibir reportes",
        body=(
            "Solicitaste recibir avisos y reportes de Control de Alquileres en esta dirección. "
            "Confirma el correo abriendo este enlace, válido por 30 minutos:\n\n"
            f"{verify_url}\n\nSi no lo solicitaste, ignora este mensaje."
        ),
        dedupe_key=f"report-email-verification:user:{user.id}:{user.report_email_verification_hash}",
    )
    await db.commit()
    return {
        "report_email": email_address,
        "verified": False,
        "email_delivery_configured": delivery_is_configured(),
        "message": "Correo guardado. Debes confirmarlo antes de recibir información de alquileres.",
    }


@router.post("/verify-report-email")
async def verify_report_email(
    data: ReportEmailVerify,
    db: AsyncSession = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    user = await db.scalar(
        select(User).where(
            User.report_email_verification_hash == verification_digest(data.token),
            User.report_email_verification_expires_at > now,
            User.is_active.is_(True),
        ).with_for_update()
    )
    if user is None:
        raise HTTPException(400, "El enlace de confirmación no es válido o ya venció")
    user.report_email_verified_at = now
    user.report_email_verification_hash = None
    user.report_email_verification_expires_at = None
    await db.commit()
    return {"verified": True}


class DeliveryChoice(BaseModel):
    channel: Literal["email", "whatsapp", "both"]
    whatsapp: str | None = None


@router.put("/me/delivery")
async def choose_delivery(data: DeliveryChoice, db: AsyncSession = Depends(get_db),
                          user: User = Depends(current_user)):
    await db.refresh(user, with_for_update=True)
    if data.channel != "email" and (not user.whatsapp or data.whatsapp != user.whatsapp):
        raise HTTPException(409, "Confirma con administración tu número de WhatsApp y actualiza la página.")
    user.delivery_preference = data.channel
    await db.commit()
    return {"delivery_preference": data.channel}
