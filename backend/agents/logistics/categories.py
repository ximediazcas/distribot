"""
backend/agents/logistics/categories.py
CRUD de categorías de productos (vía SPs de Supabase).
"""

import logging
from sqlalchemy.orm import Session
from sqlalchemy import text

from backend.agents.agent_context import AgentContext
from backend.agents.logistics.action_registry import ActionHandler, ActionRegistry
from backend.database.models import Categoria
from backend.core.exceptions import ValidationError, CategoriaNoEncontradoError, DatabaseError

log = logging.getLogger(__name__)


@ActionRegistry.register("crear_categoria")
class CrearCategoriaHandler(ActionHandler):
    """Handler para crear categorías."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Crea una categoría de productos llamando al SP sp_crear_categoria."""
        nombre = str(accion.get("nombre", "")).strip()
        if not nombre:
            raise ValidationError("El nombre de la categoría es requerido")
        try:
            result = db.execute(
                text("SELECT sp_crear_categoria(:tenant_id, :nombre)"),
                {"tenant_id": context.tenant_id, "nombre": nombre},
            ).scalar()
            if result.get("ok"):
                db.commit()
                return {"ok": True, "categoria_id": result["categoria_id"], "nombre": nombre}
            raise ValidationError(result.get("error", "Error al crear categoría"))
        except ValidationError:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al crear categoría: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al crear categoría: {str(e)}")


# Función legacy para compatibilidad
def ejecutar_crear_categoria(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = CrearCategoriaHandler()
    return handler.execute(accion, context, db)


@ActionRegistry.register("actualizar_categoria")
class ActualizarCategoriaHandler(ActionHandler):
    """Handler para actualizar categorías."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Actualiza el nombre de una categoría usando sp_actualizar_categoria."""
        categoria_id = accion.get("categoria_id")
        nombre       = str(accion.get("nombre", "")).strip()
        if not categoria_id:
            raise ValidationError("Falta categoria_id")
        c = db.query(Categoria).filter(Categoria.id == categoria_id, Categoria.tenant_id == context.tenant_id).first()
        if not c:
            raise CategoriaNoEncontradoError(f"Categoría #{categoria_id} no encontrada")
        try:
            result = db.execute(
                text("SELECT sp_actualizar_categoria(:tenant_id, :cat_id, :nombre)"),
                {"tenant_id": context.tenant_id, "cat_id": categoria_id, "nombre": nombre},
            ).scalar()
            if result.get("ok"):
                db.commit()
                return {"ok": True, "nombre_anterior": c.nombre, "nombre_nuevo": nombre}
            raise ValidationError(result.get("error", "Error al actualizar categoría"))
        except (ValidationError, CategoriaNoEncontradoError):
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al actualizar categoría: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al actualizar categoría: {str(e)}")


# Función legacy para compatibilidad
async def ejecutar_actualizar_categoria(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = ActualizarCategoriaHandler()
    return await handler.execute(accion, context, db)


@ActionRegistry.register("desactivar_categoria")
class DesactivarCategoriaHandler(ActionHandler):
    """Handler para desactivar categorías."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Desactiva una categoría usando sp_desactivar_categoria."""
        categoria_id = accion.get("categoria_id")
        if not categoria_id:
            raise ValidationError("Falta categoria_id")
        c = db.query(Categoria).filter(Categoria.id == categoria_id, Categoria.tenant_id == context.tenant_id).first()
        if not c:
            raise CategoriaNoEncontradoError(f"Categoría #{categoria_id} no encontrada")
        try:
            result = db.execute(
                text("SELECT sp_desactivar_categoria(:tenant_id, :cat_id)"),
                {"tenant_id": context.tenant_id, "cat_id": categoria_id},
            ).scalar()
            if result.get("ok"):
                db.commit()
                return {"ok": True, "nombre": c.nombre}
            raise ValidationError(result.get("error", "Error al desactivar categoría"))
        except (ValidationError, CategoriaNoEncontradoError):
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al desactivar categoría: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al desactivar categoría: {str(e)}")


# Función legacy para compatibilidad
async def ejecutar_desactivar_categoria(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = DesactivarCategoriaHandler()
    return await handler.execute(accion, context, db)
