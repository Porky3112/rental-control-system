from pathlib import Path
from uuid import uuid4
from xml.sax.saxutils import escape

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import settings


def _text(value) -> str:
    return escape(str(value if value not in (None, "") else "No registrado"))


def _money(value) -> str:
    return f"$ {value:,.2f}"


def generate_contract_document(contract, property_row, owner, tenant) -> str:
    """Create an immutable PDF version and return its registered storage path."""
    root = Path(settings.contract_dir)
    contract_folder = root / str(contract.id)
    contract_folder.mkdir(parents=True, exist_ok=True)

    filename = f"contrato-{contract.id:08d}-{uuid4().hex}.pdf"
    destination = contract_folder / filename
    temporary = contract_folder / f".{filename}.tmp"

    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ContractTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#102a4c"),
        alignment=TA_CENTER,
        spaceAfter=5 * mm,
    ))
    styles.add(ParagraphStyle(
        name="ContractSection",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#102a4c"),
        spaceBefore=4 * mm,
        spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="ContractCell",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=11,
    ))
    styles.add(ParagraphStyle(
        name="ContractLabel",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=11,
    ))

    p = lambda value, style="ContractCell": Paragraph(_text(value), styles[style])
    story = [
        Paragraph("CONTROL DE ALQUILERES", styles["ContractTitle"]),
        Paragraph(f"CONTRATO DE ARRENDAMIENTO · CA-{contract.id:08d}", styles["Heading2"]),
        Spacer(1, 2 * mm),
        p("Documento generado a partir de los datos registrados en la plataforma."),
        Paragraph("1. INMUEBLE", styles["ContractSection"]),
    ]

    rows = [
        [p("Inmueble", "ContractLabel"), p(property_row.name)],
        [p("Dirección", "ContractLabel"), p(property_row.address)],
        [p("Propietario", "ContractLabel"), p(owner.full_name)],
        [p("Correo del propietario", "ContractLabel"), p(owner.email)],
        [p("Teléfono del propietario", "ContractLabel"), p(owner.phone)],
    ]
    table = Table(rows, colWidths=[48 * mm, 122 * mm], hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef3f8")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([table, Paragraph("2. PARTES", styles["ContractSection"])])

    party_rows = [
        [p("Inquilino", "ContractLabel"), p(tenant.full_name)],
        [p("Correo del inquilino", "ContractLabel"), p(tenant.email)],
        [p("Teléfono del inquilino", "ContractLabel"), p(tenant.phone)],
    ]
    party_table = Table(party_rows, colWidths=[48 * mm, 122 * mm], hAlign="LEFT")
    party_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef3f8")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([party_table, Paragraph("3. CONDICIONES REGISTRADAS", styles["ContractSection"])])

    late_fee = "No aplica"
    if contract.late_fee_enabled:
        late_fee = (
            f"{_money(contract.late_fee_value)} (valor fijo)"
            if contract.late_fee_type == "fixed"
            else f"{contract.late_fee_value}% (porcentaje)"
        )
    terms = [
        [p("Fecha de inicio", "ContractLabel"), p(contract.start_date.strftime("%d/%m/%Y"))],
        [p("Fecha de terminación", "ContractLabel"), p(contract.end_date.strftime("%d/%m/%Y"))],
        [p("Canon mensual", "ContractLabel"), p(_money(contract.rent_amount))],
        [p("Día límite de pago", "ContractLabel"), p(contract.payment_day)],
        [p("Días de gracia", "ContractLabel"), p(contract.grace_days)],
        [p("Condición de mora", "ContractLabel"), p(late_fee)],
    ]
    terms_table = Table(terms, colWidths=[48 * mm, 122 * mm], hAlign="LEFT")
    terms_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef3f8")),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([
        terms_table,
        Spacer(1, 8 * mm),
        p("Firmas de las partes:"),
        Spacer(1, 18 * mm),
    ])

    signature_table = Table(
        [[p("_______________________________"), p("_______________________________")],
         [p("Propietario"), p("Inquilino")]],
        colWidths=[85 * mm, 85 * mm],
        hAlign="LEFT",
    )
    signature_table.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.extend([
        signature_table,
        Spacer(1, 8 * mm),
        p("Documento generado automáticamente por Control de Alquileres. La plataforma reproduce los datos registrados; no agrega cláusulas que no hayan sido ingresadas."),
    ])

    try:
        pdf = SimpleDocTemplate(
            str(temporary),
            pagesize=A4,
            rightMargin=20 * mm,
            leftMargin=20 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=f"Contrato CA-{contract.id:08d}",
            author="Control de Alquileres",
        )
        pdf.build(story)
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise

    return str(destination)


def resolve_contract_document(stored_path: str) -> Path:
    """Resolve a registered contract PDF only if it stays inside contract storage."""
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
