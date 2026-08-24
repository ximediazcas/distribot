"""
backend/agents/commercial/queries.py
Consultas de catálogo, stock y cross-selling para el AgenteComercial.
"""

from collections import Counter

from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.database.models import Producto, Stock, PedidoVenta


def get_stock_producto(producto_id: int, tenant_id: str, db: Session) -> int:
    """Retorna el stock total consolidado de un producto para el tenant."""
    result = (
        db.query(func.coalesce(func.sum(Stock.cantidad), 0))
        .filter(Stock.producto_id == producto_id, Stock.tenant_id == tenant_id)
        .scalar()
    )
    return int(result)


def get_productos_info(tenant_id: str, db: Session) -> list[dict]:
    """Retorna catálogo activo con stock actual por producto."""
    rows = (
        db.query(
            Producto.id,
            Producto.nombre,
            Producto.codigo,
            Producto.precio_venta,
            Producto.unidad,
            func.coalesce(func.sum(Stock.cantidad), 0).label("stock_actual"),
        )
        .outerjoin(Stock, (Stock.producto_id == Producto.id) & (Stock.tenant_id == tenant_id))
        .filter(Producto.tenant_id == tenant_id, Producto.activo)
        .group_by(Producto.id, Producto.nombre, Producto.codigo, Producto.precio_venta, Producto.unidad)
        .all()
    )
    return [
        {
            "id":           r.id,
            "nombre":       r.nombre,
            "codigo":       r.codigo,
            "precio_venta": float(r.precio_venta),
            "unidad":       r.unidad,
            "stock_actual": int(r.stock_actual),
        }
        for r in rows
    ]


def get_cross_selling(tenant_id: str, db: Session, limit: int = 3) -> list[str]:
    """Retorna los nombres de productos más frecuentes en pedidos recientes."""
    pedidos = (
        db.query(PedidoVenta.items)
        .filter(PedidoVenta.tenant_id == tenant_id)
        .order_by(PedidoVenta.fecha.desc())
        .limit(50)
        .all()
    )
    counter: Counter = Counter()
    for (items,) in pedidos:
        if isinstance(items, list):
            for item in items:
                nombre = item.get("nombre", "")
                if nombre:
                    counter[nombre] += 1
    return [nombre for nombre, _ in counter.most_common(limit)]
