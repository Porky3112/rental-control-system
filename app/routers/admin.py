import base64
from fastapi import Form, Response
from email_validator import EmailNotValidError, validate_email
from app.services.installation import preferences, save_preferences, relay_ready
from io import BytesIO
from datetime import datetime, timezone
from PIL import Image
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from app.core.database import get_db
from app.core.config import settings
from app.dependencies import current_user, require_roles
from app.models.entities import User, Role, Property, Contract, ContractCharge, Payment, PaymentChannel, AlertRule, ChargeConcept, AuditEvent
from app.schemas import UserCreate, PropertyCreate, PropertyUpdate, ContractCreate, ChannelCreate, AlertRuleCreate, PropertyStatusUpdate, ChargeConceptCreate, ChargeConceptUpdate, ContractChargeItem
from app.core.security import hash_password
from app.services.resource_access import property_visibility_statement, contract_visibility_statement
from app.services.property_photos import (
    photo_media_type,
    resolve_registered_photo,
    store_property_photo,
)
from app.services.contract_documents import generate_contract_document
from app.services.email_notifications import enqueue_contract_report

router=APIRouter(prefix="/api",tags=["Administración"])
admin=require_roles(Role.SUPER_ADMIN,Role.ADMIN)

@router.post("/users")
async def create_user(data: UserCreate, db: AsyncSession = Depends(get_db), actor: User = Depends(admin)):
    if actor.role == Role.ADMIN and data.role not in (Role.OWNER, Role.TENANT):
        raise HTTPException(403, "Un administrador solo puede crear propietarios e inquilinos")
    normalized_email = str(data.email).strip().lower()
    if await db.scalar(select(User).where(User.email == normalized_email)):
        raise HTTPException(409, "El correo ya existe")
    user = User(
        email=normalized_email,
        full_name=data.full_name.strip(),
        password_hash=hash_password(data.password),
        role=data.role,
        whatsapp=data.whatsapp,
        phone=data.phone.strip() if data.phone else None,
        identity_type=data.identity_type,
        identity_number=data.identity_number,
    )
    db.add(user)
    try:
        await db.flush()
        db.add(AuditEvent(
            actor_id=actor.id, entity_type="user", entity_id=str(user.id),
            action="user.created",
            details={"email": normalized_email, "role": data.role.value,
                     "identity_type": data.identity_type,
                     "identity_number_masked": (f"***{data.identity_number[-4:]}" if data.identity_number else None)},
        ))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "El correo o documento ya está registrado") from exc
    await db.refresh(user)
    return {"id": user.id, "email": user.email, "role": user.role.value, "is_active": user.is_active}

async def property_details(db, properties):
    occupied = {}
    if properties:
        rows = await db.execute(
            select(Contract.property_id, Contract.id, User.full_name)
            .join(User, Contract.tenant_id == User.id)
            .where(Contract.active.is_(True), Contract.property_id.in_([p.id for p in properties]))
        )
        occupied = {pid: {"contract_id": cid, "name": name} for pid, cid, name in rows}
    return [dict(id=p.id, name=p.name, address=p.address, description=p.description,
                 photos=p.photos, owner_id=p.owner_id, is_active=p.is_active,
                 features=p.features or {}, tenant=occupied.get(p.id)) for p in properties]


@router.get("/properties")
async def list_properties(db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    rows=(await db.scalars(property_visibility_statement(user))).all()
    return await property_details(db, rows)

@router.get("/properties/{property_id}")
async def get_property(property_id:int,db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    statement=property_visibility_statement(user).where(Property.id==property_id)
    prop=await db.scalar(statement)
    if prop is None: raise HTTPException(404,"Propiedad no encontrada")
    return (await property_details(db, [prop]))[0]

@router.post("/properties")
async def create_property(data:PropertyCreate,db:AsyncSession=Depends(get_db),actor:User=Depends(admin)):
    owner=await db.scalar(select(User).where(User.id == data.owner_id).with_for_update())
    if not owner or owner.role != Role.OWNER or not owner.is_active:
        raise HTTPException(400,"El usuario asignado debe ser un propietario activo")
    obj=Property(**data.model_dump()); db.add(obj); await db.flush()
    db.add(AuditEvent(actor_id=actor.id,entity_type="property",entity_id=str(obj.id),action="property.created",details={"name":obj.name,"owner_id":owner.id}))
    await db.commit(); await db.refresh(obj)
    return {"id":obj.id,"name":obj.name,"photos":obj.photos,"is_active":obj.is_active}

@router.put("/properties/{property_id}")
async def update_property(property_id:int,data:PropertyUpdate,db:AsyncSession=Depends(get_db),actor:User=Depends(admin)):
    prop=await db.get(Property,property_id)
    if prop is None:
        raise HTTPException(404,"Propiedad no encontrada")

    updates=data.model_dump(exclude_unset=True)
    if updates.get("features") is not None:
        updates["features"] = {**(prop.features or {}), **updates["features"]}
    if "owner_id" in updates and updates["owner_id"] != prop.owner_id:
        owner=await db.scalar(select(User).where(User.id == updates["owner_id"]).with_for_update())
        if owner is None or owner.role != Role.OWNER or not owner.is_active:
            raise HTTPException(400,"El usuario asignado debe ser un propietario activo")

    before={field:getattr(prop,field) for field in updates}
    for field,value in updates.items():
        setattr(prop,field,value)
    after={field:getattr(prop,field) for field in updates}

    db.add(AuditEvent(
        actor_id=actor.id,
        entity_type="property",
        entity_id=str(prop.id),
        action="property.updated",
        details={"before":before,"after":after},
    ))
    await db.commit()
    await db.refresh(prop)
    return {
        "id":prop.id,
        "name":prop.name,
        "address":prop.address,
        "description":prop.description,
        "owner_id":prop.owner_id,
        "photos":prop.photos,
        "is_active":prop.is_active,
    }


@router.patch("/properties/{property_id}/status")
async def update_property_status(
    property_id: int,
    data: PropertyStatusUpdate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    prop = await db.get(Property, property_id)
    if prop is None:
        raise HTTPException(404, "Propiedad no encontrada")

    before = prop.is_active
    if before == data.is_active:
        return {"id": prop.id, "is_active": prop.is_active}

    if not data.is_active:
        active_contract = await db.scalar(
            select(Contract.id).where(
                Contract.property_id == property_id,
                Contract.active.is_(True),
            ).limit(1)
        )
        if active_contract is not None:
            raise HTTPException(
                409,
                "No se puede desactivar una propiedad con contratos activos",
            )

    prop.is_active = data.is_active
    action = "property.activated" if data.is_active else "property.deactivated"
    db.add(
        AuditEvent(
            actor_id=actor.id,
            entity_type="property",
            entity_id=str(prop.id),
            action=action,
            details={"before": before, "after": prop.is_active},
        )
    )
    await db.commit()
    await db.refresh(prop)
    return {"id": prop.id, "is_active": prop.is_active}


@router.get("/properties/{property_id}/photos/{photo_index}")
async def get_property_photo(
    property_id: int,
    photo_index: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    statement = property_visibility_statement(user).where(Property.id == property_id)
    prop = await db.scalar(statement)
    if prop is None:
        raise HTTPException(404, "Propiedad no encontrada")

    photos = prop.photos or []
    if photo_index < 0 or photo_index >= len(photos):
        raise HTTPException(404, "Fotografía no encontrada")

    photo_path = resolve_registered_photo(property_id, photos[photo_index])
    return FileResponse(photo_path, media_type=photo_media_type(photo_path))


@router.post("/properties/{property_id}/photos")
async def upload_photo(
    property_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    prop = await db.get(Property, property_id)
    if prop is None:
        raise HTTPException(404, "Propiedad no encontrada")

    stored_path = await store_property_photo(file, property_id)
    prop.photos = [*(prop.photos or []), stored_path]
    photo_path = resolve_registered_photo(property_id, stored_path)

    db.add(
        AuditEvent(
            actor_id=actor.id,
            entity_type="property",
            entity_id=str(prop.id),
            action="property.photo_uploaded",
            details={
                "filename": photo_path.name,
                "before_count": len(prop.photos) - 1,
                "after_count": len(prop.photos),
            },
        )
    )
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        photo_path.unlink(missing_ok=True)
        raise

    return {"photos": prop.photos}


@router.delete("/properties/{property_id}/photos/{photo_index}")
async def delete_property_photo(
    property_id: int,
    photo_index: int,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    prop = await db.get(Property, property_id)
    if prop is None:
        raise HTTPException(404, "Propiedad no encontrada")

    photos = list(prop.photos or [])
    if photo_index < 0 or photo_index >= len(photos):
        raise HTTPException(404, "Fotografía no encontrada")

    photo_path = resolve_registered_photo(property_id, photos[photo_index])
    quarantine_path = photo_path.with_name(f".{photo_path.name}.{uuid4().hex}.deleting")
    photo_path.replace(quarantine_path)

    photos.pop(photo_index)
    prop.photos = photos
    db.add(
        AuditEvent(
            actor_id=actor.id,
            entity_type="property",
            entity_id=str(prop.id),
            action="property.photo_deleted",
            details={
                "filename": photo_path.name,
                "before_count": len(photos) + 1,
                "after_count": len(photos),
            },
        )
    )

    try:
        await db.commit()
    except Exception:
        await db.rollback()
        if quarantine_path.exists():
            quarantine_path.replace(photo_path)
        raise

    try:
        quarantine_path.unlink(missing_ok=True)
    except OSError:
        # The database no longer references the file; a failed cleanup leaves
        # only an inaccessible quarantine file, never a registered photo.
        pass

    return {"photos": prop.photos}


@router.get("/contracts")
async def list_contracts(db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    rows=(await db.scalars(contract_visibility_statement(user))).all()
    signed = set((await db.scalars(select(AuditEvent.entity_id).where(
        AuditEvent.action == "contract.signed_uploaded",
        AuditEvent.entity_id.in_([str(c.id) for c in rows])
    ))).all())
    return [{"signed_available":str(c.id) in signed,"id":c.id,"property_id":c.property_id,"tenant_id":c.tenant_id,"start_date":c.start_date.isoformat(),"end_date":c.end_date.isoformat(),"rent_amount":str(c.rent_amount),"payment_day":c.payment_day,"proration_mode":c.proration_mode,"apply_grace":c.apply_grace,"grace_days":c.grace_days,"late_fee_enabled":c.late_fee_enabled,"late_fee_type":c.late_fee_type,"late_fee_value":str(c.late_fee_value),"late_fee_daily_rate":str(c.late_fee_daily_rate) if c.late_fee_daily_rate is not None else None,"payment_allocation_order":c.payment_allocation_order,"active":c.active,"document_available":bool(c.document_path)} for c in rows]

@router.get("/contracts/{contract_id}")
async def get_contract(contract_id:int,db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    statement=contract_visibility_statement(user).where(Contract.id==contract_id)
    contract=await db.scalar(statement)
    if contract is None: raise HTTPException(404,"Contrato no encontrado")
    return {"id":contract.id,"property_id":contract.property_id,"tenant_id":contract.tenant_id,"start_date":contract.start_date.isoformat(),"end_date":contract.end_date.isoformat(),"rent_amount":str(contract.rent_amount),"payment_day":contract.payment_day,"proration_mode":contract.proration_mode,"apply_grace":contract.apply_grace,"grace_days":contract.grace_days,"late_fee_enabled":contract.late_fee_enabled,"late_fee_type":contract.late_fee_type,"late_fee_value":str(contract.late_fee_value),"late_fee_daily_rate":str(contract.late_fee_daily_rate) if contract.late_fee_daily_rate is not None else None,"payment_allocation_order":contract.payment_allocation_order,"active":contract.active,"document_available":bool(contract.document_path),"document_generated_at":contract.document_generated_at.isoformat() if contract.document_generated_at else None}

@router.post("/contracts")
async def create_contract(data:ContractCreate,db:AsyncSession=Depends(get_db),actor:User=Depends(admin)):
    if data.end_date<=data.start_date: raise HTTPException(400, "La fecha de vencimiento debe ser posterior al inicio")

    # Lock the property row so concurrent requests for the same property are serialized.
    prop=await db.scalar(
        select(Property).where(Property.id==data.property_id).with_for_update()
    )
    if prop is None: raise HTTPException(404, "Propiedad no encontrada")
    if not prop.is_active: raise HTTPException(409, "No se pueden crear contratos para una propiedad inactiva")

    tenant=await db.scalar(select(User).where(User.id == data.tenant_id).with_for_update())
    if tenant is None or tenant.role != Role.TENANT or not tenant.is_active:
        raise HTTPException(400, "El usuario asignado debe ser un inquilino activo")
    if data.late_fee_type not in {"fixed", "percent"}:
        raise HTTPException(422, "El tipo de mora debe ser fixed o percent")
    if data.grace_days < 0 or data.late_fee_value < 0:
        raise HTTPException(422, "Los parámetros de mora no pueden ser negativos")

    active_contract=await db.scalar(
        select(Contract.id).where(
            Contract.property_id==data.property_id,
            Contract.active.is_(True),
        ).limit(1)
    )
    if active_contract is not None:
        raise HTTPException(409, "La propiedad ya tiene un contrato activo. Termine el contrato vigente antes de crear otro.")

    obj=Contract(**data.model_dump())
    db.add(obj)
    document_path = None
    try:
        await db.flush()
        owner=await db.get(User,prop.owner_id)
        if owner is None:
            raise HTTPException(409, "No fue posible identificar al propietario del inmueble")

        # The PDF is created before commit. If rendering or persistence fails,
        # the contract transaction is rolled back and no contract is formalized.
        document_path=generate_contract_document(obj,prop,owner,tenant)
        obj.document_path=document_path
        obj.document_generated_at=datetime.now(timezone.utc)
        await enqueue_contract_report(
            db, contract=obj, prop=prop, tenant=tenant,
            document_path=document_path, event_key="contract-created",
        )

        db.add(AuditEvent(
            actor_id=actor.id,
            entity_type="contract",
            entity_id=str(obj.id),
            action="contract.created",
            details={"property_id":prop.id,"tenant_id":tenant.id},
        ))
        db.add(AuditEvent(
            actor_id=actor.id,
            entity_type="contract",
            entity_id=str(obj.id),
            action="contract.document_generated",
            details={"document_available": True},
        ))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        if document_path:
            Path(document_path).unlink(missing_ok=True)
        constraint_name=(
            getattr(getattr(exc.orig,"diag",None),"constraint_name",None)
            or getattr(exc.orig,"constraint_name",None)
            or getattr(getattr(exc.orig,"__cause__",None),"constraint_name",None)
        )
        if constraint_name=="uq_contracts_one_active_per_property":
            raise HTTPException(409, "La propiedad ya tiene un contrato activo. Termine el contrato vigente antes de crear otro.") from exc
        raise
    except Exception:
        await db.rollback()
        if document_path:
            Path(document_path).unlink(missing_ok=True)
        raise

    await db.refresh(obj)
    return {"id":obj.id}

def channel_qr(value: str | None) -> str | None:
    if not value:
        return None
    try:
        header, payload = value.split(",", 1)
        image_type = {"data:image/png;base64": "PNG", "data:image/jpeg;base64": "JPEG"}.get(header)
        if not image_type:
            raise ValueError
        raw = base64.b64decode(payload, validate=True)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError
        with Image.open(BytesIO(raw), formats=[image_type]) as image:
            if max(image.size) > 2048 or getattr(image, "is_animated", False):
                raise ValueError
            image.load()
    except (ValueError, OSError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(422, "Sube un PNG o JPEG válido, máximo 2 MB y 2048 píxeles por lado")
    return value


async def save_channel(db, actor, channel, data, action):
    channel.name = data.name
    channel.instructions = data.instructions
    channel.destination = data.destination or None
    channel.qr_image = channel_qr(data.qr_image)
    if channel.qr_image:
        channel.image_path = None
    channel.active = data.active
    db.add(channel)
    await db.flush()
    channel_id = channel.id
    db.add(AuditEvent(actor_id=actor.id, entity_type="payment_channel", entity_id=str(channel_id),
                      action=action, details={"active": channel.active, "has_qr": bool(channel.qr_image)}))
    await db.commit()
    return {"ok": True, "id": channel_id}


@router.post("/payment-channels")
async def create_channel(data: ChannelCreate, db: AsyncSession = Depends(get_db), actor: User = Depends(admin)):
    return await save_channel(db, actor, PaymentChannel(), data, "payment_channel.created")


@router.put("/payment-channels/{channel_id}")
async def update_channel(channel_id: int, data: ChannelCreate, db: AsyncSession = Depends(get_db),
                         actor: User = Depends(admin)):
    channel = await db.get(PaymentChannel, channel_id)
    if not channel:
        raise HTTPException(404, "Medio de pago no encontrado")
    return await save_channel(db, actor, channel, data, "payment_channel.updated")


@router.get("/payment-channels")
async def channels(include_inactive: bool = False, db: AsyncSession = Depends(get_db),
                   user: User = Depends(current_user)):
    if include_inactive and user.role not in (Role.ADMIN, Role.SUPER_ADMIN):
        raise HTTPException(403, "Solo administración puede consultar medios inactivos")
    query = select(PaymentChannel).order_by(PaymentChannel.id)
    if not include_inactive:
        query = query.where(PaymentChannel.active.is_(True))
    return [{"id": row.id, "name": row.name, "instructions": row.instructions,
             "destination": row.destination, "qr_image": row.qr_image,
             "active": row.active, "image_path": row.image_path} for row in await db.scalars(query)]

@router.post("/alert-rules")
async def create_alert_rule(data: AlertRuleCreate, db: AsyncSession = Depends(get_db), actor: User = Depends(admin)):
    return await save_rule(db, AlertRule(), data, actor)


@router.get("/alert-rules")
async def list_rules(db: AsyncSession = Depends(get_db), _: User = Depends(admin)):
    return [rule for rule in await db.scalars(select(AlertRule).order_by(AlertRule.id))
            if set(rule.channels) & {"email", "whatsapp"}]


@router.put("/alert-rules/{rule_id}")
async def edit_rule(rule_id: int, data: AlertRuleCreate, db: AsyncSession = Depends(get_db),
                    actor: User = Depends(admin)):
    rule = await db.get(AlertRule, rule_id)
    if not rule:
        raise HTTPException(404, "Regla no encontrada")
    return await save_rule(db, rule, data, actor)


async def save_rule(db, rule, data, actor):
    action = "alert_rule.updated" if rule.id else "alert_rule.created"
    for key, value in data.model_dump().items():
        setattr(rule, key, value)
    db.add(rule)
    await db.flush()
    rule_id = rule.id
    db.add(AuditEvent(actor_id=actor.id, entity_type="alert_rule", entity_id=str(rule_id),
                      action=action, details=data.model_dump()))
    await db.commit()
    return {"ok": True, "id": rule_id}

@router.get("/charge-concepts")
async def list_charge_concepts(db:AsyncSession=Depends(get_db),_:User=Depends(admin)):
    rows=(await db.scalars(select(ChargeConcept).order_by(ChargeConcept.name))).all()
    return [{"id":row.id,"name":row.name,"description":row.description,"active":row.active} for row in rows]

@router.post("/charge-concepts")
async def create_charge_concept(data:ChargeConceptCreate,db:AsyncSession=Depends(get_db),actor:User=Depends(admin)):
    obj=ChargeConcept(**data.model_dump()); db.add(obj)
    try:
        await db.flush()
        db.add(AuditEvent(actor_id=actor.id,entity_type="charge_concept",entity_id=str(obj.id),action="charge_concept.created",details={"name":obj.name}))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409,"Ya existe un concepto con ese nombre") from exc
    return {"id":obj.id,"name":obj.name,"description":obj.description,"active":obj.active}

@router.put("/charge-concepts/{concept_id}")
async def update_charge_concept(concept_id:int,data:ChargeConceptUpdate,db:AsyncSession=Depends(get_db),actor:User=Depends(admin)):
    obj=await db.get(ChargeConcept,concept_id)
    if obj is None: raise HTTPException(404,"Concepto no encontrado")
    before={key:getattr(obj,key) for key in data.model_fields_set}
    for key,value in data.model_dump(exclude_unset=True).items(): setattr(obj,key,value)
    try:
        db.add(AuditEvent(actor_id=actor.id,entity_type="charge_concept",entity_id=str(obj.id),action="charge_concept.updated",details={"before":before,"after":{key:getattr(obj,key) for key in data.model_fields_set}}))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409,"Ya existe un concepto con ese nombre") from exc
    return {"id":obj.id,"name":obj.name,"description":obj.description,"active":obj.active}

@router.get("/contracts/{contract_id}/charges")
async def list_contract_charges(contract_id:int,db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    contract=await db.scalar(contract_visibility_statement(user).where(Contract.id==contract_id))
    if contract is None: raise HTTPException(404,"Contrato no encontrado")
    rows=(await db.execute(select(ContractCharge,ChargeConcept.name).join(ChargeConcept,ChargeConcept.id==ContractCharge.concept_id).where(ContractCharge.contract_id==contract_id).order_by(ContractCharge.id))).all()
    return [{"id":charge.id,"concept_id":charge.concept_id,"concept_name":name,"amount":str(charge.amount),"recurring":charge.recurring,"enabled":charge.enabled,"charge_date":charge.charge_date.isoformat() if charge.charge_date else None} for charge,name in rows]

@router.post("/contracts/{contract_id}/charges")
async def add_contract_charge(contract_id:int,data:ContractChargeItem,db:AsyncSession=Depends(get_db),actor:User=Depends(admin)):
    if await db.get(Contract,contract_id) is None: raise HTTPException(404,"Contrato no encontrado")
    concept=await db.get(ChargeConcept,data.concept_id)
    if concept is None or not concept.active: raise HTTPException(422,"Seleccione un concepto activo")
    obj=ContractCharge(contract_id=contract_id,**data.model_dump()); db.add(obj)
    await db.flush()
    db.add(AuditEvent(actor_id=actor.id,entity_type="contract_charge",entity_id=str(obj.id),action="contract_charge.created",details={"contract_id":contract_id,"concept_id":obj.concept_id,"amount":str(obj.amount),"recurring":obj.recurring,"enabled":obj.enabled,"charge_date":obj.charge_date.isoformat() if obj.charge_date else None}))
    await db.commit()
    return {"id":obj.id,"concept_id":obj.concept_id,"amount":str(obj.amount),"recurring":obj.recurring,"enabled":obj.enabled,"charge_date":obj.charge_date.isoformat() if obj.charge_date else None}

@router.patch("/contracts/{contract_id}/charges/{charge_id}")
async def update_contract_charge(contract_id:int,charge_id:int,data:ContractChargeItem,db:AsyncSession=Depends(get_db),actor:User=Depends(admin)):
    obj=await db.scalar(select(ContractCharge).where(ContractCharge.id==charge_id,ContractCharge.contract_id==contract_id))
    if obj is None: raise HTTPException(404,"Cargo contractual no encontrado")
    concept=await db.get(ChargeConcept,data.concept_id)
    if concept is None: raise HTTPException(422,"Concepto no encontrado")
    before={"concept_id":obj.concept_id,"amount":str(obj.amount),"recurring":obj.recurring,"enabled":obj.enabled,"charge_date":obj.charge_date.isoformat() if obj.charge_date else None}
    for key,value in data.model_dump().items(): setattr(obj,key,value)
    db.add(AuditEvent(actor_id=actor.id,entity_type="contract_charge",entity_id=str(obj.id),action="contract_charge.updated",details={"before":before,"after":{"concept_id":obj.concept_id,"amount":str(obj.amount),"recurring":obj.recurring,"enabled":obj.enabled,"charge_date":obj.charge_date.isoformat() if obj.charge_date else None}}))
    await db.commit()
    return {"id":obj.id,"concept_id":obj.concept_id,"amount":str(obj.amount),"recurring":obj.recurring,"enabled":obj.enabled,"charge_date":obj.charge_date.isoformat() if obj.charge_date else None}

@router.get("/dashboard")
async def dashboard(db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    if user.role==Role.OWNER:
        property_ids=select(Property.id).where(Property.owner_id==user.id)
        contract_filter=Contract.property_id.in_(property_ids)
    elif user.role==Role.TENANT: contract_filter=Contract.tenant_id==user.id
    else: contract_filter=True
    contracts=(await db.scalars(select(Contract).where(contract_filter,Contract.active.is_(True)))).all()
    return {"properties":len({c.property_id for c in contracts}),"active_contracts":len(contracts),"payments":await db.scalar(select(func.count(Payment.id)).join(Contract).where(contract_filter)) or 0}

@router.get("/my-account")
async def my_account(db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    if user.role!=Role.TENANT: raise HTTPException(403,"Disponible para inquilinos")
    contracts=(await db.scalars(select(Contract).where(Contract.tenant_id==user.id,Contract.active.is_(True)))).all()
    result=[]
    for c in contracts:
        prop=await db.get(Property,c.property_id)
        payments=(await db.scalars(select(Payment).where(Payment.contract_id==c.id).order_by(Payment.paid_at.desc()))).all()
        result.append({"contract_id":c.id,"property":prop.name,"address":prop.address,"rent":str(c.rent_amount),"due_day":c.payment_day,"end_date":c.end_date.isoformat(),"photos":prop.photos,"payments":[{"id":p.id,"amount":str(p.amount),"paid_at":p.paid_at.isoformat(),"reference":p.reference,"receipt":f"/api/payments/{p.id}/receipt"} for p in payments]})
    return result


@router.delete("/charge-concepts/{concept_id}")
async def remove_concept(concept_id: int, db: AsyncSession = Depends(get_db), actor: User = Depends(admin)):
    concept = await db.get(ChargeConcept, concept_id, with_for_update=True)
    if not concept:
        raise HTTPException(404, "Concepto no encontrado")
    if await db.scalar(select(ContractCharge.id).where(ContractCharge.concept_id == concept_id)):
        raise HTTPException(409, "Este concepto pertenece a un contrato. Desactívalo para conservar su historial.")
    db.add(AuditEvent(actor_id=actor.id, entity_type="charge_concept", entity_id=str(concept_id),
                      action="charge_concept.deleted", details={"name": concept.name}))
    await db.delete(concept)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "El concepto tiene registros asociados.")
    return {"deleted": True}


@router.get("/brand")
def brand():
    data = preferences()
    return {"name": data.get("name") or settings.app_name, "logo": data.get("logo")}


@router.get("/installation")
def installation(_: User = Depends(admin)):
    data = preferences()
    return {**brand(), "inbox": data.get("inbox", ""), "sender": data.get("sender", ""),
            "whatsapp": data.get("whatsapp", ""), "relay": relay_ready(),
            "default_inbox": settings.imap_username, "default_sender": settings.email_from_address}


@router.put("/installation")
async def configure_installation(name: str = Form(min_length=1, max_length=100),
                                 inbox: str = Form(""), sender: str = Form(""),
                                 whatsapp: str = Form("", pattern=r"^(?:[+][1-9][0-9]{7,14})?$"),
                                 logo: UploadFile | None = None, clear: bool = Form(False),
                                 actor: User = Depends(admin)):
    if not name.strip():
        raise HTTPException(422, "Escribe el nombre de la empresa")
    data = {"name": name.strip(), "whatsapp": whatsapp, "updated_by": actor.id}
    for key, value in (("inbox", inbox), ("sender", sender)):
        try:
            data[key] = validate_email(value, check_deliverability=False).normalized if value else ""
        except EmailNotValidError:
            raise HTTPException(422, "Correo no válido")
    if actor.role == Role.ADMIN:
        previous = preferences()
        if clear or (logo and logo.filename) or name != brand()["name"] or whatsapp != previous.get("whatsapp", ""):
            raise HTTPException(403, "Solo superadministración modifica la marca o vincula WhatsApp.")
        previous.update(inbox=data["inbox"], sender=data["sender"], updated_by=actor.id)
        save_preferences(previous)
        return brand()
    if not clear:
        data["logo"] = preferences().get("logo")
        if logo and logo.filename:
            raw = await logo.read(2097153)
            try:
                if len(raw) > 2097152:
                    raise ValueError()
                with Image.open(BytesIO(raw), formats=["PNG", "JPEG"]) as image:
                    if image.width * image.height > 8000000:
                        raise ValueError()
                    image.thumbnail((256, 256))
                    output = BytesIO()
                    image.convert("RGBA").save(output, format="PNG")
                data["logo"] = "data:image/png;base64," + base64.b64encode(output.getvalue()).decode()
            except (ValueError, OSError, Image.DecompressionBombError):
                raise HTTPException(422, "Usa un PNG o JPEG de hasta 2 MB y 8 megapíxeles")
    save_preferences(data)
    return brand()


@router.post("/installation/whatsapp/{action}")
async def whatsapp_link(action: str, response: Response,
                        _: User = Depends(require_roles(Role.SUPER_ADMIN))):
    from app.services.whatsapp import request_bridge
    if action not in {"pair", "status"}:
        raise HTTPException(404)
    response.headers["Cache-Control"] = "no-store"
    sender = preferences().get("whatsapp")
    if not sender:
        raise HTTPException(422, "Guarda primero el WhatsApp de la empresa.")
    return await request_bridge(action, sender)
