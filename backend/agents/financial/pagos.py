"""
backend/agents/financial/pagos.py
Registro de pagos contra facturas para el AgenteFinanciero.
"""

from datetime import datetime, UTC

from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.database.models import Factura, Pago

_METODOS_VALIDOS = ("efectivo", "transferencia", "tarjeta", "yape", "plin")


def ejecutar_registrar_pago(accion: dict, context: AgentContext, db: Session) -> dict:
    """Registra un pago y marca la factura como pagada si el monto cubre el total."""
    factura_id = accion.get("factura_id")
    monto      = float(accion.get("monto", 0))
    metodo     = accion.get("metodo", "").lower()
    referencia = accion.get("referencia", "")

    if not factura_id:
        return {"ok": False, "error": "Falta el ID de la factura"}
    if monto <= 0:
        return {"ok": False, "error": "El monto debe ser mayor a 0"}
    if metodo not in _METODOS_VALIDOS:
        return {"ok": False, "error": f"Método de pago inválido: '{metodo}'"}

    factura = db.query(Factura).filter(
        Factura.id == factura_id,
        Factura.tenant_id == context.tenant_id,
    ).first()
    if not factura:
        return {"ok": False, "error": f"Factura #{factura_id} no encontrada"}

    pago = Pago(
        tenant_id  = context.tenant_id,
        factura_id = factura_id,
        monto      = monto,
        metodo     = metodo,
        referencia = referencia,
        fecha      = datetime.now(UTC),
    )
    db.add(pago)

    # Marcar factura como pagada si el monto acumulado cubre el total
    pagado_total = sum(float(p.monto) for p in factura.pagos) + monto
    if pagado_total >= float(factura.total):
        factura.estado = "pagada"

    db.commit()
    db.refresh(pago)

    return {
        "ok":   True,
        "pago": {
            "id":         pago.id,
            "factura_id": pago.factura_id,
            "monto":      float(pago.monto),
            "metodo":     pago.metodo,
            "referencia": pago.referencia,
        },
    }
