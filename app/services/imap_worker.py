"""IMAP notices are auto-confirmed only by an exact, allowlisted match."""

import asyncio
import email
import hashlib
import imaplib
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation

from app.core.config import settings
from app.core.database import SessionLocal
from app.services.finance import process_bank_payment_notice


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


def _fetch_unseen():
    connection = imaplib.IMAP4_SSL(settings.imap_host, settings.imap_port)
    try:
        connection.login(settings.imap_username, settings.imap_password.get_secret_value())
        connection.select(settings.imap_folder)
        _, data = connection.search(None, "UNSEEN")
        messages = []
        for message_id in data[0].split():
            _, response = connection.fetch(message_id, "(RFC822)")
            messages.append(response[0][1])
        return messages
    finally:
        try:
            connection.logout()
        except Exception:
            pass


async def process_unseen():
    if not all([
        settings.imap_host,
        settings.imap_username,
        settings.imap_password.get_secret_value(),
        settings.allowed_senders,
    ]):
        return

    for raw_message in await asyncio.to_thread(_fetch_unseen):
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
