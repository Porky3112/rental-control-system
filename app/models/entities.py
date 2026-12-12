import enum
from datetime import datetime, date
from decimal import Decimal
from sqlalchemy import String, Boolean, Date, DateTime, ForeignKey, Numeric, Integer, Text, Enum, UniqueConstraint, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

class Base(DeclarativeBase): pass
class Role(str, enum.Enum): SUPER_ADMIN="super_admin"; ADMIN="admin"; OWNER="owner"; TENANT="tenant"
class PaymentStatus(str, enum.Enum): PAID="paid"; REJECTED="rejected"; INCIDENT="incident"
class User(Base):
    __tablename__="users"
    id: Mapped[int]=mapped_column(primary_key=True)
    email: Mapped[str]=mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str]=mapped_column(String(160))
    password_hash: Mapped[str]=mapped_column(String(255))
    role: Mapped[Role]=mapped_column(Enum(Role), default=Role.TENANT)
    phone: Mapped[str|None]=mapped_column(String(40))
    is_active: Mapped[bool]=mapped_column(Boolean, default=True)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=datetime.utcnow)
class Property(Base):
    __tablename__="properties"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(160))
    address: Mapped[str]=mapped_column(String(300))
    description: Mapped[str|None]=mapped_column(Text)
    photos: Mapped[list]=mapped_column(JSON, default=list)
    owner_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    is_active: Mapped[bool]=mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=datetime.utcnow)
class Contract(Base):
    __tablename__="contracts"
    id: Mapped[int]=mapped_column(primary_key=True)
    property_id: Mapped[int]=mapped_column(ForeignKey("properties.id"), index=True)
    tenant_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    start_date: Mapped[date]=mapped_column(Date)
    end_date: Mapped[date]=mapped_column(Date)
    rent_amount: Mapped[Decimal]=mapped_column(Numeric(14,2))
    payment_day: Mapped[int]=mapped_column(Integer, default=1)
    grace_days: Mapped[int]=mapped_column(Integer, default=0)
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
class PaymentChannel(Base):
    __tablename__="payment_channels"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(100))
    instructions: Mapped[str]=mapped_column(Text)
    image_path: Mapped[str|None]=mapped_column(String(500))
    active: Mapped[bool]=mapped_column(Boolean, default=True)
class AlertRule(Base):
    __tablename__="alert_rules"
    id: Mapped[int]=mapped_column(primary_key=True)
    name: Mapped[str]=mapped_column(String(120))
    days_offset: Mapped[int]=mapped_column(Integer) # negative=before due date, 0=due, positive=overdue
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
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=datetime.utcnow)
class AuditEvent(Base):
    __tablename__="audit_events"
    id: Mapped[int]=mapped_column(primary_key=True)
    actor_id: Mapped[int|None]=mapped_column(ForeignKey("users.id"), nullable=True)
    entity_type: Mapped[str]=mapped_column(String(80), index=True)
    entity_id: Mapped[str]=mapped_column(String(80), index=True)
    action: Mapped[str]=mapped_column(String(80))
    details: Mapped[dict]=mapped_column(JSON, default=dict)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=datetime.utcnow)
class Notification(Base):
    __tablename__="notifications"
    id: Mapped[int]=mapped_column(primary_key=True)
    user_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str]=mapped_column(String(160))
    body: Mapped[str]=mapped_column(Text)
    channel: Mapped[str]=mapped_column(String(30), default="in_app")
    sent_at: Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True), default=datetime.utcnow)
