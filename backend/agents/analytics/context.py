"""
backend/agents/analytics/context.py
Construcción del resumen de contexto para el AgenteAnalítico.
"""

from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.agents.analytics.queries import get_kpis_mes, get_tendencia


def build_context_summary(context: AgentContext, db: Session) -> str:
    """Genera el bloque de KPIs y tendencia que se inyecta en el system prompt."""
    kpis      = get_kpis_mes(context.tenant_id, db)
    tendencia = get_tendencia(context.tenant_id, db, meses=3)

    lines = [f"KPIs DEL MES {kpis['periodo']}:"]
    lines.append(f"  Ventas totales:       S/ {kpis['ventas_total']:,.2f} ({kpis['n_pedidos']} pedidos)")
    lines.append(f"  Facturado:            S/ {kpis['facturado_total']:,.2f} ({kpis['n_facturas']} facturas)")
    lines.append(f"  Cobrado:              S/ {kpis['cobrado_mes']:,.2f}")
    lines.append(f"  Pendiente de cobro:   S/ {kpis['monto_pendiente']:,.2f} ({kpis['facturas_pendientes']} facturas)")
    lines.append(f"  Stock crítico:        {kpis['productos_stock_critico']} productos bajo mínimo")

    if kpis["top_5_productos"]:
        lines.append("\nTOP 5 PRODUCTOS MÁS VENDIDOS:")
        for i, p in enumerate(kpis["top_5_productos"], 1):
            lines.append(f"  {i}. {p['nombre']}: S/ {p['ventas']:,.2f}")

    if kpis.get("bottom_5_productos"):
        lines.append("\n5 PRODUCTOS MENOS VENDIDOS (de los que sí tuvieron ventas):")
        for i, p in enumerate(kpis["bottom_5_productos"], 1):
            lines.append(f"  {i}. {p['nombre']}: S/ {p['ventas']:,.2f}")

    sin_ventas = kpis.get("productos_sin_ventas") or []
    if sin_ventas:
        muestra = ", ".join(sin_ventas[:15])
        resto   = f" (y {len(sin_ventas) - 15} más)" if len(sin_ventas) > 15 else ""
        lines.append(f"\nPRODUCTOS ACTIVOS SIN NINGUNA VENTA EN EL PERÍODO ({len(sin_ventas)}):")
        lines.append(f"  {muestra}{resto}")

    if tendencia:
        lines.append("\nTENDENCIA DE VENTAS (últimos 3 meses):")
        for t in tendencia:
            lines.append(f"  {t['periodo']}: S/ {t['ventas']:,.2f}")

    return "\n".join(lines)
