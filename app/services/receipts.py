from pathlib import Path
from decimal import Decimal
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from app.core.config import settings

def generate_receipt(payment_id: int, tenant: str, property_name: str, amount: Decimal, paid_at: str, reference: str) -> str:
    folder=Path(settings.receipt_dir); folder.mkdir(parents=True, exist_ok=True)
    path=folder/f"recibo-{payment_id}.pdf"
    c=canvas.Canvas(str(path), pagesize=letter); w,h=letter
    c.setFillColorRGB(.04,.13,.27); c.rect(0,h-34*mm,w,34*mm,fill=1,stroke=0)
    c.setFillColorRGB(1,1,1); c.setFont("Helvetica-Bold",18); c.drawString(20*mm,h-22*mm,"CONTROL DE ALQUILERES")
    c.setFillColorRGB(.08,.12,.18); c.setFont("Helvetica-Bold",16); c.drawString(20*mm,h-55*mm,"RECIBO DE PAGO")
    rows=[("Recibo",f"CA-{payment_id:08d}"),("Inquilino",tenant),("Propiedad",property_name),("Valor recibido",f"$ {amount:,.2f}"),("Fecha de pago",paid_at),("Referencia",reference),("Estado","PAGADO")]
    y=h-72*mm
    for label,value in rows:
        c.setFont("Helvetica-Bold",10); c.drawString(20*mm,y,label)
        c.setFont("Helvetica",10); c.drawString(65*mm,y,str(value)[:90]); y-=12*mm
    c.setStrokeColorRGB(.8,.84,.9); c.line(20*mm,y-4*mm,w-20*mm,y-4*mm)
    c.setFont("Helvetica",8); c.drawString(20*mm,20*mm,"Comprobante generado automáticamente por Control de Alquileres.")
    c.save(); return str(path)
