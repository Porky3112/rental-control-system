from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

from reportlab.platypus import KeepTogether, Paragraph, Table

from app.services import contract_documents


def test_signature_heading_and_signatures_are_kept_in_one_block(monkeypatch, tmp_path):
    captured = {}

    class CapturingDocTemplate:
        def __init__(self, filename, **kwargs):
            self.filename = filename

        def build(self, story):
            captured["story"] = story
            Path(self.filename).write_bytes(b"test pdf placeholder")

    monkeypatch.setattr(contract_documents.settings, "contract_dir", str(tmp_path))
    monkeypatch.setattr(contract_documents, "SimpleDocTemplate", CapturingDocTemplate)

    contract_documents.generate_contract_document(
        SimpleNamespace(
            id=41,
            start_date=date(2026, 12, 1),
            end_date=date(2027, 11, 30),
            rent_amount=Decimal("1500000"),
            payment_day=5,
            grace_days=5,
            late_fee_enabled=False,
            late_fee_type="fixed",
            late_fee_value=Decimal("0"),
        ),
        SimpleNamespace(name="Apto 4", address="Calle 1"),
        SimpleNamespace(full_name="Propietario", email="o@test.com", phone=None),
        SimpleNamespace(full_name="Inquilino", email="t@test.com", phone=None),
    )

    signature_block = captured["story"][-1]
    assert isinstance(signature_block, KeepTogether)
    assert any(
        isinstance(item, Paragraph) and "Firmas de las partes:" in item.getPlainText()
        for item in signature_block._content
    )
    assert any(isinstance(item, Table) for item in signature_block._content)


def test_contract_pdf_records_daily_late_fee_and_principal_first_order(monkeypatch, tmp_path):
    captured = {}

    class CapturingDocTemplate:
        def __init__(self, filename, **kwargs):
            self.filename = filename

        def build(self, story):
            captured["story"] = story
            Path(self.filename).write_bytes(b"%PDF-test")

    monkeypatch.setattr(contract_documents.settings, "contract_dir", str(tmp_path))
    monkeypatch.setattr(contract_documents, "SimpleDocTemplate", CapturingDocTemplate)
    contract_documents.generate_contract_document(
        SimpleNamespace(
            id=42,
            start_date=date(2026, 12, 1),
            end_date=date(2027, 11, 30),
            rent_amount=Decimal("1500000"),
            payment_day=5,
            grace_days=15,
            proration_mode="full_month",
            late_fee_enabled=True,
            late_fee_daily_rate=Decimal("0.10000"),
            payment_allocation_order="principal_first",
            late_fee_type="percent",
            late_fee_value=Decimal("0"),
        ),
        SimpleNamespace(name="Apto 42", address="Calle 42"),
        SimpleNamespace(full_name="Propietario", email="o@test.com", phone=None),
        SimpleNamespace(full_name="Inquilino", email="t@test.com", phone=None),
    )

    text = []
    for item in captured["story"]:
        if isinstance(item, Paragraph):
            text.append(item.getPlainText())
        if isinstance(item, Table):
            for row in item._cellvalues:
                for cell in row:
                    if isinstance(cell, Paragraph):
                        text.append(cell.getPlainText())
    combined = " ".join(text)
    assert "0.10000% diario simple" in combined
    assert "día calendario siguiente al vencimiento" in combined
    assert "abonos se aplican primero al capital pendiente" in combined
    assert "sin capitalizar" in combined
