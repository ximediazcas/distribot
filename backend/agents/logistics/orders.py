"""
backend/agents/logistics/orders.py
Lógica de órdenes de compra y scoring de proveedores.
"""

import logging
from datetime import datetime, timedelta, UTC

from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.agents.logistics.action_registry import ActionHandler, ActionRegistry
from backend.database.models import Proveedor, OrdenCompra, OrdenCompraItem
from backend.core.exceptions import ValidationError, ProveedorNoEncontradoError, DatabaseError

log = logging.getLogger(__name__)


def score_proveedor(p: Proveedor, precio_referencia: float = 0) -> float:
    """Score: 50% tiempo entrega (inverso) + 50% rating."""
    tiempo = int(p.tiempo_entrega_dias or 30)
    tiempo_score = max(0.0, 1.0 - tiempo / 30.0)

    rating = float(p.rating or 0)
    rating_score = rating / 5.0

    return round(0.50 * tiempo_score + 0.50 * rating_score, 3)


@ActionRegistry.register("crear_orden_compra")
class CrearOrdenHandler(ActionHandler):
    """Handler para crear órdenes de compra."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        proveedor_id = accion.get("proveedor_id")
        items = accion.get("items", [])
        fecha_entrega_dias = int(accion.get("fecha_entrega_dias", 7))

        if not proveedor_id:
            raise ValidationError("Falta el ID del proveedor")
        if not items:
            raise ValidationError("No se especificaron items")

        proveedor = db.query(Proveedor).filter(
            Proveedor.id == proveedor_id,
            Proveedor.tenant_id == context.tenant_id,
        ).first()
        if not proveedor:
            raise ProveedorNoEncontradoError(f"Proveedor #{proveedor_id} no encontrado")

        try:
            for item in items:
                item["subtotal"] = round(float(item.get("cantidad", 0)) * float(item.get("precio_unit", 0)), 2)
            total = round(sum(i["subtotal"] for i in items), 2)

            orden = OrdenCompra(
                tenant_id=context.tenant_id,
                proveedor_id=proveedor_id,
                total=total,
                estado="pendiente",
                fecha_creacion=datetime.now(UTC),
                fecha_entrega=datetime.now(UTC) + timedelta(days=fecha_entrega_dias),
            )
            db.add(orden)
            db.flush()  # para obtener orden.id

            # Crear los ítems relacionales
            for item in items:
                db.add(OrdenCompraItem(
                    tenant_id=context.tenant_id,
                    orden_compra_id=orden.id,
                    producto_id=item.get("producto_id"),
                    nombre=item.get("nombre", ""),
                    cantidad=float(item.get("cantidad", 0)),
                    precio_unit=float(item.get("precio_unit", 0)),
                    subtotal=item["subtotal"],
                ))

            db.commit()
            db.refresh(orden)

            return {
                "ok": True,
                "orden": {
                    "id": orden.id,
                    "proveedor": proveedor.nombre,
                    "items": items,
                    "total": float(orden.total),
                    "estado": orden.estado,
                    "fecha_entrega": orden.fecha_entrega.strftime("%d/%m/%Y") if orden.fecha_entrega else None,
                },
            }
        except (ValidationError, ProveedorNoEncontradoError):
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al crear orden de compra: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al crear orden de compra: {str(e)}")


# Mantener función legacy para compatibilidad hacia atrás
def ejecutar_crear_orden(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = CrearOrdenHandler()
    return handler.execute(accion, context, db)
