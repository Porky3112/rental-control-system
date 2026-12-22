"""Receivable balances, payment declarations, and payment allocations."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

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
    User,
)
from app.schemas import PaymentIntentCreate
from app.services.receipts import generate_receipt
from app.services.email_notifications import (
    enqueue_bank_review_notice,
    enqueue_payment_report,
    enqueue_user_email,
)


CENT = Decimal("0.01")
PERCENT = Decimal("100")
BOGOTA = ZoneInfo("America/Bogota")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def local_day(value: datetime) -> date:
    if value.tzinfo is None or value.utcoffset() is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(BOGOTA).date()


def today_in_bogota() -> date:
    return datetime.now(timezone.utc).astimezone(BOGOTA).date()


async def obligation_balance(
    db: AsyncSession,
    obligation: MonthlyObligation,
    *,
    as_of: date | None = None,
    include_reservations: bool = True,
) -> dict:
    """Calculate simple daily late fee and remaining balance for one obligation."""
    as_of = as_of or today_in_bogota()
    principal = Decimal(obligation.amount)
    accrued_fee = Decimal("0")
    fee_paid = Decimal("0")
    paid = Decimal("0")
    daily = getattr(obligation, "fee_rate", None)
    if daily is None:
        contract = await db.get(Contract, obligation.contract_id)
        daily = contract.late_fee_daily_rate if contract and contract.late_fee_enabled else 0
    rate = Decimal(daily or 0) / PERCENT
    grace = getattr(obligation, "fee_grace_days", 0) or 0

    rows = (
        await db.execute(
            select(PaymentAllocation, Payment.paid_at)
            .join(Payment, Payment.id == PaymentAllocation.payment_id)
            .where(
                PaymentAllocation.obligation_id == obligation.id,
                Payment.status == PaymentStatus.PAID,
            )
            .order_by(Payment.paid_at, Payment.id, PaymentAllocation.id)
        )
    ).all()

    cursor = obligation.due_date + timedelta(days=grace + 1)
    for allocation, paid_at in rows:
        payment_day = local_day(paid_at)
        if payment_day > as_of:
            continue
        paid += Decimal(allocation.amount)
        if payment_day >= cursor:
            days = (payment_day - cursor).days + 1
            if principal > 0 and rate > 0:
                accrued_fee += principal * rate * days
            cursor = payment_day + timedelta(days=1)
        principal = max(Decimal("0"), principal - Decimal(allocation.principal_amount or 0))
        fee_paid += Decimal(allocation.late_fee_amount or 0)

    if cursor <= as_of and principal > 0 and rate > 0:
        days = (as_of - cursor).days + 1
        accrued_fee += principal * rate * days

    principal_outstanding = money(max(Decimal("0"), principal))
    fee_outstanding = money(max(Decimal("0"), money(accrued_fee) - fee_paid))
    total_outstanding = money(principal_outstanding + fee_outstanding)
    reserved = Decimal("0")
    if include_reservations:
        reserved = await db.scalar(
            select(func.coalesce(func.sum(PaymentIntentAllocation.amount), 0))
            .join(PaymentIntent, PaymentIntent.id == PaymentIntentAllocation.intent_id)
            .where(
                PaymentIntentAllocation.obligation_id == obligation.id,
                PaymentIntent.status == "pending",
            )
        ) or Decimal("0")
    reserved = money(Decimal(reserved))
    return {
        "principal_outstanding": principal_outstanding,
        "paid": money(paid),
        "late_fee_accrued": money(accrued_fee),
        "late_fee_outstanding": fee_outstanding,
        "total_outstanding": total_outstanding,
        "reserved_amount": reserved,
        "available_to_pay": money(max(Decimal("0"), total_outstanding - reserved)),
        "late_days": max(0, (as_of - obligation.due_date).days),
        "fee_days": max(0, (as_of - obligation.due_date).days - grace) if rate else 0,
        "fee_rate": str(daily or 0),
        "fee_grace_days": grace,
    }


async def create_payment_intent(
    db: AsyncSession,
    *,
    data: PaymentIntentCreate,
    tenant: User,
    manual_actor: User | None = None,
) -> PaymentIntent:
    """Reserve selected obligation amounts and issue a unique transfer reference."""
    contract = await db.scalar(
        select(Contract)
        .where(Contract.id == data.contract_id, Contract.tenant_id == tenant.id, Contract.active.is_(True))
        .with_for_update()
    )
    if contract is None:
        raise HTTPException(404, "Contrato activo no encontrado")
    if contract.payment_allocation_order is None:
        raise HTTPException(409, "La administración debe actualizar el contrato y dejar registrada la imputación de abonos antes de declarar pagos")
    if contract.late_fee_enabled and contract.late_fee_daily_rate is None:
        raise HTTPException(409, "La administración debe actualizar la mora diaria del contrato antes de declarar pagos")

    allocation_rows = []
    total = Decimal("0")
    for requested in sorted(data.allocations, key=lambda item: item.obligation_id):
        obligation = await db.scalar(
            select(MonthlyObligation)
            .where(
                MonthlyObligation.id == requested.obligation_id,
                MonthlyObligation.contract_id == contract.id,
            )
            .with_for_update()
        )
        if obligation is None:
            raise HTTPException(404, "La obligación no pertenece al contrato seleccionado")
        balance = await obligation_balance(db, obligation)
        amount = money(Decimal(requested.amount))
        if amount > balance["available_to_pay"]:
            raise HTTPException(
                409,
                f"El abono supera el saldo disponible de la obligación {obligation.id}",
            )
        allocation_rows.append((obligation, amount))
        total += amount

    total = money(total)
    if total <= 0:
        raise HTTPException(422, "El valor total del abono debe ser mayor que cero")

    intent = PaymentIntent(
        contract_id=contract.id,
        tenant_id=tenant.id,
        reference=f"CA-{uuid4().hex[:20].upper()}",
        amount=total,
        status="pending",
    )
    db.add(intent)
    await db.flush()
    for obligation, amount in allocation_rows:
        db.add(
            PaymentIntentAllocation(
                intent_id=intent.id,
                obligation_id=obligation.id,
                amount=amount,
            )
        )
    if manual_actor:
        db.add(AuditEvent(actor_id=manual_actor.id, entity_type="payment_intent", entity_id=str(intent.id),
                          action="payment_intent.manual", details={"contract_id": contract.id}))
        await db.flush()
        return intent
    await enqueue_user_email(
        db,
        user=tenant,
        subject="Declaración de pago creada",
        body=(
            f"Se registró tu declaración de pago.\nReferencia: {intent.reference}\n"
            f"Contrato: {contract.id}\nValor total: $ {total}. "
            "Esta referencia aún no confirma el pago. Consulta Pagar en la plataforma "
            "y transfiere el valor exacto indicando la referencia."
        ),
        dedupe_key=f"payment-intent:{intent.id}:created",
    )
    db.add(
        AuditEvent(
            actor_id=tenant.id,
            entity_type="payment_intent",
            entity_id=str(intent.id),
            action="payment_intent.created",
            details={
                "contract_id": contract.id,
                "reference": intent.reference,
                "amount": str(total),
                "allocations": [
                    {"obligation_id": obligation.id, "amount": str(amount)}
                    for obligation, amount in allocation_rows
                ],
            },
        )
    )
    await db.commit()
    await db.refresh(intent)
    return intent


async def confirm_payment_intent(
    db: AsyncSession,
    *,
    intent: PaymentIntent,
    paid_at: datetime,
    actor: User | None,
    source: str,
    external_id: str,
    raw: dict | None = None,
    notice: BankPaymentNotice | None = None,
) -> Payment:
    """Confirm a declaration and persist receipt, allocation, and audit atomically."""
    locked = await db.scalar(
        select(PaymentIntent).where(PaymentIntent.id == intent.id).with_for_update()
    )
    if locked is None:
        raise HTTPException(404, "Declaración de pago no encontrada")
    if locked.status != "pending":
        raise HTTPException(409, "La declaración ya fue procesada")

    contract = await db.get(Contract, locked.contract_id)
    prop = await db.get(Property, contract.property_id) if contract else None
    tenant = await db.get(User, locked.tenant_id)
    if contract is None or prop is None or tenant is None:
        raise HTTPException(409, "No se encontraron los datos del contrato para registrar el pago")
    if contract.payment_allocation_order is None:
        raise HTTPException(409, "El contrato debe registrar la imputación de abonos antes de confirmar el pago")
    if contract.late_fee_enabled and contract.late_fee_daily_rate is None:
        raise HTTPException(409, "El contrato debe registrar su tasa de mora diaria antes de confirmar el pago")

    allocations = (
        await db.scalars(
            select(PaymentIntentAllocation)
            .where(PaymentIntentAllocation.intent_id == locked.id)
            .order_by(PaymentIntentAllocation.obligation_id)
        )
    ).all()
    declared_total = money(sum((Decimal(row.amount) for row in allocations), Decimal("0")))
    if declared_total != money(Decimal(locked.amount)):
        raise HTTPException(409, "La suma de los abonos no coincide con la declaración")

    payment = Payment(
        contract_id=locked.contract_id,
        amount=locked.amount,
        paid_at=paid_at,
        reference=locked.reference,
        source=source,
        external_id=external_id,
        status=PaymentStatus.PAID,
        raw_notification=raw or {},
    )
    db.add(payment)
    await db.flush()

    for requested in allocations:
        obligation = await db.scalar(
            select(MonthlyObligation)
            .where(MonthlyObligation.id == requested.obligation_id)
            .with_for_update()
        )
        if obligation is None or obligation.contract_id != locked.contract_id:
            raise HTTPException(409, "Una obligación de la declaración dejó de ser válida")
        amount = money(Decimal(requested.amount))
        balance = await obligation_balance(db, obligation, as_of=local_day(paid_at), include_reservations=True)
        other_reserved = max(Decimal("0"), balance["reserved_amount"] - amount)
        available_after_other_reservations = money(max(Decimal("0"), balance["total_outstanding"] - other_reserved))
        if amount > available_after_other_reservations:
            raise HTTPException(409, "El abono declarado supera el saldo al confirmar el pago")

        principal_balance = balance["principal_outstanding"]
        fee_balance = balance["late_fee_outstanding"]
        principal_amount = min(amount, principal_balance)
        fee_amount = min(amount - principal_amount, fee_balance)
        if money(principal_amount + fee_amount) != amount:
            raise HTTPException(409, "No fue posible distribuir el abono en los saldos vigentes")
        db.add(
            PaymentAllocation(
                payment_id=payment.id,
                obligation_id=obligation.id,
                amount=amount,
                principal_amount=money(principal_amount),
                late_fee_amount=money(fee_amount),
            )
        )

    payment.receipt_path = generate_receipt(
        payment.id,
        tenant.full_name,
        prop.name,
        Decimal(payment.amount),
        paid_at.isoformat(),
        payment.reference,
    )
    locked.status = "confirmed"
    locked.confirmed_at = datetime.now(timezone.utc)
    locked.confirmed_by_user_id = actor.id if actor else None
    locked.payment_id = payment.id
    if notice is not None:
        notice.status = "matched"
        notice.intent_id = locked.id
        notice.payment_id = payment.id
        notice.review_reason = "Coincidencia revisada y confirmada por administrador"

    db.add(
        AuditEvent(
            actor_id=actor.id if actor else None,
            entity_type="payment",
            entity_id=str(payment.id),
            action="payment.bank_notice_confirmed" if source in {"imap", "bancolombia_qr"} else "payment.intent_confirmed",
            details={
                "contract_id": locked.contract_id,
                "payment_intent_id": locked.id,
                "amount": str(payment.amount),
                "source": source,
                "allocation_order": contract.payment_allocation_order,
                "allocations": [
                    {"obligation_id": row.obligation_id, "amount": str(row.amount)}
                    for row in allocations
                ],
            },
        )
    )
    await enqueue_payment_report(
        db,
        payment_id=payment.id,
        contract=contract,
        prop=prop,
        tenant=tenant,
        amount=str(payment.amount),
        reference=payment.reference,
        paid_at=paid_at,
        receipt_path=payment.receipt_path,
    )
    await db.commit()
    await db.refresh(payment)
    return payment


async def notify_unconfirmed(db: AsyncSession, notice: BankPaymentNotice) -> None:
    """Only contact a tenant for an authenticated, identifiable pending reference."""
    intent = await db.scalar(select(PaymentIntent).where(
        PaymentIntent.reference == notice.reference,
        PaymentIntent.contract_id == notice.contract_id,
        PaymentIntent.status == "pending",
    ).with_for_update())
    if intent is None:
        return
    notice.intent_id = intent.id
    status = "Aviso descartado por administración" if notice.status == "rejected" else "Aviso en revisión"
    await enqueue_user_email(
        db, user=await db.get(User, intent.tenant_id),
        subject=f"Pago sin confirmar · {intent.reference}",
        body=(f"{status}. La plataforma no ha registrado un pago para la referencia "
              f"{intent.reference} del contrato #{intent.contract_id}. "
              "Esto no indica que el banco haya rechazado la transferencia. "
              "Si ya transferiste, conserva el comprobante y contacta a administración antes de volver a pagar."),
        dedupe_key=f"unconfirmed:{notice.id}:{notice.status}",
    )


async def process_bank_payment_notice(
    db: AsyncSession,
    *,
    fingerprint: str,
    sender: str,
    subject: str,
    sender_is_allowed: bool,
    sender_is_authenticated: bool,
    parsed: dict | None,
    parse_error: str,
    source: str = "imap",
    review_only: str = "",
) -> dict:
    """Auto-confirm only an allowlisted sender with an exact pending declaration."""
    existing = await db.scalar(
        select(BankPaymentNotice).where(BankPaymentNotice.fingerprint == fingerprint)
    )
    if existing is not None:
        return {"status": existing.status, "notice_id": existing.id, "duplicate": True}

    notice = BankPaymentNotice(
        fingerprint=fingerprint,
        sender=(sender or "")[:255],
        # The message body and subject are deliberately not persisted or returned.
        subject="",
        contract_id=parsed.get("contract_id") if parsed else None,
        amount=parsed.get("amount") if parsed else None,
        reference=(parsed.get("reference")[:160] if parsed and parsed.get("reference") else None),
        paid_at=parsed.get("paid_at") if parsed else None,
        status="pending",
    )
    db.add(notice)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        existing = await db.scalar(
            select(BankPaymentNotice).where(BankPaymentNotice.fingerprint == fingerprint)
        )
        if existing is not None:
            return {"status": existing.status, "notice_id": existing.id, "duplicate": True}
        raise

    reason = ""
    if review_only:
        reason = review_only
    elif not sender_is_allowed:
        reason = "Remitente no autorizado; requiere revisión administrativa"
    elif not sender_is_authenticated:
        reason = "No se pudo validar DMARC desde el servidor de correo confiable; requiere revisión administrativa"
    elif parsed is None:
        reason = parse_error or "Formato de aviso no reconocido; requiere revisión administrativa"
    else:
        intent = await db.scalar(
            select(PaymentIntent)
            .where(PaymentIntent.reference == parsed["reference"])
            .with_for_update()
        )
        if intent is None:
            reason = "No existe declaración con esa referencia"
        elif intent.status != "pending":
            reason = "La declaración ya fue procesada o cancelada"
        elif intent.contract_id != parsed["contract_id"]:
            reason = "El contrato no coincide con la declaración"
        elif money(Decimal(intent.amount)) != money(Decimal(parsed["amount"])):
            reason = "El importe no coincide con la declaración"
        else:
            contract = await db.get(Contract, intent.contract_id)
            if contract is None or contract.payment_allocation_order is None:
                reason = "El contrato requiere actualización de la imputación de abonos"
            elif contract.late_fee_enabled and contract.late_fee_daily_rate is None:
                reason = "El contrato requiere actualizar la tasa diaria de mora"
            else:
                try:
                    payment = await confirm_payment_intent(
                        db,
                        intent=intent,
                        paid_at=parsed["paid_at"],
                        actor=None,
                        source=source,
                        external_id=fingerprint,
                        raw={"sender": sender, "fingerprint": fingerprint},
                        notice=notice,
                    )
                    return {"status": "matched", "notice_id": notice.id, "payment_id": payment.id, "duplicate": False}
                except HTTPException as exc:
                    # Keep the incoming notice available for an administrator
                    # if its declaration became stale before reconciliation.
                    await db.rollback()
                    reason = str(exc.detail)
                    notice = BankPaymentNotice(
                        fingerprint=fingerprint,
                        sender=(sender or "")[:255],
                        subject="",
                        contract_id=parsed.get("contract_id"),
                        amount=parsed.get("amount"),
                        reference=(parsed.get("reference")[:160] if parsed.get("reference") else None),
                        paid_at=parsed.get("paid_at"),
                        status="pending",
                    )
                    db.add(notice)
                    try:
                        await db.flush()
                    except IntegrityError:
                        await db.rollback()
                        existing = await db.scalar(
                            select(BankPaymentNotice).where(BankPaymentNotice.fingerprint == fingerprint)
                        )
                        if existing is not None:
                            return {"status": existing.status, "notice_id": existing.id, "duplicate": True}
                        raise

    notice.review_reason = reason[:300]
    if sender_is_allowed and sender_is_authenticated and parsed:
        await notify_unconfirmed(db, notice)
    await enqueue_bank_review_notice(
        db,
        fingerprint=fingerprint,
        sender=notice.sender,
        amount=str(notice.amount) if notice.amount is not None else None,
        reference=notice.reference,
        reason=notice.review_reason,
    )
    db.add(
        AuditEvent(
            actor_id=None,
            entity_type="bank_payment_notice",
            entity_id=str(notice.id),
            action="bank_payment_notice.pending_review",
            details={
                "fingerprint": fingerprint,
                "sender": (sender or "")[:255],
                "reason": notice.review_reason,
            },
        )
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing = await db.scalar(
            select(BankPaymentNotice).where(BankPaymentNotice.fingerprint == fingerprint)
        )
        if existing is not None:
            return {"status": existing.status, "notice_id": existing.id, "duplicate": True}
        raise
    return {"status": "pending", "notice_id": notice.id, "duplicate": False}
