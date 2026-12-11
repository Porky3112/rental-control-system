from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.config import settings
from app.dependencies import current_user, require_roles
from app.models.entities import User, Role, Property, Contract, Payment, PaymentChannel, AlertRule, ChargeConcept, AuditEvent
from app.schemas import UserCreate, PropertyCreate, ContractCreate, ChannelCreate, AlertRuleCreate
from app.core.security import hash_password
router=APIRouter(prefix="/api",tags=["Administración"])
admin=require_roles(Role.SUPER_ADMIN,Role.ADMIN)
@router.post("/users")
async def create_user(data:UserCreate,db:AsyncSession=Depends(get_db),_:User=Depends(admin)):
    if await db.scalar(select(User).where(User.email==data.email)): raise HTTPException(409,"El correo ya existe")
    user=User(email=data.email,full_name=data.full_name,password_hash=hash_password(data.password),role=data.role,phone=data.phone); db.add(user); await db.commit(); await db.refresh(user); return {"id":user.id,"email":user.email}
@router.post("/properties")
async def create_property(data:PropertyCreate,db:AsyncSession=Depends(get_db),_:User=Depends(admin)):
    owner=await db.get(User,data.owner_id)
    if not owner or owner.role not in (Role.OWNER,Role.SUPER_ADMIN): raise HTTPException(400,"Propietario inválido")
    obj=Property(**data.model_dump()); db.add(obj); await db.commit(); await db.refresh(obj); return {"id":obj.id,"name":obj.name,"photos":obj.photos}
@router.post("/properties/{property_id}/photos")
async def upload_photo(property_id:int,file:UploadFile=File(...),db:AsyncSession=Depends(get_db),_:User=Depends(admin)):
    prop=await db.get(Property,property_id)
    if not prop: raise HTTPException(404,"Propiedad no encontrada")
    if file.content_type not in {"image/jpeg","image/png","image/webp"}: raise HTTPException(415,"Formato permitido: JPG, PNG o WEBP")
    data=await file.read()
    if len(data)>8*1024*1024: raise HTTPException(413,"La imagen supera 8 MB")
    folder=Path(settings.upload_dir)/"properties"/str(property_id); folder.mkdir(parents=True,exist_ok=True)
    ext={"image/jpeg":".jpg","image/png":".png","image/webp":".webp"}[file.content_type]
    path=folder/f"{len(prop.photos)+1}{ext}"; path.write_bytes(data)
    prop.photos=[*prop.photos,str(path)]; await db.commit(); return {"photos":prop.photos}
@router.post("/contracts")
async def create_contract(data:ContractCreate,db:AsyncSession=Depends(get_db),_:User=Depends(admin)):
    if data.end_date<=data.start_date: raise HTTPException(400,"La fecha de vencimiento debe ser posterior al inicio")
    obj=Contract(**data.model_dump()); db.add(obj); await db.commit(); await db.refresh(obj); return {"id":obj.id}
@router.post("/payment-channels")
async def create_channel(data:ChannelCreate,db:AsyncSession=Depends(get_db),_:User=Depends(admin)):
    obj=PaymentChannel(**data.model_dump()); db.add(obj); await db.commit(); return {"ok":True}
@router.get("/payment-channels")
async def channels(db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    rows=(await db.scalars(select(PaymentChannel).where(PaymentChannel.active.is_(True)))).all(); return [{"id":x.id,"name":x.name,"instructions":x.instructions,"image_path":x.image_path} for x in rows]
@router.post("/alert-rules")
async def create_alert_rule(data:AlertRuleCreate,db:AsyncSession=Depends(get_db),_:User=Depends(admin)):
    obj=AlertRule(**data.model_dump()); db.add(obj); await db.commit(); return {"ok":True}
@router.get("/dashboard")
async def dashboard(db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    if user.role==Role.OWNER:
        property_ids=select(Property.id).where(Property.owner_id==user.id)
        contract_filter=Contract.property_id.in_(property_ids)
    elif user.role==Role.TENANT: contract_filter=Contract.tenant_id==user.id
    else: contract_filter=True
    contracts=(await db.scalars(select(Contract).where(contract_filter,Contract.active.is_(True)))).all()
    return {"properties":len({c.property_id for c in contracts}),"active_contracts":len(contracts),"payments":await db.scalar(select(func.count(Payment.id)).join(Contract).where(contract_filter)) or 0}
@router.get("/my-account")
async def my_account(db:AsyncSession=Depends(get_db),user:User=Depends(current_user)):
    if user.role!=Role.TENANT: raise HTTPException(403,"Disponible para inquilinos")
    contracts=(await db.scalars(select(Contract).where(Contract.tenant_id==user.id,Contract.active.is_(True)))).all()
    result=[]
    for c in contracts:
        prop=await db.get(Property,c.property_id)
        payments=(await db.scalars(select(Payment).where(Payment.contract_id==c.id).order_by(Payment.paid_at.desc()))).all()
        result.append({"contract_id":c.id,"property":prop.name,"address":prop.address,"rent":str(c.rent_amount),"due_day":c.payment_day,"end_date":c.end_date.isoformat(),"photos":prop.photos,"payments":[{"id":p.id,"amount":str(p.amount),"paid_at":p.paid_at.isoformat(),"reference":p.reference,"receipt":f"/api/payments/{p.id}/receipt"} for p in payments]})
    return result
