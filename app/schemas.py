from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_validator, model_validator
from app.models.entities import Role


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).strip().lower()


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ReportEmailUpdate(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).strip().lower()


class ReportEmailVerify(BaseModel):
    token: str = Field(min_length=32, max_length=128)


class UserCreate(BaseModel):
    whatsapp: str = Field(pattern=r"^\+[1-9][0-9]{7,14}$")
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=12, max_length=72)
    role: Role
    phone: str | None = Field(default=None, max_length=40)
    identity_type: str | None = Field(default=None, min_length=2, max_length=20)
    identity_number: str | None = Field(default=None, min_length=3, max_length=40)

    @field_validator("identity_type")
    @classmethod
    def normalize_identity_type(cls, value):
        return value.strip().upper() if value else value

    @field_validator("identity_number")
    @classmethod
    def normalize_identity_number(cls, value):
        return value.strip().upper() if value else value

    @model_validator(mode="after")
    def validate_identity_pair(self):
        if bool(self.identity_type) != bool(self.identity_number):
            raise ValueError("Debe proporcionar tipo y número de documento juntos")
        if self.identity_type and self.identity_type not in {"CC", "CE", "NIT", "PASSPORT", "OTHER"}:
            raise ValueError("Tipo de documento no permitido")
        if self.role not in {Role.OWNER, Role.TENANT} and self.identity_type:
            raise ValueError("La identificación solo aplica a propietarios e inquilinos")
        return self

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return str(value).strip().lower()

    @field_validator("full_name")
    @classmethod
    def normalize_name(cls, value):
        return value.strip()


class PropertyFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    kind: str | None = Field(None, max_length=60)
    area_m2: float | None = Field(None, gt=0, le=10000000, allow_inf_nan=False)
    bedrooms: int | None = Field(None, ge=0, le=999)
    bathrooms: int | None = Field(None, ge=0, le=999)
    parking: int | None = Field(None, ge=0, le=999)


class PropertyCreate(BaseModel):
    features: PropertyFeatures | None = None
    name: str = Field(min_length=2, max_length=160)
    address: str = Field(min_length=5, max_length=300)
    owner_id: int = Field(gt=0)
    description: str | None = None


class PropertyUpdate(BaseModel):
    features: PropertyFeatures | None = None
    name: str | None = Field(default=None, min_length=2, max_length=160)
    address: str | None = Field(default=None, min_length=5, max_length=300)
    owner_id: int | None = Field(default=None, gt=0)
    description: str | None = Field(default=None, max_length=5000)

    @field_validator("name", "address")
    @classmethod
    def normalize_property_text(cls, value):
        if value is None:
            return value
        return value.strip()

    @model_validator(mode="after")
    def validate_update_fields(self):
        if not self.model_fields_set:
            raise ValueError("Debe indicar al menos un campo para actualizar")
        for field in ("name", "address", "owner_id"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} no puede ser nulo")
        if self.name is not None and len(self.name) < 2:
            raise ValueError("El nombre debe contener al menos 2 caracteres")
        if self.address is not None and len(self.address) < 5:
            raise ValueError("La dirección debe contener al menos 5 caracteres")
        return self


class ContractCreate(BaseModel):
    property_id: int = Field(gt=0)
    tenant_id: int = Field(gt=0)
    start_date: date
    end_date: date
    rent_amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    payment_day: int = Field(ge=1, le=28)
    proration_mode: str = "full_month"
    grace_days: int = Field(default=0, ge=0, le=90)
    late_fee_enabled: bool = False
    late_fee_type: str = "fixed"
    late_fee_value: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    late_fee_daily_rate: Decimal = Field(default=Decimal("0"), ge=0, max_digits=8, decimal_places=5)
    payment_allocation_order: str = "principal_first"

    @model_validator(mode="after")
    def validate_dates_and_late_fee(self):
        if self.end_date <= self.start_date:
            raise ValueError("La fecha de vencimiento debe ser posterior al inicio")
        if self.late_fee_type not in {"fixed", "percent"}:
            raise ValueError("late_fee_type debe ser fixed o percent")
        if self.proration_mode not in {"full_month", "by_days"}:
            raise ValueError("proration_mode debe ser full_month o by_days")
        if self.late_fee_enabled and self.late_fee_daily_rate <= 0:
            raise ValueError("La mora habilitada requiere una tasa diaria mayor que cero")
        if self.payment_allocation_order != "principal_first":
            raise ValueError("Los abonos nuevos deben imputarse primero al capital")
        return self


class ContractUpdate(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    rent_amount: Decimal | None = Field(default=None, gt=0, max_digits=14, decimal_places=2)
    payment_day: int | None = Field(default=None, ge=1, le=28)
    proration_mode: str | None = None
    grace_days: int | None = Field(default=None, ge=0, le=90)
    late_fee_enabled: bool | None = None
    late_fee_type: str | None = None
    late_fee_value: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)
    late_fee_daily_rate: Decimal | None = Field(default=None, ge=0, max_digits=8, decimal_places=5)
    payment_allocation_order: str | None = None

    @model_validator(mode="after")
    def validate_update_fields(self):
        if not self.model_fields_set:
            raise ValueError("Debe indicar al menos un campo para actualizar")
        for field in self.model_fields_set:
            if getattr(self, field) is None:
                raise ValueError(f"{field} no puede ser nulo")
        if self.late_fee_type is not None and self.late_fee_type not in {"fixed", "percent"}:
            raise ValueError("late_fee_type debe ser fixed o percent")
        if self.payment_allocation_order is not None and self.payment_allocation_order != "principal_first":
            raise ValueError("Los abonos nuevos deben imputarse primero al capital")
        if self.proration_mode is not None and self.proration_mode not in {"full_month", "by_days"}:
            raise ValueError("proration_mode debe ser full_month o by_days")
        return self


class ContractTermination(BaseModel):
    reason: str = Field(min_length=5, max_length=1000)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value):
        return value.strip()

    @model_validator(mode="after")
    def validate_reason(self):
        if len(self.reason) < 5:
            raise ValueError("El motivo de terminación debe contener al menos 5 caracteres")
        return self


class PaymentCreate(BaseModel):
    contract_id: int = Field(gt=0)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    paid_at: datetime
    reference: str = Field(min_length=1, max_length=160)

    @field_validator("paid_at")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("paid_at debe incluir zona horaria")
        return value


class ChannelCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=100)
    instructions: str = Field(default="", max_length=2000)
    destination: str | None = Field(default=None, max_length=160)
    qr_image: str | None = Field(default=None, max_length=2800000)
    active: bool = True

    @model_validator(mode="after")
    def check_payment_details(self):
        if not (self.destination or self.qr_image or self.instructions):
            raise ValueError("Indica una cuenta, llave, teléfono, QR o instrucciones de pago")
        return self


class AlertRuleCreate(BaseModel):
    on_fee_start: bool = False
    active: bool = True
    name: str = Field(min_length=2, max_length=120)
    days_offset: int = Field(ge=-90, le=365)
    repeat_every_days: int = Field(default=0, ge=0, le=365)
    channels: list[str] = Field(default_factory=lambda: ["email"], min_length=1)

    @field_validator("channels")
    @classmethod
    def validate_channels(cls, value):
        if value != ["in_app"] and (len(set(value)) != len(value) or not set(value) <= {"email", "whatsapp"}):
            raise ValueError("Tipo de aviso no válido")
        return value


class ChargeConceptCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=5000)

    @field_validator("name")
    @classmethod
    def normalize_concept_name(cls, value):
        return value.strip()


class ChargeConceptUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=5000)
    active: bool | None = None

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Debe indicar al menos un campo para actualizar")
        if self.name is not None:
            self.name = self.name.strip()
        if "name" in self.model_fields_set and not self.name:
            raise ValueError("El nombre no puede estar vacío")
        return self


class ContractChargeItem(BaseModel):
    concept_id: int = Field(gt=0)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)
    recurring: bool = True
    enabled: bool = True
    charge_date: date | None = None

    @model_validator(mode="after")
    def validate_schedule(self):
        if not self.recurring and self.charge_date is None:
            raise ValueError("Un cargo único requiere la fecha en que se cobrará")
        if self.recurring and self.charge_date is not None:
            raise ValueError("Los cargos recurrentes no requieren fecha única")
        return self


class ContractChargesUpdate(BaseModel):
    charges: list[ContractChargeItem] = Field(default_factory=list, max_length=100)


class ObligationGenerate(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)


class PaymentIntentAllocationIn(BaseModel):
    obligation_id: int = Field(gt=0)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class PaymentIntentCreate(BaseModel):
    contract_id: int = Field(gt=0)
    allocations: list[PaymentIntentAllocationIn] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_obligations(self):
        ids = [allocation.obligation_id for allocation in self.allocations]
        if len(ids) != len(set(ids)):
            raise ValueError("Cada obligación solo puede aparecer una vez")
        return self


class PaymentIntentConfirm(BaseModel):
    paid_at: datetime

    @field_validator("paid_at")
    @classmethod
    def require_timezone(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("paid_at debe incluir zona horaria")
        return value


class BankNoticeMatch(BaseModel):
    intent_id: int = Field(gt=0)


class BankNoticeReject(BaseModel):
    reason: str = Field(min_length=5, max_length=300)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value):
        return value.strip()


class PaymentAllocationIn(BaseModel):
    obligation_id: int = Field(gt=0)
    amount: Decimal = Field(gt=0, max_digits=14, decimal_places=2)


class PaymentAllocationUpdate(BaseModel):
    allocations: list[PaymentAllocationIn] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def unique_obligations(self):
        ids = [allocation.obligation_id for allocation in self.allocations]
        if len(ids) != len(set(ids)):
            raise ValueError("Cada obligación solo puede aparecer una vez")
        return self


class PropertyStatusUpdate(BaseModel):
    is_active: bool
