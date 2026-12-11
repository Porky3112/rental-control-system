"""IMAP notification processor. Provider-specific parsing must be configured per bank.
Only strict, authenticated, uniquely matched notifications are auto-posted.
"""
import imaplib, email, re, hashlib, asyncio
from email.header import decode_header
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from sqlalchemy import select
from app.core.config import settings
from app.core.database import SessionLocal
from app.models.entities import Contract
from app.services.payments import register_payment

# Example canonical notification format: CONTRATO:123 IMPORTE:250000.00 REF:ABC123 FECHA:2026-12-10T10:00:00-05:00
PATTERN=re.compile(r"CONTRATO:(?P<contract>\d+)\s+IMPORTE:(?P<amount>[\d.,]+)\s+REF:(?P<ref>[A-Za-z0-9_-]+)\s+FECHA:(?P<date>[^\s]+)",re.I)
def decode_part(part):
    raw=part.get_payload(decode=True) or b""
    charset=part.get_content_charset() or "utf-8"
    return raw.decode(charset,errors="replace")
def parse_notification(msg):
    sender=email.utils.parseaddr(msg.get("From",""))[1].lower()
    if sender not in settings.allowed_senders: return None
    body=""
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type()=="text/plain": body+=decode_part(part)
    else: body=decode_part(msg)
    match=PATTERN.search(body)
    if not match: return None
    try:
        amount=Decimal(match.group("amount").replace(",",""))
        paid_at=datetime.fromisoformat(match.group("date"))
        if paid_at.tzinfo is None: return None
    except (InvalidOperation,ValueError): return None
    return {"sender":sender,"contract_id":int(match.group("contract")),"amount":amount,"reference":match.group("ref"),"paid_at":paid_at,"body":body[:4000]}

async def process_unseen():
    if not all([settings.imap_host,settings.imap_username,settings.imap_password.get_secret_value(),settings.allowed_senders]): return
    def fetch_messages():
        conn=imaplib.IMAP4_SSL(settings.imap_host,settings.imap_port); conn.login(settings.imap_username,settings.imap_password.get_secret_value()); conn.select(settings.imap_folder)
        _,data=conn.search(None,"UNSEEN"); result=[]
        for num in data[0].split():
            _,raw=conn.fetch(num,"(RFC822)"); result.append((num,raw[0][1]))
        conn.logout(); return result
    for uid,raw in await asyncio.to_thread(fetch_messages):
        msg=email.message_from_bytes(raw); parsed=parse_notification(msg)
        if not parsed: continue
        external_id=hashlib.sha256((msg.get("Message-ID","")+parsed["reference"]).encode()).hexdigest()
        async with SessionLocal() as db:
            contract=await db.get(Contract,parsed["contract_id"])
            if not contract or not contract.active: continue
            # Do not accept arbitrary values: notification must equal current contractual monthly obligation.
            expected=Decimal(contract.rent_amount)
            if parsed["amount"] != expected: continue
            await register_payment(db,contract_id=contract.id,amount=parsed["amount"],paid_at=parsed["paid_at"],reference=parsed["reference"],source="imap",external_id=external_id,raw={"sender":parsed["sender"],"subject":msg.get("Subject",""),"message_id":msg.get("Message-ID"),"body":parsed["body"]})
