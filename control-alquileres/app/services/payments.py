from datetime import datetime, timezone
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.entities import Payment, Contract, Property, User, AuditEvent, PaymentStatus
from app.services.receipts import generate_receipt

async def register_payment(db: AsyncSession, *, contract_id: int, amount: Decimal, paid_at: datetime, reference: str, source: str, external_id: str, raw: dict) -> Payment:
    # Idempotency is enforced both here and by a database unique constraint.
    existing=await db.scalar(select(Payment).where(Payment.source==source, Payment.external_id==external_id))
    if existing: return existing
    contract=await db.get(Contract, contract_id)
    if not contract: raise ValueError("Contrato no encontrado")
    prop=await db.get(Property, contract.property_id); tenant=await db.get(User, contract.tenant_id)
    payment=Payment(contract_id=contract_id, amount=amount, paid_at=paid_at, reference=reference, source=source, external_id=external_id, status=PaymentStatus.PAID, raw_notification=raw)
    db.add(payment); await db.flush()
    payment.receipt_path=generate_receipt(payment.id, tenant.full_name, prop.name, amount, paid_at.isoformat(), reference)
    db.add(AuditEvent(entity_type="payment", entity_id=str(payment.id), action="payment.auto_paid" if source=="imap" else "payment.registered", details={"amount":str(amount),"reference":reference,"source":source,"external_id":external_id}))
    await db.commit(); await db.refresh(payment)
    return payment
