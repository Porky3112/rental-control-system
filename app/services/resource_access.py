"""Role-scoped query builders for properties and rental contracts."""
from fastapi import HTTPException
from sqlalchemy import select

from app.models.entities import Contract, Property, Role, User


def property_visibility_statement(user: User):
    statement = select(Property).order_by(Property.id.asc()).limit(200)
    if user.role in (Role.SUPER_ADMIN, Role.ADMIN):
        return statement
    if user.role == Role.OWNER:
        return statement.where(Property.owner_id == user.id)
    raise HTTPException(status_code=403, detail="No tiene permisos para esta operación")


def contract_visibility_statement(user: User):
    statement = select(Contract).order_by(Contract.id.asc()).limit(200)
    if user.role in (Role.SUPER_ADMIN, Role.ADMIN):
        return statement
    if user.role == Role.OWNER:
        return statement.join(Property, Contract.property_id == Property.id).where(Property.owner_id == user.id)
    if user.role == Role.TENANT:
        return statement.where(Contract.tenant_id == user.id)
    raise HTTPException(status_code=403, detail="No tiene permisos para esta operación")
