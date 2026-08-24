"""
backend/agents/analytics/queries.py
Queries de KPIs y tendencias para el AgenteAnalítico. SOLO LECTURA.
"""

from datetime import datetime, timedelta, UTC
from calendar import monthrange

from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.database.models import Factura, Pago, PedidoVenta, Producto, Stock, Sede


def get_kpis_mes(tenant_id: str, db: Session, año: int | None = None, mes: int | None = None) -> dict:
    """Calcula KPIs del mes indicado (por defecto el mes actual)."""
    now = datetime.now(UTC)
    año = año or now.year
    mes = mes or now.month

    _, dias_mes = monthrange(año, mes)
    inicio = datetime(año, mes, 1)
    fin    = datetime(año, mes, dias_mes, 23, 59, 59)

    # Ventas del mes
    vr = (
        db.query(func.count(PedidoVenta.id), func.coalesce(func.sum(PedidoVenta.total), 0))
        .filter(PedidoVenta.tenant_id == tenant_id, PedidoVenta.fecha.between(inicio, fin))
        .first()
    )
    n_pedidos    = int(vr[0] or 0) if vr else 0
    ventas_total = float(vr[1] or 0) if vr else 0.0

    # Facturas del mes
    fr = (
        db.query(func.count(Factura.id), func.coalesce(func.sum(Factura.total), 0))
        .filter(Factura.tenant_id == tenant_id, Factura.fecha.between(inicio, fin))
        .first()
    )
    n_facturas      = int(fr[0] or 0) if fr else 0
    facturado_total = float(fr[1] or 0) if fr else 0.0

    # Facturas pendientes (acumuladas, no solo del mes)
    pr = (
        db.query(func.count(Factura.id), func.coalesce(func.sum(Factura.total), 0))
        .filter(Factura.tenant_id == tenant_id, Factura.estado == "pendiente")
        .first()
    )
    facturas_pendientes = int(pr[0] or 0) if pr else 0
    monto_pendiente     = float(pr[1] or 0) if pr else 0.0

    # Cobros del mes
    cobrado_mes = float(
        db.query(func.coalesce(func.sum(Pago.monto), 0))
        .filter(Pago.tenant_id == tenant_id, Pago.fecha.between(inicio, fin))
        .scalar() or 0
    )

    # Top 5 productos por ventas del mes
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
    ranking = sorted(prod_ventas.items(), key=lambda x: x[1], reverse=True)
    top_5_productos = [{"nombre": k, "ventas": round(v, 2)} for k, v in ranking[:5]]
    # Ranking inverso: sin esto el agente no podía responder "productos con
    # menos ventas" — solo recibía los cinco mayores.
    bottom_5_productos = [{"nombre": k, "ventas": round(v, 2)} for k, v in ranking[-5:][::-1]]

    # Productos activos que no vendieron nada en el período
    nombres_activos = {
        n for (n,) in db.query(Producto.nombre)
        .filter(Producto.tenant_id == tenant_id, Producto.activo)
        .all()
    }
    sin_ventas = sorted(nombres_activos - set(prod_ventas))

    # Stock crítico: filas producto+sede bajo mínimo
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

    return {
        "periodo":               f"{mes:02d}/{año}",
        "ventas_total":          ventas_total,
        "n_pedidos":             n_pedidos,
        "facturado_total":       facturado_total,
        "n_facturas":            n_facturas,
        "cobrado_mes":           cobrado_mes,
        "facturas_pendientes":   facturas_pendientes,
        "monto_pendiente":       monto_pendiente,
        "top_5_productos":       top_5_productos,
        "bottom_5_productos":    bottom_5_productos,
        "productos_sin_ventas":  sin_ventas,
        "productos_stock_critico": stock_critico,
        "margen_bruto":          "N/D (requiere datos de costo por pedido)",
    }


def get_tendencia(tenant_id: str, db: Session, meses: int = 3) -> list[dict]:
    """Retorna ventas totales de los últimos N meses."""
    tendencia = []
    now = datetime.now(UTC)
    for i in range(meses - 1, -1, -1):
        target = now - timedelta(days=30 * i)
        año, mes = target.year, target.month
        _, dias_mes = monthrange(año, mes)
        inicio = datetime(año, mes, 1)
        fin    = datetime(año, mes, dias_mes, 23, 59, 59)
        total = (
            db.query(func.coalesce(func.sum(PedidoVenta.total), 0))
            .filter(PedidoVenta.tenant_id == tenant_id, PedidoVenta.fecha.between(inicio, fin))
            .scalar()
        )
        tendencia.append({"periodo": f"{mes:02d}/{año}", "ventas": float(total or 0)})
    return tendencia
