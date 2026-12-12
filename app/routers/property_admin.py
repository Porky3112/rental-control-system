from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.dependencies import require_roles
from app.models.entities import Role, User

router = APIRouter(prefix="/api", tags=["Administración"])
admin = require_roles(Role.SUPER_ADMIN, Role.ADMIN)


@router.get("/users/owners")
async def list_owners(
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    """List owner accounts for property assignment forms."""
    rows = (
        await db.scalars(
            select(User)
            .where(User.role == Role.OWNER)
            .order_by(User.full_name.asc(), User.id.asc())
            .limit(500)
        )
    ).all()
    return [
        {
            "id": owner.id,
            "full_name": owner.full_name,
            "email": owner.email,
            "is_active": owner.is_active,
        }
        for owner in rows
    ]
