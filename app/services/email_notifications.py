"""Durable, role-scoped email delivery for reports and finance events."""

import asyncio
import hashlib
from decimal import Decimal
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.installation import sender_address, preferences, relay_ready
from app.core.config import settings
from app.models.entities import Contract, OutboundEmail, Property, Role, User


MAX_ATTEMPTS = 6
BATCH_SIZE = 25


def delivery_is_configured() -> bool:
    sender = sender_address()
    username = bool(settings.email_smtp_username)
    password = bool(settings.email_smtp_password.get_secret_value())
    return bool(settings.email_smtp_host and sender and username == password)


async def enqueue_email(
    db: AsyncSession,
    *,
    recipient: str,
    subject: str,
    body: str,
    dedupe_key: str,
    attachment_path: str | None = None,
) -> None:
    if not recipient or not dedupe_key:
        return
    existing = await db.scalar(
        select(OutboundEmail.id).where(OutboundEmail.dedupe_key == dedupe_key)
    )
    if existing is not None:
        return
    db.add(OutboundEmail(
        recipient=recipient,
        subject=subject.replace("\r", " ").replace("\n", " ")[:255],
        body=body,
        attachment_path=attachment_path,
        dedupe_key=dedupe_key[:255],
        status="pending",
    ))


async def enqueue_user_email(
    db: AsyncSession,
    *,
    user: User | None,
    subject: str,
    body: str,
    dedupe_key: str,
    attachment_path: str | None = None,
    channels: set[str] | None = None,
) -> None:
    if user is None or not user.is_active:
        return
    choices = {"email", "whatsapp"} if channels is None else channels
    preference = getattr(user, "delivery_preference", "email")
    key = f"{dedupe_key}:user:{user.id}"
    if "email" in choices and preference != "whatsapp" and user.report_email_verified_at and user.report_email:
        await enqueue_email(db, recipient=user.report_email, subject=subject, body=body,
                            dedupe_key=key, attachment_path=attachment_path)
    if "whatsapp" in choices and preference in {"both", "whatsapp"} and user.whatsapp:
        await enqueue_email(db, recipient=user.whatsapp, subject=subject, body=body,
                            dedupe_key="wa:" + key, attachment_path=attachment_path)


async def enqueue_admin_emails(
    db: AsyncSession,
    *,
    subject: str,
    body: str,
    dedupe_key: str,
    attachment_path: str | None = None,
) -> None:
    admins = (await db.scalars(
        select(User).where(
            User.role.in_([Role.ADMIN, Role.SUPER_ADMIN]),
            User.is_active.is_(True),
        )
    )).all()
    for user in admins:
        await enqueue_user_email(
            db,
            user=user,
            subject=subject,
            body=body,
            dedupe_key=dedupe_key,
            attachment_path=attachment_path,
        )


async def enqueue_contract_report(
    db: AsyncSession,
    *,
    contract: Contract,
    prop: Property,
    tenant: User,
    document_path: str,
    event_key: str,
) -> None:
    owner = await db.get(User, prop.owner_id)
    details = (
        f"Contrato #{contract.id} de {prop.name}. Se adjunta el documento PDF generado."
    )
    for user in (tenant, owner):
        await enqueue_user_email(
            db,
            user=user,
            subject=f"Documento del contrato #{contract.id}",
            body=details,
            dedupe_key=f"{event_key}:contract:{contract.id}",
            attachment_path=document_path,
        )
    await enqueue_admin_emails(
        db,
        subject=f"Contrato #{contract.id} generado",
        body=f"Se generó el documento del contrato #{contract.id} para la propiedad {prop.name}.",
        dedupe_key=f"{event_key}:contract:{contract.id}:admins",
        attachment_path=document_path,
    )


async def enqueue_payment_report(
    db: AsyncSession,
    *,
    payment_id: int,
    contract: Contract,
    prop: Property,
    tenant: User,
    amount: str,
    reference: str,
    paid_at: datetime,
    receipt_path: str,
) -> None:
    owner = await db.get(User, prop.owner_id)
    body = (
        f"Control de Alquileres registró el pago #{payment_id} en la plataforma.\n"
        f"Propiedad: {prop.name} · Contrato #{contract.id}\n"
        f"Valor: $ {amount}\nReferencia: {reference}\n"
        f"Fecha: {paid_at.isoformat()}\nSe adjunta el recibo PDF."
    )
    for user in (tenant, owner):
        await enqueue_user_email(
            db,
            user=user,
            subject=f"Pago confirmado · recibo #{payment_id}",
            body=body,
            dedupe_key=f"payment:{payment_id}:recipient",
            attachment_path=receipt_path,
        )
    await enqueue_admin_emails(
        db,
        subject=f"Pago recibido · {prop.name}",
        body=body,
        dedupe_key=f"payment:{payment_id}:admins",
        attachment_path=receipt_path,
    )


async def enqueue_obligation_notice(
    db: AsyncSession,
    *,
    contract: Contract,
    prop: Property,
    obligation_id: int,
    year: int,
    month: int,
    due_date: str,
    amount: str,
    carried: Decimal = Decimal("0.00"),
) -> None:
    tenant = await db.get(User, contract.tenant_id)
    owner = await db.get(User, prop.owner_id)
    body = (
        f"Se generó la obligación de {month:02d}/{year} para {prop.name}.\n"
        f"Valor: $ {amount}\nFecha límite: {due_date}.\n"
        f"Saldo anterior al emitir este aviso: $ {carried}.\n"
        f"Total pendiente incluido este periodo: $ {Decimal(amount) + carried}. "
        "Consulta el saldo actualizado en Obligaciones antes de pagar."
    )
    for user in (tenant, owner):
        await enqueue_user_email(
            db,
            user=user,
            subject=f"Obligación de alquiler · {month:02d}/{year}",
            body=body,
            dedupe_key=f"obligation:{obligation_id}:recipient",
        )
    await enqueue_admin_emails(
        db,
        subject=f"Obligación generada · {prop.name}",
        body=body,
        dedupe_key=f"obligation:{obligation_id}:admins",
    )


async def enqueue_bank_review_notice(
    db: AsyncSession,
    *,
    fingerprint: str,
    sender: str,
    amount: str | None,
    reference: str | None,
    reason: str,
) -> None:
    body = (
        "Hay un aviso bancario pendiente de revisión administrativa.\n"
        f"Remitente: {sender or 'No identificado'}\n"
        f"Importe detectado: {amount or 'No disponible'}\n"
        f"Referencia: {reference or 'No disponible'}\n"
        f"Motivo: {reason}"
    )
    await enqueue_admin_emails(
        db,
        subject="Aviso bancario pendiente de revisión",
        body=body,
        dedupe_key=f"bank-notice:{fingerprint}:admins",
    )


def _build_message(row: OutboundEmail) -> EmailMessage:
    sender = sender_address()
    message = EmailMessage()
    message["From"] = sender
    message["To"] = row.recipient
    message["Subject"] = row.subject
    message.set_content(row.body)
    if row.attachment_path:
        path = attachment_file(row)
        message.add_attachment(
            path.read_bytes(), maintype="application", subtype="pdf", filename=path.name
        )
    return message


def _deliver(row: OutboundEmail) -> None:
    message = _build_message(row)
    context = ssl.create_default_context()
    if settings.email_smtp_use_ssl:
        client = smtplib.SMTP_SSL(
            settings.email_smtp_host, settings.email_smtp_port, timeout=20, context=context
        )
    else:
        client = smtplib.SMTP(settings.email_smtp_host, settings.email_smtp_port, timeout=20)
    try:
        client.ehlo()
        if not settings.email_smtp_use_ssl:
            client.starttls(context=context)
            client.ehlo()
        if settings.email_smtp_username:
            client.login(settings.email_smtp_username, settings.email_smtp_password.get_secret_value())
        client.send_message(message)
    finally:
        try:
            client.quit()
        except Exception:
            client.close()


async def dispatch_pending_emails(db_factory) -> int:
    """Claim a small outbox batch, deliver securely, and persist retry state."""
    email_ready, wa_ready = delivery_is_configured(), relay_ready()
    if not email_ready and not wa_ready:
        return 0
    mobile = OutboundEmail.dedupe_key.startswith("wa:")
    now = datetime.now(timezone.utc)
    async with db_factory() as db:
        rows = (await db.scalars(
            select(OutboundEmail)
            .where(
                or_(
                    OutboundEmail.status == "pending",
                    and_(
                        OutboundEmail.status == "sending",
                        OutboundEmail.locked_at < now - timedelta(minutes=15),
                    ),
                ),
                OutboundEmail.attempts < MAX_ATTEMPTS,
                or_(and_(mobile, wa_ready), and_(~mobile, email_ready)),
            )
            .order_by(OutboundEmail.created_at, OutboundEmail.id)
            .with_for_update(skip_locked=True)
            .limit(BATCH_SIZE)
        )).all()
        ids = [row.id for row in rows]
        for row in rows:
            row.status = "sending"
            row.locked_at = now
            row.attempts += 1
        await db.commit()

    delivered = 0
    for email_id in ids:
        async with db_factory() as db:
            row = await db.get(OutboundEmail, email_id)
            if row is None or row.status != "sending":
                continue
            try:
                is_mobile = row.dedupe_key.startswith("wa:")
                key = row.dedupe_key.removeprefix("wa:")
                if ":user:" in key and not key.startswith("report-email-verification:"):
                    user = await db.get(User, int(key.rsplit(":user:", 1)[1]))
                    allowed = user and user.is_active and (
                        (user.whatsapp == row.recipient and user.delivery_preference in {"whatsapp", "both"})
                        if is_mobile else (user.report_email_verified_at and user.report_email == row.recipient
                                           and user.delivery_preference in {"email", "both"}))
                    if not allowed:
                        row.status = "cancelled"
                        row.locked_at = None
                        await db.commit()
                        continue
                if key.startswith(("collection:", "unconfirmed:")):
                    from app.services.collection import notice_is_current
                    if not await notice_is_current(db, row):
                        row.status = "cancelled"
                        row.locked_at = None
                        await db.commit()
                        continue
                if is_mobile:
                    await deliver_whatsapp(row)
                else:
                    await asyncio.to_thread(_deliver, row)
            except Exception as exc:
                row.last_error = type(exc).__name__
                row.status = "failed" if row.attempts >= MAX_ATTEMPTS else "pending"
            else:
                row.status = "sent"
                row.sent_at = datetime.now(timezone.utc)
                row.last_error = None
                row.body = ""
                row.attachment_path = None
                delivered += 1
            row.locked_at = None
            await db.commit()
    return delivered


def verification_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()

async def deliver_whatsapp(row):
    from app.services.whatsapp import request_bridge
    sender = preferences().get("whatsapp")
    attachment = None
    if row.attachment_path:
        attachment = str(attachment_file(row))
    result = await request_bridge("send", sender, id=row.dedupe_key, to=row.recipient,
                                  text=f"{row.subject}\n\n{row.body}", attachment=attachment)
    if result["state"] != "accepted":
        raise RuntimeError("WhatsApp no confirmó el envío")


def attachment_file(row):
    path = Path(row.attachment_path).resolve(strict=True)
    allowed_roots = [Path(settings.contract_dir).resolve(), Path(settings.receipt_dir).resolve()]
    if not any(path == root or root in path.parents for root in allowed_roots):
        raise ValueError("El adjunto no pertenece al almacenamiento de documentos permitido")
    if path.suffix.lower() != ".pdf" or not path.is_file():
        raise ValueError("El adjunto del correo no es un PDF válido")
    return path
