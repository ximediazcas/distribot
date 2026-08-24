"""
backend/database/queries.py
Queries SQLAlchemy ORM — reemplaza las queries sqlite3 raw.
Compatible con PostgreSQL (Supabase).
"""

import json
import calendar
from datetime import date, datetime, time
from sqlalchemy import func, case, text

from backend.database.connection import db_session
from backend.database.models import Producto, Stock, Entrada, Salida, ChatLog, Sede, Categoria, Proveedor, Cliente


def _dt_start(d: str) -> datetime:
    """'2026-03-01' → datetime(2026, 3, 1, 0, 0, 0) — inicio del día."""
    return datetime.fromisoformat(d)


def _dt_end(d: str) -> datetime:
    """'2026-03-01' → datetime(2026, 3, 1, 23, 59, 59, 999999) — fin del día."""
    return datetime.fromisoformat(d).replace(hour=23, minute=59, second=59, microsecond=999999)


# ── STOCK ─────────────────────────────────────────────────────────

def _build_stock_query(db, tenant_id: str, categoria: str = None, nombre: str = None, sede_id: int = None):
    """Construye la query de stock sin ejecutarla. Usada por get_stock y get_stock_paginado."""
    q = (
        db.query(
            Sede.nombre.label("almacen"),
            Producto.codigo,
            Producto.nombre,
            func.coalesce(Categoria.nombre, "").label("categoria"),
            Producto.unidad,
            Stock.cantidad,
            Producto.stock_min,
            Producto.precio_venta,
            case(
                (Stock.cantidad == 0,                   "SIN STOCK"),
                (Stock.cantidad <= Producto.stock_min,  "STOCK BAJO"),
                else_="OK",
            ).label("estado"),
            case(
                (Stock.cantidad <= Producto.stock_min, 1),
                else_=0,
            ).label("bajo_minimo"),
            Stock.fecha_actualizacion,
            Stock.sede_id,
        )
        .join(Stock, Stock.producto_id == Producto.id)
        .join(Sede, (Sede.id == Stock.sede_id) & (Sede.tenant_id == tenant_id))
        .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
        .filter(
            Stock.tenant_id == tenant_id,
            Producto.activo,
            Sede.activo,
        )
    )
    if sede_id is not None:
        q = q.filter(Stock.sede_id == sede_id)
    if categoria:
        q = q.filter(func.lower(Categoria.nombre) == categoria.lower())
    if nombre:
        q = q.filter(func.lower(Producto.nombre).contains(nombre.lower()))
    return q


def get_stock(tenant_id: str, categoria: str = None, nombre: str = None, sede_id: int = None):
    with db_session() as db:
        q = _build_stock_query(db, tenant_id, categoria, nombre, sede_id)
        rows = q.order_by(Sede.nombre, Categoria.nombre, Producto.nombre).all()
        return [row._asdict() for row in rows]


def get_stock_paginado(tenant_id: str, categoria: str = None, nombre: str = None, sede_id: int = None,
                       page: int = 1, per_page: int = 50, offset: int = 0):
    with db_session() as db:
        q = _build_stock_query(db, tenant_id, categoria, nombre, sede_id)
        total = q.count()
        rows = q.order_by(Sede.nombre, Categoria.nombre, Producto.nombre).offset(offset).limit(per_page).all()
        return {
            "success": True,
            "data": {
                "items": [row._asdict() for row in rows],
                "total": total,
                "page": page,
                "per_page": per_page,
            },
            "message": "OK",
        }


def get_categorias_activas(tenant_id: str) -> list[str]:
    """Devuelve nombres de categorías con productos activos, ordenadas alfabéticamente.
    Usa DISTINCT directo — sin traer todo el stock a Python."""
    with db_session() as db:
        rows = (
            db.query(Categoria.nombre)
            .join(Producto, Producto.categoria_id == Categoria.id)
            .filter(
                Categoria.tenant_id == tenant_id,
                Producto.tenant_id  == tenant_id,
                Producto.activo,
            )
            .distinct()
            .all()
        )
        return sorted([r[0] for r in rows if r[0]])


def get_stock_global(db, tenant_id: str):
    """Stock sin sede asignada (sede_id IS NULL) — nivel empresa."""
    return _build_stock_query(db, tenant_id).filter(Stock.sede_id.is_(None)).all()


def get_stock_por_sede(db, tenant_id: str, sede_id: int):
    """Stock de una sede específica."""
    return _build_stock_query(db, tenant_id, sede_id=sede_id).all()


def get_resumen(tenant_id: str, sede_id: int = None):
    with db_session() as db:
        stock_q = db.query(func.coalesce(func.sum(Stock.cantidad), 0)).filter(Stock.tenant_id == tenant_id)
        alerta_q = (
            db.query(func.count()).select_from(Stock)
            .join(Producto, Producto.id == Stock.producto_id)
            .filter(Stock.tenant_id == tenant_id, Stock.cantidad <= Producto.stock_min, Producto.activo)
        )
        today_start = datetime.combine(date.today(), time.min)
        today_end   = datetime.combine(date.today(), time.max)
        ent_q = db.query(func.coalesce(func.sum(Entrada.cantidad), 0)).filter(
            Entrada.tenant_id == tenant_id,
            Entrada.fecha >= today_start, Entrada.fecha <= today_end)
        sal_q = db.query(func.coalesce(func.sum(Salida.cantidad), 0)).filter(
            Salida.tenant_id == tenant_id,
            Salida.fecha >= today_start, Salida.fecha <= today_end)

        if sede_id is not None:
            stock_q  = stock_q.filter(Stock.sede_id == sede_id)
            alerta_q = alerta_q.filter(Stock.sede_id == sede_id)
            ent_q    = ent_q.filter(Entrada.sede_id == sede_id)
            sal_q    = sal_q.filter(Salida.sede_id == sede_id)

        return {
            "stock_total":   int(stock_q.scalar()),
            "alertas_stock": int(alerta_q.scalar()),
            "entradas_hoy":  int(ent_q.scalar()),
            "salidas_hoy":   int(sal_q.scalar()),
        }


# ── MOVIMIENTOS ───────────────────────────────────────────────────

def _get_movimientos(model_class, join_model, join_attr, join_label, tenant_id,
                     fecha_desde=None, fecha_hasta=None, producto=None,
                     filter_extra_param=None, filter_extra_value=None, sede_id=None,
                     limit=500, offset=0):
    """Plantilla interna para construir queries de Entrada o Salida.

    Args:
        model_class: Entrada o Salida
        join_model: Proveedor o Cliente
        join_attr: nombre del atributo FK en model_class (ej. 'proveedor_id')
        join_label: label para el join (ej. 'proveedor' o 'cliente')
        filter_extra_param: columna a filtrar (join_model o Categoria)
        filter_extra_value: valor a filtrar
    """
    with db_session() as db:
        q = (
            db.query(
                model_class.id,
                Producto.nombre.label("producto"),
                func.coalesce(Categoria.nombre, "").label("categoria"),
                Producto.unidad,
                model_class.cantidad,
                func.coalesce(join_model.nombre, "").label(join_label),
                model_class.precio_unit,
                model_class.fecha,
            )
            .join(Producto, Producto.id == model_class.producto_id)
            .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
            .outerjoin(join_model, join_model.id == getattr(model_class, join_attr))
            .filter(model_class.tenant_id == tenant_id)
        )
        if fecha_desde:
            q = q.filter(model_class.fecha >= _dt_start(fecha_desde))
        if fecha_hasta:
            q = q.filter(model_class.fecha <= _dt_end(fecha_hasta))
        if producto:
            q = q.filter(func.lower(Producto.nombre).contains(producto.lower()))
        if filter_extra_param is not None and filter_extra_value is not None:
            q = q.filter(func.lower(filter_extra_param).contains(filter_extra_value.lower()))
        if sede_id is not None:
            q = q.filter(model_class.sede_id == sede_id)
        total = q.count()
        rows = q.order_by(model_class.fecha.desc()).offset(offset).limit(limit).all()
        return {"total": total, "offset": offset, "limit": limit,
                "items": [row._asdict() for row in rows]}


def get_entradas(tenant_id, fecha_desde=None, fecha_hasta=None,
                 producto=None, categoria=None, sede_id=None, limit=500, offset=0):
    return _get_movimientos(
        Entrada, Proveedor, "proveedor_id", "proveedor",
        tenant_id=tenant_id, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta,
        producto=producto, filter_extra_param=Categoria.nombre if categoria else None,
        filter_extra_value=categoria, sede_id=sede_id, limit=limit, offset=offset
    )


def get_salidas(tenant_id, fecha_desde=None, fecha_hasta=None,
                producto=None, cliente=None, sede_id=None, limit=500, offset=0):
    return _get_movimientos(
        Salida, Cliente, "cliente_id", "cliente",
        tenant_id=tenant_id, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta,
        producto=producto, filter_extra_param=Cliente.nombre if cliente else None,
        filter_extra_value=cliente, sede_id=sede_id, limit=limit, offset=offset
    )


def get_top_productos(tenant_id, tipo="salidas", limite=10, mes=None):
    with db_session() as db:
        Model = Salida if tipo == "salidas" else Entrada
        q = (
            db.query(
                Producto.nombre,
                func.coalesce(Categoria.nombre, "").label("categoria"),
                func.sum(Model.cantidad).label("total"),
            )
            .join(Producto, Producto.id == Model.producto_id)
            .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
            .filter(Model.tenant_id == tenant_id)
        )
        if mes:
            year, month = map(int, mes.split("-"))
            last_day = calendar.monthrange(year, month)[1]
            q = q.filter(
                Model.fecha >= datetime(year, month, 1),
                Model.fecha <= datetime(year, month, last_day, 23, 59, 59, 999999),
            )
        rows = (
            q.group_by(Producto.nombre, Categoria.nombre)
            .order_by(func.sum(Model.cantidad).desc())
            .limit(limite)
            .all()
        )
        return [row._asdict() for row in rows]


# ── HISTORIAL DE CHAT ─────────────────────────────────────────────

def get_chat_history(tenant_id: str, limit: int = 60):
    with db_session() as db:
        logs = (
            db.query(ChatLog)
            .filter(ChatLog.tenant_id == tenant_id)
            .order_by(ChatLog.created_at.asc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id":         l.id,
                "role":       l.role,
                "content":    l.content,
                "username":   l.username,
                "session_id": l.session_id,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs
        ]


# ── CONTEXTO PARA LA IA ───────────────────────────────────────────

import logging as _logging
_ctx_log = _logging.getLogger("DistriBotCtx")


def _query_safe(db, sql: str, params: dict, label: str) -> list:
    """Ejecuta una query; si falla, loguea el error y retorna lista vacía."""
    try:
        # Cada query en su propio savepoint para no contaminar la sesión
        return db.execute(text(sql), params).mappings().all()
    except Exception as e:
        _ctx_log.error(f"[ctx:{label}] {e}")
        db.rollback()
        return []


def _ctx_stock(db, tid: str) -> list:
    return _query_safe(db, """
        SELECT p.nombre, COALESCE(c.nombre, '') AS categoria, p.unidad, s.cantidad, p.stock_min,
               p.precio_compra, p.precio_venta,
               CASE WHEN s.cantidad <= p.stock_min THEN 'BAJO MINIMO' ELSE 'OK' END AS estado
        FROM stock s
        JOIN productos p ON p.id = s.producto_id
        LEFT JOIN categorias c ON c.id = p.categoria_id
        WHERE s.tenant_id = :tid AND p.activo = true
        ORDER BY c.nombre, p.nombre
    """, {"tid": tid}, "stock")


def _ctx_movement_summary(db, tid: str, table_name: str, value_col: str) -> list:
    """Plantilla interna para resumen diario de entradas/salidas.

    Args:
        table_name: 'entradas' o 'salidas'
        value_col: 'total_compra' o 'total_venta'
    """
    return _query_safe(db, f"""
        SELECT DATE(fecha) AS dia,
               COUNT(*)        AS registros,
               SUM(cantidad)   AS cantidad_total,
               ROUND(SUM(cantidad * COALESCE(precio_unit::NUMERIC, 0)), 2) AS {value_col}
        FROM {table_name}
        WHERE tenant_id = :tid
          AND fecha >= NOW() - INTERVAL '30 days'
        GROUP BY DATE(fecha)
        ORDER BY dia DESC
    """, {"tid": tid}, f"{table_name}_resumen")


def _ctx_entradas(db, tid: str) -> tuple[list, list]:
    resumen = _ctx_movement_summary(db, tid, 'entradas', 'total_compra')
    detalle = _query_safe(db, """
        SELECT p.nombre, COALESCE(c.nombre, '') AS categoria, e.cantidad,
               COALESCE(pv.nombre, '') AS proveedor,
               e.precio_unit,
               (e.cantidad * COALESCE(e.precio_unit::NUMERIC, 0)) AS total_compra,
               e.fecha
        FROM entradas e
        JOIN productos p ON p.id = e.producto_id
        LEFT JOIN categorias c ON c.id = p.categoria_id
        LEFT JOIN proveedores pv ON pv.id = e.proveedor_id
        WHERE e.tenant_id = :tid
        ORDER BY e.fecha DESC LIMIT 15
    """, {"tid": tid}, "entradas")
    return resumen, detalle


def _ctx_salidas(db, tid: str) -> tuple[list, list]:
    resumen = _ctx_movement_summary(db, tid, 'salidas', 'total_venta')
    detalle = _query_safe(db, """
        SELECT p.nombre, COALESCE(c.nombre, '') AS categoria, s.cantidad,
               COALESCE(cl.nombre, '') AS cliente,
               s.precio_unit,
               (s.cantidad * COALESCE(s.precio_unit::NUMERIC, 0)) AS total_venta,
               s.fecha
        FROM salidas s
        JOIN productos p ON p.id = s.producto_id
        LEFT JOIN categorias c ON c.id = p.categoria_id
        LEFT JOIN clientes cl ON cl.id = s.cliente_id
        WHERE s.tenant_id = :tid
        ORDER BY s.fecha DESC LIMIT 15
    """, {"tid": tid}, "salidas")
    return resumen, detalle


def _ctx_lotes(db, tid: str) -> list:
    return _query_safe(db, """
        SELECT p.nombre, COALESCE(c.nombre, '') AS categoria, l.cantidad, l.lote_codigo, l.fecha_venc
        FROM lotes l
        JOIN productos p ON p.id = l.producto_id
        LEFT JOIN categorias c ON c.id = p.categoria_id
        WHERE l.tenant_id = :tid AND l.activo = true
          AND l.fecha_venc IS NOT NULL
        ORDER BY l.fecha_venc ASC LIMIT 30
    """, {"tid": tid}, "lotes")


def get_ai_context(tenant_id: str) -> str:
    with db_session() as db:
        stock                         = _ctx_stock(db, tenant_id)
        entradas_resumen, entradas    = _ctx_entradas(db, tenant_id)
        salidas_resumen,  salidas     = _ctx_salidas(db, tenant_id)
        lotes                         = _ctx_lotes(db, tenant_id)

        _j = lambda rows: json.dumps([dict(r) for r in rows], ensure_ascii=False, default=str)
        return f"""
STOCK ACTUAL (incluye precio_compra y precio_venta en S/):
{_j(stock)}

RESUMEN DIARIO ENTRADAS (últimos 30 días — usa esto para rangos de fechas):
{_j(entradas_resumen)}

DETALLE ENTRADAS RECIENTES (últimos 15 registros individuales):
{_j(entradas)}

RESUMEN DIARIO SALIDAS (últimos 30 días — usa esto para rangos de fechas):
{_j(salidas_resumen)}

DETALLE SALIDAS RECIENTES (últimos 15 registros individuales):
{_j(salidas)}

LOTES CON FECHA DE VENCIMIENTO (próximos a vencer primero):
{_j(lotes)}
"""
