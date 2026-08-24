"""Generador de reportes de ventas (pedidos_venta + facturas)."""
import io
from datetime import date
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.database.models import Factura, PedidoVenta


def _cliente_nombre(p) -> str:
    """Extrae el nombre de cliente desde un campo que puede ser str u ORM Cliente."""
    cli = getattr(p, "cliente", None)
    if cli is None:
        return ""
    if isinstance(cli, str):
        return cli
    return getattr(cli, "nombre", None) or ""


def _query_pedidos(db: Session, tenant_id: str, desde: date, hasta: date, filtros: Optional[dict]) -> list:
    q = (
        db.query(PedidoVenta)
        .filter(
            PedidoVenta.tenant_id == tenant_id,
            PedidoVenta.created_at >= desde,
            PedidoVenta.created_at <= hasta,
        )
    )
    if filtros and filtros.get("estado"):
        q = q.filter(PedidoVenta.estado == filtros["estado"])
    return q.order_by(PedidoVenta.created_at.desc()).all()


def _query_facturas(db: Session, tenant_id: str, desde: date, hasta: date, filtros: Optional[dict]) -> list:
    q = (
        db.query(Factura)
        .filter(
            Factura.tenant_id == tenant_id,
            Factura.created_at >= desde,
            Factura.created_at <= hasta,
        )
    )
    if filtros and filtros.get("estado"):
        q = q.filter(Factura.estado == filtros["estado"])
    return q.order_by(Factura.created_at.desc()).all()


def generate_excel(
    db: Session,
    tenant_id: str,
    desde: date,
    hasta: date,
    filtros: Optional[dict[str, Any]] = None,
) -> bytes:
    from openpyxl import Workbook

    pedidos  = _query_pedidos(db, tenant_id, desde, hasta, filtros)
    facturas = _query_facturas(db, tenant_id, desde, hasta, filtros)

    wb = Workbook()
    _fill_pedidos_sheet(wb.active, pedidos, desde, hasta)
    wb.active.title = "Ventas"
    ws2 = wb.create_sheet("Facturas")
    _fill_facturas_sheet(ws2, facturas)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _fill_pedidos_sheet(ws, pedidos: list, desde: date, hasta: date) -> None:
    from openpyxl.styles import Font

    ws.append([f"Reporte de Ventas: {desde} — {hasta}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])

    headers = ["ID", "Cliente", "Estado", "Total (S/)", "Fecha"]
    ws.append(headers)
    header_row = ws.max_row
    _apply_header_style(ws, header_row, len(headers))

    for p in pedidos:
        ws.append([
            p.id,
            _cliente_nombre(p),
            p.estado or "",
            float(p.total or 0),
            p.created_at.strftime("%Y-%m-%d %H:%M") if p.created_at else "",
        ])

    _autofit_columns(ws)


def _fill_facturas_sheet(ws, facturas: list) -> None:
    ws.title = "Facturas"
    headers = ["ID", "Número", "Estado", "Subtotal (S/)", "IGV (S/)", "Total (S/)", "Fecha"]
    ws.append(headers)
    _apply_header_style(ws, 1, len(headers))

    for f in facturas:
        ws.append([
            f.id,
            getattr(f, "numero", "") or "",
            f.estado or "",
            float(f.subtotal or 0),
            float(f.igv or 0),
            float(f.total or 0),
            f.created_at.strftime("%Y-%m-%d %H:%M") if f.created_at else "",
        ])

    _autofit_columns(ws)


def generate_pdf(
    db: Session,
    tenant_id: str,
    desde: date,
    hasta: date,
    filtros: Optional[dict[str, Any]] = None,
) -> bytes:
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    pedidos  = _query_pedidos(db, tenant_id, desde, hasta, filtros)
    facturas = _query_facturas(db, tenant_id, desde, hasta, filtros)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.5*cm, rightMargin=1.5*cm,
                            topMargin=1.5*cm, bottomMargin=1.5*cm)
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"Reporte de Ventas: {desde} — {hasta}", styles["Title"]))
    elements.append(Spacer(1, 0.4*cm))

    # Tabla pedidos
    elements.append(Paragraph("Pedidos de Venta", styles["Heading2"]))
    data = [["ID", "Cliente", "Estado", "Total (S/)", "Fecha"]]
    for p in pedidos:
        data.append([
            str(p.id),
            _cliente_nombre(p)[:40],
            p.estado or "",
            f"{float(p.total or 0):.2f}",
            p.created_at.strftime("%Y-%m-%d") if p.created_at else "",
        ])
    if len(data) == 1:
        data.append(["Sin datos en el período", "", "", "", ""])
    elements.append(_build_table(data))
    elements.append(Spacer(1, 0.6*cm))

    # Tabla facturas
    elements.append(Paragraph("Facturas", styles["Heading2"]))
    data2 = [["ID", "Número", "Estado", "Subtotal", "IGV", "Total (S/)", "Fecha"]]
    for f in facturas:
        data2.append([
            str(f.id),
            getattr(f, "numero", "") or "",
            f.estado or "",
            f"{float(f.subtotal or 0):.2f}",
            f"{float(f.igv or 0):.2f}",
            f"{float(f.total or 0):.2f}",
            f.created_at.strftime("%Y-%m-%d") if f.created_at else "",
        ])
    if len(data2) == 1:
        data2.append(["Sin datos en el período", "", "", "", "", "", ""])
    elements.append(_build_table(data2))

    doc.build(elements)
    return buf.getvalue()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _apply_header_style(ws, row: int, num_cols: int) -> None:
    from openpyxl.styles import Font, PatternFill, Alignment

    header_fill = PatternFill("solid", fgColor="1F4E79")
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row, column=col)
        cell.font      = Font(bold=True, color="FFFFFF")
        cell.fill      = header_fill
        cell.alignment = Alignment(horizontal="center")


def _autofit_columns(ws) -> None:
    for col in ws.columns:
        max_len = max((len(str(c.value or "")) for c in col), default=0)
        ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 50)


def _build_table(data: list):
    from reportlab.lib import colors
    from reportlab.platypus import Table, TableStyle

    t = Table(data, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F4E79")),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EBF3FB")]),
        ("GRID",       (0, 0), (-1, -1), 0.5, colors.HexColor("#AAAAAA")),
        ("ALIGN",      (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING",    (0, 0), (-1, -1), 4),
    ]))
    return t
