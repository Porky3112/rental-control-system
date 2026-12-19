from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator, EmailStr
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import require_roles
from app.models.entities import AuditEvent, Contract, Property, Role, User
from app.core.security import hash_password

router = APIRouter(prefix="/api", tags=["Administración"])
admin = require_roles(Role.SUPER_ADMIN, Role.ADMIN)
super_admin = require_roles(Role.SUPER_ADMIN)
ALLOWED_IDENTITY_TYPES = {"CC", "CE", "NIT", "PASSPORT", "OTHER"}
MANAGED_ROLES = {Role.OWNER, Role.TENANT, Role.ADMIN, Role.SUPER_ADMIN}


def _mask_identity(number: str | None) -> str | None:
    if not number:
        return None
    return f"***{number[-4:]}"


def _user_payload(user: User) -> dict:
    return {
        "id": user.id, "full_name": user.full_name, "email": user.email,
        "whatsapp": getattr(user, "whatsapp", None), "phone": user.phone, "role": user.role.value, "is_active": user.is_active,
        "identity_type": getattr(user, "identity_type", None),
        "identity_number_masked": _mask_identity(getattr(user, "identity_number", None)),
        "has_identity": bool(getattr(user, "identity_number", None)),
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


class IdentityUpdate(BaseModel):
    identity_type: str = Field(min_length=2, max_length=20)
    identity_number: str = Field(min_length=3, max_length=40)

    @field_validator("identity_type", "identity_number")
    @classmethod
    def normalize_values(cls, value):
        return value.strip().upper()

    @model_validator(mode="after")
    def validate_identity(self):
        if self.identity_type not in ALLOWED_IDENTITY_TYPES:
            raise ValueError("Tipo permitido: CC, CE, NIT, PASSPORT u OTHER")
        if len(self.identity_number) < 3:
            raise ValueError("El documento debe contener al menos 3 caracteres")
        return self


class UserUpdate(BaseModel):
    whatsapp: str | None = Field(default=None, pattern=r"^\+[1-9][0-9]{7,14}$")
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=40)

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value):
        return value.strip()

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).strip().lower()


class UserStatusUpdate(BaseModel):
    is_active: bool


@router.get("/users")
async def list_users(
    role: str | None = None,
    status: str = "all",
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    statement = select(User).where(User.role.in_(
        {Role.OWNER, Role.TENANT} if actor.role == Role.ADMIN else MANAGED_ROLES
    ))
    if role:
        try:
            requested_role = Role(role)
        except ValueError:
            raise HTTPException(422, "Rol no válido")
        if actor.role == Role.ADMIN and requested_role not in {Role.OWNER, Role.TENANT}:
            raise HTTPException(403, "No tiene permisos para consultar cuentas administrativas")
        statement = statement.where(User.role == requested_role)
    if status == "active":
        statement = statement.where(User.is_active.is_(True))
    elif status == "inactive":
        statement = statement.where(User.is_active.is_(False))
    elif status != "all":
        raise HTTPException(422, "Filtro de estado no válido")
    rows = (await db.scalars(statement.order_by(User.full_name.asc(), User.id.asc()).limit(500))).all()
    return [_user_payload(user) for user in rows]


@router.get("/users/owners")
async def list_owners(db: AsyncSession = Depends(get_db), actor: User = Depends(admin)):
    rows = (await db.scalars(
        select(User).where(User.role == Role.OWNER)
        .order_by(User.full_name.asc(), User.id.asc()).limit(500)
    )).all()
    return [{
        "id": user.id, "full_name": user.full_name, "email": user.email,
        "is_active": user.is_active, "identity_type": getattr(user, "identity_type", None),
        "identity_number_masked": _mask_identity(getattr(user, "identity_number", None)),
    } for user in rows]


@router.get("/users/tenants")
async def list_tenants(db: AsyncSession = Depends(get_db), actor: User = Depends(admin)):
    rows = (await db.scalars(
        select(User).where(User.role == Role.TENANT, User.is_active.is_(True))
        .order_by(User.full_name.asc(), User.id.asc()).limit(500)
    )).all()
    return [{
        "id": user.id, "full_name": user.full_name, "email": user.email,
        "phone": user.phone, "identity_type": user.identity_type,
        "identity_number_masked": _mask_identity(user.identity_number),
    } for user in rows]


@router.put("/users/{user_id}")
async def update_user(
    user_id: int, data: UserUpdate, db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    user = await db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(404, "Usuario no encontrado")
    if actor.role == Role.ADMIN and user.role not in {Role.OWNER, Role.TENANT}:
        raise HTTPException(403, "Solo SUPER_ADMIN puede editar cuentas administrativas")
    duplicate = await db.scalar(select(User.id).where(User.email == data.email, User.id != user_id))
    if duplicate:
        raise HTTPException(409, "El correo ya está registrado")
    before = {"full_name": user.full_name, "email": user.email, "phone": user.phone}
    user.full_name, user.email, user.phone = data.full_name, str(data.email), data.phone
    if "whatsapp" in data.model_fields_set:
        before["whatsapp"] = getattr(user, "whatsapp", None)
        if before["whatsapp"] != data.whatsapp:
            user.delivery_preference = "email"
        user.whatsapp = data.whatsapp
    db.add(AuditEvent(actor_id=actor.id, entity_type="user", entity_id=str(user.id),
        action="user.updated", details={"before": before,
        "after": {key: getattr(user, key) for key in before}}))
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "El correo ya está registrado") from exc
    await db.refresh(user)
    return _user_payload(user)


@router.patch("/users/{user_id}/identity")
async def update_user_identity(
    user_id: int, data: IdentityUpdate, db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    user = await db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(404, "Usuario no encontrado")
    if user.role not in {Role.OWNER, Role.TENANT}:
        raise HTTPException(409, "Solo se puede registrar identificación de propietarios e inquilinos")
    before_type = user.identity_type
    before_masked = _mask_identity(user.identity_number)
    user.identity_type, user.identity_number = data.identity_type, data.identity_number
    db.add(AuditEvent(actor_id=actor.id, entity_type="user", entity_id=str(user.id),
        action="user.identity_updated", details={
            "before": {"identity_type": before_type, "identity_number_masked": before_masked},
            "after": {"identity_type": data.identity_type,
                      "identity_number_masked": _mask_identity(data.identity_number)},
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }))
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "Ese tipo y número de documento ya están registrados") from exc
    await db.refresh(user)
    return {"id": user.id, "identity_type": user.identity_type,
            "identity_number_masked": _mask_identity(user.identity_number), "has_identity": True}


@router.patch("/users/{user_id}/status")
async def update_user_status(
    user_id: int, data: UserStatusUpdate, db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    user = await db.scalar(select(User).where(User.id == user_id).with_for_update())
    if user is None:
        raise HTTPException(404, "Usuario no encontrado")
    if user.id == actor.id:
        raise HTTPException(409, "No puede cambiar el estado de su propia cuenta")
    if actor.role == Role.ADMIN and user.role not in {Role.OWNER, Role.TENANT}:
        raise HTTPException(403, "Solo SUPER_ADMIN puede cambiar cuentas administrativas")
    if user.is_active == data.is_active:
        return {"id": user.id, "is_active": user.is_active}
    if not data.is_active:
        if user.role == Role.OWNER:
            active_property = await db.scalar(select(Property.id).where(
                Property.owner_id == user.id, Property.is_active.is_(True)).limit(1))
            active_contract = await db.scalar(select(Contract.id).join(
                Property, Contract.property_id == Property.id).where(
                Property.owner_id == user.id, Contract.active.is_(True)).limit(1))
            if active_property is not None or active_contract is not None:
                raise HTTPException(409, "No se puede desactivar un propietario con propiedades activas o contratos vigentes")
        elif user.role == Role.TENANT:
            active_contract = await db.scalar(select(Contract.id).where(
                Contract.tenant_id == user.id, Contract.active.is_(True)).limit(1))
            if active_contract is not None:
                raise HTTPException(409, "No se puede desactivar un inquilino con contratos activos")
    before = user.is_active
    user.is_active = data.is_active
    db.add(AuditEvent(actor_id=actor.id, entity_type="user", entity_id=str(user.id),
        action="user.activated" if user.is_active else "user.deactivated",
        details={"before": before, "after": user.is_active}))
    await db.commit()
    await db.refresh(user)
    return {"id": user.id, "is_active": user.is_active}
