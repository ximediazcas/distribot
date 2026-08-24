"""Generador de reportes financieros (facturas + pagos + cuentas_cobrar)."""
import io
from datetime import date
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.database.models import Factura, Pago


def _query_facturas(db: Session, tenant_id: str, desde: date, hasta: date) -> list:
    return (
        db.query(Factura)
        .filter(
            Factura.tenant_id == tenant_id,
            Factura.created_at >= desde,
            Factura.created_at <= hasta,
        )
        .order_by(Factura.created_at.desc())
        .all()
    )


def _query_pagos(db: Session, tenant_id: str, desde: date, hasta: date) -> list:
    return (
        db.query(Pago)
        .filter(
            Pago.tenant_id == tenant_id,
            Pago.created_at >= desde,
            Pago.created_at <= hasta,
        )
        .order_by(Pago.created_at.desc())
        .all()
    )


def _query_cuentas_cobrar(db: Session, tenant_id: str) -> list:
    try:
        from backend.features.credito.models import CuentaCobrar
        return (
            db.query(CuentaCobrar)
            .filter(
                CuentaCobrar.tenant_id == tenant_id,
                CuentaCobrar.estado.in_(["pendiente", "vencido"]),
            )
            .order_by(CuentaCobrar.fecha_vencimiento)
            .all()
        )
    except Exception:
        return []


def generate_excel(
    db: Session,
    tenant_id: str,
    desde: date,
    hasta: date,
    filtros: Optional[dict[str, Any]] = None,
) -> bytes:
    from openpyxl import Workbook

    facturas = _query_facturas(db, tenant_id, desde, hasta)
    pagos    = _query_pagos(db, tenant_id, desde, hasta)
    cxc      = _query_cuentas_cobrar(db, tenant_id)

    wb = Workbook()

    ws1 = wb.active
    ws1.title = "Facturas"
    _fill_facturas_sheet(ws1, facturas, desde, hasta)

    ws2 = wb.create_sheet("Pagos")
    _fill_pagos_sheet(ws2, pagos)

    ws3 = wb.create_sheet("Cuentas por Cobrar")
    _fill_cxc_sheet(ws3, cxc)

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _fill_facturas_sheet(ws, facturas: list, desde: date, hasta: date) -> None:
    from openpyxl.styles import Font

    ws.append([f"Facturas: {desde} — {hasta}"])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])

    headers = ["ID", "Número", "Estado", "Subtotal (S/)", "IGV (S/)", "Total (S/)", "Crédito", "Fecha"]
    ws.append(headers)
    _apply_header_style(ws, ws.max_row, len(headers))

    total_acum = 0.0
    for f in facturas:
        total = float(f.total or 0)
        total_acum += total
        ws.append([
            f.id,
            getattr(f, "numero", "") or "",
            f.estado or "",
            float(f.subtotal or 0),
            float(f.igv or 0),
            total,
            "Sí" if getattr(f, "es_credito", False) else "No",
            f.created_at.strftime("%Y-%m-%d") if f.created_at else "",
        ])

    ws.append([])
    ws.append(["", "", "TOTAL", "", "", total_acum, "", ""])
    total_row = ws.max_row
    ws.cell(total_row, 3).font = Font(bold=True)
    ws.cell(total_row, 6).font = Font(bold=True)
    _autofit_columns(ws)


def _fill_pagos_sheet(ws, pagos: list) -> None:
    headers = ["ID", "Factura ID", "Monto (S/)", "Método", "Fecha"]
    ws.append(headers)
    _apply_header_style(ws, 1, len(headers))
    for p in pagos:
        ws.append([
            p.id,
            getattr(p, "factura_id", "") or "",
            float(p.monto or 0),
            getattr(p, "metodo", "") or "",
            p.created_at.strftime("%Y-%m-%d %H:%M") if p.created_at else "",
        ])
    _autofit_columns(ws)


def _fill_cxc_sheet(ws, cxc: list) -> None:
    headers = ["ID", "Cliente ID", "Monto Original (S/)", "Saldo Pendiente (S/)", "Estado", "Vencimiento"]
    ws.append(headers)
    _apply_header_style(ws, 1, len(headers))
    for c in cxc:
        ws.append([
            c.id,
            c.cliente_id,
            float(c.monto_original or 0),
            float(c.saldo_pendiente or 0),
            c.estado or "",
            c.fecha_vencimiento.strftime("%Y-%m-%d") if c.fecha_vencimiento else "",
        ])
    if not cxc:
        ws.append(["Sin cuentas pendientes", "", "", "", "", ""])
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

    facturas = _query_facturas(db, tenant_id, desde, hasta)
    pagos    = _query_pagos(db, tenant_id, desde, hasta)
    cxc      = _query_cuentas_cobrar(db, tenant_id)

    buf  = io.BytesIO()
    doc  = SimpleDocTemplate(buf, pagesize=landscape(A4), leftMargin=1.5*cm, rightMargin=1.5*cm,
                             topMargin=1.5*cm, bottomMargin=1.5*cm)
    styles   = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(f"Reporte Financiero: {desde} — {hasta}", styles["Title"]))
    elements.append(Spacer(1, 0.4*cm))

    # Facturas
    elements.append(Paragraph("Facturas", styles["Heading2"]))
    data = [["ID", "Número", "Estado", "Subtotal", "IGV", "Total (S/)", "Fecha"]]
    total_acum = 0.0
    for f in facturas:
        total_acum += float(f.total or 0)
        data.append([str(f.id), getattr(f, "numero", "") or "", f.estado or "",
                     f"{float(f.subtotal or 0):.2f}", f"{float(f.igv or 0):.2f}",
                     f"{float(f.total or 0):.2f}",
                     f.created_at.strftime("%Y-%m-%d") if f.created_at else ""])
    if len(data) == 1:
        data.append(["Sin datos", "", "", "", "", "", ""])
    else:
        data.append(["", "", "TOTAL", "", "", f"{total_acum:.2f}", ""])
    elements.append(_build_table(data))
    elements.append(Spacer(1, 0.6*cm))

    # Pagos
    elements.append(Paragraph("Pagos", styles["Heading2"]))
    data2 = [["ID", "Factura ID", "Monto (S/)", "Método", "Fecha"]]
    for p in pagos:
        data2.append([str(p.id), str(getattr(p, "factura_id", "") or ""),
                      f"{float(p.monto or 0):.2f}", getattr(p, "metodo", "") or "",
                      p.created_at.strftime("%Y-%m-%d") if p.created_at else ""])
    if len(data2) == 1:
        data2.append(["Sin datos", "", "", "", ""])
    elements.append(_build_table(data2))
    elements.append(Spacer(1, 0.6*cm))

    # Cuentas por cobrar
    elements.append(Paragraph("Cuentas por Cobrar Pendientes", styles["Heading2"]))
    data3 = [["ID", "Cliente ID", "Monto Original", "Saldo Pendiente", "Estado", "Vencimiento"]]
    for c in cxc:
        data3.append([str(c.id), str(c.cliente_id),
                      f"{float(c.monto_original or 0):.2f}", f"{float(c.saldo_pendiente or 0):.2f}",
                      c.estado or "",
                      c.fecha_vencimiento.strftime("%Y-%m-%d") if c.fecha_vencimiento else ""])
    if len(data3) == 1:
        data3.append(["Sin cuentas pendientes", "", "", "", "", ""])
    elements.append(_build_table(data3))

    doc.build(elements)
    return buf.getvalue()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _apply_header_style(ws, row: int, num_cols: int) -> None:
    from openpyxl.styles import Alignment, Font, PatternFill

    fill = PatternFill("solid", fgColor="375623")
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
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#375623")),
        ("TEXTCOLOR",  (0, 0), (-1, 0), colors.white),
        ("FONTNAME",   (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",   (0, 0), (-1, -1), 8),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#EAF4E8")]),
        ("GRID",       (0, 0), (-1, -1), 0.5, colors.HexColor("#AAAAAA")),
        ("ALIGN",      (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("PADDING",    (0, 0), (-1, -1), 4),
    ]))
    return t
