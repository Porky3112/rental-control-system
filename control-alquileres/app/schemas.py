from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, EmailStr, Field, ConfigDict
from app.models.entities import Role
class LoginIn(BaseModel): email: EmailStr; password: str
class TokenOut(BaseModel): access_token: str; token_type: str="bearer"
class UserCreate(BaseModel): email: EmailStr; full_name: str; password: str=Field(min_length=12); role: Role; phone: str|None=None
class PropertyCreate(BaseModel): name: str; address: str; owner_id: int; description: str|None=None
class ContractCreate(BaseModel): property_id: int; tenant_id: int; start_date: date; end_date: date; rent_amount: Decimal=Field(gt=0); payment_day: int=Field(ge=1,le=28); grace_days: int=0; late_fee_enabled: bool=False; late_fee_type: str="fixed"; late_fee_value: Decimal=0
class PaymentCreate(BaseModel): contract_id: int; amount: Decimal=Field(gt=0); paid_at: datetime; reference: str
class ChannelCreate(BaseModel): name: str; instructions: str; image_path: str|None=None
class AlertRuleCreate(BaseModel): name: str; days_offset: int; repeat_every_days: int=0; channels: list[str]=["in_app"]
