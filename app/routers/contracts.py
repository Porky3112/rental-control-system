from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import require_roles
from app.models.entities import AuditEvent, Contract, Property, Role, User
from app.schemas import ContractTermination, ContractUpdate

router = APIRouter(prefix="/api", tags=["Contratos"])
admin = require_roles(Role.SUPER_ADMIN, Role.ADMIN)


def _contract_snapshot(contract: Contract) -> dict:
    return {
        "start_date": contract.start_date.isoformat(),
        "end_date": contract.end_date.isoformat(),
        "rent_amount": str(contract.rent_amount),
        "payment_day": contract.payment_day,
        "grace_days": contract.grace_days,
        "late_fee_enabled": contract.late_fee_enabled,
        "late_fee_type": contract.late_fee_type,
        "late_fee_value": str(contract.late_fee_value),
    }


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
    start_date = updates.get("start_date", contract.start_date)
    end_date = updates.get("end_date", contract.end_date)
    late_fee_enabled = updates.get("late_fee_enabled", contract.late_fee_enabled)
    late_fee_value = updates.get("late_fee_value", contract.late_fee_value)
    if end_date <= start_date:
        raise HTTPException(422, "La fecha de vencimiento debe ser posterior al inicio")
    if late_fee_enabled and late_fee_value <= 0:
        raise HTTPException(422, "La mora habilitada requiere un valor mayor que cero")

    before = _contract_snapshot(contract)
    for field, value in updates.items():
        setattr(contract, field, value)
    after = _contract_snapshot(contract)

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
    await db.refresh(contract)
    return {"id": contract.id, **after, "active": contract.active}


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
            "details": event.details,
            "created_at": event.created_at.isoformat(),
        }
        for event, actor_name in rows
    ]
