"""
backend/services/kpi_service.py
Lógica de cálculo de KPIs del mes para el dashboard por rol.
Extraído de panels.py para separar la lógica de negocio de la capa HTTP.
"""

from datetime import datetime, timedelta
from calendar import monthrange

from sqlalchemy.orm import Session
from sqlalchemy import func, distinct

from backend.database.models import (
    Factura, Pago, OrdenCompra, PedidoVenta, Proveedor, Producto, Stock, Sede,
)


def get_kpis_data(tenant_id: str, db: Session) -> dict:
    """
    Calcula KPIs del mes actual para el tenant.
    Retorna dict con todos los KPIs usados por los distintos roles del dashboard.
    """
    now = datetime.utcnow()
    año, mes = now.year, now.month
    _, dias_mes = monthrange(año, mes)
    inicio = datetime(año, mes, 1)
    fin    = datetime(año, mes, dias_mes, 23, 59, 59)
    hoy_i  = datetime(now.year, now.month, now.day)
    hoy_f  = datetime(now.year, now.month, now.day, 23, 59, 59)

    # ── Ventas / Pedidos ──────────────────────────────────────────────────────
    v = (
        db.query(func.count(PedidoVenta.id), func.coalesce(func.sum(PedidoVenta.total), 0))
        .filter(PedidoVenta.tenant_id == tenant_id, PedidoVenta.fecha.between(inicio, fin))
        .first()
    )
    n_pedidos, ventas_total = int(v[0] or 0), float(v[1] or 0)

    pedidos_hoy = int(
        db.query(func.count(PedidoVenta.id))
        .filter(PedidoVenta.tenant_id == tenant_id, PedidoVenta.fecha.between(hoy_i, hoy_f))
        .scalar() or 0
    )

    # ── Facturas / Pagos ──────────────────────────────────────────────────────
    fp = (
        db.query(func.count(Factura.id), func.coalesce(func.sum(Factura.total), 0))
        .filter(Factura.tenant_id == tenant_id, Factura.estado == "pendiente")
        .first()
    )
    n_fact_pend, monto_pend = int(fp[0] or 0), float(fp[1] or 0)

    pagos_hoy = float(
        db.query(func.coalesce(func.sum(Pago.monto), 0))
        .filter(Pago.tenant_id == tenant_id, Pago.fecha.between(hoy_i, hoy_f))
        .scalar() or 0
    )

    # ── Órdenes / Proveedores ─────────────────────────────────────────────────
    ordenes_pend = int(
        db.query(func.count(OrdenCompra.id))
        .filter(OrdenCompra.tenant_id == tenant_id, OrdenCompra.estado.in_(["pendiente", "aprobada"]))
        .scalar() or 0
    )

    prov_activos = int(
        db.query(func.count(Proveedor.id))
        .filter(Proveedor.tenant_id == tenant_id, Proveedor.activo)
        .scalar() or 0
    )

    # ── Stock crítico ─────────────────────────────────────────────────────────
    stock_critico = int(
        db.query(func.count(Stock.id))
        .join(Producto, (Producto.id == Stock.producto_id) & (Producto.tenant_id == tenant_id))
        .join(Sede,     (Sede.id == Stock.sede_id)         & (Sede.tenant_id == tenant_id))
        .filter(
            Stock.tenant_id == tenant_id,
            Producto.activo,
            Producto.stock_min > 0,
            Sede.activo,
            Stock.cantidad <= Producto.stock_min,
        )
        .scalar() or 0
    )

    # ── Top 5 productos ───────────────────────────────────────────────────────
    pedidos_mes = (
        db.query(PedidoVenta.items)
        .filter(PedidoVenta.tenant_id == tenant_id, PedidoVenta.fecha.between(inicio, fin))
        .all()
    )
    prod_ventas: dict[str, float] = {}
    for (items,) in pedidos_mes:
        if isinstance(items, list):
            for item in items:
                nombre = item.get("nombre", "?")
                prod_ventas[nombre] = prod_ventas.get(nombre, 0) + float(item.get("subtotal", 0))
    top_5 = [
        {"nombre": k, "ventas": round(vv, 2)}
        for k, vv in sorted(prod_ventas.items(), key=lambda x: x[1], reverse=True)[:10]
    ]

    # ── Tendencia 3 meses ─────────────────────────────────────────────────────
    tendencia = []
    for i in range(2, -1, -1):
        target = now - timedelta(days=30 * i)
        a, m = target.year, target.month
        _, dm = monthrange(a, m)
        total = (
            db.query(func.coalesce(func.sum(PedidoVenta.total), 0))
            .filter(
                PedidoVenta.tenant_id == tenant_id,
                PedidoVenta.fecha.between(datetime(a, m, 1), datetime(a, m, dm, 23, 59, 59)),
            )
            .scalar()
        )
        tendencia.append({"periodo": f"{m:02d}/{a}", "ventas": float(total or 0)})

    # ── KPIs específicos de finanzas ──────────────────────────────────────────
    total_facturado_mes = float(
        db.query(func.coalesce(func.sum(Factura.total), 0))
        .filter(Factura.tenant_id == tenant_id, Factura.fecha.between(inicio, fin))
        .scalar() or 0
    )

    facturas_vencidas = int(
        db.query(func.count(Factura.id))
        .filter(Factura.tenant_id == tenant_id, Factura.estado == "vencida")
        .scalar() or 0
    )

    cobros_mes = float(
        db.query(func.coalesce(func.sum(Pago.monto), 0))
        .filter(Pago.tenant_id == tenant_id, Pago.fecha.between(inicio, fin))
        .scalar() or 0
    )

    # ── KPIs específicos de ventas ────────────────────────────────────────────
    clientes_unicos_mes = int(
        db.query(func.count(distinct(PedidoVenta.cliente_id)))
        .filter(
            PedidoVenta.tenant_id == tenant_id,
            PedidoVenta.cliente_id.isnot(None),
            PedidoVenta.fecha.between(inicio, fin),
        )
        .scalar() or 0
    )

    return {
        "periodo": f"{mes:02d}/{año}",
        "ventas_total": ventas_total,
        "n_pedidos": n_pedidos,
        "pedidos_hoy": pedidos_hoy,
        "facturas_pendientes": n_fact_pend,
        "monto_pendiente": monto_pend,
        "pagos_hoy": pagos_hoy,
        "ordenes_pendientes": ordenes_pend,
        "proveedores_activos": prov_activos,
        "stock_critico": stock_critico,
        "top_5_productos": top_5,
        "tendencia": tendencia,
        "ticket_promedio": round(ventas_total / n_pedidos, 2) if n_pedidos else 0,
        "clientes_unicos_mes": clientes_unicos_mes,
        "total_facturado_mes": total_facturado_mes,
        "facturas_vencidas": facturas_vencidas,
        "cobros_mes": cobros_mes,
    }
