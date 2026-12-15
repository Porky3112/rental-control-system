from fastapi import HTTPException
from sqlalchemy import select

from app.models.entities import Contract, Payment, Property, Role, User


def payment_visibility_statement(user: User):
    """Build a payment query restricted to the authenticated user's scope."""
    statement = select(Payment)
    if user.role == Role.OWNER:
        statement = (
            statement.join(Contract, Payment.contract_id == Contract.id)
            .join(Property, Contract.property_id == Property.id)
            .where(Property.owner_id == user.id)
        )
    elif user.role == Role.TENANT:
        statement = (
            statement.join(Contract, Payment.contract_id == Contract.id)
            .where(Contract.tenant_id == user.id)
        )
    elif user.role not in (Role.SUPER_ADMIN, Role.ADMIN):
        raise HTTPException(403, "No tiene permisos para consultar este listado")
    return statement.order_by(Payment.paid_at.desc()).limit(200)
