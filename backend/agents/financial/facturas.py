"""
backend/agents/financial/facturas.py
Creación de facturas con IGV para el AgenteFinanciero.
"""

from datetime import datetime, UTC

from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.agents.agent_utils import get_or_create_cliente
from backend.database.models import Factura, FacturaItem

IGV_RATE = 0.18


def next_factura_numero(db: Session, tenant_id: str) -> str:
    """Genera el número correlativo siguiente: F001-XXXX."""
    count = db.query(Factura).filter(Factura.tenant_id == tenant_id).count()
    return f"F001-{(count + 1):04d}"


def ejecutar_crear_factura(accion: dict, context: AgentContext, db: Session) -> dict:
    """Crea una factura con IGV 18% automático y número correlativo."""
    items          = accion.get("items", [])
    nombre_cliente = accion.get("cliente", "").strip()

    if not items:
        return {"ok": False, "error": "No se especificaron ítems en la factura"}
    if not nombre_cliente:
        return {"ok": False, "error": "Falta el nombre del cliente"}

    subtotal   = sum(float(i.get("cantidad", 0)) * float(i.get("precio_unit", 0)) for i in items)
    igv        = round(subtotal * IGV_RATE, 2)
    total      = round(subtotal + igv, 2)
    numero     = next_factura_numero(db, context.tenant_id)
    cliente_id = get_or_create_cliente(nombre_cliente, context.tenant_id, db)

    # Calcular subtotal por ítem
    for item in items:
        item["subtotal"] = round(float(item.get("cantidad", 0)) * float(item.get("precio_unit", 0)), 2)

    factura = Factura(
        tenant_id  = context.tenant_id,
        cliente_id = cliente_id,
        numero     = numero,
        subtotal   = round(subtotal, 2),
        igv        = igv,
        total      = total,
        estado     = "pendiente",
        fecha      = datetime.now(UTC),
    )
    db.add(factura)
    db.flush()  # para obtener factura.id

    # Crear los ítems relacionales
    for item in items:
        db.add(FacturaItem(
            tenant_id=context.tenant_id,
            factura_id=factura.id,
            producto=item.get("producto", ""),
            cantidad=float(item.get("cantidad", 0)),
            precio_unit=float(item.get("precio_unit", 0)),
            subtotal=item["subtotal"],
        ))

    db.commit()
    db.refresh(factura)

    return {
        "ok":      True,
        "factura": {
            "id":       factura.id,
            "numero":   factura.numero,
            "cliente":  nombre_cliente,
            "subtotal": float(factura.subtotal),
            "igv":      float(factura.igv),
            "total":    float(factura.total),
            "estado":   factura.estado,
        },
    }
