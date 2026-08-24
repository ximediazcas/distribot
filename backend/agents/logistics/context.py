"""
backend/agents/logistics/context.py
Construir contexto de inventario para el AgenteLogístico (sin cache).
Separado para permitir caching en logistics_agent.py.
"""

from sqlalchemy import func
from sqlalchemy.orm import Session
from backend.agents.agent_context import AgentContext
from backend.database.models import (
    Producto, Stock, Proveedor, OrdenCompra, Sede
)
from backend.agents.logistics.transfers import get_transferencias


def _get_stock_bajo(tenant_id: str, db: Session) -> list[dict]:
    """Productos con stock actual < stock mínimo."""
    rows = (
        db.query(
            Producto.id,
            Producto.nombre,
            func.coalesce(Stock.cantidad, 0).label("stock_actual"),
            Producto.stock_min,
            Producto.precio_compra,
        )
        .outerjoin(Stock, (Stock.producto_id == Producto.id) & (Stock.tenant_id == tenant_id))
        .filter(
            Producto.tenant_id == tenant_id,
            Producto.activo,
            Producto.stock_min > 0,
            func.coalesce(Stock.cantidad, 0) < Producto.stock_min,
        )
        .all()
    )
    return [
        {
            "id": r.id,
            "nombre": r.nombre,
            "stock_actual": int(r.stock_actual),
            "stock_min": r.stock_min,
            "diferencia": r.stock_min - int(r.stock_actual),
            "precio_compra": float(r.precio_compra),
        }
        for r in rows
    ]


def _get_proveedores(tenant_id: str, db: Session) -> list[dict]:
    """Proveedores activos con scoring info."""
    proveedores = (
        db.query(Proveedor)
        .filter(Proveedor.tenant_id == tenant_id, Proveedor.activo)
        .all()
    )
    return [
        {
            "id": p.id,
            "nombre": p.nombre,
            "numero_documento": p.numero_documento,
            "tiempo_entrega_dias": p.tiempo_entrega_dias,
            "rating": float(p.rating or 0),
        }
        for p in proveedores
    ]


def _get_sedes(tenant_id: str, db: Session) -> list[dict]:
    """Sedes activas."""
    sedes = (
        db.query(Sede)
        .filter(Sede.tenant_id == tenant_id, Sede.activo)
        .order_by(Sede.id)
        .all()
    )
    return [{"id": s.id, "nombre": s.nombre} for s in sedes]


async def build_ai_context(context: AgentContext, db: Session) -> str:
    """
    Construye contexto de inventario para el LLM.
    NO cachea — el caller (logistics_agent) maneja caching.
    Ventana reducida: stock bajo + 5 últimas OCs + proveedores + sedes + 5 transferencias pendientes.
    """
    lines = []

    # Stock bajo
    stock_bajo = _get_stock_bajo(context.tenant_id, db)
    if stock_bajo:
        lines.append("ALERTAS DE STOCK BAJO:")
        for p in stock_bajo[:10]:
            lines.append(
                f"  - {p['nombre']}: stock={p['stock_actual']}, mínimo={p['stock_min']}, "
                f"reponer={p['diferencia']} unidades"
            )
    else:
        lines.append("No hay productos con stock bajo actualmente.")

    # Proveedores
    proveedores = _get_proveedores(context.tenant_id, db)
    if proveedores:
        lines.append(f"\nPROVEEDORES ACTIVOS ({len(proveedores)}):")
        for p in proveedores[:8]:
            lines.append(
                f"  - ID:{p['id']} {p['nombre']} | entrega:{p['tiempo_entrega_dias']}d | rating:{p['rating']:.1f}/5"
            )

    # Últimas 5 órdenes de compra (reducido de 5, era 5 ya)
    ultimas_ordenes = (
        db.query(OrdenCompra)
        .filter(OrdenCompra.tenant_id == context.tenant_id)
        .order_by(OrdenCompra.fecha_creacion.desc())
        .limit(5)
        .all()
    )
    if ultimas_ordenes:
        lines.append("\nÚLTIMAS ÓRDENES DE COMPRA:")
        for o in ultimas_ordenes:
            lines.append(
                f"  - OC#{o.id} | proveedor_id:{o.proveedor_id} | S/{float(o.total):.2f} | {o.estado}"
            )

    # Sedes disponibles
    sedes = _get_sedes(context.tenant_id, db)
    if sedes:
        lines.append(f"\nSEDES DISPONIBLES ({len(sedes)}):")
        for s in sedes:
            lines.append(f"  - ID:{s['id']} {s['nombre']}")

    # 5 transferencias pendientes (reducido de 5, era 5 ya)
    pendientes = get_transferencias(context.tenant_id, db, limite=5, estado="pendiente")
    if pendientes:
        lines.append(f"\nTRANSFERENCIAS PENDIENTES ({len(pendientes)}):")
        for t in pendientes:
            lines.append(
                f"  - TRF#{t['id']} | {t['producto']} x{t['cantidad']} | "
                f"{t['sede_origen']} → {t['sede_destino']} | {t['fecha']}"
            )

    return "\n".join(lines)
