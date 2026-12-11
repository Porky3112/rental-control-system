from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.core.security import decode_token
from app.models.entities import User, Role

oauth2_scheme=OAuth2PasswordBearer(tokenUrl="/api/auth/login")
async def current_user(token: str=Depends(oauth2_scheme), db: AsyncSession=Depends(get_db)):
    subject=decode_token(token)
    if not subject: raise HTTPException(401,"Sesión inválida o vencida")
    user=await db.scalar(select(User).where(User.email==subject, User.is_active.is_(True)))
    if not user: raise HTTPException(401,"Usuario no disponible")
    return user
def require_roles(*roles: Role):
    async def guard(user: User=Depends(current_user)):
        if user.role not in roles: raise HTTPException(403,"No tiene permisos para esta operación")
        return user
    return guard
