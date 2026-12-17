from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import settings


def _text(value) -> str:
    return escape(str(value if value not in (None, "") else "No registrado"))


def _money(value) -> str:
    return f"$ {value:,.2f}"


def generate_contract_document(contract, property_row, owner, tenant, reconstructed=False) -> str:
    """Generate an immutable PDF using current registered data."""
    root = Path(settings.contract_dir)
    folder = root / str(contract.id)
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"contrato-{contract.id:08d}-{uuid4().hex}.pdf"
    destination = folder / filename
    temporary = folder / f".{filename}.tmp"

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ContractTitle", parent=styles["Title"], fontName="Helvetica-Bold",
        fontSize=17, leading=21, textColor=colors.HexColor("#102a4c"),
        alignment=TA_CENTER, spaceAfter=5 * mm,
    ))
    styles.add(ParagraphStyle(
        name="ContractSection", parent=styles["Heading2"], fontName="Helvetica-Bold",
        fontSize=10, leading=13, textColor=colors.HexColor("#102a4c"),
        spaceBefore=4 * mm, spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(name="ContractCell", parent=styles["BodyText"], fontSize=8.5, leading=11))
    styles.add(ParagraphStyle(name="ContractLabel", parent=styles["BodyText"], fontName="Helvetica-Bold", fontSize=8.5, leading=11))
    p = lambda value, style="ContractCell": Paragraph(_text(value), styles[style])

    def table(rows):
        obj = Table(rows, colWidths=[48 * mm, 122 * mm], hAlign="LEFT")
        obj.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef3f8")),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ]))
        return obj

    story = [
        Paragraph("CONTROL DE ALQUILERES", styles["ContractTitle"]),
        Paragraph(f"CONTRATO DE ARRENDAMIENTO · CA-{contract.id:08d}", styles["Heading2"]),
        Spacer(1, 2 * mm),
        p("Documento generado a partir de los datos registrados en la plataforma."),
    ]
    if reconstructed:
        story.extend([
            Paragraph("DOCUMENTO HISTÓRICO RECONSTRUIDO", styles["ContractSection"]),
            p("Este PDF fue reconstruido posteriormente usando los datos actualmente registrados. No es el archivo original emitido al formalizar el contrato."),
            p("Fecha de reconstrucción: " + datetime.now(timezone.utc).strftime("%d/%m/%Y %H:%M UTC")),
        ])

    story.extend([
        Paragraph("1. INMUEBLE Y PROPIETARIO", styles["ContractSection"]),
        table([
            [p("Inmueble", "ContractLabel"), p(property_row.name)],
            [p("Dirección", "ContractLabel"), p(property_row.address)],
            [p("Propietario", "ContractLabel"), p(owner.full_name)],
            [p("Tipo de documento", "ContractLabel"), p(getattr(owner, "identity_type", None) or "No registrado")],
            [p("Número de documento", "ContractLabel"), p(getattr(owner, "identity_number", None) or "No registrado")],
            [p("Correo", "ContractLabel"), p(owner.email)],
            [p("Teléfono", "ContractLabel"), p(owner.phone)],
        ]),
        Paragraph("2. INQUILINO", styles["ContractSection"]),
        table([
            [p("Nombre", "ContractLabel"), p(tenant.full_name)],
            [p("Tipo de documento", "ContractLabel"), p(getattr(tenant, "identity_type", None) or "No registrado")],
            [p("Número de documento", "ContractLabel"), p(getattr(tenant, "identity_number", None) or "No registrado")],
            [p("Correo", "ContractLabel"), p(tenant.email)],
            [p("Teléfono", "ContractLabel"), p(tenant.phone)],
        ]),
        Paragraph("3. CONDICIONES REGISTRADAS", styles["ContractSection"]),
    ])

    late_fee = "No aplica"
    if contract.late_fee_enabled:
        daily_rate = getattr(contract, "late_fee_daily_rate", None)
        if daily_rate is not None:
            if getattr(contract, "apply_grace", False) and contract.grace_days:
                late_fee = (
                    f"{daily_rate}% diario simple sobre el capital pendiente desde el día "
                    f"{contract.grace_days + 1} posterior al vencimiento, sin capitalizar ni cobrar la gracia."
                )
            else:
                late_fee = (
                    f"{daily_rate}% diario simple sobre el capital pendiente, desde el día calendario "
                    "siguiente al vencimiento; sin capitalizar y sin aplicar días de gracia."
                )
        else:
            late_fee = (
                f"{_money(contract.late_fee_value)} (valor fijo)"
                if contract.late_fee_type == "fixed"
                else f"{contract.late_fee_value}% (porcentaje)"
            )
    allocation_order = getattr(contract, "payment_allocation_order", None)
    allocation_clause = (
        "Los abonos se aplican primero al capital pendiente; la mora permanece separada y no se capitaliza."
        if allocation_order == "principal_first"
        else "La imputación de pagos conserva las condiciones contractuales registradas."
    )
    story.extend([
        table([
            [p("Fecha de inicio", "ContractLabel"), p(contract.start_date.strftime("%d/%m/%Y"))],
            [p("Fecha de terminación", "ContractLabel"), p(contract.end_date.strftime("%d/%m/%Y"))],
            [p("Canon mensual", "ContractLabel"), p(_money(contract.rent_amount))],
            [p("Día límite de pago", "ContractLabel"), p(contract.payment_day)],
            [p("Cálculo de meses parciales", "ContractLabel"), p("Prorrateo por días" if getattr(contract, "proration_mode", "full_month") == "by_days" else "Canon mensual completo")],
            [p("Días de gracia", "ContractLabel"), p(contract.grace_days)],
            [p("Condición de mora", "ContractLabel"), p(late_fee)],
            [p("Imputación de abonos", "ContractLabel"), p(allocation_clause)],
        ]),
    ])
    owner_document = getattr(owner, "identity_number", None) or "No registrado"
    tenant_document = getattr(tenant, "identity_number", None) or "No registrado"
    signatures = Table(
        [[p("_______________________________"), p("_______________________________")],
         [p("Propietario"), p("Inquilino")],
         [p(f"Nombre: {owner.full_name}"), p(f"Nombre: {tenant.full_name}")],
         [p(f"Documento: {owner_document}"), p(f"Documento: {tenant_document}")],
         [p("Fecha: _______________________"), p("Fecha: _______________________")]],
        colWidths=[85 * mm, 85 * mm], hAlign="LEFT",
    )
    signatures.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("TOPPADDING", (0, 0), (-1, -1), 5)]))
    story.append(KeepTogether([
        Spacer(1, 8 * mm),
        p("Firmas de las partes:"),
        Spacer(1, 18 * mm),
        signatures, Spacer(1, 8 * mm),
        p("Documento generado automáticamente por Control de Alquileres. La plataforma reproduce los datos registrados; no agrega cláusulas que no hayan sido ingresadas."),
        p("La generación de este documento no acredita por sí misma la firma, aceptación o formalización por las partes."),
    ]))

    try:
        pdf = SimpleDocTemplate(
            str(temporary), pagesize=A4, rightMargin=20 * mm, leftMargin=20 * mm,
            topMargin=18 * mm, bottomMargin=18 * mm,
            title=f"Contrato CA-{contract.id:08d}", author="Control de Alquileres",
        )
        pdf.build(story)
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise
    return str(destination)


def resolve_contract_document(stored_path: str) -> Path:
    if not isinstance(stored_path, str) or not stored_path.strip():
        raise HTTPException(404, "Documento del contrato no disponible")
    root = Path(settings.contract_dir).resolve()
    candidate = Path(stored_path)
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    try:
        if candidate.is_symlink():
            raise HTTPException(404, "Documento del contrato no disponible")
        resolved = candidate.resolve(strict=True)
        resolved.relative_to(root)
    except HTTPException:
        raise
    except (OSError, RuntimeError, ValueError):
        raise HTTPException(404, "Documento del contrato no disponible")
    if not resolved.is_file() or resolved.suffix.lower() != ".pdf":
        raise HTTPException(404, "Documento del contrato no disponible")
    return resolved
