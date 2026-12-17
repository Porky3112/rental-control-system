import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import current_user, require_roles
from app.models.entities import AuditEvent, Contract, ContractCharge, MonthlyObligation, Property, Role, User, ChargeConcept
from app.schemas import ObligationGenerate
from app.services.email_notifications import enqueue_obligation_notice
from app.services.finance import obligation_balance, today_in_bogota


router = APIRouter(prefix="/api", tags=["Obligaciones"])
admin = require_roles(Role.SUPER_ADMIN, Role.ADMIN)
CENT = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@router.post("/obligations/generate")
async def generate_monthly_obligations(
    request: ObligationGenerate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    return await generate_period(db, request.year, request.month, actor.id)


async def generate_period(db, year, month, actor_id=None, *, through=None, contract_id=None):
    request = ObligationGenerate(year=year, month=month)
    period_start = date(request.year, request.month, 1)
    period_end = date(request.year, request.month, calendar.monthrange(request.year, request.month)[1])
    query = select(Contract).where(Contract.start_date <= period_end, Contract.end_date >= period_start)
    if through is not None:
        query = query.where(Contract.active.is_(True))
    if contract_id is not None:
        query = query.where(Contract.id == contract_id)
    existing = select(MonthlyObligation.contract_id).where(
        MonthlyObligation.period_year == year, MonthlyObligation.period_month == month)
    contracts = (await db.scalars(query.where(Contract.id.not_in(existing)).with_for_update())).all()
    generated = 0

    for contract in contracts:
        effective_end = min(contract.end_date, contract.terminated_at.date()) if contract.terminated_at else contract.end_date
        active_start = max(contract.start_date, period_start)
        active_end = min(effective_end, period_end)
        if active_start > active_end:
            continue
        due_date = max(active_start, min(active_end, date(year, month, contract.payment_day)))
        if through is not None and due_date > through:
            continue

        charges = (await db.execute(
            select(ContractCharge, ChargeConcept.name)
            .join(ChargeConcept, ChargeConcept.id == ContractCharge.concept_id)
            .where(ContractCharge.contract_id == contract.id, ContractCharge.enabled.is_(True))
            .order_by(ContractCharge.id)
        )).all()

        details = []
        days_in_period = Decimal(calendar.monthrange(request.year, request.month)[1])
        active_days = Decimal((active_end - active_start).days + 1)
        factor = active_days / days_in_period if contract.proration_mode == "by_days" else Decimal("1")
        rent_amount = _money(Decimal(contract.rent_amount) * factor)
        details.append({"type": "rent", "description": "Canon de arrendamiento", "amount": str(rent_amount)})
        total = rent_amount

        for charge, concept_name in charges:
            if charge.recurring:
                amount = _money(Decimal(charge.amount) * factor)
                details.append({"type": "contract_charge", "charge_id": charge.id, "concept_id": charge.concept_id, "description": concept_name, "amount": str(amount)})
                total += amount
            elif charge.charge_date and active_start <= charge.charge_date <= active_end:
                amount = _money(Decimal(charge.amount))
                details.append({"type": "contract_charge", "charge_id": charge.id, "concept_id": charge.concept_id, "description": concept_name, "amount": str(amount), "charge_date": charge.charge_date.isoformat()})
                total += amount

        inserted = await db.scalar(
            pg_insert(MonthlyObligation)
            .values(
                contract_id=contract.id,
                period_year=request.year,
                period_month=request.month,
                due_date=due_date,
                amount=_money(total),
                fee_rate=(contract.late_fee_daily_rate or 0) if contract.late_fee_enabled else 0,
                fee_grace_days=contract.grace_days if contract.apply_grace and contract.late_fee_enabled else 0,
                details=details,
            )
            .on_conflict_do_nothing(constraint="uq_monthly_obligation_contract_period")
            .returning(MonthlyObligation.id)
        )
        if inserted is not None:
            generated += 1
            prop = await db.get(Property, contract.property_id)
            if prop is not None:
                previous = await db.scalars(select(MonthlyObligation).where(
                    MonthlyObligation.contract_id == contract.id, MonthlyObligation.due_date < period_start
                ))
                carried = Decimal("0.00")
                for old in previous:
                    balance = await obligation_balance(db, old, as_of=today_in_bogota(), include_reservations=False)
                    carried += balance["total_outstanding"]
                await enqueue_obligation_notice(
                    db, contract=contract, prop=prop, obligation_id=inserted,
                    year=request.year, month=request.month,
                    due_date=due_date.isoformat(), amount=str(_money(total)),
                    carried=carried,
                )
            db.add(AuditEvent(
                actor_id=actor_id,
                entity_type="monthly_obligation",
                entity_id=str(inserted),
                action="monthly_obligation.generated",
                details={"contract_id": contract.id, "year": request.year, "month": request.month, "amount": str(_money(total))},
            ))

    await db.commit()
    return {"year": request.year, "month": request.month, "created": generated, "idempotent": True}


@router.get("/obligations")
async def list_obligations(db: AsyncSession = Depends(get_db), user: User = Depends(current_user)):
    statement = select(MonthlyObligation, Contract, Property).join(
        Contract, Contract.id == MonthlyObligation.contract_id
    ).join(Property, Property.id == Contract.property_id)
    if user.role == Role.OWNER:
        statement = statement.where(Property.owner_id == user.id)
    elif user.role == Role.TENANT:
        statement = statement.where(Contract.tenant_id == user.id)
    elif user.role not in {Role.ADMIN, Role.SUPER_ADMIN}:
        raise HTTPException(403, "Sin acceso a obligaciones")
    rows = (await db.execute(statement.order_by(MonthlyObligation.period_year.desc(), MonthlyObligation.period_month.desc(), MonthlyObligation.due_date))).all()
    return [
        {
            "id": obligation.id,
            "contract_id": contract.id,
            "property": prop.name,
            "year": obligation.period_year,
            "month": obligation.period_month,
            "due_date": obligation.due_date.isoformat(),
            "amount": str(obligation.amount),
            "details": obligation.details,
        }
        for obligation, contract, prop in rows
    ]
