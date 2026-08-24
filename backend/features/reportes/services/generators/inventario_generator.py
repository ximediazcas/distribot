"""Generador de reportes de inventario (stock actual + entradas + salidas)."""
import io
from datetime import date
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.database.models import Entrada, Producto, Salida, Stock


def _query_stock(db: Session, tenant_id: str, filtros: Optional[dict]) -> list:
    q = (
        db.query(Stock, Producto)
        .join(Producto, Stock.producto_id == Producto.id)
        .filter(Stock.tenant_id == tenant_id)
    )
    if filtros and filtros.get("sede_id"):
        q = q.filter(Stock.sede_id == filtros["sede_id"])
    return q.all()


def _query_entradas(db: Session, tenant_id: str, desde: date, hasta: date) -> list:
    return (
        db.query(Entrada)
        .filter(
            Entrada.tenant_id == tenant_id,
            Entrada.created_at >= desde,
            Entrada.created_at <= hasta,
        )
        .order_by(Entrada.created_at.desc())
        .all()
    )


def _query_salidas(db: Session, tenant_id: str, desde: date, hasta: date) -> list:
    return (
        db.query(Salida)
        .filter(
            Salida.tenant_id == tenant_id,
            Salida.created_at >= desde,
            Salida.created_at <= hasta,
        )
        .order_by(Salida.created_at.desc())
        .all()
    )


def generate_excel(
    db: Session,
    tenant_id: str,
    desde: date,
    hasta: date,
    filtros: Optional[dict[str, Any]] = None,
) -> bytes:
    from openpyxl import Workbook

    stock    = _query_stock(db, tenant_id, filtros)
    entradas = _query_entradas(db, tenant_id, desde, hasta)
    salidas  = _query_salidas(db, tenant_id, desde, hasta)

    wb = Workbook()

    ws1 = wb.active
    ws1.title = "Stock Actual"
    _fill_stock_sheet(ws1, stock)

    ws2 = wb.create_sheet("Entradas")
    _fill_entradas_sheet(ws2, entradas)

    ws3 = wb.create_sheet("Salidas")
    _fill_salidas_sheet(ws3, salidas)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _fill_stock_sheet(ws, rows: list) -> None:
    from openpyxl.styles import Font

    ws.append(["Stock Actual por Producto"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])

    headers = ["Producto ID", "Código", "Nombre", "Cantidad", "Stock Mínimo", "Alerta"]
    ws.append(headers)
    _apply_header_style(ws, ws.max_row, len(headers))

    for stock, prod in rows:
        alerta = "⚠ BAJO" if prod.stock_min and stock.cantidad <= prod.stock_min else ""
        ws.append([
            prod.id,
            prod.codigo or "",
            prod.nombre or "",
            float(stock.cantidad or 0),
            float(prod.stock_min or 0),
            alerta,
        ])
    _autofit_columns(ws)


def _fill_entradas_sheet(ws, entradas: list) -> None:
    headers = ["ID", "Producto ID", "Cantidad", "Precio Unit (S/)", "Total (S/)", "Proveedor", "Fecha"]
    ws.append(headers)
    _apply_header_style(ws, 1, len(headers))
    for e in entradas:
        ws.append([
            e.id,
            e.producto_id,
            float(e.cantidad or 0),
            float(getattr(e, "precio_unitario", 0) or 0),
            float(getattr(e, "total", 0) or 0),
            getattr(e, "proveedor", "") or "",
            e.created_at.strftime("%Y-%m-%d %H:%M") if e.created_at else "",
        ])
    _autofit_columns(ws)


def _fill_salidas_sheet(ws, salidas: list) -> None:
    headers = ["ID", "Producto ID", "Cantidad", "Precio Unit (S/)", "Total (S/)", "Cliente", "Fecha"]
    ws.append(headers)
    _apply_header_style(ws, 1, len(headers))
    for s in salidas:
        ws.append([
            s.id,
            s.producto_id,
            float(s.cantidad or 0),
            float(getattr(s, "precio_unitario", 0) or 0),
            float(getattr(s, "total", 0) or 0),
            getattr(s, "cliente", "") or "",
            s.created_at.strftime("%Y-%m-%d %H:%M") if s.created_at else "",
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

    stock    = _query_stock(db, tenant_id, filtros)
    entradas = _query_entradas(db, tenant_id, desde, hasta)
    salidas  = _query_salidas(db, tenant_id, desde, hasta)

    buf  = io.BytesIO()
    doc  = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.5*cm, rightMargin=1.5*cm,
                             topMargin=1.5*cm, bottomMargin=1.5*cm)
    styles   = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"Reporte de Inventario: {desde} — {hasta}", styles["Title"]))
    elements.append(Spacer(1, 0.4*cm))

    elements.append(Paragraph("Stock Actual", styles["Heading2"]))
    data = [["Producto ID", "Código", "Nombre", "Cantidad", "Stock Mín", "Alerta"]]
    for s, p in stock:
        alerta = "BAJO" if p.stock_min and s.cantidad <= p.stock_min else ""
        data.append([str(p.id), p.codigo or "", (p.nombre or "")[:35],
                     f"{float(s.cantidad or 0):.0f}", f"{float(p.stock_min or 0):.0f}", alerta])
    if len(data) == 1:
        data.append(["Sin datos", "", "", "", "", ""])
    elements.append(_build_table(data))
    elements.append(Spacer(1, 0.6*cm))

    elements.append(Paragraph(f"Entradas ({desde} — {hasta})", styles["Heading2"]))
    data2 = [["ID", "Producto ID", "Cantidad", "Total (S/)", "Proveedor", "Fecha"]]
    for e in entradas:
        data2.append([str(e.id), str(e.producto_id), f"{float(e.cantidad or 0):.0f}",
                      f"{float(getattr(e, 'total', 0) or 0):.2f}",
                      (getattr(e, "proveedor", "") or "")[:25],
                      e.created_at.strftime("%Y-%m-%d") if e.created_at else ""])
    if len(data2) == 1:
        data2.append(["Sin datos", "", "", "", "", ""])
    elements.append(_build_table(data2))
    elements.append(Spacer(1, 0.6*cm))

    elements.append(Paragraph(f"Salidas ({desde} — {hasta})", styles["Heading2"]))
    data3 = [["ID", "Producto ID", "Cantidad", "Total (S/)", "Cliente", "Fecha"]]
    for s in salidas:
        data3.append([str(s.id), str(s.producto_id), f"{float(s.cantidad or 0):.0f}",
                      f"{float(getattr(s, 'total', 0) or 0):.2f}",
                      (getattr(s, "cliente", "") or "")[:25],
                      s.created_at.strftime("%Y-%m-%d") if s.created_at else ""])
    if len(data3) == 1:
        data3.append(["Sin datos", "", "", "", "", ""])
    elements.append(_build_table(data3))

    doc.build(elements)
    return buf.getvalue()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _apply_header_style(ws, row: int, num_cols: int) -> None:
    from openpyxl.styles import Alignment, Font, PatternFill

    fill = PatternFill("solid", fgColor="17375E")
    for col in range(1, num_cols + 1):
        cell = ws.cell(row=row, column=col)
        cell.font      = Font(bold=True, color="FFFFFF")
        cell.fill      = fill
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
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#17375E")),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#E8F4FD")]),
        ("GRID",       (0, 0), (-1, -1), 0.5, colors.HexColor("#AAAAAA")),
        ("ALIGN",      (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING",    (0, 0), (-1, -1), 4),
    ]))
    return t
