"""IMAP notices are auto-confirmed only by an exact, allowlisted match."""

import asyncio
import email
import hashlib
import imaplib
import logging
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from app.services.installation import mailbox
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.entities import ImapWorkerStatus
from app.services.finance import process_bank_payment_notice

logger = logging.getLogger(__name__)
worker_state = {"last_run_at": None, "last_success_at": None, "last_error": None, "processed_last_run": 0}


async def _persist_worker_state(**changes) -> None:
    async with SessionLocal() as db:
        row = await db.get(ImapWorkerStatus, 1)
        if row is None:
            row = ImapWorkerStatus(id=1, processed_last_run=0)
            db.add(row)
        for key, value in changes.items():
            setattr(row, key, value)
        row.updated_at = datetime.now(timezone.utc)
        await db.commit()
    worker_state.update(changes)


async def _record_worker_state(**changes) -> None:
    try:
        await _persist_worker_state(**changes)
    except Exception as exc:
        # Keep a process-local fallback, but never lose the operational error silently.
        worker_state.update(changes)
        logger.error("No se pudo persistir el estado del worker IMAP (%s)", type(exc).__name__)


PATTERN = re.compile(
    r"CONTRATO:(?P<contract>\d+)\s+IMPORTE:(?P<amount>[\d.,]+)\s+"
    r"REF:(?P<ref>[A-Za-z0-9_-]+)\s+FECHA:(?P<date>[^\s]+)",
    re.I,
)


def _body_text(message) -> str:
    parts = message.walk() if message.is_multipart() else [message]
    bodies = []
    for part in parts:
        if part.get_content_type() != "text/plain":
            continue
        raw = part.get_payload(decode=True) or b""
        charset = part.get_content_charset() or "utf-8"
        bodies.append(raw.decode(charset, errors="replace"))
    return "\n".join(bodies)


def parse_notification(message) -> tuple[str, dict | None, str]:
    """Extract only reconciliation fields; never return or persist the body."""
    sender = email.utils.parseaddr(message.get("From", ""))[1].strip().lower()
    match = PATTERN.search(_body_text(message))
    if not match:
        return sender, None, "Formato de aviso no reconocido"
    try:
        amount = Decimal(match.group("amount").replace(",", ""))
        paid_at = datetime.fromisoformat(match.group("date"))
        if paid_at.tzinfo is None or paid_at.utcoffset() is None:
            return sender, None, "La fecha del aviso no incluye zona horaria"
    except (InvalidOperation, ValueError):
        return sender, None, "Importe o fecha del aviso no válidos"
    return sender, {
        "contract_id": int(match.group("contract")),
        "amount": amount,
        "reference": match.group("ref"),
        "paid_at": paid_at,
    }, ""


def sender_has_trusted_dmarc_pass(message, sender: str, trusted_authserv_id: str) -> bool:
    """Require DMARC pass from the configured mailbox ingress and exact domain alignment.

    The mailbox provider must strip sender-supplied Authentication-Results headers
    before adding its own. Configuration is deliberately empty by default.
    """
    sender = (sender or "").strip().lower()
    if sender.count("@") != 1 or not trusted_authserv_id.strip():
        return False
    sender_domain = sender.rsplit("@", 1)[1].rstrip(".")
    expected_authserv = trusted_authserv_id.strip().lower().rstrip(".")
    trusted_headers = []
    for value in message.get_all("Authentication-Results", []):
        fields = [part.strip() for part in str(value).split(";")]
        if fields and fields[0].lower().rstrip(".") == expected_authserv:
            trusted_headers.append(fields)
    # Duplicated trusted identifiers make header provenance ambiguous.
    if len(trusted_headers) != 1:
        return False
    results = ";".join(trusted_headers[0][1:])
    dmarc_pass = re.search(r"(?:^|;)\s*dmarc\s*=\s*pass\b", results, re.I)
    aligned_from = re.search(r"\bheader\.from\s*=\s*([^\s;]+)", results, re.I)
    return bool(
        dmarc_pass
        and aligned_from
        and aligned_from.group(1).strip().lower().rstrip(".") == sender_domain
    )


def _open_unseen():
    connection = imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port)
    try:
        connection.login(mailbox(), settings.imap_password.get_secret_value())
        status, _ = connection.select(settings.imap_folder)
        if status != "OK":
            raise RuntimeError("No se pudo seleccionar la carpeta IMAP")
        status, data = connection.uid("search", None, "UNSEEN")
        if status != "OK":
            raise RuntimeError("No se pudieron buscar avisos IMAP sin leer")
        messages = []
        for message_id in (data[0].split() if data else []):
            status, response = connection.uid("fetch", message_id, "(BODY.PEEK[])")
            if status != "OK":
                raise RuntimeError("No se pudo leer un aviso IMAP")
            raw = next((item[1] for item in response if isinstance(item, tuple)), None)
            if raw is None:
                raise RuntimeError("La respuesta IMAP no incluyó el mensaje solicitado")
            messages.append((message_id, raw))
        return connection, messages
    except Exception:
        try:
            connection.logout()
        except Exception:
            pass
        raise


def _mark_seen(connection, message_id: bytes) -> None:
    status, _ = connection.uid("store", message_id, "+FLAGS", "(\\Seen)")
    if status != "OK":
        raise RuntimeError("No se pudo confirmar el procesamiento IMAP")


async def process_unseen():
    if not all([
        settings.imap_host,
        mailbox(),
        settings.imap_password.get_secret_value(),
        settings.allowed_senders,
    ]):
        await _record_worker_state(last_error="IMAP no está configurado")
        return

    await _record_worker_state(
        last_run_at=datetime.now(timezone.utc), processed_last_run=0
    )
    connection = None
    cycle_failed = False
    try:
        connection, messages = await asyncio.to_thread(_open_unseen)
        for message_id, raw_message in messages:
            try:
                message = email.message_from_bytes(raw_message)
                fingerprint = hashlib.sha256(raw_message).hexdigest()
                sender, parsed, parse_error = parse_notification(message)
                async with SessionLocal() as db:
                    await process_bank_payment_notice(
                        db,
                        fingerprint=fingerprint,
                        sender=sender,
                        subject=message.get("Subject", ""),
                        sender_is_allowed=sender in settings.allowed_senders,
                        sender_is_authenticated=sender_has_trusted_dmarc_pass(
                            message, sender, settings.imap_trusted_authserv_id
                        ),
                        parsed=parsed,
                        parse_error=parse_error,
                    )
                # Acknowledge only after the notice or duplicate is durable.
                await asyncio.to_thread(_mark_seen, connection, message_id)
                await _record_worker_state(processed_last_run=worker_state["processed_last_run"] + 1)
            except Exception as exc:
                cycle_failed = True
                logger.exception("No se pudo procesar un aviso IMAP; quedará disponible para reintento")
                await _record_worker_state(last_error=type(exc).__name__)
        if not cycle_failed:
            await _record_worker_state(
                last_success_at=datetime.now(timezone.utc), last_error=None
            )
    except Exception as exc:
        logger.exception("Falló la conexión o lectura IMAP")
        await _record_worker_state(last_error=type(exc).__name__)
    finally:
        if connection is not None:
            try:
                await asyncio.to_thread(connection.logout)
            except Exception:
                pass
