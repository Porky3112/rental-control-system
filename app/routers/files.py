"""Reusable unsigned templates and private transfer evidence."""
from io import BytesIO
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from PIL import Image
from pypdf import PdfReader, PdfWriter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.dependencies import require_roles
from app.models.entities import AuditEvent, Contract, Payment, PaymentIntent, Property, Role, User
from app.services.resource_access import contract_visibility_statement
from app.services.contract_documents import resolve_contract_document

router = APIRouter(prefix="/api", tags=["Documentos"])
admin = require_roles(Role.ADMIN, Role.SUPER_ADMIN)
participant = require_roles(Role.ADMIN, Role.SUPER_ADMIN, Role.TENANT)
limit = 10 * 1024 * 1024


def pdf_reader(raw):
    try:
        reader = PdfReader(BytesIO(raw))
        if not raw.startswith(b"%PDF-") or reader.is_encrypted or not len(reader.pages):
            raise ValueError()
        return reader
    except Exception:
        raise HTTPException(422, "Elige un PDF válido sin contraseña.")


async def read_upload(file):
    raw = await file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, "Máximo 10 MB por archivo.")
    return raw


async def current_template(db):
    event = await db.scalar(select(AuditEvent).where(
        AuditEvent.entity_type == "contract_template"
    ).order_by(AuditEvent.id.desc()).limit(1))
    return event.details.get("version") if event else None


def template_path(version):
    return Path(settings.contract_dir) / "templates" / (version + ".pdf")


@router.get("/contract-template")
async def template_info(db: AsyncSession = Depends(get_db), user: User = Depends(admin)):
    return {"custom": bool(await current_template(db))}


@router.get("/contract-template/download")
async def download_template(db: AsyncSession = Depends(get_db), user: User = Depends(admin)):
    version = await current_template(db)
    if not version or not template_path(version).is_file():
        raise HTTPException(404, "Plantilla personalizada no disponible.")
    return FileResponse(template_path(version), filename="plantilla.pdf")


@router.put("/contract-template")
async def set_template(file: UploadFile | None = None, restore: bool = False,
                       db: AsyncSession = Depends(get_db), user: User = Depends(admin)):
    version = None
    if not restore:
        if not file:
            raise HTTPException(422, "Selecciona una plantilla.")
        raw = await read_upload(file)
        reader = pdf_reader(raw)
        if any(f.get("/FT") == "/Sig" and f.get("/V") for f in (reader.get_fields() or {}).values()):
            raise HTTPException(422, "La plantilla debe estar sin firmar.")
        version = uuid4().hex
        path = template_path(version)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    db.add(AuditEvent(actor_id=user.id, entity_type="contract_template", entity_id="global",
                      action="template.restore" if restore else "template.upload", details={"version": version}))
    await db.commit()
    return {"custom": bool(version)}


@router.get("/contracts/{contract_id}/for-signing")
async def for_signing(contract_id: int, db: AsyncSession = Depends(get_db),
                      user: User = Depends(require_roles(Role.SUPER_ADMIN, Role.ADMIN, Role.OWNER))):
    contract = await db.scalar(contract_visibility_statement(user).where(Contract.id == contract_id))
    if not contract:
        raise HTTPException(404, "Contrato no disponible.")
    version = await current_template(db)
    filename = f"para-firmar-{contract_id}.pdf"
    if not version:
        if not contract.document_path:
            raise HTTPException(404, "Falta generar el documento del contrato.")
        return FileResponse(resolve_contract_document(contract.document_path), filename=filename)
    path = template_path(version)
    if not path.is_file():
        raise HTTPException(404, "Plantilla no disponible.")
    reader = pdf_reader(path.read_bytes())
    fields = reader.get_fields() or {}
    prop = await db.get(Property, contract.property_id)
    tenant = await db.get(User, contract.tenant_id)
    owner = await db.get(User, prop.owner_id)
    values = dict(contrato=str(contract_id), propiedad=prop.name, direccion=prop.address,
                  inquilino=tenant.full_name, propietario=owner.full_name,
                  inicio=str(contract.start_date), fin=str(contract.end_date),
                  canon=str(contract.rent_amount), dia_pago=str(contract.payment_day))
    fill = {k: v for k, v in values.items() if k in fields and fields[k].get("/FT") == "/Tx"}
    if not fill:
        return FileResponse(path, filename=filename)
    writer = PdfWriter(clone_from=reader)
    writer.update_page_form_field_values(None, fill, auto_regenerate=False)
    out = BytesIO()
    writer.write(out)
    return Response(out.getvalue(), media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


Kind = Literal["intent", "payment"]


async def proof_key(db, user, kind, item_id):
    if kind == "intent":
        intent = await db.get(PaymentIntent, item_id)
        if not intent or (user.role == Role.TENANT and intent.tenant_id != user.id):
            raise HTTPException(404, "Referencia no disponible.")
    else:
        if user.role == Role.TENANT or not await db.get(Payment, item_id):
            raise HTTPException(404, "Pago no disponible.")
        intent = await db.scalar(select(PaymentIntent).where(PaymentIntent.payment_id == item_id))
    return f"intent-{intent.id}" if intent else f"payment-{item_id}"


def evidence(key):
    return select(AuditEvent).where(AuditEvent.entity_type == "payment_proof", AuditEvent.entity_id == key)


def proof_folder(key):
    return Path(settings.receipt_dir) / "proofs" / key


@router.get("/proofs/{kind}/{item_id}")
async def list_proofs(kind: Kind, item_id: int, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    key = await proof_key(db, user, kind, item_id)
    rows = await db.scalars(evidence(key).order_by(AuditEvent.id))
    return [{"id": row.id, "format": row.details["format"]} for row in rows]


@router.post("/proofs/{kind}/{item_id}")
async def upload_proofs(kind: Kind, item_id: int, files: list[UploadFile],
                        user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    key = await proof_key(db, user, kind, item_id)
    uploads = await validate_proofs(files)
    stage_proofs(db, user, key, uploads)
    await db.commit()
    return {"count": len(uploads)}


async def validate_proofs(files):
    if not 1 <= len(files) <= 5:
        raise HTTPException(422, "Selecciona entre uno y cinco comprobantes por carga.")
    uploads = []
    for file in files:
        raw = await read_upload(file)
        if raw.startswith(b"%PDF-"):
            pdf_reader(raw)
            ext = "pdf"
        else:
            try:
                with Image.open(BytesIO(raw), formats=["JPEG", "PNG"]) as image:
                    if image.width * image.height > 20000000:
                        raise ValueError()
                    ext = "png" if image.format == "PNG" else "jpg"
                    image.verify()
            except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
                raise HTTPException(422, "Comprobante inválido. Usa PDF, JPG o PNG.")
        uploads.append((raw, ext))
    return uploads


def stage_proofs(db, user, key, uploads):
    folder = proof_folder(key)
    folder.mkdir(parents=True, exist_ok=True)
    for raw, ext in uploads:
        name = uuid4().hex + "." + ext
        (folder / name).write_bytes(raw)
        db.add(AuditEvent(actor_id=user.id, entity_type="payment_proof", entity_id=key,
                          action="payment.proof_uploaded", details={"file": name, "format": ext}))


@router.get("/proofs/{kind}/{item_id}/{proof_id}")
async def download_proof(kind: Kind, item_id: int, proof_id: int,
                         user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    key = await proof_key(db, user, kind, item_id)
    row = await db.scalar(evidence(key).where(AuditEvent.id == proof_id))
    if not row or not (path := proof_folder(key) / row.details["file"]).is_file():
        raise HTTPException(404, "Comprobante no disponible.")
    return FileResponse(path, filename=f"comprobante-{proof_id}." + row.details["format"],
                        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})
