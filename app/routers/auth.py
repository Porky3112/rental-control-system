from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.core.security import verify_password, create_access_token
from app.models.entities import User
from app.schemas import LoginIn, TokenOut
router=APIRouter(prefix="/api/auth",tags=["Autenticación"])
@router.post("/login",response_model=TokenOut)
async def login(data: LoginIn,db:AsyncSession=Depends(get_db)):
    user=await db.scalar(select(User).where(User.email==data.email))
    if not user or not user.is_active or not verify_password(data.password,user.password_hash): raise HTTPException(401,"Correo o contraseña incorrectos")
    return TokenOut(access_token=create_access_token(user.email))
