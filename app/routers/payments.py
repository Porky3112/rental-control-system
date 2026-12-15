from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.dependencies import current_user, require_roles
from app.models.entities import User, Role, Contract, Property, Payment
from app.schemas import PaymentCreate
from app.services.payments import register_payment
from app.services.payment_access import payment_visibility_statement
router=APIRouter(prefix="/api/payments",tags=["Pagos"])

@router.post("")
async def manual_payment(data:PaymentCreate,db:AsyncSession=Depends(get_db),user:User=Depends(require_roles(Role.SUPER_ADMIN,Role.ADMIN))):
    # Administrative entry is explicitly identified as manual and fully audited.
    p=await register_payment(db,contract_id=data.contract_id,amount=data.amount,paid_at=data.paid_at,reference=data.reference,source="manual",external_id=f"manual-{user.id}-{data.reference}",raw={},actor_id=user.id)
    return {"id":p.id,"status":p.status.value,"receipt":f"/api/payments/{p.id}/receipt"}
@router.get("/{payment_id}/receipt")
async def receipt(payment_id:int,db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    p=await db.get(Payment,payment_id)
    if not p or not p.receipt_path: raise HTTPException(404,"Recibo no disponible")
    c=await db.get(Contract,p.contract_id)
    if c is None: raise HTTPException(404,"Contrato asociado no encontrado")
    if user.role not in (Role.SUPER_ADMIN, Role.ADMIN, Role.OWNER, Role.TENANT): raise HTTPException(403,"Sin acceso")
    if user.role==Role.TENANT and c.tenant_id!=user.id: raise HTTPException(403,"Sin acceso")
    prop=await db.get(Property,c.property_id)
    if user.role==Role.OWNER and (prop is None or prop.owner_id!=user.id): raise HTTPException(403,"Sin acceso")
    return FileResponse(p.receipt_path,media_type="application/pdf",filename=f"recibo-{p.id}.pdf")
@router.get("")
async def list_payments(db:AsyncSession=Depends(get_db),user:User=Depends(require_roles(Role.SUPER_ADMIN,Role.ADMIN,Role.OWNER,Role.TENANT))):
    rows=(await db.scalars(payment_visibility_statement(user))).all()
    return [{"id":p.id,"contract_id":p.contract_id,"amount":str(p.amount),"paid_at":p.paid_at.isoformat(),"reference":p.reference,"source":p.source,"status":p.status.value,"receipt":f"/api/payments/{p.id}/receipt" if p.receipt_path else None} for p in rows]
