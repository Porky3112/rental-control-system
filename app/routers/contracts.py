from datetime import datetime, timezone
from pathlib import Path
from io import BytesIO
from uuid import uuid4
from fastapi import UploadFile
from pypdf import PdfReader
from app.core.config import settings

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import current_user, require_roles
from app.models.entities import AuditEvent, Contract, Property, Role, User
from app.schemas import ContractTermination, ContractUpdate
from app.services.contract_documents import generate_contract_document, resolve_contract_document
from app.services.email_notifications import enqueue_contract_report
from app.services.resource_access import contract_visibility_statement

router = APIRouter(prefix="/api", tags=["Contratos"])
admin = require_roles(Role.SUPER_ADMIN, Role.ADMIN)


def _safe_audit_details(value):
    """Remove internal document storage paths from current and legacy audit payloads."""
    if isinstance(value, dict):
        return {
            key: _safe_audit_details(item)
            for key, item in value.items()
            if key not in {"document_path", "previous_document_path", "storage_path"}
        }
    if isinstance(value, list):
        return [_safe_audit_details(item) for item in value]
    return value


def _contract_snapshot(contract: Contract) -> dict:
    return {
        "start_date": contract.start_date.isoformat(),
        "end_date": contract.end_date.isoformat(),
        "rent_amount": str(contract.rent_amount),
        "payment_day": contract.payment_day,
        "proration_mode": contract.proration_mode,
        "grace_days": contract.grace_days,
        "apply_grace": getattr(contract, "apply_grace", False),
        "late_fee_enabled": contract.late_fee_enabled,
        "late_fee_type": contract.late_fee_type,
        "late_fee_value": str(contract.late_fee_value),
        "late_fee_daily_rate": str(contract.late_fee_daily_rate) if contract.late_fee_daily_rate is not None else None,
        "payment_allocation_order": contract.payment_allocation_order,
    }


@router.get("/contracts/{contract_id}/document")
async def download_contract_document(
    contract_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    statement = contract_visibility_statement(user).where(Contract.id == contract_id)
    contract = await db.scalar(statement)
    if contract is None or not contract.document_path:
        raise HTTPException(404, "Documento del contrato no disponible")
    document_path = resolve_contract_document(contract.document_path)
    return FileResponse(
        document_path,
        media_type="application/pdf",
        filename=f"contrato-{contract.id:08d}.pdf",
    )


@router.put("/contracts/{contract_id}")
async def update_contract(
    contract_id: int,
    data: ContractUpdate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    contract = await db.scalar(
        select(Contract).where(Contract.id == contract_id).with_for_update()
    )
    if contract is None:
        raise HTTPException(404, "Contrato no encontrado")
    if not contract.active:
        raise HTTPException(409, "No se puede modificar un contrato terminado")

    updates = data.model_dump(exclude_unset=True)
    if "grace_days" in updates:
        if updates["grace_days"] is None:
            raise HTTPException(422, "Indica los días de gracia")
        updates["apply_grace"] = True
    start_date = updates.get("start_date", contract.start_date)
    end_date = updates.get("end_date", contract.end_date)
    late_fee_enabled = updates.get("late_fee_enabled", contract.late_fee_enabled)
    late_fee_value = updates.get("late_fee_value", contract.late_fee_value)
    late_fee_daily_rate = updates.get("late_fee_daily_rate", contract.late_fee_daily_rate)
    if end_date <= start_date:
        raise HTTPException(422, "La fecha de vencimiento debe ser posterior al inicio")
    if late_fee_enabled and (late_fee_daily_rate is None or late_fee_daily_rate <= 0):
        raise HTTPException(422, "La mora habilitada requiere una tasa diaria mayor que cero")

    before = _contract_snapshot(contract)
    for field, value in updates.items():
        setattr(contract, field, value)
    after = _contract_snapshot(contract)

    new_document_path = None
    try:
        # A revised contract receives a new immutable PDF version. The previous
        # file remains stored; only the current document pointer is updated.
        if contract.document_path:
            property_row = await db.get(Property, contract.property_id)
            tenant = await db.get(User, contract.tenant_id)
            owner = await db.get(User, property_row.owner_id) if property_row else None
            if property_row is None or tenant is None or owner is None:
                raise HTTPException(409, "No fue posible reconstruir los datos del contrato")
            new_document_path = generate_contract_document(contract, property_row, owner, tenant)
            previous_document_path = contract.document_path
            contract.document_path = new_document_path
            contract.document_generated_at = datetime.now(timezone.utc)
            await enqueue_contract_report(
                db,
                contract=contract,
                prop=property_row,
                tenant=tenant,
                document_path=new_document_path,
                event_key=f"contract-updated-{contract.document_generated_at.isoformat()}",
            )
            db.add(AuditEvent(
                actor_id=actor.id,
                entity_type="contract",
                entity_id=str(contract.id),
                action="contract.document_regenerated",
                details={"document_available": True, "document_version_updated": True},
            ))

        db.add(
            AuditEvent(
                actor_id=actor.id,
                entity_type="contract",
                entity_id=str(contract.id),
                action="contract.updated",
                details={"before": before, "after": after},
            )
        )
        await db.commit()
    except Exception:
        await db.rollback()
        if new_document_path:
            Path(new_document_path).unlink(missing_ok=True)
        raise

    await db.refresh(contract)
    return {
        "id": contract.id,
        **after,
        "active": contract.active,
        "document_available": bool(contract.document_path),
        "document_generated_at": contract.document_generated_at.isoformat() if contract.document_generated_at else None,
    }


@router.post("/contracts/{contract_id}/terminate")
async def terminate_contract(
    contract_id: int,
    data: ContractTermination,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    contract = await db.scalar(
        select(Contract).where(Contract.id == contract_id).with_for_update()
    )
    if contract is None:
        raise HTTPException(404, "Contrato no encontrado")
    if not contract.active:
        raise HTTPException(409, "El contrato ya se encuentra terminado")

    # Serialize termination against creation of a replacement contract for this property.
    await db.scalar(
        select(Property.id).where(Property.id == contract.property_id).with_for_update()
    )
    terminated_at = datetime.now(timezone.utc)
    contract.active = False
    contract.terminated_at = terminated_at
    contract.termination_reason = data.reason

    db.add(
        AuditEvent(
            actor_id=actor.id,
            entity_type="contract",
            entity_id=str(contract.id),
            action="contract.terminated",
            details={
                "before": {"active": True},
                "after": {
                    "active": False,
                    "terminated_at": terminated_at.isoformat(),
                    "reason": data.reason,
                },
            },
        )
    )
    await db.commit()
    await db.refresh(contract)
    return {
        "id": contract.id,
        "active": contract.active,
        "terminated_at": contract.terminated_at.isoformat(),
        "termination_reason": contract.termination_reason,
    }


@router.get("/contracts/{contract_id}/history")
async def contract_history(
    contract_id: int,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    contract = await db.get(Contract, contract_id)
    if contract is None:
        raise HTTPException(404, "Contrato no encontrado")

    rows = (
        await db.execute(
            select(AuditEvent, User.full_name)
            .outerjoin(User, AuditEvent.actor_id == User.id)
            .where(
                AuditEvent.entity_type == "contract",
                AuditEvent.entity_id == str(contract_id),
            )
            .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        )
    ).all()
    return [
        {
            "id": event.id,
            "action": event.action,
            "actor_id": event.actor_id,
            "actor_name": actor_name,
            "details": _safe_audit_details(event.details or {}),
            "created_at": event.created_at.isoformat(),
        }
        for event, actor_name in rows
    ]


@router.post("/contracts/{contract_id}/signed")
async def upload_signed(contract_id: int, file: UploadFile, db: AsyncSession = Depends(get_db),
                        actor: User = Depends(admin)):
    if not await db.get(Contract, contract_id):
        raise HTTPException(404, "Contrato no encontrado")
    raw = await file.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(413, "El máximo es 10 MB")
    try:
        pdf = PdfReader(BytesIO(raw))
        if not raw.startswith(b"%PDF-") or pdf.is_encrypted or not len(pdf.pages):
            raise ValueError()
    except Exception:
        raise HTTPException(422, "Selecciona un PDF válido sin contraseña")
    version = uuid4().hex
    folder = Path(settings.contract_dir) / "signed" / str(contract_id)
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / f"{version}.pdf").open("xb") as out:
        out.write(raw)
    db.add(AuditEvent(actor_id=actor.id, entity_type="contract", entity_id=str(contract_id),
                      action="contract.signed_uploaded", details={"version": version}))
    await db.commit()
    return {"version": version}


@router.get("/contracts/{contract_id}/signed")
async def download_signed(contract_id: int, db: AsyncSession = Depends(get_db),
                          user: User = Depends(require_roles(Role.ADMIN, Role.SUPER_ADMIN, Role.OWNER))):
    if not await db.scalar(contract_visibility_statement(user).where(Contract.id == contract_id)):
        raise HTTPException(404, "Contrato no encontrado")
    event = await db.scalar(select(AuditEvent).where(
        AuditEvent.action == "contract.signed_uploaded", AuditEvent.entity_id == str(contract_id)
    ).order_by(AuditEvent.id.desc()).limit(1))
    if not event:
        raise HTTPException(404, "No hay contrato firmado")
    path = Path(settings.contract_dir) / "signed" / str(contract_id) / (event.details["version"] + ".pdf")
    if not path.is_file():
        raise HTTPException(404, "Archivo no disponible")
    return FileResponse(path, media_type="application/pdf", filename=f"firmado-{contract_id}.pdf")
