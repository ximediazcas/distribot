"""
backend/agents/logistics/transfers.py
Transferencias entre sedes: creación y consulta.
"""

import logging
from datetime import datetime, UTC

from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.agents.logistics.action_registry import ActionHandler, ActionRegistry
from backend.database.models import Producto, Sede, Transferencia
from backend.core.exceptions import ValidationError, ProductoNoEncontradoError, SedeNoEncontradaError, DatabaseError

log = logging.getLogger(__name__)


def get_transferencias(tenant_id: str, db: Session, limite: int = 10,
                       estado: str = "", producto_id: int | None = None) -> list[dict]:
    """Retorna las transferencias más recientes con filtros opcionales."""
    q = (
        db.query(Transferencia, Producto.nombre.label("producto_nombre"),
                 Sede.nombre.label("sede_origen_nombre"))
        .join(Producto, Transferencia.producto_id == Producto.id)
        .outerjoin(Sede, Transferencia.sede_origen_id == Sede.id)
        .filter(Transferencia.tenant_id == tenant_id)
    )
    if estado:
        q = q.filter(Transferencia.estado == estado)
    if producto_id:
        q = q.filter(Transferencia.producto_id == producto_id)
    rows = q.order_by(Transferencia.created_at.desc()).limit(limite).all()

    result = []
    for t, prod_nombre, origen_nombre in rows:
        sede_dest = db.query(Sede).filter(Sede.id == t.sede_destino_id).first()
        result.append({
            "id": t.id,
            "producto": prod_nombre,
            "cantidad": t.cantidad,
            "sede_origen": origen_nombre or f"Sede {t.sede_origen_id}",
            "sede_destino": sede_dest.nombre if sede_dest else f"Sede {t.sede_destino_id}",
            "estado": t.estado,
            "fecha": t.fecha.strftime("%d/%m/%Y") if t.fecha else "—",
            "observacion": t.observacion or "",
        })
    return result


@ActionRegistry.register("crear_transferencia")
class CrearTransferenciaHandler(ActionHandler):
    """Handler para crear transferencias entre sedes."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Crea una transferencia entre sedes."""
        producto_id     = accion.get("producto_id")
        sede_origen_id  = accion.get("sede_origen_id")
        sede_destino_id = accion.get("sede_destino_id")
        cantidad        = int(accion.get("cantidad", 0))
        observacion     = accion.get("observacion", "")

        if not producto_id or not sede_origen_id or not sede_destino_id:
            raise ValidationError("Se requieren producto_id, sede_origen_id y sede_destino_id")
        if cantidad <= 0:
            raise ValidationError("La cantidad debe ser mayor a 0")
        if sede_origen_id == sede_destino_id:
            raise ValidationError("La sede de origen y destino no pueden ser la misma")
        if cantidad > 50000:
            raise ValidationError("Cantidad excede el límite máximo de 50,000 unidades")

        producto = db.query(Producto).filter(
            Producto.id == producto_id, Producto.tenant_id == context.tenant_id, Producto.activo
        ).first()
        if not producto:
            raise ProductoNoEncontradoError("Producto no encontrado o inactivo")

        sede_origen  = db.query(Sede).filter(Sede.id == sede_origen_id,  Sede.tenant_id == context.tenant_id).first()
        sede_destino = db.query(Sede).filter(Sede.id == sede_destino_id, Sede.tenant_id == context.tenant_id).first()
        if not sede_origen:
            raise SedeNoEncontradaError(f"Sede origen ID {sede_origen_id} no encontrada")
        if not sede_destino:
            raise SedeNoEncontradaError(f"Sede destino ID {sede_destino_id} no encontrada")

        try:
            transferencia = Transferencia(
                tenant_id=context.tenant_id,
                sede_origen_id=sede_origen_id,
                sede_destino_id=sede_destino_id,
                producto_id=producto_id,
                cantidad=cantidad,
                estado="pendiente",
                observacion=observacion,
                fecha=datetime.now(UTC),
                created_at=datetime.now(UTC),
            )
            db.add(transferencia)
            db.commit()
            db.refresh(transferencia)

            return {
                "ok": True,
                "transferencia": {
                    "id": transferencia.id,
                    "producto": producto.nombre,
                    "cantidad": cantidad,
                    "sede_origen": sede_origen.nombre,
                    "sede_destino": sede_destino.nombre,
                    "estado": transferencia.estado,
                },
            }
        except (ValidationError, ProductoNoEncontradoError, SedeNoEncontradaError):
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al crear transferencia: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al crear transferencia: {str(e)}")


# Función legacy para compatibilidad
def ejecutar_crear_transferencia(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = CrearTransferenciaHandler()
    return handler.execute(accion, context, db)


@ActionRegistry.register("consultar_transferencias")
class ConsultarTransferenciasHandler(ActionHandler):
    """Handler para consultar transferencias."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Consulta transferencias y devuelve datos estructurados."""
        limite      = int(accion.get("limite", 10))
        estado      = accion.get("estado", "")
        producto_id = accion.get("producto_id")

        rows = get_transferencias(context.tenant_id, db, limite=limite, estado=estado, producto_id=producto_id)
        return {"ok": True, "transferencias": rows}


# Función legacy para compatibilidad
async def ejecutar_consultar_transferencias(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = ConsultarTransferenciasHandler()
    return await handler.execute(accion, context, db)
