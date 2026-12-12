from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import current_user
from app.core.security import create_access_token, verify_password
from app.models.entities import User
from app.schemas import LoginIn, TokenOut

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


async def _authenticate_user(email: str, password: str, db: AsyncSession) -> User:
    """Validate credentials shared by the web JSON login and Swagger OAuth2 flow."""
    normalized_email = email.strip().lower()
    user = await db.scalar(select(User).where(User.email == normalized_email))
    if (
        user is None
        or not user.is_active
        or not verify_password(password, user.password_hash)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo o contraseña incorrectos",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/login", response_model=TokenOut)
async def login(data: LoginIn, db: AsyncSession = Depends(get_db)):
    """Application login: JSON body with email and password."""
    user = await _authenticate_user(data.email, data.password, db)
    return TokenOut(access_token=create_access_token(str(user.id)))


@router.post("/token", response_model=TokenOut)
async def swagger_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Swagger OAuth2 password flow: form fields username and password.

    The OAuth2 `username` field contains the user's email address. This endpoint
    deliberately shares the same credential validation and token creation as
    `/login`, so both entry points issue equivalent access tokens.
    """
    user = await _authenticate_user(form_data.username, form_data.password, db)
    return TokenOut(access_token=create_access_token(str(user.id)))


@router.get("/me")
async def get_current_user_profile(user: User = Depends(current_user)):
    """Return the minimum authenticated profile needed by the web interface."""
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value,
        "is_active": user.is_active,
    }
