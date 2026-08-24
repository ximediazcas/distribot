"""
backend/agents/logistics/products.py
CRUD de productos del catálogo (vía SPs de Supabase).
"""

import logging
from sqlalchemy.orm import Session
from sqlalchemy import text

from backend.agents.agent_context import AgentContext
from backend.agents.logistics.action_registry import ActionHandler, ActionRegistry
from backend.database.models import Producto
from backend.core.exceptions import ValidationError, ProductoNoEncontradoError, DatabaseError

log = logging.getLogger(__name__)


@ActionRegistry.register("crear_producto")
class CrearProductoHandler(ActionHandler):
    """Handler para crear productos."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Crea un nuevo producto llamando al SP sp_crear_producto."""
        try:
            result = db.execute(
                text("SELECT sp_crear_producto(:tenant_id,:codigo,:nombre,:categoria,:unidad,:precio_compra,:precio_venta,:stock_min,:categoria_id)"),
                {
                    "tenant_id":    context.tenant_id,
                    "codigo":       accion.get("codigo") or None,
                    "nombre":       str(accion.get("nombre", "")).strip(),
                    "categoria":    "",
                    "unidad":       accion.get("unidad", "UND"),
                    "precio_compra": float(accion.get("precio_compra", 0)),
                    "precio_venta": float(accion.get("precio_venta", 0)),
                    "stock_min":    int(accion.get("stock_min", 0)),
                    "categoria_id": accion.get("categoria_id"),
                },
            ).scalar()
            if result.get("ok"):
                db.commit()
                return {"ok": True, "producto_id": result["producto_id"], "codigo": result.get("codigo"), "nombre": accion.get("nombre")}
            raise ValidationError(result.get("error", "Error al crear producto"))
        except ValidationError:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al crear producto: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al crear producto: {str(e)}")


# Función legacy para compatibilidad
def ejecutar_crear_producto(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = CrearProductoHandler()
    return handler.execute(accion, context, db)


@ActionRegistry.register("actualizar_producto")
class ActualizarProductoHandler(ActionHandler):
    """Handler para actualizar productos."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Actualiza campos de un producto usando sp_actualizar_producto."""
        producto_id = accion.get("producto_id")
        if not producto_id:
            raise ValidationError("Falta producto_id")
        p = db.query(Producto).filter(Producto.id == producto_id, Producto.tenant_id == context.tenant_id).first()
        if not p:
            raise ProductoNoEncontradoError(f"Producto #{producto_id} no encontrado")
        try:
            result = db.execute(
                text("SELECT sp_actualizar_producto(:tenant_id,:producto_id,:nombre,:categoria,:unidad,:precio_compra,:precio_venta,:stock_min,:categoria_id)"),
                {
                    "tenant_id":    context.tenant_id,
                    "producto_id":  producto_id,
                    "nombre":       accion.get("nombre"),
                    "categoria":    None,
                    "unidad":       accion.get("unidad"),
                    "precio_compra": accion.get("precio_compra"),
                    "precio_venta": accion.get("precio_venta"),
                    "stock_min":    accion.get("stock_min"),
                    "categoria_id": accion.get("categoria_id"),
                },
            ).scalar()
            if result.get("ok"):
                db.commit()
                return {"ok": True, "nombre": p.nombre}
            raise ValidationError(result.get("error", "Error al actualizar"))
        except (ValidationError, ProductoNoEncontradoError):
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al actualizar producto: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al actualizar producto: {str(e)}")


# Función legacy para compatibilidad
async def ejecutar_actualizar_producto(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = ActualizarProductoHandler()
    return await handler.execute(accion, context, db)


@ActionRegistry.register("desactivar_producto")
class DesactivarProductoHandler(ActionHandler):
    """Handler para desactivar productos."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Desactiva (soft delete) un producto usando sp_desactivar_producto."""
        producto_id = accion.get("producto_id")
        if not producto_id:
            raise ValidationError("Falta producto_id")
        p = db.query(Producto).filter(Producto.id == producto_id, Producto.tenant_id == context.tenant_id).first()
        if not p:
            raise ProductoNoEncontradoError(f"Producto #{producto_id} no encontrado")
        try:
            result = db.execute(
                text("SELECT sp_desactivar_producto(:tenant_id,:producto_id)"),
                {"tenant_id": context.tenant_id, "producto_id": producto_id},
            ).scalar()
            if result.get("ok"):
                db.commit()
                return {"ok": True, "nombre": p.nombre}
            raise ValidationError(result.get("error", "Error al desactivar"))
        except (ValidationError, ProductoNoEncontradoError):
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al desactivar producto: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al desactivar producto: {str(e)}")


# Función legacy para compatibilidad
async def ejecutar_desactivar_producto(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = DesactivarProductoHandler()
    return await handler.execute(accion, context, db)
