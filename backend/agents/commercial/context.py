"""
backend/agents/commercial/context.py
Construcción del resumen de contexto para el AgenteComercial.
"""

from datetime import datetime, UTC

from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.agents.commercial.queries import get_productos_info, get_cross_selling
from backend.database.models import PedidoVenta


def build_context_summary(context: AgentContext, db: Session) -> str:
    """Genera el bloque de contexto que se inyecta en el system prompt del LLM."""
    productos = get_productos_info(context.tenant_id, db)
    top_cross = get_cross_selling(context.tenant_id, db)

    lines = []
    if productos:
        lines.append(f"CATÁLOGO DISPONIBLE ({len(productos)} productos):")
        for p in productos[:15]:
            disponible = "✅" if p["stock_actual"] > 0 else "❌ SIN STOCK"
            lines.append(
                f"  ID:{p['id']} {p['nombre']} | S/{p['precio_venta']:.2f}/{p['unidad']} "
                f"| stock:{p['stock_actual']} {disponible}"
            )
    else:
        lines.append("No hay productos en catálogo.")

    if top_cross:
        lines.append(f"\nPRODUCTOS MÁS VENDIDOS (cross-selling): {', '.join(top_cross)}")

    # Pedidos pendientes de hoy
    hoy_inicio = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    pendientes_hoy = (
        db.query(PedidoVenta)
        .filter(
            PedidoVenta.tenant_id == context.tenant_id,
            PedidoVenta.estado == "pendiente",
            PedidoVenta.fecha >= hoy_inicio,
        )
        .order_by(PedidoVenta.fecha.desc())
        .all()
    )
    if pendientes_hoy:
        lines.append(f"\nPEDIDOS PENDIENTES HOY ({len(pendientes_hoy)}):")
        for p in pendientes_hoy:
            nombre_cli = p.cliente.nombre if p.cliente else "—"
            lines.append(f"  - PV#{p.id} | {nombre_cli} | S/{float(p.total):.2f} | pendiente")
    else:
        lines.append("\nPEDIDOS PENDIENTES HOY: ninguno")

    # Últimos pedidos recientes (todos los estados)
    ultimos = (
        db.query(PedidoVenta)
        .filter(PedidoVenta.tenant_id == context.tenant_id)
        .order_by(PedidoVenta.fecha.desc())
        .limit(5)
        .all()
    )
    if ultimos:
        lines.append("\nÚLTIMOS PEDIDOS (recientes):")
        for p in ultimos:
            nombre_cli = p.cliente.nombre if p.cliente else "—"
            lines.append(f"  - PV#{p.id} | {nombre_cli} | S/{float(p.total):.2f} | {p.estado}")

    return "\n".join(lines)
