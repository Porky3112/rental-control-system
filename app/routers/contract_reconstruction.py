from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import require_roles
from app.models.entities import AuditEvent, Contract, Property, Role, User
from app.services.contract_documents import generate_contract_document, resolve_contract_document
from app.services.email_notifications import enqueue_contract_report

router = APIRouter(prefix="/api", tags=["Reconstrucción documental"])
admin = require_roles(Role.SUPER_ADMIN, Role.ADMIN)


@router.post("/contracts/{contract_id}/reconstruct-document")
async def reconstruct_historical_contract_document(
    contract_id: int,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    contract = await db.scalar(
        select(Contract).where(Contract.id == contract_id).with_for_update()
    )
    if contract is None:
        raise HTTPException(404, "Contrato no encontrado")

    if contract.document_path:
        try:
            existing = resolve_contract_document(contract.document_path)
            return {
                "id": contract.id,
                "document_available": True,
                "already_existed": True,
            }
        except HTTPException:
            # The database pointer exists but the file is missing/invalid;
            # rebuild a replacement and preserve the audit trail.
            pass

    property_row = await db.get(Property, contract.property_id)
    tenant = await db.get(User, contract.tenant_id)
    owner = await db.get(User, property_row.owner_id) if property_row else None
    if property_row is None or tenant is None or owner is None:
        raise HTTPException(409, "No fue posible reconstruir los participantes del contrato")

    generated_path = None
    reconstructed_at = datetime.now(timezone.utc)
    try:
        generated_path = generate_contract_document(
            contract, property_row, owner, tenant, reconstructed=True
        )
        previous_path = contract.document_path
        contract.document_path = generated_path
        contract.document_generated_at = reconstructed_at
        await enqueue_contract_report(
            db,
            contract=contract,
            prop=property_row,
            tenant=tenant,
            document_path=generated_path,
            event_key=f"contract-reconstructed-{reconstructed_at.isoformat()}",
        )
        db.add(AuditEvent(
            actor_id=actor.id,
            entity_type="contract",
            entity_id=str(contract.id),
            action="contract.document_reconstructed",
            details={
                "document_available": True,
                "previous_document_available": bool(previous_path),
                "source": "current_database_records",
                "reconstructed_at": reconstructed_at.isoformat(),
                "historical_original": False,
            },
        ))
        await db.commit()
    except Exception:
        await db.rollback()
        if generated_path:
            Path(generated_path).unlink(missing_ok=True)
        raise

    return {
        "id": contract.id,
        "document_available": True,
        "already_existed": False,
        "reconstructed_at": reconstructed_at.isoformat(),
    }
