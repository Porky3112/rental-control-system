import enum
from datetime import datetime, date, timezone
from decimal import Decimal
from sqlalchemy import String, Boolean, Date, DateTime, ForeignKey, Numeric, Integer, Text, Enum, UniqueConstraint, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase): pass
class Role(str, enum.Enum): SUPER_ADMIN="super_admin"; ADMIN="admin"; OWNER="owner"; TENANT="tenant"
class PaymentStatus(str, enum.Enum): PAID="paid"; REJECTED="rejected"; INCIDENT="incident"

def utc_now():
    return datetime.now(timezone.utc)

class User(Base):
    __tablename__="users"
    __table_args__ = (UniqueConstraint("identity_type", "identity_number", name="uq_users_identity_type_number"),)
    id: Mapped[int]=mapped_column(primary_key=True)
    email: Mapped[str]=mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str]=mapped_column(String(160))
    password_hash: Mapped[str]=mapped_column(String(255))
    role: Mapped[Role]=mapped_column(Enum(Role), default=Role.TENANT)
    delivery_preference: Mapped[str] = mapped_column(String(12), default="email", server_default="email")
    whatsapp: Mapped[str | None] = mapped_column(String(16))
    phone: Mapped[str|None]=mapped_column(String(40))
    identity_type: Mapped[str|None]=mapped_column(String(20), nullable=True)
    identity_number: Mapped[str|None]=mapped_column(String(40), nullable=True)
    report_email: Mapped[str|None]=mapped_column(String(255), nullable=True)
    report_email_verified_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True)
    report_email_verification_hash: Mapped[str|None]=mapped_column(String(64), nullable=True)
    report_email_verification_expires_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool]=mapped_column(Boolean, default=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=utc_now)
class Property(Base):
    __tablename__="properties"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(160))
    address: Mapped[str]=mapped_column(String(300))
    description: Mapped[str|None]=mapped_column(Text)
    photos: Mapped[list]=mapped_column(JSON, default=list)
    features: Mapped[dict | None] = mapped_column(JSON)
    owner_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    is_active: Mapped[bool]=mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=utc_now)


class PropertyExpense(Base):
    __tablename__ = "property_expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    property_id: Mapped[int] = mapped_column(ForeignKey("properties.id"), index=True)
    concept: Mapped[str] = mapped_column(String(160))
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    paid_on: Mapped[date] = mapped_column(Date)
    receipt: Mapped[bytes | None] = mapped_column(deferred=True)
    void_reason: Mapped[str | None] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class Contract(Base):
    __tablename__="contracts"
    id: Mapped[int]=mapped_column(primary_key=True)
    property_id: Mapped[int]=mapped_column(ForeignKey("properties.id"), index=True)
    tenant_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    start_date: Mapped[date]=mapped_column(Date)
    end_date: Mapped[date]=mapped_column(Date)
    rent_amount: Mapped[Decimal]=mapped_column(Numeric(14,2))
    payment_day: Mapped[int]=mapped_column(Integer, default=1)
    proration_mode: Mapped[str]=mapped_column(String(20), default="full_month")
    # Daily Phase 3 rate. Nullable preserves historical contract terms until amended.
    late_fee_daily_rate: Mapped[Decimal|None]=mapped_column(Numeric(8,5), nullable=True)
    # New/amended contracts can explicitly opt into principal-first allocation.
    payment_allocation_order: Mapped[str|None]=mapped_column(String(20), nullable=True, default="principal_first")
    grace_days: Mapped[int]=mapped_column(Integer, default=0)
    apply_grace: Mapped[bool] = mapped_column(Boolean, default=True)
    late_fee_enabled: Mapped[bool]=mapped_column(Boolean, default=False)
    late_fee_type: Mapped[str]=mapped_column(String(12), default="fixed")
    late_fee_value: Mapped[Decimal]=mapped_column(Numeric(12,2), default=0)
    active: Mapped[bool]=mapped_column(Boolean, default=True)
    terminated_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True)
    termination_reason: Mapped[str|None]=mapped_column(Text, nullable=True)
    document_path: Mapped[str|None]=mapped_column(String(500), nullable=True)
    document_generated_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True)
    property: Mapped[Property]=relationship()
class ChargeConcept(Base):
    __tablename__="charge_concepts"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(100), unique=True)
    description: Mapped[str|None]=mapped_column(Text)
    active: Mapped[bool]=mapped_column(Boolean, default=True)
class ContractCharge(Base):
    __tablename__="contract_charges"
    id: Mapped[int]=mapped_column(primary_key=True)
    contract_id: Mapped[int]=mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    concept_id: Mapped[int]=mapped_column(ForeignKey("charge_concepts.id"))
    amount: Mapped[Decimal]=mapped_column(Numeric(14,2))
    recurring: Mapped[bool]=mapped_column(Boolean, default=True)
    enabled: Mapped[bool]=mapped_column(Boolean, default=True)
    charge_date: Mapped[date|None]=mapped_column(Date, nullable=True)
class MonthlyObligation(Base):
    fee_rate: Mapped[Decimal | None] = mapped_column(Numeric(8, 5))
    fee_grace_days: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    __tablename__="monthly_obligations"
    __table_args__=(UniqueConstraint("contract_id", "period_year", "period_month", name="uq_monthly_obligation_contract_period"),)
    id: Mapped[int]=mapped_column(primary_key=True)
    contract_id: Mapped[int]=mapped_column(ForeignKey("contracts.id", ondelete="CASCADE"), index=True)
    period_year: Mapped[int]=mapped_column(Integer)
    period_month: Mapped[int]=mapped_column(Integer)
    due_date: Mapped[date]=mapped_column(Date)
    amount: Mapped[Decimal]=mapped_column(Numeric(14,2))
    details: Mapped[list]=mapped_column(JSON, default=list)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=utc_now)
class PaymentChannel(Base):
    __tablename__="payment_channels"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(100))
    instructions: Mapped[str]=mapped_column(Text)
    image_path: Mapped[str|None]=mapped_column(String(500))
    destination: Mapped[str | None] = mapped_column(String(160))
    qr_image: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool]=mapped_column(Boolean, default=True)
class AlertRule(Base):
    on_fee_start: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    __tablename__="alert_rules"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(120))
    days_offset: Mapped[int]=mapped_column(Integer)
    repeat_every_days: Mapped[int]=mapped_column(Integer, default=0)
    channels: Mapped[list]=mapped_column(JSON, default=list)
    active: Mapped[bool]=mapped_column(Boolean, default=True)
class Payment(Base):
    __tablename__="payments"
    __table_args__=(UniqueConstraint("source", "external_id", name="uq_payment_source_external"),)
    id: Mapped[int]=mapped_column(primary_key=True)
    contract_id: Mapped[int]=mapped_column(ForeignKey("contracts.id"), index=True)
    amount: Mapped[Decimal]=mapped_column(Numeric(14,2))
    paid_at: Mapped[datetime]=mapped_column(DateTime(timezone=True))
    reference: Mapped[str]=mapped_column(String(160), index=True)
    source: Mapped[str]=mapped_column(String(30), default="manual")
    external_id: Mapped[str]=mapped_column(String(255), default="")
    status: Mapped[PaymentStatus]=mapped_column(Enum(PaymentStatus), default=PaymentStatus.PAID)
    raw_notification: Mapped[dict]=mapped_column(JSON, default=dict)
    receipt_path: Mapped[str|None]=mapped_column(String(500))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=utc_now)
class PaymentIntent(Base):
    __tablename__="payment_intents"
    id: Mapped[int]=mapped_column(primary_key=True)
    contract_id: Mapped[int]=mapped_column(ForeignKey("contracts.id"), index=True)
    tenant_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    reference: Mapped[str]=mapped_column(String(80), unique=True)
    amount: Mapped[Decimal]=mapped_column(Numeric(14,2))
    status: Mapped[str]=mapped_column(String(20), default="pending", index=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=utc_now)
    confirmed_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_by_user_id: Mapped[int|None]=mapped_column(ForeignKey("users.id"), nullable=True)
    payment_id: Mapped[int|None]=mapped_column(ForeignKey("payments.id"), unique=True, nullable=True)
class PaymentIntentAllocation(Base):
    __tablename__="payment_intent_allocations"
    __table_args__=(UniqueConstraint("intent_id", "obligation_id", name="uq_intent_allocation_obligation"),)
    id: Mapped[int]=mapped_column(primary_key=True)
    intent_id: Mapped[int]=mapped_column(ForeignKey("payment_intents.id", ondelete="CASCADE"), index=True)
    obligation_id: Mapped[int]=mapped_column(ForeignKey("monthly_obligations.id", ondelete="CASCADE"), index=True)
    amount: Mapped[Decimal]=mapped_column(Numeric(14,2))
class PaymentAllocation(Base):
    __tablename__="payment_allocations"
    __table_args__=(UniqueConstraint("payment_id", "obligation_id", name="uq_payment_allocation_obligation"),)
    id: Mapped[int]=mapped_column(primary_key=True)
    payment_id: Mapped[int]=mapped_column(ForeignKey("payments.id", ondelete="CASCADE"), index=True)
    obligation_id: Mapped[int]=mapped_column(ForeignKey("monthly_obligations.id", ondelete="CASCADE"), index=True)
    amount: Mapped[Decimal]=mapped_column(Numeric(14,2))
    principal_amount: Mapped[Decimal]=mapped_column(Numeric(14,2), default=0)
    late_fee_amount: Mapped[Decimal]=mapped_column(Numeric(14,2), default=0)
class BankPaymentNotice(Base):
    __tablename__="bank_payment_notices"
    id: Mapped[int]=mapped_column(primary_key=True)
    fingerprint: Mapped[str]=mapped_column(String(64), unique=True)
    sender: Mapped[str]=mapped_column(String(255), default="")
    subject: Mapped[str]=mapped_column(String(500), default="")
    contract_id: Mapped[int|None]=mapped_column(Integer, nullable=True)
    amount: Mapped[Decimal|None]=mapped_column(Numeric(14,2), nullable=True)
    reference: Mapped[str|None]=mapped_column(String(160), nullable=True)
    paid_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str]=mapped_column(String(20), default="pending", index=True)
    review_reason: Mapped[str]=mapped_column(String(300), default="")
    intent_id: Mapped[int|None]=mapped_column(ForeignKey("payment_intents.id"), nullable=True)
    payment_id: Mapped[int|None]=mapped_column(ForeignKey("payments.id"), nullable=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=utc_now)
class AuditEvent(Base):
    __tablename__="audit_events"
    id: Mapped[int]=mapped_column(primary_key=True)
    actor_id: Mapped[int|None]=mapped_column(ForeignKey("users.id"), nullable=True)
    entity_type: Mapped[str]=mapped_column(String(80), index=True)
    entity_id: Mapped[str]=mapped_column(String(80), index=True)
    action: Mapped[str]=mapped_column(String(80))
    details: Mapped[dict]=mapped_column(JSON, default=dict)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=utc_now)
class Notification(Base):
    __tablename__="notifications"
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str]=mapped_column(String(160))
    body: Mapped[str]=mapped_column(Text)
    channel: Mapped[str]=mapped_column(String(30), default="in_app")
    sent_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=utc_now)

class OutboundEmail(Base):
    __tablename__ = "outbound_emails"
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    attachment_path: Mapped[str|None] = mapped_column(String(500), nullable=True)
    dedupe_key: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[str|None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    sent_at: Mapped[datetime|None] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_at: Mapped[datetime|None] = mapped_column(DateTime(timezone=True), nullable=True)


class ImapWorkerStatus(Base):
    """Singleton durable status row for the bank notice intake worker."""
    __tablename__ = "imap_worker_status"
    id: Mapped[int] = mapped_column(primary_key=True)
    last_run_at: Mapped[datetime|None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime|None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str|None] = mapped_column(String(120), nullable=True)
    processed_last_run: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
