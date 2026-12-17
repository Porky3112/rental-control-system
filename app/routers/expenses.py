"""Paid expenses by property. Corrections preserve the original entry."""

from calendar import monthrange
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import require_roles
from app.models.entities import AuditEvent, Property, PropertyExpense, Role, User
from app.services.finance import money, today_in_bogota

router = APIRouter(prefix="/api/properties/{property_id}/expenses", tags=["Gastos"])
admin = require_roles(Role.ADMIN, Role.SUPER_ADMIN)
reader = require_roles(Role.ADMIN, Role.SUPER_ADMIN, Role.OWNER)
MAX_PDF = 5 * 1024 * 1024


async def accessible_property(property_id: int, db: AsyncSession = Depends(get_db),
                              user: User = Depends(reader)) -> Property:
    prop = await db.get(Property, property_id)
    if not prop or (user.role == Role.OWNER and prop.owner_id != user.id):
        raise HTTPException(404, "Propiedad no encontrada")
    return prop


@router.get("")
async def list_expenses(year: int = Query(ge=1, le=9999), month: int = Query(ge=1, le=12),
                        prop: Property = Depends(accessible_property), db: AsyncSession = Depends(get_db)):
    start = date(year, month, 1)
    end = date(year, month, monthrange(year, month)[1])
    rows = await db.execute(
        select(PropertyExpense, PropertyExpense.receipt.is_not(None))
        .where(PropertyExpense.property_id == prop.id, PropertyExpense.paid_on.between(start, end))
        .order_by(PropertyExpense.paid_on.desc(), PropertyExpense.id.desc())
    )
    total = Decimal("0.00")
    items = []
    for expense, has_receipt in rows:
        if not expense.void_reason:
            total += expense.amount
        items.append(dict(id=expense.id, concept=expense.concept, paid_on=expense.paid_on,
                          amount=str(expense.amount), has_receipt=has_receipt, void_reason=expense.void_reason))
    return {"total": str(total), "items": items}


@router.post("", status_code=201)
async def add_expense(
    actor: User = Depends(admin), prop: Property = Depends(accessible_property),
    db: AsyncSession = Depends(get_db), concept: str = Form(max_length=160),
    amount: Decimal = Form(gt=0, max_digits=14, decimal_places=2),
    paid_on: date = Form(), receipt: UploadFile | None = File(None),
):
    if not concept.strip() or paid_on > today_in_bogota():
        raise HTTPException(422, "Indica el concepto y una fecha de pago que no sea futura")
    pdf = None
    if receipt:
        pdf = await receipt.read(MAX_PDF + 1)
        if len(pdf) > MAX_PDF:
            raise HTTPException(413, "El comprobante supera los 5 MB")
        if not pdf.startswith(b"%PDF-") or b"%%EOF" not in pdf[-1024:]:
            raise HTTPException(422, "El comprobante debe ser un PDF")
    expense = PropertyExpense(property_id=prop.id, concept=concept.strip(), amount=money(amount),
                              paid_on=paid_on, receipt=pdf)
    db.add(expense)
    await db.flush()
    expense_id = expense.id
    db.add(AuditEvent(actor_id=actor.id, entity_type="property_expense", entity_id=str(expense_id),
                      action="expense.created", details=dict(property_id=prop.id, concept=expense.concept,
                      amount=str(expense.amount), paid_on=paid_on.isoformat(), has_receipt=pdf is not None)))
    await db.commit()
    return {"id": expense_id}


@router.post("/{expense_id}/void")
async def void_expense(expense_id: int, reason: str = Form(max_length=300),
                       actor: User = Depends(admin), prop: Property = Depends(accessible_property),
                       db: AsyncSession = Depends(get_db)):
    if not reason.strip():
        raise HTTPException(422, "Indica el motivo de anulación")
    expense = await db.scalar(select(PropertyExpense).where(
        PropertyExpense.id == expense_id, PropertyExpense.property_id == prop.id
    ).with_for_update())
    if not expense:
        raise HTTPException(404, "Gasto no encontrado")
    if expense.void_reason:
        raise HTTPException(409, "Gasto ya anulado")
    expense.void_reason = reason.strip()
    db.add(AuditEvent(actor_id=actor.id, entity_type="property_expense", entity_id=str(expense_id),
                      action="expense.voided", details=dict(property_id=prop.id, reason=expense.void_reason)))
    await db.commit()
    return {"id": expense_id}


@router.get("/{expense_id}/receipt")
async def download_receipt(expense_id: int, prop: Property = Depends(accessible_property),
                           db: AsyncSession = Depends(get_db)):
    pdf = await db.scalar(select(PropertyExpense.receipt).where(
        PropertyExpense.id == expense_id, PropertyExpense.property_id == prop.id
    ))
    if not pdf:
        raise HTTPException(404, "Comprobante no encontrado")
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="gasto-{expense_id}.pdf"',
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    })
