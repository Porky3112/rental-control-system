"""Financial obligation balances and payment reconciliation endpoints."""

from datetime import datetime, timezone
from decimal import Decimal
import os

from fastapi import APIRouter, Depends, Form, HTTPException, Query, UploadFile
from pydantic import ValidationError
from app.routers.files import stage_proofs, validate_proofs
from sqlalchemy import Date, cast, func, literal, literal_column, select, union_all
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.installation import mailbox, sender_address, relay_ready, preferences
from app.dependencies import current_user, require_roles
from app.models.entities import (
    AuditEvent,
    BankPaymentNotice,
    Contract,
    MonthlyObligation,
    Payment,
    PaymentAllocation,
    PaymentIntent,
    PaymentIntentAllocation,
    PaymentStatus,
    Property,
    PropertyExpense,
    Role,
    User,
    OutboundEmail,
    ImapWorkerStatus,
)
from app.schemas import (
    BankNoticeMatch,
    BankNoticeReject,
    PaymentAllocationUpdate,
    PaymentIntentConfirm,
    PaymentIntentCreate,
)
from app.routers.expenses import accessible_property
from app.services.finance import (
    BOGOTA,
    confirm_payment_intent,
    create_payment_intent,
    local_day,
    money,
    notify_unconfirmed,
    obligation_balance,
    today_in_bogota,
)


router = APIRouter(prefix="/api/finance", tags=["Finanzas"])
admin = require_roles(Role.SUPER_ADMIN, Role.ADMIN)


@router.get("/properties/{property_id}/cash-flow")
async def cash_flow(
    year: int = Query(ge=1900, le=9998),
    month: int = Query(ge=1, le=12),
    prop: Property = Depends(accessible_property),
    db: AsyncSession = Depends(get_db),
):
    """One row per confirmed payment or non-voided expense, by local cash date."""
    start = datetime(year, month, 1, tzinfo=BOGOTA)
    end = datetime(year + (month == 12), month % 12 + 1, 1, tzinfo=BOGOTA)
    # A payment can settle multiple obligations. Joining allocations would duplicate it.
    receipts = select(
        cast(func.timezone(BOGOTA.key, Payment.paid_at), Date).label("day"),
        literal("income").label("kind"), Payment.id.label("id"),
        literal("Pago de alquiler").label("concept"), Payment.amount.label("amount"),
    ).join(Contract, Contract.id == Payment.contract_id).where(
        Contract.property_id == prop.id, Payment.status == PaymentStatus.PAID,
        Payment.paid_at >= start, Payment.paid_at < end,
    )
    expenses = select(
        PropertyExpense.paid_on, literal("expense"), PropertyExpense.id,
        PropertyExpense.concept, PropertyExpense.amount,
    ).where(
        PropertyExpense.property_id == prop.id, PropertyExpense.void_reason.is_(None),
        PropertyExpense.paid_on >= start.date(), PropertyExpense.paid_on < end.date(),
    )
    movements = union_all(receipts, expenses).subquery()
    rows = await db.execute(select(movements).order_by(
        movements.c.day.desc(), movements.c.kind, movements.c.id.desc()
    ))
    totals = {"income": Decimal("0.00"), "expense": Decimal("0.00")}
    items = []
    for row in rows.mappings():
        totals[row["kind"]] += row["amount"]
        items.append({**row, "amount": str(row["amount"])})
    return {
        "property_id": prop.id, "property_name": prop.name, "period": start.strftime("%Y-%m"),
        "income": str(totals["income"]), "expense": str(totals["expense"]),
        "net": str(totals["income"] - totals["expense"]), "items": items,
    }


@router.get("/monthly-summary")
async def monthly_summary(
    year: int = Query(ge=1, le=9999),
    month: int = Query(ge=1, le=12),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(admin),
):
    """Current balances grouped by obligation period, regardless of payment date."""
    as_of = today_in_bogota()
    statement = (
        select(MonthlyObligation, Contract, Property)
        .join(Contract, Contract.id == MonthlyObligation.contract_id)
        .join(Property, Property.id == Contract.property_id)
        .where(MonthlyObligation.period_year == year, MonthlyObligation.period_month == month)
        .order_by(Property.name, Property.id)
    )
    totals = dict.fromkeys(("billed", "fees", "paid", "outstanding"), Decimal("0.00"))
    groups = {}
    for obligation, contract, prop in (await db.execute(statement)).all():
        balance = await obligation_balance(db, obligation, as_of=as_of, include_reservations=False)
        row = groups.setdefault(prop.id, {
            "property_id": prop.id, "name": prop.name,
            **dict.fromkeys(totals, Decimal("0.00")),
        })
        amounts = {
            "billed": obligation.amount,
            "fees": balance["late_fee_accrued"],
            "paid": balance["paid"],
            "outstanding": balance["total_outstanding"],
        }
        for key, amount in amounts.items():
            row[key] += amount
            totals[key] += amount

    def serialize(row):
        return {key: str(value) if key in totals else value for key, value in row.items()}

    return {"as_of": as_of, "totals": serialize(totals),
            "properties": [serialize(row) for row in groups.values()]}


@router.get("/processing-status")
async def processing_status(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(admin),
):
    """Administrative health summary for bank intake and receipt delivery."""
    from app.core.config import settings
    from app.services.scheduler import scheduler
    from app.services.email_notifications import delivery_is_configured
    worker = await db.get(ImapWorkerStatus, 1)
    imap_configured = bool(
        settings.imap_host and mailbox()
        and settings.imap_password.get_secret_value() and settings.allowed_senders
    )
    imap_polling = scheduler.running and any(
        job.id == "imap-payments" for job in scheduler.get_jobs()
    )
    if imap_polling:
        imap_status = "active"
    elif os.environ.get("PATCH009_TEST_MODE") == "1":
        imap_status = "paused_test_mode"
    elif imap_configured:
        imap_status = "not_scheduled"
    else:
        imap_status = "not_configured"
    notice_rows = (await db.execute(
        select(BankPaymentNotice.status, func.count(BankPaymentNotice.id))
        .group_by(BankPaymentNotice.status)
    )).all()
    email_rows = (await db.execute(
        select(OutboundEmail.status, func.count(OutboundEmail.id))
        .group_by(OutboundEmail.status)
    )).all()
    return {
        "imap_enabled": imap_polling,
        "bank_auth_configured": bool(settings.imap_trusted_authserv_id.strip()),
        "smtp_configured": delivery_is_configured(),
        "same_mailbox": bool(mailbox() and mailbox().strip().lower() == sender_address().strip().lower()),
        "messaging_configured": relay_ready(),
        "whatsapp_configured": relay_ready() and bool(preferences().get("whatsapp")),
        "imap_configured": imap_configured,
        "imap_polling": imap_polling,
        "imap_status": imap_status,
        "imap_poll_seconds": settings.imap_poll_seconds,
        "last_run_at": worker.last_run_at.isoformat() if worker and worker.last_run_at else None,
        "last_success_at": worker.last_success_at.isoformat() if worker and worker.last_success_at else None,
        "last_error": worker.last_error if worker else None,
        "processed_last_run": worker.processed_last_run if worker else 0,
        "notices": dict(notice_rows),
        "emails": dict(email_rows),
    }


@router.get("/email-deliveries")
async def list_email_deliveries(
    status: str = "failed",
    db: AsyncSession = Depends(get_db),
    _: User = Depends(admin),
):
    """List sanitized delivery state for administrators to investigate failures."""
    if status not in {"pending", "sending", "sent", "failed"}:
        raise HTTPException(422, "Estado de correo no válido")
    rows = (await db.scalars(
        select(OutboundEmail)
        .where(OutboundEmail.status == status)
        .order_by(OutboundEmail.created_at.desc(), OutboundEmail.id.desc())
        .limit(200)
    )).all()
    return [
        {
            "id": row.id,
            "channel": "WhatsApp" if row.dedupe_key.startswith("wa:") else "Correo",
            "recipient": row.recipient,
            "subject": row.subject,
            "status": row.status,
            "attempts": row.attempts,
            "last_error": row.last_error,
            "created_at": row.created_at.isoformat(),
            "sent_at": row.sent_at.isoformat() if row.sent_at else None,
        }
        for row in rows
    ]


@router.post("/email-deliveries/{email_id}/retry")
async def retry_email_delivery(
    email_id: int,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    row = await db.scalar(
        select(OutboundEmail).where(OutboundEmail.id == email_id).with_for_update()
    )
    if row is None:
        raise HTTPException(404, "Envío no encontrado")
    if row.status != "failed":
        raise HTTPException(409, "Solo se puede reintentar un envío fallido")
    row.status = "pending"
    row.attempts = 0
    row.last_error = None
    row.locked_at = None
    db.add(AuditEvent(
        actor_id=actor.id,
        entity_type="outbound_email",
        entity_id=str(row.id),
        action="outbound_email.retry_requested",
        details={"recipient": row.recipient, "subject": row.subject},
    ))
    await db.commit()
    return {"id": row.id, "status": row.status}


async def _legacy_unallocated_count(db: AsyncSession, contract_id: int) -> int:
    allocated = select(PaymentAllocation.id).where(PaymentAllocation.payment_id == Payment.id).exists()
    return int(
        await db.scalar(
            select(func.count(Payment.id)).where(
                Payment.contract_id == contract_id,
                Payment.status == PaymentStatus.PAID,
                ~allocated,
            )
        )
        or 0
    )


@router.get("/obligations")
async def financial_obligations(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    statement = (
        select(MonthlyObligation, Contract, Property)
        .join(Contract, Contract.id == MonthlyObligation.contract_id)
        .join(Property, Property.id == Contract.property_id)
    )
    if user.role == Role.OWNER:
        statement = statement.where(Property.owner_id == user.id)
    elif user.role == Role.TENANT:
        statement = statement.where(Contract.tenant_id == user.id)
    elif user.role not in {Role.ADMIN, Role.SUPER_ADMIN}:
        raise HTTPException(403, "Sin acceso a obligaciones")

    rows = (
        await db.execute(
            statement.order_by(
                MonthlyObligation.period_year.desc(),
                MonthlyObligation.period_month.desc(),
                MonthlyObligation.due_date,
            )
        )
    ).all()
    names = {}
    if user.role in {Role.ADMIN, Role.SUPER_ADMIN}:
        names = dict((await db.execute(select(User.id, User.full_name).where(
            User.id.in_({contract.tenant_id for _, contract, _ in rows})
        ))).all())
    legacy_counts = {}
    result = []
    for obligation, contract, prop in rows:
        balance = await obligation_balance(db, obligation)
        if contract.id not in legacy_counts:
            legacy_counts[contract.id] = await _legacy_unallocated_count(db, contract.id)
        result.append(
            {
                "id": obligation.id,
                "contract_id": contract.id,
                "property": prop.name,
                "tenant_id": contract.tenant_id,
                "year": obligation.period_year,
                "month": obligation.period_month,
                "due_date": obligation.due_date.isoformat(),
                "amount": str(obligation.amount),
                "details": obligation.details,
                "property_id": prop.id,
                "tenant_name": names.get(contract.tenant_id),
                "paid": str(balance["paid"]),
                "active_contract": contract.active,
                "principal_outstanding": str(balance["principal_outstanding"]),
                "late_fee_accrued": str(balance["late_fee_accrued"]),
                "late_fee_outstanding": str(balance["late_fee_outstanding"]),
                "total_outstanding": str(balance["total_outstanding"]),
                "reserved_amount": str(balance["reserved_amount"]),
                "available_to_pay": str(balance["available_to_pay"]),
                "late_days": balance["late_days"],
                "fee_rate": balance["fee_rate"],
                "fee_grace_days": balance["fee_grace_days"],
                "has_unallocated_payments": legacy_counts[contract.id] > 0,
            }
        )
    return result


@router.post("/payment-intents")
async def create_intent(
    data: PaymentIntentCreate,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_roles(Role.TENANT)),
):
    intent = await create_payment_intent(db, data=data, tenant=user)
    allocations = (
        await db.scalars(
            select(PaymentIntentAllocation)
            .where(PaymentIntentAllocation.intent_id == intent.id)
            .order_by(PaymentIntentAllocation.obligation_id)
        )
    ).all()
    return {
        "id": intent.id,
        "contract_id": intent.contract_id,
        "reference": intent.reference,
        "amount": str(intent.amount),
        "status": intent.status,
        "created_at": intent.created_at.isoformat(),
        "allocations": [
            {"obligation_id": row.obligation_id, "amount": str(row.amount)} for row in allocations
        ],
    }


@router.get("/payment-intents")
async def list_intents(
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    statement = select(PaymentIntent, Contract, Property).join(
        Contract, Contract.id == PaymentIntent.contract_id
    ).join(Property, Property.id == Contract.property_id)
    if user.role == Role.TENANT:
        statement = statement.where(PaymentIntent.tenant_id == user.id)
    elif user.role == Role.OWNER:
        statement = statement.where(Property.owner_id == user.id)
    elif user.role not in {Role.ADMIN, Role.SUPER_ADMIN}:
        raise HTTPException(403, "Sin acceso a declaraciones de pago")
    if status is not None:
        if status not in {"pending", "confirmed", "cancelled"}:
            raise HTTPException(422, "Estado de declaración no válido")
        statement = statement.where(PaymentIntent.status == status)

    rows = (
        await db.execute(statement.order_by(PaymentIntent.created_at.desc(), PaymentIntent.id.desc()))
    ).all()
    result = []
    pending_ids = [intent.id for intent, _, _ in rows if intent.status == "pending"]
    reviews = {}
    if pending_ids:
        notices = await db.execute(select(BankPaymentNotice.intent_id, BankPaymentNotice.status)
                                   .where(BankPaymentNotice.intent_id.in_(pending_ids))
                                   .order_by(BankPaymentNotice.id))
        reviews = {intent_id: status for intent_id, status in notices}
    tenants = {}
    if rows and user.role in {Role.ADMIN, Role.SUPER_ADMIN}:
        people = await db.execute(select(User.id, User.full_name, User.identity_number)
                                  .where(User.id.in_({row[0].tenant_id for row in rows})))
        for uid, name, document in people:
            tenants[uid] = {"tenant_name": name,
                            "document_suffix": document[-4:] if document and len(document) > 4 else None}
    for intent, contract, prop in rows:
        allocations = (
            await db.scalars(
                select(PaymentIntentAllocation)
                .where(PaymentIntentAllocation.intent_id == intent.id)
                .order_by(PaymentIntentAllocation.obligation_id)
            )
        ).all()
        result.append(
            {
                "id": intent.id,
                "contract_id": intent.contract_id,
                "tenant_id": intent.tenant_id,
                "property": prop.name,
                "reference": intent.reference,
                "amount": str(intent.amount),
                "status": intent.status,
                "review_status": reviews.get(intent.id),
                **tenants.get(intent.tenant_id, {}),
                "created_at": intent.created_at.isoformat(),
                "confirmed_at": intent.confirmed_at.isoformat() if intent.confirmed_at else None,
                "payment_id": intent.payment_id,
                "allocations": [
                    {"obligation_id": row.obligation_id, "amount": str(row.amount)}
                    for row in allocations
                ],
            }
        )
    return result


@router.delete("/payment-intents/{intent_id}")
async def cancel_intent(
    intent_id: int,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(current_user),
):
    intent = await db.scalar(select(PaymentIntent).where(PaymentIntent.id == intent_id).with_for_update())
    if intent is None:
        raise HTTPException(404, "Declaración de pago no encontrada")
    if user.role not in {Role.ADMIN, Role.SUPER_ADMIN} and not (
        user.role == Role.TENANT and intent.tenant_id == user.id
    ):
        raise HTTPException(404, "Declaración de pago no encontrada")
    if intent.status != "pending":
        raise HTTPException(409, "Solo se puede cancelar una declaración pendiente")
    intent.status = "cancelled"
    db.add(
        AuditEvent(
            actor_id=user.id,
            entity_type="payment_intent",
            entity_id=str(intent.id),
            action="payment_intent.cancelled",
            details={"reference": intent.reference},
        )
    )
    await db.commit()
    return {"id": intent.id, "status": intent.status}


@router.post("/payment-intents/{intent_id}/confirm")
async def confirm_intent_manually(
    intent_id: int,
    data: PaymentIntentConfirm,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    intent = await db.get(PaymentIntent, intent_id)
    if intent is None:
        raise HTTPException(404, "Declaración de pago no encontrada")
    payment = await confirm_payment_intent(
        db,
        intent=intent,
        paid_at=data.paid_at,
        actor=actor,
        source="manual",
        external_id=f"intent-{intent.reference}",
    )
    return {"id": payment.id, "status": payment.status.value, "receipt": f"/api/payments/{payment.id}/receipt"}


@router.get("/bank-notices")
async def list_bank_notices(
    status: str = "pending",
    db: AsyncSession = Depends(get_db),
    _: User = Depends(admin),
):
    if status not in {"pending", "matched", "rejected"}:
        raise HTTPException(422, "Estado de aviso bancario no válido")
    rows = (
        await db.scalars(
            select(BankPaymentNotice)
            .where(BankPaymentNotice.status == status)
            .order_by(BankPaymentNotice.created_at.desc(), BankPaymentNotice.id.desc())
            .limit(200)
        )
    ).all()
    return [
        {
            "id": row.id,
            "intent_id": row.intent_id,
            "payment_id": row.payment_id,
            "sender": row.sender,
            "subject": row.subject,
            "contract_id": row.contract_id,
            "amount": str(row.amount) if row.amount is not None else None,
            "reference": row.reference,
            "paid_at": row.paid_at.isoformat() if row.paid_at else None,
            "status": row.status,
            "review_reason": row.review_reason,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@router.post("/bank-notices/{notice_id}/match")
async def match_bank_notice(
    notice_id: int,
    data: BankNoticeMatch,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    notice = await db.scalar(
        select(BankPaymentNotice).where(BankPaymentNotice.id == notice_id).with_for_update()
    )
    if notice is None:
        raise HTTPException(404, "Aviso bancario no encontrado")
    if notice.status != "pending":
        raise HTTPException(409, "El aviso ya fue revisado")
    if notice.amount is None or notice.contract_id is None or notice.paid_at is None:
        raise HTTPException(422, "El aviso no contiene datos suficientes para una asignación segura")
    intent = await db.scalar(
        select(PaymentIntent).where(PaymentIntent.id == data.intent_id).with_for_update()
    )
    if intent is None or intent.status != "pending":
        raise HTTPException(404, "Declaración pendiente no encontrada")
    if intent.contract_id != notice.contract_id or money(Decimal(intent.amount)) != money(Decimal(notice.amount)):
        raise HTTPException(409, "Contrato o importe no coinciden con la declaración")
    if not notice.reference or notice.reference != intent.reference:
        raise HTTPException(409, "La referencia del aviso no coincide con la declaración")
    payment = await confirm_payment_intent(
        db,
        intent=intent,
        paid_at=notice.paid_at,
        actor=actor,
        source="manual_review",
        external_id=f"notice-{notice.fingerprint}",
        raw={"sender": notice.sender, "subject": notice.subject},
        notice=notice,
    )
    return {"notice_id": notice.id, "payment_id": payment.id, "status": notice.status, "receipt": f"/api/payments/{payment.id}/receipt"}


@router.post("/bank-notices/{notice_id}/reject")
async def reject_bank_notice(
    notice_id: int,
    data: BankNoticeReject,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    notice = await db.scalar(
        select(BankPaymentNotice).where(BankPaymentNotice.id == notice_id).with_for_update()
    )
    if notice is None:
        raise HTTPException(404, "Aviso bancario no encontrado")
    if notice.status != "pending":
        raise HTTPException(409, "El aviso ya fue revisado")
    notice.status = "rejected"
    notice.review_reason = data.reason
    if notice.intent_id:
        await notify_unconfirmed(db, notice)
    db.add(
        AuditEvent(
            actor_id=actor.id,
            entity_type="bank_payment_notice",
            entity_id=str(notice.id),
            action="bank_payment_notice.rejected",
            details={"reason": data.reason, "fingerprint": notice.fingerprint},
        )
    )
    await db.commit()
    return {"id": notice.id, "status": notice.status}


@router.get("/unallocated-payments")
async def list_unallocated_payments(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(admin),
):
    allocated = select(PaymentAllocation.id).where(PaymentAllocation.payment_id == Payment.id).exists()
    rows = (
        await db.scalars(
            select(Payment)
            .where(Payment.status == PaymentStatus.PAID, ~allocated)
            .order_by(Payment.paid_at, Payment.id)
            .limit(200)
        )
    ).all()
    result = []
    for payment in rows:
        contract = await db.get(Contract, payment.contract_id)
        prop = await db.get(Property, contract.property_id) if contract else None
        result.append(
            {
                "id": payment.id,
                "contract_id": payment.contract_id,
                "property": prop.name if prop else "",
                "amount": str(payment.amount),
                "paid_at": payment.paid_at.isoformat(),
                "reference": payment.reference,
                "source": payment.source,
            }
        )
    return result


@router.post("/unallocated-payments/{payment_id}/allocate")
async def allocate_legacy_payment(
    payment_id: int,
    data: PaymentAllocationUpdate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    payment = await db.scalar(select(Payment).where(Payment.id == payment_id).with_for_update())
    if payment is None or payment.status != PaymentStatus.PAID:
        raise HTTPException(404, "Pago no disponible para asignación")
    existing = await db.scalar(
        select(PaymentAllocation.id).where(PaymentAllocation.payment_id == payment.id)
    )
    if existing:
        raise HTTPException(409, "El pago ya tiene asignaciones")

    contract = await db.get(Contract, payment.contract_id)
    if contract is None:
        raise HTTPException(409, "Contrato asociado no encontrado")
    if contract.payment_allocation_order is None:
        raise HTTPException(409, "El contrato debe actualizarse y registrar la imputación de abonos antes de asignar el pago")
    if contract.late_fee_enabled and contract.late_fee_daily_rate is None:
        raise HTTPException(409, "El contrato debe actualizarse con su tasa diaria de mora antes de asignar el pago")
    total = money(sum((Decimal(row.amount) for row in data.allocations), Decimal("0")))
    if total != money(Decimal(payment.amount)):
        raise HTTPException(422, "La suma de asignaciones debe coincidir con el valor del pago")

    created = []
    payment_day = local_day(payment.paid_at)
    for requested in sorted(data.allocations, key=lambda item: item.obligation_id):
        obligation = await db.scalar(
            select(MonthlyObligation)
            .where(
                MonthlyObligation.id == requested.obligation_id,
                MonthlyObligation.contract_id == payment.contract_id,
            )
            .with_for_update()
        )
        if obligation is None:
            raise HTTPException(404, "Obligación no encontrada en el contrato del pago")
        balance = await obligation_balance(db, obligation, as_of=payment_day, include_reservations=True)
        amount = money(Decimal(requested.amount))
        if amount > balance["total_outstanding"]:
            raise HTTPException(409, "La asignación supera el saldo pendiente de la obligación")
        principal_amount = min(amount, balance["principal_outstanding"])
        fee_amount = min(amount - principal_amount, balance["late_fee_outstanding"])
        if money(principal_amount + fee_amount) != amount:
            raise HTTPException(409, "No fue posible distribuir la asignación en los saldos")
        created.append(
            PaymentAllocation(
                payment_id=payment.id,
                obligation_id=obligation.id,
                amount=amount,
                principal_amount=money(principal_amount),
                late_fee_amount=money(fee_amount),
            )
        )

    db.add_all(created)
    db.add(
        AuditEvent(
            actor_id=actor.id,
            entity_type="payment",
            entity_id=str(payment.id),
            action="payment.allocations_reconciled",
            details={
                "allocations": [
                    {"obligation_id": row.obligation_id, "amount": str(row.amount)}
                    for row in created
                ]
            },
        )
    )
    await db.commit()
    return {"payment_id": payment.id, "allocated": str(total)}


@router.post("/manual-payment")
async def manual_payment(declaration: PaymentIntentCreate, confirmation: PaymentIntentConfirm,
                         db: AsyncSession = Depends(get_db), actor: User = Depends(admin)):
    return await register_manual(db, actor, declaration, confirmation)


@router.post("/manual-payment/with-proofs")
async def manual_with_proofs(files: list[UploadFile], declaration: str = Form(...),
                             confirmation: str = Form(...), db: AsyncSession = Depends(get_db),
                             actor: User = Depends(admin)):
    try:
        data = PaymentIntentCreate.model_validate_json(declaration)
        paid = PaymentIntentConfirm.model_validate_json(confirmation)
    except ValidationError:
        raise HTTPException(422, "Revisa la obligación, el importe y la fecha del pago.")
    uploads = await validate_proofs(files)
    return await register_manual(db, actor, data, paid, uploads)


async def register_manual(db, actor, declaration, confirmation, uploads=()):
    if confirmation.paid_at > datetime.now(timezone.utc):
        raise HTTPException(422, "El pago no puede tener una fecha futura")
    contract = await db.get(Contract, declaration.contract_id)
    if not contract:
        raise HTTPException(404, "Contrato no encontrado")
    tenant = await db.get(User, contract.tenant_id)
    intent = await create_payment_intent(db, data=declaration, tenant=tenant, manual_actor=actor)
    if uploads:
        stage_proofs(db, actor, f"intent-{intent.id}", uploads)
    payment = await confirm_payment_intent(db, intent=intent, paid_at=confirmation.paid_at,
                                           actor=actor, source="manual", external_id=f"intent-{intent.reference}")
    return {"id": payment.id, "receipt": f"/api/payments/{payment.id}/receipt"}


@router.get("/comparison")
async def compare_cash(start: str = Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$"),
                       end: str = Query(pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$"),
                       ids: list[int] = Query(default=[]), db: AsyncSession = Depends(get_db),
                       user: User = Depends(require_roles(Role.SUPER_ADMIN, Role.ADMIN, Role.OWNER))):
    first, last = [int(v[:4])*12 + int(v[5:])-1 for v in (start, end)]
    if not 1900*12 <= first <= last < 9999*12 or last-first >= 36:
        raise HTTPException(422, "Selecciona entre 1 y 36 meses consecutivos")
    props = select(Property.id, Property.name)
    if user.role == Role.OWNER:
        props = props.where(Property.owner_id == user.id)
    if ids:
        props = props.where(Property.id.in_(ids))
    names = dict((await db.execute(props.order_by(Property.name, Property.id))).all())
    begin = datetime(first//12, first%12+1, 1, tzinfo=BOGOTA)
    stop = datetime((last+1)//12, (last+1)%12+1, 1, tzinfo=BOGOTA)
    income = select(Contract.property_id, func.to_char(func.timezone(BOGOTA.key, Payment.paid_at), "YYYY-MM"),
                    func.sum(Payment.amount)).join(Payment, Payment.contract_id == Contract.id).where(
        Contract.property_id.in_(names.keys()), Payment.status == PaymentStatus.PAID,
        Payment.paid_at >= begin, Payment.paid_at < stop).group_by(Contract.property_id, literal_column("2"))
    expense = select(PropertyExpense.property_id, func.to_char(PropertyExpense.paid_on, "YYYY-MM"),
                     func.sum(PropertyExpense.amount)).where(
        PropertyExpense.property_id.in_(names.keys()), PropertyExpense.void_reason.is_(None),
        PropertyExpense.paid_on >= begin.date(), PropertyExpense.paid_on < stop.date()
    ).group_by(PropertyExpense.property_id, literal_column("2"))
    received = {(i, p): v for i, p, v in await db.execute(income)}
    spent = {(i, p): v for i, p, v in await db.execute(expense)}
    result = []
    for index in range(first, last+1):
        period = f"{index//12:04}-{index%12+1:02}"
        for pid, name in names.items():
            inc, cost = received.get((pid, period), 0), spent.get((pid, period), 0)
            result.append(dict(period=period, property_id=pid, name=name, income=str(inc),
                               expense=str(cost), net=str(inc-cost)))
    return result
