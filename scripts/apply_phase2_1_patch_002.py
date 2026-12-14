
from pathlib import Path
from datetime import datetime
import shutil
import sys

ROOT = Path(r"C:\rental-control-system")
MODEL = ROOT / "app" / "models" / "entities.py"
ADMIN = ROOT / "app" / "routers" / "admin.py"
SCHEMAS = ROOT / "app" / "schemas.py"
MIGRATION = ROOT / "migrations" / "versions" / "a2f2c9d1b701_property_active_status.py"

def fail(message):
    print("ERROR=" + message)
    raise SystemExit(2)

def replace_once(content, old, new, label):
    count = content.count(old)
    if count != 1:
        fail(f"{label}: se esperaba exactamente 1 coincidencia, encontradas {count}")
    return content.replace(old, new, 1)

if not ROOT.exists():
    fail(f"No existe la ruta del proyecto: {ROOT}")
for path in (MODEL, ADMIN, SCHEMAS):
    if not path.is_file():
        fail(f"No existe el archivo requerido: {path}")
if MIGRATION.exists():
    fail(f"La migración ya existe: {MIGRATION}")

model = MODEL.read_text(encoding="utf-8-sig")
admin = ADMIN.read_text(encoding="utf-8-sig")
schemas = SCHEMAS.read_text(encoding="utf-8-sig")

prop_block = model[model.find("class Property"):model.find("class Contract")]
if "is_active: Mapped[bool]" in prop_block:
    fail("Property.is_active ya existe; revisar el estado antes de continuar.")
if "class PropertyStatusUpdate" in schemas:
    fail("PropertyStatusUpdate ya existe; revisar el estado antes de continuar.")
if '"/properties/{property_id}/status"' in admin:
    fail("El endpoint de estado ya existe; revisar el estado antes de continuar.")

model = replace_once(
    model,
    '    owner_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)\n    created_at:',
    '    owner_id: Mapped[int]=mapped_column(ForeignKey("users.id"), index=True)\n    is_active: Mapped[bool]=mapped_column(Boolean, default=True, nullable=False)\n    created_at:',
    "modelo Property",
)

schemas += '\n\n\nclass PropertyStatusUpdate(BaseModel):\n    is_active: bool\n'

schema_imports = [line for line in admin.splitlines() if line.startswith("from app.schemas import ")]
if len(schema_imports) != 1:
    fail(f"importación de schemas: se esperaba 1 línea, encontradas {len(schema_imports)}")
schema_line = schema_imports[0]
if "PropertyStatusUpdate" not in schema_line:
    admin = admin.replace(schema_line, schema_line + ", PropertyStatusUpdate", 1)
admin = replace_once(
    admin,
    '"photos":p.photos,"owner_id":p.owner_id} for p in rows]',
    '"photos":p.photos,"owner_id":p.owner_id,"is_active":p.is_active} for p in rows]',
    "respuesta list_properties",
)
admin = replace_once(
    admin,
    '"photos":prop.photos,"owner_id":prop.owner_id}',
    '"photos":prop.photos,"owner_id":prop.owner_id,"is_active":prop.is_active}',
    "respuesta get_property",
)
admin = replace_once(
    admin,
    'return {"id":obj.id,"name":obj.name,"photos":obj.photos}',
    'return {"id":obj.id,"name":obj.name,"photos":obj.photos,"is_active":obj.is_active}',
    "respuesta create_property",
)
if '"photos":prop.photos}' in admin:
    admin = replace_once(admin, '"photos":prop.photos}', '"photos":prop.photos,"is_active":prop.is_active}', "respuesta update_property")

status_endpoint = '''

@router.patch("/properties/{property_id}/status")
async def update_property_status(
    property_id: int,
    data: PropertyStatusUpdate,
    db: AsyncSession = Depends(get_db),
    actor: User = Depends(admin),
):
    prop = await db.get(Property, property_id)
    if prop is None:
        raise HTTPException(404, "Propiedad no encontrada")

    before = prop.is_active
    if before == data.is_active:
        return {"id": prop.id, "is_active": prop.is_active}

    if not data.is_active:
        active_contract = await db.scalar(
            select(Contract.id).where(
                Contract.property_id == property_id,
                Contract.active.is_(True),
            ).limit(1)
        )
        if active_contract is not None:
            raise HTTPException(
                409,
                "No se puede desactivar una propiedad con contratos activos",
            )

    prop.is_active = data.is_active
    action = "property.activated" if data.is_active else "property.deactivated"
    db.add(
        AuditEvent(
            actor_id=actor.id,
            entity_type="property",
            entity_id=str(prop.id),
            action=action,
            details={"before": before, "after": prop.is_active},
        )
    )
    await db.commit()
    await db.refresh(prop)
    return {"id": prop.id, "is_active": prop.is_active}
'''
admin = replace_once(
    admin,
    '@router.post("/properties/{property_id}/photos")',
    status_endpoint + '\n@router.post("/properties/{property_id}/photos")',
    "punto de inserción del endpoint de estado",
)
admin = replace_once(
    admin,
    '    if prop is None: raise HTTPException(404,"Propiedad no encontrada")\n    if tenant is None',
    '    if prop is None: raise HTTPException(404,"Propiedad no encontrada")\n    if not prop.is_active: raise HTTPException(409,"No se pueden crear contratos para una propiedad inactiva")\n    if tenant is None',
    "validación de propiedad al crear contrato",
)

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
backup_root = ROOT / "_backups" / f"phase2_1_patch_002_{stamp}"
for path in (MODEL, ADMIN, SCHEMAS):
    dest = backup_root / path.relative_to(ROOT)
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, dest)

MODEL.write_text(model, encoding="utf-8", newline="\n")
ADMIN.write_text(admin, encoding="utf-8", newline="\n")
SCHEMAS.write_text(schemas, encoding="utf-8", newline="\n")
MIGRATION.parent.mkdir(parents=True, exist_ok=True)
shutil.copy2(Path(__file__).resolve().parents[1] / "migrations" / "versions" / MIGRATION.name, MIGRATION)

print("PATCH=APPLIED")
print(f"BACKUP={backup_root}")
print(f"MIGRATION={MIGRATION}")
print("DATABASE_CHANGED=NO")
