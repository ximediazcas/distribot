"""
backend/agents/financial/context.py
Construcción del resumen de contexto para el AgenteFinanciero.
"""

from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.database.models import Factura, Proveedor


def build_context_summary(context: AgentContext, db: Session) -> str:
    """Genera el bloque de contexto con facturas y proveedores para el LLM."""
    parts = []

    try:
        facturas = (
            db.query(Factura)
            .filter(Factura.tenant_id == context.tenant_id)
            .order_by(Factura.fecha.desc())
            .limit(10)
            .all()
        )
        if facturas:
            lines = ["Últimas facturas:"]
            for f in facturas:
                nombre_cli = f.cliente.nombre if f.cliente else "—"
                lines.append(
                    f"  #{f.id} {f.numero} | {nombre_cli} | S/ {float(f.total):.2f} | {f.estado} | {f.fecha.strftime('%d/%m/%Y')}"
                )
            parts.append("\n".join(lines))
    except Exception:
        pass

    try:
        proveedores = (
            db.query(Proveedor)
            .filter(Proveedor.tenant_id == context.tenant_id, Proveedor.activo)
            .order_by(Proveedor.nombre)
            .all()
        )
        if proveedores:
            lines = ["Proveedores registrados:"]
            for p in proveedores:
                td = p.tipo_documento
                tipo = td.nombre if td else "Doc"
                num = p.numero_documento or "—"
                lines.append(f"  {p.nombre} | {tipo}: {num}")
            parts.append("\n".join(lines))
    except Exception:
        pass

    return "\n\n".join(parts) if parts else "Sin datos disponibles."
