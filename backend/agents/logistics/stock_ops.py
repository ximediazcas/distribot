"""
backend/agents/logistics/stock_ops.py
Registro de entradas, salidas y ajustes de stock (vía SPs de Supabase).
"""

from datetime import datetime, UTC
import logging

from sqlalchemy.orm import Session
from sqlalchemy import text

from backend.agents.agent_context import AgentContext
from backend.agents.logistics.action_registry import ActionHandler, ActionRegistry
from backend.database.models import Producto, Stock, Proveedor, Sede, Entrada, Salida
from backend.core.exceptions import (
    ProductoNoEncontradoError,
    ValidationError,
    DatabaseError,
)

log = logging.getLogger(__name__)


def adj_stock(db: Session, tenant_id: str, producto_id: int, sede_id, delta: int):
    """Ajusta el stock de un producto en una sede. Crea la fila si no existe."""
    if sede_id is None:
        return
    stock = db.query(Stock).filter(
        Stock.tenant_id == tenant_id,
        Stock.producto_id == producto_id,
        Stock.sede_id == sede_id,
    ).first()
    if stock:
        stock.cantidad = max(0, stock.cantidad + delta)
    elif delta > 0:
        db.add(Stock(tenant_id=tenant_id, producto_id=producto_id, sede_id=sede_id, cantidad=delta))


@ActionRegistry.register("registrar_entrada")
class RegistrarEntradaHandler(ActionHandler):
    """Handler para registrar entradas de inventario."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        producto_id = accion.get("producto_id")
        cantidad    = accion.get("cantidad", 0)
        proveedor_id = accion.get("proveedor_id")
        precio_unit  = accion.get("precio_unit", 0)
        lote_codigo  = accion.get("lote_codigo", "")
        observacion  = accion.get("observacion", "")
        sede_id      = accion.get("sede_id")
        referencia   = accion.get("referencia", "")
        fecha_venc   = accion.get("fecha_venc")

        if not producto_id or cantidad <= 0:
            raise ValidationError("Producto ID y cantidad válida son requeridos")
        if cantidad > 50000:
            raise ValidationError("Cantidad excede el límite máximo de 50,000 unidades")

        producto = db.query(Producto).filter(
            Producto.id == producto_id,
            Producto.tenant_id == context.tenant_id,
            Producto.activo,
        ).first()
        if not producto:
            raise ProductoNoEncontradoError("Producto no encontrado o inactivo")

        if sede_id is None:
            primera_sede = db.query(Sede).filter(
                Sede.tenant_id == context.tenant_id, Sede.activo
            ).order_by(Sede.id).first()
            if primera_sede:
                sede_id = primera_sede.id

        proveedor_nombre = ""
        if proveedor_id:
            proveedor_obj = db.query(Proveedor).filter(
                Proveedor.id == proveedor_id, Proveedor.tenant_id == context.tenant_id
            ).first()
            if proveedor_obj:
                proveedor_nombre = proveedor_obj.nombre

        try:
            result = db.execute(
                text("""
                    SELECT sp_registrar_entrada(
                        :tenant_id, :producto_id, :cantidad, :sede_id, :proveedor_id,
                        :proveedor, :precio_unit, CAST(:fecha AS TIMESTAMP),
                        :observacion, :referencia, :lote_codigo, CAST(:fecha_venc AS TIMESTAMP)
                    ) AS result
                """),
                {
                    "tenant_id": context.tenant_id, "producto_id": producto_id,
                    "cantidad": cantidad, "sede_id": sede_id, "proveedor_id": proveedor_id,
                    "proveedor": proveedor_nombre, "precio_unit": precio_unit,
                    "fecha": datetime.now(UTC).isoformat(), "observacion": observacion,
                    "referencia": referencia, "lote_codigo": lote_codigo, "fecha_venc": fecha_venc,
                }
            )
            row = result.fetchone()
            if row:
                response = row[0]
                if response.get("ok"):
                    db.commit()
                    return {
                        "ok": True,
                        "entrada": {
                            "entrada_id": response.get("entrada_id"),
                            "producto": producto.nombre,
                            "cantidad": cantidad,
                            "lote_id": response.get("lote_id"),
                        },
                    }
                raise ValidationError(response.get("error", "Error al registrar entrada"))
        except (ValidationError, ProductoNoEncontradoError):
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al registrar entrada: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al ejecutar operación: {str(e)}")


# Función legacy para compatibilidad
def ejecutar_registrar_entrada(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = RegistrarEntradaHandler()
    return handler.execute(accion, context, db)


@ActionRegistry.register("registrar_salida")
class RegistrarSalidaHandler(ActionHandler):
    """Handler para registrar salidas de inventario."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        """Registra una salida llamando al SP sp_registrar_salida."""
        producto_id = accion.get("producto_id")
        cantidad    = accion.get("cantidad", 0)
        cliente     = accion.get("cliente", "")
        precio_unit = accion.get("precio_unit", 0)
        observacion = accion.get("observacion", "")
        sede_id     = accion.get("sede_id")
        referencia  = accion.get("referencia", "")

        if not producto_id or cantidad <= 0:
            raise ValidationError("Producto ID y cantidad válida son requeridos")
        if cantidad > 50000:
            raise ValidationError("Cantidad excede el límite máximo de 50,000 unidades")

        producto = db.query(Producto).filter(
            Producto.id == producto_id,
            Producto.tenant_id == context.tenant_id,
            Producto.activo,
        ).first()
        if not producto:
            raise ProductoNoEncontradoError("Producto no encontrado o inactivo")

        if sede_id is None:
            primera_sede = db.query(Sede).filter(
                Sede.tenant_id == context.tenant_id, Sede.activo
            ).order_by(Sede.id).first()
            if primera_sede:
                sede_id = primera_sede.id

        try:
            result = db.execute(
                text("""
                    SELECT sp_registrar_salida(
                        :tenant_id, :producto_id, :cantidad, :sede_id, :cliente,
                        :precio_unit, CAST(:fecha AS TIMESTAMP), :observacion, :referencia
                    ) AS result
                """),
                {
                    "tenant_id": context.tenant_id, "producto_id": producto_id,
                    "cantidad": cantidad, "sede_id": sede_id, "cliente": cliente,
                    "precio_unit": precio_unit, "fecha": datetime.now(UTC).isoformat(),
                    "observacion": observacion, "referencia": referencia,
                }
            )
            row = result.fetchone()
            if row:
                response = row[0]
                if response.get("ok"):
                    db.commit()
                    return {
                        "ok": True,
                        "salida": {
                            "salida_id": response.get("salida_id"),
                            "producto": producto.nombre,
                            "cantidad": cantidad,
                        },
                    }
                raise ValidationError(response.get("error", "Error al registrar salida"))
        except (ValidationError, ProductoNoEncontradoError):
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al registrar salida: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al ejecutar operación: {str(e)}")


# Función legacy para compatibilidad
async def ejecutar_registrar_salida(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = RegistrarSalidaHandler()
    return await handler.execute(accion, context, db)


@ActionRegistry.register("editar_entrada")
class EditarEntradaHandler(ActionHandler):
    """Handler para editar entradas de inventario."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        entrada_id = accion.get("entrada_id")
        if not entrada_id:
            raise ValidationError("Falta entrada_id")

        entrada = db.query(Entrada).filter(
            Entrada.id == entrada_id, Entrada.tenant_id == context.tenant_id
        ).first()
        if not entrada:
            raise ValidationError(f"Entrada #{entrada_id} no encontrada")

        try:
            new_sede_id = accion.get("sede_id")
            if new_sede_id and new_sede_id != entrada.sede_id:
                adj_stock(db, context.tenant_id, entrada.producto_id, entrada.sede_id, -entrada.cantidad)
                adj_stock(db, context.tenant_id, entrada.producto_id, new_sede_id, +entrada.cantidad)
                entrada.sede_id = new_sede_id

            for campo in ("proveedor_id", "proveedor", "precio_unit", "referencia", "observacion"):
                if accion.get(campo) is not None:
                    setattr(entrada, campo, accion[campo])

            db.commit()
            prod = db.query(Producto).filter(Producto.id == entrada.producto_id).first()
            sede = db.query(Sede).filter(Sede.id == entrada.sede_id).first()
            return {
                "ok": True,
                "entrada": {
                    "id": entrada.id,
                    "producto": prod.nombre if prod else f"ID {entrada.producto_id}",
                    "sede": sede.nombre if sede else f"Sede {entrada.sede_id}",
                    "cantidad": entrada.cantidad,
                },
            }
        except Exception as e:
            db.rollback()
            log.error(f"Error al editar entrada: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al editar entrada: {str(e)}")


# Función legacy para compatibilidad
async def ejecutar_editar_entrada(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = EditarEntradaHandler()
    return await handler.execute(accion, context, db)


@ActionRegistry.register("editar_salida")
class EditarSalidaHandler(ActionHandler):
    """Handler para editar salidas de inventario."""

    def execute(self, accion: dict, context: AgentContext, db: Session) -> dict:
        return self._ejecutar(accion, context, db)

    def _ejecutar(self, accion: dict, context: AgentContext, db: Session) -> dict:
        salida_id = accion.get("salida_id")
        if not salida_id:
            raise ValidationError("Falta salida_id")

        salida = db.query(Salida).filter(
            Salida.id == salida_id, Salida.tenant_id == context.tenant_id
        ).first()
        if not salida:
            raise ValidationError(f"Salida #{salida_id} no encontrada")

        try:
            new_sede_id = accion.get("sede_id")
            if new_sede_id and new_sede_id != salida.sede_id:
                adj_stock(db, context.tenant_id, salida.producto_id, salida.sede_id, +salida.cantidad)
                new_stock = db.query(Stock).filter(
                    Stock.tenant_id == context.tenant_id,
                    Stock.producto_id == salida.producto_id,
                    Stock.sede_id == new_sede_id,
                ).first()
                disponible = new_stock.cantidad if new_stock else 0
                if disponible < salida.cantidad:
                    raise ValidationError(
                        f"Stock insuficiente en sede destino ({disponible} < {salida.cantidad})"
                    )
                adj_stock(db, context.tenant_id, salida.producto_id, new_sede_id, -salida.cantidad)
                salida.sede_id = new_sede_id

            for campo in ("cliente", "precio_unit", "observacion"):
                if accion.get(campo) is not None:
                    setattr(salida, campo, accion[campo])

            db.commit()
            prod = db.query(Producto).filter(Producto.id == salida.producto_id).first()
            sede = db.query(Sede).filter(Sede.id == salida.sede_id).first()
            return {
                "ok": True,
                "salida": {
                    "id": salida.id,
                    "producto": prod.nombre if prod else f"ID {salida.producto_id}",
                    "sede": sede.nombre if sede else f"Sede {salida.sede_id}",
                    "cantidad": salida.cantidad,
                },
            }
        except ValidationError:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            log.error(f"Error al editar salida: {str(e)}", exc_info=True)
            raise DatabaseError(f"Error al editar salida: {str(e)}")


# Función legacy para compatibilidad
async def ejecutar_editar_salida(accion: dict, context: AgentContext, db: Session) -> dict:
    handler = EditarSalidaHandler()
    return await handler.execute(accion, context, db)
