"""One consolidated reminder per contract, day and channel."""

import re
from datetime import timedelta
from decimal import Decimal

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.services.installation import relay_ready, preferences

from app.core.database import SessionLocal
from app.models.entities import (
    AlertRule, AuditEvent, Contract, MonthlyObligation, Payment, PaymentAllocation, PaymentStatus, Property, User,
)
from app.services.email_notifications import enqueue_user_email
from app.services.finance import obligation_balance, today_in_bogota


def scheduled(rule, obligation, today):
    if rule.on_fee_start:
        if not obligation.fee_rate:
            return False
        offset = obligation.fee_grace_days + 1
    else:
        offset = rule.days_offset
    elapsed = (today - obligation.due_date).days - offset
    return elapsed == 0 or (elapsed > 0 and rule.repeat_every_days > 0
                            and elapsed % rule.repeat_every_days == 0)


async def collect(db, today, *, contract_id=None, preview=False):
    from app.routers.obligations import generate_period

    rules = [r for r in await db.scalars(select(AlertRule).where(AlertRule.active.is_(True)))
             if set(r.channels) & ({"email"} if preview else {"email", "sms", "whatsapp"})]
    if not rules:
        return
    lead = max([0] + [-r.days_offset for r in rules if not r.on_fee_start])
    through = today + timedelta(days=lead)
    period = today.replace(day=1)
    while not preview and period <= through:
        # Always prepare the current month. Only generate later months as their reminder approaches.
        limit = max(through, (today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1))
        await generate_period(db, period.year, period.month, through=limit, contract_id=contract_id)
        period = (period.replace(day=28) + timedelta(days=4)).replace(day=1)

    unallocated = select(Payment.contract_id).where(
        Payment.status == PaymentStatus.PAID,
        ~select(PaymentAllocation.id).where(PaymentAllocation.payment_id == Payment.id).exists(),
    )
    query = (select(MonthlyObligation, Contract, Property, User)
             .join(Contract, Contract.id == MonthlyObligation.contract_id)
             .join(Property, Property.id == Contract.property_id)
             .join(User, User.id == Contract.tenant_id)
             .where(Contract.active.is_(True), Contract.id.not_in(unallocated),
                    MonthlyObligation.due_date <= through, User.is_active.is_(True))
             .order_by(Contract.id, MonthlyObligation.due_date))
    if contract_id is not None:
        query = query.where(Contract.id == contract_id)
    groups = {}
    for obligation, contract, prop, tenant in (await db.execute(query)).all():
        groups.setdefault(contract.id, []).append((obligation, prop, tenant))

    for cid, rows in groups.items():
        due = {o.id for o, _, _ in rows if any(scheduled(r, o, today) for r in rules)}
        if not due:
            continue
        lines = []
        total = Decimal("0.00")
        channels = set()
        for obligation, prop, tenant in rows:
            if obligation.due_date > today and obligation.id not in due:
                continue
            balance = await obligation_balance(db, obligation, as_of=today, include_reservations=False)
            remaining = balance["total_outstanding"]
            if remaining <= 0:
                continue
            if obligation.id in due:
                for rule in rules:
                    if scheduled(rule, obligation, today):
                        channels.update(rule.channels)
            total += remaining
            lines.append(f"{obligation.period_month:02d}/{obligation.period_year} · "
                         f"vencimiento {obligation.due_date} · capital {balance['principal_outstanding']} "
                         f"· mora {balance['late_fee_outstanding']} · saldo {remaining} COP")
        if channels:
            body = (f"Contrato #{cid} · {prop.name}\nSaldo al {today}\n" + "\n".join(lines)
                    + f"\nTotal pendiente: {total} COP.\nConsulta Obligaciones para ver el saldo actualizado. "
                      "Si ya transferiste, revisa el estado en Pagar antes de repetir el pago.")
            if preview:
                return tenant, body
            if "email" in channels and tenant.report_email_verified_at and tenant.report_email:
                await enqueue_user_email(
                    db, user=tenant, subject=f"Recordatorio de pago · {prop.name}", body=body,
                    dedupe_key=f"collection:{cid}:{today.isoformat()}",
                )
            for channel in channels & {"whatsapp", "sms"}:
                await send_mobile(db, tenant, cid, today, channel, total)
    if not preview:
        await db.commit()


async def notice_is_current(db, row):
    """Refresh the balance at dispatch time, including after an SMTP retry."""
    from app.models.entities import BankPaymentNotice, PaymentIntent

    kind, identifier, stamp, _, user_id = row.dedupe_key.split(":")
    if kind == "collection":
        today = today_in_bogota()
        if stamp != today.isoformat():
            return False
        result = await collect(db, today, contract_id=int(identifier), preview=True)
        if not result:
            return False
        tenant, row.body = result
    else:
        notice = await db.get(BankPaymentNotice, int(identifier))
        if not notice or notice.status != stamp or not notice.intent_id:
            return False
        intent = await db.get(PaymentIntent, notice.intent_id)
        if not intent or intent.status != "pending":
            return False
        tenant = await db.get(User, intent.tenant_id)
    return bool(tenant and tenant.is_active and tenant.id == int(user_id)
                and tenant.report_email_verified_at and tenant.report_email == row.recipient)


async def run_collection():
    async with SessionLocal() as db:
        await collect(db, today_in_bogota())


async def send_mobile(db, tenant, cid, today, channel, total):
    """Relay must honor Idempotency-Key even when its response is lost."""
    key = f"{channel}:{cid}:{today.isoformat()}"
    if await db.scalar(select(AuditEvent.id).where(
        AuditEvent.action == "collection.accepted", AuditEvent.entity_id == key
    )):
        return
    phone = re.sub(r"[ ()-]", "", tenant.phone or "")
    sender = preferences().get("whatsapp") if channel == "whatsapp" else None
    status = "unconfigured"
    if not re.fullmatch(r"[+][1-9][0-9]{7,14}", phone):
        status = "invalid_phone"
    elif relay_ready() and (channel == "sms" or sender):
        try:
            async with httpx.AsyncClient(timeout=8, follow_redirects=False) as client:
                response = await client.post(settings.messaging_relay_url,
                    headers={"Authorization": "Bearer " + settings.messaging_relay_token.get_secret_value(),
                             "Idempotency-Key": key},
                    json={"channel": channel, "from": sender, "to": phone,
                          "text": f"Recordatorio de alquiler. Saldo al {today}: {total} COP. "
                                  "Consulta tus obligaciones en la plataforma. Si ya pagaste, verifica el estado."})
                status = "accepted" if response.is_success else "failed"
        except httpx.HTTPError:
            status = "failed"
    db.add(AuditEvent(entity_type="collection", entity_id=key, action="collection." + status,
                      details={"channel": channel, "contract_id": cid}))
