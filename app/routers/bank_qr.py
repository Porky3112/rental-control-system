"""Internal contract for QR Integrado. Wire formats belong to the bank adapter."""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from typing import Protocol, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import AwareDatetime, BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import require_roles
from app.models.entities import AuditEvent, PaymentIntent, Role, User
from app.services.finance import process_bank_payment_notice

router = APIRouter(prefix="/api/finance/bancolombia", tags=["QR Bancolombia"])


class IssuedQR(BaseModel):
    reference: str
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    currency: Literal["COP"]
    merchant: str = Field(min_length=1)
    operation: str = Field(min_length=1, max_length=150)
    expires: AwareDatetime
    png: str = Field(pattern=r"^iVBORw0KGgo[A-Za-z0-9+/=]+$", max_length=1000000)


class SettledCredit(BaseModel):
    merchant: str = Field(min_length=1)
    operation: str = Field(min_length=1, max_length=150)
    transaction: str = Field(min_length=1, max_length=150)
    reference: str = Field(min_length=1, max_length=80)
    currency: Literal["COP"]
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    paid_at: AwareDatetime


class BankAdapter(Protocol):
    merchant: str

    async def issue(self, reference: str, amount: Decimal) -> IssuedQR:
        """Issue or recover the same unexpired order for this reference."""
        ...

    async def verify_credit(self, request: Request) -> SettledCredit:
        """Verify bank authentication and final settlement before returning any data."""
        ...


def bank_adapter() -> BankAdapter | None:
    # Do not accept a browser-supplied assertion or invent a bank endpoint.
    return None


def digest(*parts):
    return sha256("\0".join(("bancolombia_qr", *parts)).encode()).hexdigest()


@router.get("/status")
def status(user: User = Depends(require_roles(Role.ADMIN, Role.SUPER_ADMIN, Role.TENANT)),
           bank=Depends(bank_adapter)):
    return {"available": bank is not None}


@router.post("/intents/{intent_id}/qr")
async def issue(intent_id: int, response: Response, db: AsyncSession = Depends(get_db),
                user: User = Depends(require_roles(Role.TENANT)), bank=Depends(bank_adapter)):
    if bank is None:
        raise HTTPException(503, "QR Bancolombia pendiente de habilitación.")
    intent = await db.scalar(select(PaymentIntent).where(
        PaymentIntent.id == intent_id, PaymentIntent.tenant_id == user.id
    ).with_for_update())
    if not intent:
        raise HTTPException(404, "Referencia no disponible.")
    if intent.status != "pending":
        raise HTTPException(409, "Esta referencia ya no está pendiente.")
    requested = datetime.now(timezone.utc).replace(microsecond=0)
    qr = await bank.issue(intent.reference, intent.amount)
    if (qr.merchant != bank.merchant or qr.reference != intent.reference or
            qr.amount != intent.amount or qr.expires <= datetime.now(timezone.utc)):
        raise HTTPException(502, "El QR no corresponde al cobro solicitado.")
    key = digest(qr.merchant, qr.operation)
    previous = await db.scalar(select(AuditEvent).where(
        AuditEvent.entity_type == "bank_qr", AuditEvent.entity_id == key))
    details = {"intent": intent.id, "expires": qr.expires.isoformat()}
    if previous and previous.details != details:
        raise HTTPException(409, "La operación bancaria ya fue asignada.")
    if not previous:
        db.add(AuditEvent(actor_id=user.id, entity_type="bank_qr", entity_id=key,
                          action="bank_qr.issued", created_at=requested, details=details))
        await db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"png": qr.png, "expires": qr.expires, "reference": qr.reference, "amount": str(qr.amount)}


@router.post("/notification")
async def notification(request: Request, db: AsyncSession = Depends(get_db), bank=Depends(bank_adapter)):
    if bank is None:
        raise HTTPException(503, "Canal no habilitado.")
    credit = await bank.verify_credit(request)
    if credit.merchant != bank.merchant:
        raise HTTPException(403, "Comercio incorrecto.")
    order = await db.scalar(select(AuditEvent).where(
        AuditEvent.entity_type == "bank_qr",
        AuditEvent.entity_id == digest(credit.merchant, credit.operation)))
    intent = await db.get(PaymentIntent, order.details["intent"]) if order else None
    reason = ""
    if not intent or credit.reference != intent.reference:
        reason = "Operación QR sin referencia coincidente"
    elif not order.created_at <= credit.paid_at < datetime.fromisoformat(order.details["expires"]):
        reason = "Pago fuera de la vigencia del QR"
    elif credit.paid_at > datetime.now(timezone.utc):
        reason = "Fecha bancaria futura"
    result = await process_bank_payment_notice(
        db, fingerprint=digest(credit.merchant, credit.transaction),
        sender="Bancolombia QR", subject="", sender_is_allowed=True, sender_is_authenticated=True,
        source="bancolombia_qr", review_only=reason, parse_error="",
        parsed={"reference": credit.reference, "amount": credit.amount,
                "contract_id": intent.contract_id if intent else None, "paid_at": credit.paid_at})
    return {"status": result["status"]}
