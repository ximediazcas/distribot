"""
backend/routers/movimientos.py
Endpoints REST para registrar y listar movimientos de inventario.
Los SPs sp_registrar_entrada, sp_registrar_salida y sp_transferir_entre_sedes
ya existen en Supabase — este router los expone como API.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.database.connection import get_db_dep
from backend.database.models import AuditLog, Entrada, Salida, Transferencia, Stock
from backend.middleware.role_guard import require_role
from backend.limiter import limiter
from backend.schemas import (
    EntradaRequest, SalidaRequest, TransferenciaRequest,
    EntradaUpdateRequest, SalidaUpdateRequest, TransferenciaUpdateRequest,
)

router = APIRouter(prefix="/api/movimientos", tags=["movimientos"])


# ─── Helpers ─────────────────────────────────────────────────────────────────

def _pg_error(exc: Exception) -> str:
    """Extrae el mensaje legible de una excepción de SQLAlchemy/PostgreSQL."""
    orig = getattr(exc, "orig", None)
    if orig:
        msg = getattr(orig, "pgerror", None) or str(orig)
        # El mensaje de Postgres tiene formato "ERROR:  texto\nDETAIL: ..."
        # Nos quedamos solo con la primera línea relevante
        for line in msg.splitlines():
            line = line.strip()
            if line.lower().startswith("error:"):
                return line[6:].strip()
            if line and not line.lower().startswith(("detail:", "hint:", "context:")):
                return line
    return str(exc)


def _registrar_audit(db: Session, tenant_id: str, usuario_id: int,
                     accion: str, tabla: str, registro_id: int, datos_nuevos: dict):
    db.add(AuditLog(
        tenant_id=tenant_id,
        usuario_id=usuario_id,
        accion=accion,
        tabla=tabla,
        registro_id=registro_id,
        datos_nuevos=datos_nuevos,
        fuente="crud",
    ))
    db.commit()


def _adj_stock(db: Session, tenant_id: str, producto_id: int, sede_id: int | None, delta: int):
    """Ajusta el stock de un producto en una sede en `delta` unidades."""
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
        db.add(Stock(tenant_id=tenant_id, producto_id=producto_id,
                     sede_id=sede_id, cantidad=delta))


# ─── Endpoints ───────────────────────────────────────────────────────────────

@router.post("/entrada")
@limiter.limit("50/hour")
def registrar_entrada(
    request: Request,
    body: EntradaRequest,
    payload: dict = Depends(require_role("admin", "logistica", "operador")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    fecha_venc_iso = None
    if body.fecha_venc:
        try:
            fecha_venc_iso = datetime.fromisoformat(body.fecha_venc).isoformat()
        except ValueError:
            raise HTTPException(status_code=400, detail="fecha_venc debe ser formato ISO 8601 (ej: 2026-12-31)")

    result = db.execute(
        text("SELECT sp_registrar_entrada(:tenant_id, :producto_id, :cantidad, "
             ":sede_id, :proveedor_id, :proveedor, :precio_unit, LOCALTIMESTAMP, "
             ":observacion, :referencia, :lote_codigo, :fecha_venc)"),
        {
            "tenant_id":   tenant_id,
            "producto_id": body.producto_id,
            "cantidad":    body.cantidad,
            "sede_id":     body.sede_id,
            "proveedor_id":body.proveedor_id,
            "proveedor":   "",
            "precio_unit": body.precio_unit or 0,
            "observacion": body.observacion or "",
            "referencia":  body.referencia or "",
            "lote_codigo": body.lote_codigo or "",
            "fecha_venc":  fecha_venc_iso,
        },
    ).scalar()
    db.commit()

    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Error al registrar entrada"))

    _registrar_audit(db, tenant_id, usuario_id, "crear", "entradas",
                     result.get("entrada_id"), body.model_dump())

    return {"success": True, "data": result, "message": "Entrada registrada correctamente"}


@router.post("/salida")
@limiter.limit("50/hour")
def registrar_salida(
    request: Request,
    body: SalidaRequest,
    payload: dict = Depends(require_role("admin", "logistica", "operador")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    result = db.execute(
        text("SELECT sp_registrar_salida(:tenant_id, :producto_id, :cantidad, "
             ":sede_id, :cliente, :cliente_id, :precio_unit, LOCALTIMESTAMP, :observacion, :referencia)"),
        {
            "tenant_id":   tenant_id,
            "producto_id": body.producto_id,
            "cantidad":    body.cantidad,
            "sede_id":     body.sede_id,
            "cliente":     "",
            "cliente_id":  body.cliente_id,
            "precio_unit": body.precio_unit or 0,
            "observacion": body.observacion or "",
            "referencia":  body.referencia or "",
        },
    ).scalar()
    db.commit()

    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Error al registrar salida"))

    _registrar_audit(db, tenant_id, usuario_id, "crear", "salidas",
                     result.get("salida_id"), body.model_dump())

    return {"success": True, "data": result, "message": "Salida registrada correctamente"}


@router.post("/transferencia")
@limiter.limit("50/hour")
def registrar_transferencia(
    request: Request,
    body: TransferenciaRequest,
    payload: dict = Depends(require_role("admin", "logistica")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    try:
        result = db.execute(
            text("SELECT sp_transferir_entre_sedes(:tenant_id, :producto_id, :cantidad, "
                 ":sede_origen_id, :sede_destino_id, :observacion)"),
            {
                "tenant_id":       tenant_id,
                "producto_id":     body.producto_id,
                "cantidad":        body.cantidad,
                "sede_origen_id":  body.sede_origen_id,
                "sede_destino_id": body.sede_destino_id,
                "observacion":     body.observacion or "",
            },
        ).scalar()
        db.commit()
    except SQLAlchemyError as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=_pg_error(e))

    if not result.get("ok"):
        raise HTTPException(status_code=400, detail=result.get("error", "Error al registrar transferencia"))

    _registrar_audit(db, tenant_id, usuario_id, "crear", "transferencias",
                     result.get("transferencia_id"), body.model_dump())

    return {"success": True, "data": result, "message": "Transferencia registrada correctamente"}


@router.put("/entrada/{entrada_id}")
@limiter.limit("50/hour")
def editar_entrada(
    request: Request,
    entrada_id: int,
    body: EntradaUpdateRequest,
    payload: dict = Depends(require_role("admin", "logistica", "operador")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    entrada = db.query(Entrada).filter(
        Entrada.id == entrada_id, Entrada.tenant_id == tenant_id
    ).first()
    if not entrada:
        raise HTTPException(status_code=404, detail="Entrada no encontrada")

    old_sede_id   = entrada.sede_id
    old_cantidad  = entrada.cantidad
    new_sede_id   = body.sede_id   if body.sede_id   is not None else old_sede_id
    new_cantidad  = body.cantidad  if body.cantidad  is not None else old_cantidad

    if new_cantidad <= 0:
        raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")

    if old_sede_id != new_sede_id:
        # Retirar todo del almacén anterior y colocar nuevo total en el nuevo
        _adj_stock(db, tenant_id, entrada.producto_id, old_sede_id, -old_cantidad)
        _adj_stock(db, tenant_id, entrada.producto_id, new_sede_id, +new_cantidad)
        entrada.sede_id  = new_sede_id
        entrada.cantidad = new_cantidad
    elif new_cantidad != old_cantidad:
        # Mismo almacén, solo ajustar la diferencia
        _adj_stock(db, tenant_id, entrada.producto_id, new_sede_id, new_cantidad - old_cantidad)
        entrada.cantidad = new_cantidad

    if body.proveedor_id is not None:
        entrada.proveedor_id = body.proveedor_id
    if body.precio_unit is not None:
        entrada.precio_unit = body.precio_unit
    if body.observacion is not None:
        entrada.observacion = body.observacion
    if body.referencia is not None:
        entrada.referencia = body.referencia

    db.commit()
    _registrar_audit(db, tenant_id, usuario_id, "editar", "entradas", entrada_id, body.model_dump())
    return {"success": True, "data": {}, "message": "Entrada actualizada correctamente"}


@router.delete("/entrada/{entrada_id}")
@limiter.limit("30/hour")
def eliminar_entrada(
    request: Request,
    entrada_id: int,
    payload: dict = Depends(require_role("admin", "logistica")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    entrada = db.query(Entrada).filter(
        Entrada.id == entrada_id, Entrada.tenant_id == tenant_id
    ).first()
    if not entrada:
        raise HTTPException(status_code=404, detail="Entrada no encontrada")

    _adj_stock(db, tenant_id, entrada.producto_id, entrada.sede_id, -entrada.cantidad)
    _registrar_audit(db, tenant_id, usuario_id, "eliminar", "entradas", entrada_id,
                     {"producto_id": entrada.producto_id, "cantidad": entrada.cantidad})
    db.delete(entrada)
    db.commit()
    return {"success": True, "data": {}, "message": "Entrada eliminada correctamente"}


@router.put("/salida/{salida_id}")
@limiter.limit("50/hour")
def editar_salida(
    request: Request,
    salida_id: int,
    body: SalidaUpdateRequest,
    payload: dict = Depends(require_role("admin", "logistica", "operador")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    salida = db.query(Salida).filter(
        Salida.id == salida_id, Salida.tenant_id == tenant_id
    ).first()
    if not salida:
        raise HTTPException(status_code=404, detail="Salida no encontrada")

    old_sede_id  = salida.sede_id
    old_cantidad = salida.cantidad
    new_sede_id  = body.sede_id  if body.sede_id  is not None else old_sede_id
    new_cantidad = body.cantidad if body.cantidad is not None else old_cantidad

    if new_cantidad <= 0:
        raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")

    if old_sede_id != new_sede_id:
        # Restaurar en sede antigua y descontar new_cantidad en sede nueva
        _adj_stock(db, tenant_id, salida.producto_id, old_sede_id, +old_cantidad)
        new_stock = db.query(Stock).filter(
            Stock.tenant_id == tenant_id,
            Stock.producto_id == salida.producto_id,
            Stock.sede_id == new_sede_id,
        ).first()
        disponible = new_stock.cantidad if new_stock else 0
        if disponible < new_cantidad:
            raise HTTPException(status_code=400,
                detail=f"Stock insuficiente en la sede destino ({disponible} disponibles, se necesitan {new_cantidad})")
        _adj_stock(db, tenant_id, salida.producto_id, new_sede_id, -new_cantidad)
        salida.sede_id  = new_sede_id
        salida.cantidad = new_cantidad
    elif new_cantidad != old_cantidad:
        # Mismo almacén: ajustar la diferencia (salida aumenta → stock baja más)
        delta = old_cantidad - new_cantidad  # positivo si baja cantidad, negativo si sube
        stock = db.query(Stock).filter(
            Stock.tenant_id == tenant_id,
            Stock.producto_id == salida.producto_id,
            Stock.sede_id == new_sede_id,
        ).first()
        disponible = stock.cantidad if stock else 0
        if new_cantidad > old_cantidad and disponible < (new_cantidad - old_cantidad):
            raise HTTPException(status_code=400,
                detail=f"Stock insuficiente para aumentar la salida ({disponible} disponibles adicionales)")
        _adj_stock(db, tenant_id, salida.producto_id, new_sede_id, delta)
        salida.cantidad = new_cantidad

    if body.precio_unit is not None:
        salida.precio_unit = body.precio_unit
    if body.observacion is not None:
        salida.observacion = body.observacion
    if body.referencia is not None:
        salida.referencia = body.referencia

    db.commit()
    _registrar_audit(db, tenant_id, usuario_id, "editar", "salidas", salida_id, body.model_dump())
    return {"success": True, "data": {}, "message": "Salida actualizada correctamente"}


@router.delete("/salida/{salida_id}")
@limiter.limit("30/hour")
def eliminar_salida(
    request: Request,
    salida_id: int,
    payload: dict = Depends(require_role("admin", "logistica")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    salida = db.query(Salida).filter(
        Salida.id == salida_id, Salida.tenant_id == tenant_id
    ).first()
    if not salida:
        raise HTTPException(status_code=404, detail="Salida no encontrada")

    _adj_stock(db, tenant_id, salida.producto_id, salida.sede_id, +salida.cantidad)
    _registrar_audit(db, tenant_id, usuario_id, "eliminar", "salidas", salida_id,
                     {"producto_id": salida.producto_id, "cantidad": salida.cantidad})
    db.delete(salida)
    db.commit()
    return {"success": True, "data": {}, "message": "Salida eliminada correctamente"}


@router.put("/transferencia/{transferencia_id}")
@limiter.limit("50/hour")
def editar_transferencia(
    request: Request,
    transferencia_id: int,
    body: TransferenciaUpdateRequest,
    payload: dict = Depends(require_role("admin", "logistica")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    trf = db.query(Transferencia).filter(
        Transferencia.id == transferencia_id, Transferencia.tenant_id == tenant_id
    ).first()
    if not trf:
        raise HTTPException(status_code=404, detail="Transferencia no encontrada")

    if body.cantidad is not None:
        if body.cantidad <= 0:
            raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")
        delta = body.cantidad - trf.cantidad
        if delta != 0:
            # Para aumentar: validar stock en origen
            if delta > 0:
                stock_orig = db.query(Stock).filter(
                    Stock.tenant_id == tenant_id,
                    Stock.producto_id == trf.producto_id,
                    Stock.sede_id == trf.sede_origen_id,
                ).first()
                disponible = stock_orig.cantidad if stock_orig else 0
                if disponible < delta:
                    raise HTTPException(status_code=400,
                        detail=f"Stock insuficiente en sede origen ({disponible} disponibles adicionales)")
            _adj_stock(db, tenant_id, trf.producto_id, trf.sede_origen_id, -delta)
            _adj_stock(db, tenant_id, trf.producto_id, trf.sede_destino_id, +delta)
            trf.cantidad = body.cantidad

    if body.observacion is not None:
        trf.observacion = body.observacion

    db.commit()
    _registrar_audit(db, tenant_id, usuario_id, "editar", "transferencias", transferencia_id, body.model_dump())
    return {"success": True, "data": {}, "message": "Transferencia actualizada correctamente"}


@router.delete("/transferencia/{transferencia_id}")
@limiter.limit("30/hour")
def eliminar_transferencia(
    request: Request,
    transferencia_id: int,
    payload: dict = Depends(require_role("admin", "logistica")),
    db: Session = Depends(get_db_dep),
):
    tenant_id  = payload["tenant_id"]
    usuario_id = payload["user_id"]

    trf = db.query(Transferencia).filter(
        Transferencia.id == transferencia_id, Transferencia.tenant_id == tenant_id
    ).first()
    if not trf:
        raise HTTPException(status_code=404, detail="Transferencia no encontrada")

    # Revertir el movimiento de stock
    _adj_stock(db, tenant_id, trf.producto_id, trf.sede_destino_id, -trf.cantidad)
    _adj_stock(db, tenant_id, trf.producto_id, trf.sede_origen_id,  +trf.cantidad)
    _registrar_audit(db, tenant_id, usuario_id, "eliminar", "transferencias", transferencia_id,
                     {"producto_id": trf.producto_id, "cantidad": trf.cantidad})
    db.delete(trf)
    db.commit()
    return {"success": True, "data": {}, "message": "Transferencia eliminada correctamente"}


@router.get("/lista")
def listar_movimientos(
    tipo:        Optional[str] = None,   # entrada | salida | transferencia
    sede_id:     Optional[int] = None,
    producto_id: Optional[int] = None,
    fecha_desde: Optional[str] = None,
    fecha_hasta: Optional[str] = None,
    page:        int = 1,
    payload: dict = Depends(require_role("admin", "logistica", "operador")),
    db: Session = Depends(get_db_dep),
):
    tenant_id = payload["tenant_id"]
    per_page  = 50
    offset    = (page - 1) * per_page

    rows = []
    total = 0

    if tipo in (None, "entrada"):
        q_count = """SELECT COUNT(*) as cnt FROM entradas WHERE tenant_id = :tenant_id
                     AND (:sede_id IS NULL OR sede_id = :sede_id)
                     AND (:producto_id IS NULL OR producto_id = :producto_id)
                     AND (:fecha_desde IS NULL OR fecha >= CAST(:fecha_desde AS timestamp))
                     AND (:fecha_hasta IS NULL OR fecha <= CAST(:fecha_hasta AS timestamp))"""
        count_result = db.execute(text(q_count), {
            "tenant_id": tenant_id, "sede_id": sede_id,
            "producto_id": producto_id, "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta,
        }).scalar() or 0
        if tipo == "entrada":
            total = count_result

        q = """
            SELECT e.id, 'entrada' AS tipo, e.fecha, p.nombre AS producto,
                   e.cantidad, COALESCE(pv.nombre, '') AS proveedor, s.nombre AS sede, e.observacion, e.created_at,
                   l.lote_codigo, e.sede_id, e.producto_id, e.proveedor_id, e.precio_unit,
                   e.referencia
            FROM entradas e
            JOIN productos p ON p.id = e.producto_id
            LEFT JOIN proveedores pv ON pv.id = e.proveedor_id
            LEFT JOIN sedes s ON s.id = e.sede_id
            LEFT JOIN lotes l ON l.entrada_id = e.id
            WHERE e.tenant_id = :tenant_id
              AND (:sede_id IS NULL OR e.sede_id = :sede_id)
              AND (:producto_id IS NULL OR e.producto_id = :producto_id)
              AND (:fecha_desde IS NULL OR e.fecha >= CAST(:fecha_desde AS timestamp))
              AND (:fecha_hasta IS NULL OR e.fecha <= CAST(:fecha_hasta AS timestamp))
            ORDER BY e.fecha DESC
        """ + (f" LIMIT {per_page} OFFSET {offset}" if tipo == "entrada" else "")
        result = db.execute(text(q), {
            "tenant_id": tenant_id, "sede_id": sede_id,
            "producto_id": producto_id, "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta,
        }).mappings().all()
        rows.extend([dict(r) for r in result])

    if tipo in (None, "salida"):
        q_count = """SELECT COUNT(*) as cnt FROM salidas WHERE tenant_id = :tenant_id
                     AND (:sede_id IS NULL OR sede_id = :sede_id)
                     AND (:producto_id IS NULL OR producto_id = :producto_id)
                     AND (:fecha_desde IS NULL OR fecha >= CAST(:fecha_desde AS timestamp))
                     AND (:fecha_hasta IS NULL OR fecha <= CAST(:fecha_hasta AS timestamp))"""
        count_result = db.execute(text(q_count), {
            "tenant_id": tenant_id, "sede_id": sede_id,
            "producto_id": producto_id, "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta,
        }).scalar() or 0
        if tipo == "salida":
            total = count_result

        q = """
            SELECT s.id, 'salida' AS tipo, s.fecha, p.nombre AS producto,
                   s.cantidad, COALESCE(c.nombre, '') AS cliente,
                   se.nombre AS sede, s.observacion, s.created_at,
                   s.sede_id, s.producto_id, s.precio_unit, s.referencia
            FROM salidas s
            JOIN productos p ON p.id = s.producto_id
            LEFT JOIN sedes se ON se.id = s.sede_id
            LEFT JOIN clientes c ON c.id = s.cliente_id
            WHERE s.tenant_id = :tenant_id
              AND (:sede_id IS NULL OR s.sede_id = :sede_id)
              AND (:producto_id IS NULL OR s.producto_id = :producto_id)
              AND (:fecha_desde IS NULL OR s.fecha >= CAST(:fecha_desde AS timestamp))
              AND (:fecha_hasta IS NULL OR s.fecha <= CAST(:fecha_hasta AS timestamp))
            ORDER BY s.fecha DESC
        """ + (f" LIMIT {per_page} OFFSET {offset}" if tipo == "salida" else "")
        result = db.execute(text(q), {
            "tenant_id": tenant_id, "sede_id": sede_id,
            "producto_id": producto_id, "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta,
        }).mappings().all()
        rows.extend([dict(r) for r in result])

    if tipo in (None, "transferencia"):
        q_count = """SELECT COUNT(*) as cnt FROM transferencias WHERE tenant_id = :tenant_id
                     AND (:sede_id IS NULL OR sede_origen_id = :sede_id OR sede_destino_id = :sede_id)
                     AND (:producto_id IS NULL OR producto_id = :producto_id)
                     AND (:fecha_desde IS NULL OR fecha >= CAST(:fecha_desde AS timestamp))
                     AND (:fecha_hasta IS NULL OR fecha <= CAST(:fecha_hasta AS timestamp))"""
        count_result = db.execute(text(q_count), {
            "tenant_id": tenant_id, "sede_id": sede_id,
            "producto_id": producto_id, "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta,
        }).scalar() or 0
        if tipo == "transferencia":
            total = count_result

        q = """
            SELECT t.id, 'transferencia' AS tipo, t.fecha, p.nombre AS producto,
                   t.cantidad, t.estado,
                   so.nombre AS sede_origen, sd.nombre AS sede_destino,
                   t.observacion, t.created_at,
                   t.sede_origen_id, t.sede_destino_id, t.producto_id
            FROM transferencias t
            JOIN productos p ON p.id = t.producto_id
            JOIN sedes so ON so.id = t.sede_origen_id
            JOIN sedes sd ON sd.id = t.sede_destino_id
            WHERE t.tenant_id = :tenant_id
              AND (:sede_id IS NULL OR t.sede_origen_id = :sede_id OR t.sede_destino_id = :sede_id)
              AND (:producto_id IS NULL OR t.producto_id = :producto_id)
              AND (:fecha_desde IS NULL OR t.fecha >= CAST(:fecha_desde AS timestamp))
              AND (:fecha_hasta IS NULL OR t.fecha <= CAST(:fecha_hasta AS timestamp))
            ORDER BY t.fecha DESC
        """ + (f" LIMIT {per_page} OFFSET {offset}" if tipo == "transferencia" else "")
        result = db.execute(text(q), {
            "tenant_id": tenant_id, "sede_id": sede_id,
            "producto_id": producto_id, "fecha_desde": fecha_desde, "fecha_hasta": fecha_hasta,
        }).mappings().all()
        rows.extend([dict(r) for r in result])

    # Si se pedían múltiples tipos, ordenar y paginar en Python
    if tipo is None:
        rows.sort(key=lambda r: r.get("fecha") or r.get("created_at"), reverse=True)
        total = len(rows)
        paged = rows[offset: offset + per_page]
    else:
        paged = rows

    # Serializar datetimes
    for r in paged:
        for k, v in r.items():
            if isinstance(v, datetime):
                r[k] = v.isoformat()

    return {"success": True, "data": {"items": paged, "total": total, "page": page, "per_page": per_page},
            "message": "OK"}
