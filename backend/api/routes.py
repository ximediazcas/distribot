import calendar
from datetime import date, datetime, time, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, text

from pydantic import BaseModel, Field
from typing import Optional

from backend.api.controllers.chat_controller import router as chat_router
from backend.api.routes_auth import require_jwt
from backend.database import queries
from backend.database.connection import get_db_dep
from backend.database.models import Entrada, Salida, Producto, Lote, Transferencia, Sede, Proveedor, Stock, ProveedorProducto, Categoria

api_router = APIRouter()

# ── Chat ──────────────────────────────────────────────────────────
api_router.include_router(chat_router, prefix="/chat", tags=["Chat IA"])

# ── Sedes (para el chatbot) ────────────────────────────────────────
@api_router.get("/sedes", tags=["Sedes"])
def get_sedes_tenant(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    """Lista sedes activas del tenant autenticado."""
    sedes = (
        db.query(Sede.id, Sede.nombre, Sede.direccion)
        .filter(Sede.tenant_id == payload["tenant_id"], Sede.activo)
        .order_by(Sede.id)
        .all()
    )
    return [{"id": s.id, "nombre": s.nombre, "direccion": s.direccion} for s in sedes]

# ── Stock ─────────────────────────────────────────────────────────
@api_router.get("/stock", tags=["Stock"])
def get_stock(categoria: str = None, nombre: str = None, sede_id: int = None,
              page: int = 1, payload: dict = Depends(require_jwt)):
    per_page = 50
    offset = (page - 1) * per_page
    return queries.get_stock_paginado(payload["tenant_id"], categoria, nombre, sede_id, page, per_page, offset)

@api_router.get("/stock/resumen", tags=["Stock"])
def get_resumen(sede_id: int = None, payload: dict = Depends(require_jwt)):
    return queries.get_resumen(payload["tenant_id"], sede_id)

@api_router.get("/stock/alertas", tags=["Stock"])
def get_alertas(payload: dict = Depends(require_jwt)):
    stock = queries.get_stock(payload["tenant_id"])
    return [s for s in stock if s["bajo_minimo"]]

@api_router.get("/stock/categorias", tags=["Stock"])
def get_categorias(payload: dict = Depends(require_jwt)):
    return queries.get_categorias_activas(payload["tenant_id"])

# ── Movimientos ───────────────────────────────────────────────────
@api_router.get("/movimientos/entradas", tags=["Movimientos"])
def get_entradas(
    fecha_desde: str = None, fecha_hasta: str = None,
    producto: str = None, categoria: str = None,
    sede_id: int = None, limit: int = 500, offset: int = 0,
    payload: dict = Depends(require_jwt),
):
    return queries.get_entradas(
        payload["tenant_id"], fecha_desde, fecha_hasta, producto, categoria, sede_id, limit, offset
    )

@api_router.get("/movimientos/salidas", tags=["Movimientos"])
def get_salidas(
    fecha_desde: str = None, fecha_hasta: str = None,
    producto: str = None, cliente: str = None,
    sede_id: int = None, limit: int = 500, offset: int = 0,
    payload: dict = Depends(require_jwt),
):
    return queries.get_salidas(
        payload["tenant_id"], fecha_desde, fecha_hasta, producto, cliente, sede_id, limit, offset
    )

@api_router.get("/movimientos/top", tags=["Movimientos"])
def get_top(
    tipo: str = "salidas", limite: int = 10, mes: str = None,
    payload: dict = Depends(require_jwt),
):
    return queries.get_top_productos(payload["tenant_id"], tipo, limite, mes)

# ── Reportes ──────────────────────────────────────────────────────

@api_router.get("/reportes/diario", tags=["Reportes"])
def reporte_diario(fecha: str = None, payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    tenant_id   = payload["tenant_id"]
    target_date = fecha if fecha else date.today().isoformat()
    try:
        d = datetime.fromisoformat(target_date)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Fecha inválida: '{target_date}'. Use formato YYYY-MM-DD.")
    day_start = datetime.combine(d, time.min)
    day_end   = datetime.combine(d, time.max)
    entradas = (
        db.query(
            Producto.nombre,
            func.coalesce(Categoria.nombre, "").label("categoria"),
            func.sum(Entrada.cantidad).label("cantidad"),
            func.coalesce(func.sum(Entrada.precio_unit * Entrada.cantidad), 0).label("valor_total"),
        )
        .join(Producto, Producto.id == Entrada.producto_id)
        .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
        .filter(
            Entrada.tenant_id == tenant_id,
            Entrada.fecha >= day_start, Entrada.fecha <= day_end,
        )
        .group_by(Entrada.producto_id, Producto.nombre, Categoria.nombre)
        .order_by(func.sum(Entrada.cantidad).desc())
        .all()
    )
    salidas = (
        db.query(
            Producto.nombre,
            func.coalesce(Categoria.nombre, "").label("categoria"),
            func.sum(Salida.cantidad).label("cantidad"),
            func.coalesce(func.sum(Salida.precio_unit * Salida.cantidad), 0).label("valor_total"),
        )
        .join(Producto, Producto.id == Salida.producto_id)
        .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
        .filter(
            Salida.tenant_id == tenant_id,
            Salida.fecha >= day_start, Salida.fecha <= day_end,
        )
        .group_by(Salida.producto_id, Producto.nombre, Categoria.nombre)
        .order_by(func.sum(Salida.cantidad).desc())
        .all()
    )
    e_list = [r._asdict() for r in entradas]
    s_list = [r._asdict() for r in salidas]
    for row in e_list:
        row["valor_total"] = float(row["valor_total"] or 0)
    for row in s_list:
        row["valor_total"] = float(row["valor_total"] or 0)
    return {
        "fecha":           target_date,
        "entradas":        e_list,
        "salidas":         s_list,
        "total_entradas":  sum(r["cantidad"] for r in e_list),
        "total_salidas":   sum(r["cantidad"] for r in s_list),
        "valor_entradas":  sum(r["valor_total"] for r in e_list),
        "valor_salidas":   sum(r["valor_total"] for r in s_list),
    }


@api_router.get("/reportes/mensual", tags=["Reportes"])
def reporte_mensual(
    mes: str = None,
    fecha_desde: str = None,
    fecha_hasta: str = None,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    tenant_id = payload["tenant_id"]
    # Rango explícito tiene prioridad sobre mes
    if fecha_desde and fecha_hasta:
        try:
            rng_start = datetime.fromisoformat(fecha_desde)
            rng_end   = datetime.fromisoformat(fecha_hasta).replace(hour=23, minute=59, second=59, microsecond=999999)
        except ValueError:
            raise HTTPException(status_code=400, detail="Fechas inválidas. Use formato YYYY-MM-DD.")
        label = f"{fecha_desde} → {fecha_hasta}"
        e_filter = [
            Entrada.tenant_id == tenant_id,
            Entrada.fecha >= rng_start, Entrada.fecha <= rng_end,
        ]
        s_filter = [
            Salida.tenant_id == tenant_id,
            Salida.fecha >= rng_start, Salida.fecha <= rng_end,
        ]
    else:
        target_mes = mes if mes else date.today().strftime("%Y-%m")
        label = target_mes
        year, month = map(int, target_mes.split("-"))
        last_day = calendar.monthrange(year, month)[1]
        mes_start = datetime(year, month, 1)
        mes_end   = datetime(year, month, last_day, 23, 59, 59, 999999)
        e_filter = [
            Entrada.tenant_id == tenant_id,
            Entrada.fecha >= mes_start, Entrada.fecha <= mes_end,
        ]
        s_filter = [
            Salida.tenant_id == tenant_id,
            Salida.fecha >= mes_start, Salida.fecha <= mes_end,
        ]

    entradas = (
        db.query(
            func.coalesce(Categoria.nombre, "").label("categoria"),
            func.sum(Entrada.cantidad).label("total"),
            func.coalesce(func.sum(Entrada.precio_unit * Entrada.cantidad), 0).label("valor_total"),
        )
        .join(Producto, Producto.id == Entrada.producto_id)
        .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
        .filter(*e_filter)
        .group_by(Categoria.nombre)
        .order_by(func.sum(Entrada.cantidad).desc())
        .all()
    )
    salidas = (
        db.query(
            func.coalesce(Categoria.nombre, "").label("categoria"),
            func.sum(Salida.cantidad).label("total"),
            func.coalesce(func.sum(Salida.precio_unit * Salida.cantidad), 0).label("valor_total"),
        )
        .join(Producto, Producto.id == Salida.producto_id)
        .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
        .filter(*s_filter)
        .group_by(Categoria.nombre)
        .order_by(func.sum(Salida.cantidad).desc())
        .all()
    )
    e_list = [r._asdict() for r in entradas]
    s_list = [r._asdict() for r in salidas]
    for row in e_list:
        row["valor_total"] = float(row["valor_total"] or 0)
    for row in s_list:
        row["valor_total"] = float(row["valor_total"] or 0)
    return {
        "mes":                    label,
        "entradas_por_categoria": e_list,
        "salidas_por_categoria":  s_list,
        "valor_entradas":         sum(r["valor_total"] for r in e_list),
        "valor_salidas":          sum(r["valor_total"] for r in s_list),
    }


@api_router.get("/chat/history", tags=["Chat IA"])
def get_chat_history(limit: int = 60, payload: dict = Depends(require_jwt)):
    """Retorna los últimos N mensajes del historial de chat del tenant."""
    return queries.get_chat_history(payload["tenant_id"], limit)


# ── Lotes / Vencimientos ───────────────────────────────────────────

@api_router.get("/lotes/vencimientos", tags=["Lotes"])
def get_vencimientos(
    dias: int = 30,
    sede_id: int = None,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    """
    Retorna lotes activos que vencen en los próximos `dias` días.
    dias=0 → lotes ya vencidos.
    """
    tenant_id = payload["tenant_id"]
    ahora  = datetime.now(timezone.utc)
    limite = ahora + timedelta(days=dias)
    q = (
        db.query(
            Lote.id,
            Lote.lote_codigo,
            Lote.cantidad,
            Lote.fecha_venc,
            Producto.nombre.label("producto"),
            func.coalesce(Categoria.nombre, "").label("categoria"),
            Producto.unidad,
            Lote.sede_id,
        )
        .join(Producto, Producto.id == Lote.producto_id)
        .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
        .filter(
            Lote.tenant_id == tenant_id,
            Lote.activo,
            Lote.fecha_venc is not None,
            Lote.fecha_venc <= limite,
        )
    )
    if sede_id is not None:
        q = q.filter(Lote.sede_id == sede_id)
    rows = q.order_by(Lote.fecha_venc).all()
    return [r._asdict() for r in rows]


@api_router.get("/lotes", tags=["Lotes"])
def get_lotes(
    producto_id: int = None,
    sede_id: int = None,
    search: str = None,
    solo_activos: bool = True,
    page: int = 1,
    per_page: int = 50,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    """Lista paginada de lotes del tenant, opcionalmente filtrados por producto/sede/texto."""
    tenant_id = payload["tenant_id"]
    per_page = min(per_page, 200)

    q = (
        db.query(
            Lote.id,
            Lote.lote_codigo,
            Lote.cantidad,
            Lote.fecha_venc,
            Lote.activo,
            Lote.created_at,
            Lote.sede_id,
            Lote.entrada_id,
            Producto.nombre.label("producto"),
            func.coalesce(Categoria.nombre, "").label("categoria"),
            Producto.unidad,
        )
        .join(Producto, Producto.id == Lote.producto_id)
        .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
        .filter(Lote.tenant_id == tenant_id)
    )
    if solo_activos:
        q = q.filter(Lote.activo)
    if producto_id is not None:
        q = q.filter(Lote.producto_id == producto_id)
    if sede_id is not None:
        q = q.filter(Lote.sede_id == sede_id)
    if search:
        term = f"%{search.strip().lower()}%"
        q = q.filter(or_(
            func.lower(Lote.lote_codigo).like(term),
            func.lower(Producto.nombre).like(term),
        ))

    total = q.count()
    rows = q.order_by(Lote.fecha_venc.asc().nullslast(), Producto.nombre).offset((page - 1) * per_page).limit(per_page).all()

    return {
        "success": True,
        "data": {
            "items": [r._asdict() for r in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) // per_page,
        },
        "message": "OK",
    }


# ── Transferencias entre sedes ────────────────────────────────────

@api_router.get("/transferencias", tags=["Transferencias"])
def get_transferencias(
    sede_id: int = None,
    sede_origen_id: int = None,
    sede_destino_id: int = None,
    search: str = None,
    fecha_desde: str = None,
    fecha_hasta: str = None,
    page: int = 1,
    per_page: int = 50,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    """Lista paginada de transferencias, filtrable por sede, texto y fechas.

    Tres filtros de sede, distintos a propósito:
      - sede_id: origen O destino (la sede aparece en el movimiento, sea cual sea
        el sentido). Lo usa el panel antiguo; se mantiene por compatibilidad.
      - sede_origen_id / sede_destino_id: un extremo concreto. Son los que usa el
        dashboard, porque con sede_id no se distingue lo que sale de lo que entra.
    """
    tenant_id = payload["tenant_id"]
    per_page = min(per_page, 200)
    from sqlalchemy.orm import aliased
    from backend.database.models import Sede
    SedeOrigen  = aliased(Sede, name="sede_origen")
    SedeDestino = aliased(Sede, name="sede_destino")
    q = (
        db.query(
            Transferencia.id,
            Transferencia.cantidad,
            Transferencia.fecha,
            Transferencia.estado,
            Transferencia.observacion,
            SedeOrigen.nombre.label("sede_origen"),
            SedeDestino.nombre.label("sede_destino"),
            Producto.nombre.label("producto"),
            func.coalesce(Categoria.nombre, "").label("categoria"),
            Producto.unidad,
        )
        .join(SedeOrigen,  SedeOrigen.id  == Transferencia.sede_origen_id)
        .join(SedeDestino, SedeDestino.id == Transferencia.sede_destino_id)
        .join(Producto,    Producto.id    == Transferencia.producto_id)
        .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
        .filter(Transferencia.tenant_id == tenant_id)
    )
    if sede_id is not None:
        q = q.filter(
            (Transferencia.sede_origen_id == sede_id) |
            (Transferencia.sede_destino_id == sede_id)
        )
    if sede_origen_id is not None:
        q = q.filter(Transferencia.sede_origen_id == sede_origen_id)
    if sede_destino_id is not None:
        q = q.filter(Transferencia.sede_destino_id == sede_destino_id)
    if search:
        term = f"%{search.strip().lower()}%"
        q = q.filter(func.lower(Producto.nombre).like(term))
    if fecha_desde:
        q = q.filter(Transferencia.fecha >= datetime.fromisoformat(fecha_desde))
    if fecha_hasta:
        q = q.filter(Transferencia.fecha <= datetime.fromisoformat(fecha_hasta).replace(hour=23, minute=59, second=59))
    total = q.count()
    rows  = q.order_by(Transferencia.fecha.desc()).offset((page - 1) * per_page).limit(per_page).all()
    return {
        "success": True,
        "data": {
            "items": [r._asdict() for r in rows],
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) // per_page,
        },
        "message": "OK",
    }


# ── Registrar lote manualmente ─────────────────────────────────────

class LoteCreateRequest(BaseModel):
    producto_id: int
    cantidad:    int
    lote_codigo: str = ""
    fecha_venc:  Optional[str] = None   # ISO string "YYYY-MM-DD"
    sede_id:     Optional[int] = None


@api_router.post("/lotes", tags=["Lotes"], status_code=201)
def crear_lote(body: LoteCreateRequest, payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    """Registra un lote manualmente (sin agente)."""
    tenant_id = payload["tenant_id"]
    producto = db.query(Producto).filter(
        Producto.id == body.producto_id, Producto.tenant_id == tenant_id
    ).first()
    if not producto:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    fecha_venc = None
    if body.fecha_venc:
        fecha_venc = datetime.fromisoformat(body.fecha_venc)

    lote = Lote(
        tenant_id   = tenant_id,
        sede_id     = body.sede_id,
        producto_id = body.producto_id,
        lote_codigo = body.lote_codigo,
        cantidad    = body.cantidad,
        fecha_venc  = fecha_venc,
        activo      = True,
    )
    db.add(lote)
    db.commit()
    db.refresh(lote)
    return {"ok": True, "lote_id": lote.id}


class LoteUpdateRequest(BaseModel):
    activo:     Optional[bool] = None
    cantidad:   Optional[int]  = None
    lote_codigo: Optional[str] = None
    fecha_venc: Optional[str]  = None   # ISO "YYYY-MM-DD" o null para borrar


@api_router.patch("/lotes/{lote_id}", tags=["Lotes"])
def actualizar_lote(lote_id: int, body: LoteUpdateRequest, payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    """Actualiza campos de un lote (desactivar, cambiar cantidad, etc.)."""
    tenant_id = payload["tenant_id"]
    lote = db.query(Lote).filter(Lote.id == lote_id, Lote.tenant_id == tenant_id).first()
    if not lote:
        raise HTTPException(status_code=404, detail="Lote no encontrado")
    if body.activo is not None:
        lote.activo = body.activo
    if body.cantidad is not None:
        lote.cantidad = body.cantidad
    if body.lote_codigo is not None:
        lote.lote_codigo = body.lote_codigo
    if body.fecha_venc is not None:
        lote.fecha_venc = datetime.fromisoformat(body.fecha_venc) if body.fecha_venc else None
    db.commit()
    return {"ok": True}


# ── Crear transferencia entre sedes ────────────────────────────────

class TransferenciaCreateRequest(BaseModel):
    producto_id:     int
    sede_origen_id:  int
    sede_destino_id: int
    cantidad:        int
    observacion:     str = ""


@api_router.post("/transferencias", tags=["Transferencias"], status_code=201)
def crear_transferencia(body: TransferenciaCreateRequest, payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    """Registra una transferencia de stock entre sedes del mismo tenant."""
    tenant_id = payload["tenant_id"]
    if body.sede_origen_id == body.sede_destino_id:
        raise HTTPException(status_code=400, detail="Origen y destino no pueden ser la misma sede")
    if body.cantidad <= 0:
        raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a 0")

    # Validar que ambas sedes pertenecen al tenant
    from backend.database.models import Sede
    for sede_id in (body.sede_origen_id, body.sede_destino_id):
        s = db.query(Sede).filter(Sede.id == sede_id, Sede.tenant_id == tenant_id, Sede.activo).first()
        if not s:
            raise HTTPException(status_code=404, detail=f"Sede {sede_id} no encontrada")

    # Validar producto del tenant
    p = db.query(Producto).filter(Producto.id == body.producto_id, Producto.tenant_id == tenant_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    transferencia = Transferencia(
        tenant_id       = tenant_id,
        sede_origen_id  = body.sede_origen_id,
        sede_destino_id = body.sede_destino_id,
        producto_id     = body.producto_id,
        cantidad        = body.cantidad,
        observacion     = body.observacion,
        estado          = "completada",
        fecha           = datetime.now(timezone.utc),
    )
    db.add(transferencia)
    db.commit()
    db.refresh(transferencia)
    return {"ok": True, "transferencia_id": transferencia.id}


# ── Productos (para dropdowns) ────────────────────────────────────

@api_router.get("/productos", tags=["Productos"])
def get_productos(
    sede_id: int = None,
    solo_con_stock: bool = False,
    page: int = 1,
    per_page: int = 50,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    """Retorna lista paginada de productos activos del tenant.
    Con sede_id + solo_con_stock=true devuelve solo productos con stock > 0 en esa sede.
    """
    tenant_id = payload["tenant_id"]
    per_page = min(per_page, 200)

    if sede_id is not None:
        from sqlalchemy.orm import aliased

        stock_alias = aliased(Stock)
        q = (
            db.query(Producto, stock_alias.cantidad)
            .join(
                stock_alias,
                (stock_alias.producto_id == Producto.id)
                & (stock_alias.sede_id == sede_id)
                & (stock_alias.tenant_id == tenant_id),
            )
            .filter(Producto.tenant_id == tenant_id, Producto.activo)
            .order_by(Producto.nombre)
        )
        if solo_con_stock:
            q = q.filter(stock_alias.cantidad > 0)
        total = q.count()
        rows = q.offset((page - 1) * per_page).limit(per_page).all()
        items = [
            {
                "id": p.id,
                "codigo": p.codigo,
                "nombre": p.nombre,
                "categoria_id": p.categoria_id,
                "unidad": p.unidad,
                "precio_compra": float(p.precio_compra or 0),
                "precio_venta": float(p.precio_venta or 0),
                "stock_min": p.stock_min or 0,
                "cantidad": int(cant) if cant is not None else 0,
            }
            for p, cant in rows
        ]
    else:
        q = db.query(Producto).filter(Producto.tenant_id == tenant_id, Producto.activo)
        total = q.count()
        items = [
            {
                "id": p.id,
                "codigo": p.codigo,
                "nombre": p.nombre,
                "categoria_id": p.categoria_id,
                "unidad": p.unidad,
                "precio_compra": float(p.precio_compra or 0),
                "precio_venta": float(p.precio_venta or 0),
                "stock_min": p.stock_min or 0,
            }
            for p in q.order_by(Producto.nombre).offset((page - 1) * per_page).limit(per_page).all()
        ]

    return {
        "success": True,
        "data": {
            "items": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) // per_page,
        },
        "message": "OK",
    }


# ── Proveedores (para dropdowns) ──────────────────────────────────

@api_router.get("/proveedores", tags=["Proveedores"])
def get_proveedores_list(
    page: int = 1,
    per_page: int = 50,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    """Retorna lista paginada de proveedores activos del tenant con productos vinculados."""
    tenant_id = payload["tenant_id"]
    per_page = min(per_page, 200)

    q = db.query(Proveedor).filter(Proveedor.tenant_id == tenant_id, Proveedor.activo)
    total = q.count()
    proveedores = q.order_by(Proveedor.nombre).offset((page - 1) * per_page).limit(per_page).all()

    # Productos vinculados vía tabla proveedores_productos
    rows = (
        db.query(ProveedorProducto.proveedor_id, Producto.nombre)
        .join(Producto, Producto.id == ProveedorProducto.producto_id)
        .filter(ProveedorProducto.tenant_id == tenant_id)
        .order_by(ProveedorProducto.proveedor_id, Producto.nombre)
        .all()
    )
    prod_por_prov: dict[int, list[str]] = {}
    for proveedor_id, nombre in rows:
        prod_por_prov.setdefault(proveedor_id, []).append(nombre)

    items = [
        {
            "id": p.id,
            "nombre": p.nombre,
            "numero_documento": p.numero_documento,
            "tiempo_entrega_dias": p.tiempo_entrega_dias or 0,
            "rating": float(p.rating or 0),
            "productos": prod_por_prov.get(p.id, []),
        }
        for p in proveedores
    ]

    return {
        "success": True,
        "data": {
            "items": items,
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": (total + per_page - 1) // per_page,
        },
        "message": "OK",
    }


# ── Proveedores con sus productos (para tabla de referencia) ─────

@api_router.get("/proveedores/con-productos", tags=["Proveedores"])
def get_proveedores_con_productos(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    """Retorna proveedores activos con los productos vinculados (vía proveedores_productos)."""
    tenant_id = payload["tenant_id"]

    rows = (
        db.query(ProveedorProducto.proveedor_id, Producto.id, Producto.nombre, Producto.codigo)
        .join(Producto, ProveedorProducto.producto_id == Producto.id)
        .filter(ProveedorProducto.tenant_id == tenant_id)
        .all()
    )

    prod_by_prov: dict[int, list] = {}
    for proveedor_id, prod_id, nombre, codigo in rows:
        prod_by_prov.setdefault(proveedor_id, []).append({"id": prod_id, "nombre": nombre, "codigo": codigo})

    proveedores = (
        db.query(Proveedor)
        .filter(Proveedor.tenant_id == tenant_id, Proveedor.activo)
        .order_by(Proveedor.nombre)
        .all()
    )

    return [
        {
            "id": p.id,
            "nombre": p.nombre,
            "numero_documento": p.numero_documento,
            "tiempo_entrega_dias": p.tiempo_entrega_dias or 0,
            "rating": float(p.rating or 0),
            "productos": prod_by_prov.get(p.id, []),
        }
        for p in proveedores
    ]


# ── Crear Entrada (via Stored Procedure) ──────────────────────────

class EntradaCreateRequest(BaseModel):
    producto_id: int
    cantidad: int = Field(..., gt=0, le=50000, description="Cantidad > 0 y <= 50000")
    sede_id: int
    proveedor_id: int
    precio_unit: float = 0.0
    fecha: Optional[str] = None  # ISO format: "YYYY-MM-DD" o "YYYY-MM-DDTHH:MM:SS"
    observacion: str = ""
    lote_codigo: str = ""
    fecha_venc: Optional[str] = None  # ISO format


@api_router.post("/movimientos/entradas", tags=["Movimientos"], status_code=201)
def crear_entrada(
    body: EntradaCreateRequest,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    """Registra una entrada de inventario llamando al SP sp_registrar_entrada."""
    tenant_id = payload["tenant_id"]

    # Convertir fecha a TIMESTAMP si se proporciona
    fecha = body.fecha if body.fecha else None
    if fecha:
        try:
            fecha_dt = datetime.fromisoformat(fecha)
            fecha = fecha_dt.isoformat()
        except ValueError:
            raise HTTPException(status_code=400, detail="Fecha inválida. Use formato ISO: YYYY-MM-DD o YYYY-MM-DDTHH:MM:SS")

    # Convertir fecha_venc si se proporciona
    fecha_venc = body.fecha_venc if body.fecha_venc else None
    if fecha_venc:
        try:
            fecha_venc_dt = datetime.fromisoformat(fecha_venc)
            fecha_venc = fecha_venc_dt.isoformat()
        except ValueError:
            raise HTTPException(status_code=400, detail="Fecha de vencimiento inválida. Use formato ISO.")

    # Llamar SP
    try:
        result = db.execute(
            text("""
                SELECT sp_registrar_entrada(
                    %(tenant_id)s,
                    %(producto_id)s,
                    %(cantidad)s,
                    %(sede_id)s,
                    %(proveedor_id)s,
                    '',
                    %(precio_unit)s,
                    %(fecha)s::TIMESTAMP,
                    %(observacion)s,
                    %(referencia)s,
                    %(lote_codigo)s,
                    %(fecha_venc)s::TIMESTAMP
                ) AS result
            """),
            {
                "tenant_id": tenant_id,
                "producto_id": body.producto_id,
                "cantidad": body.cantidad,
                "sede_id": body.sede_id,
                "proveedor_id": body.proveedor_id,
                "precio_unit": body.precio_unit,
                "fecha": fecha,
                "observacion": body.observacion,
                "referencia": "",
                "lote_codigo": body.lote_codigo,
                "fecha_venc": fecha_venc,
            }
        )
        row = result.fetchone()
        if row:
            response = row[0]
            if response.get("ok"):
                return {
                    "ok": True,
                    "data": {
                        "entrada_id": response.get("entrada_id"),
                        "lote_id": response.get("lote_id"),
                    }
                }
            else:
                raise HTTPException(status_code=400, detail=response.get("error", "Error al registrar entrada"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al ejecutar SP: {str(e)}")


# ── Crear Salida (via Stored Procedure) ────────────────────────

class SalidaCreateRequest(BaseModel):
    producto_id: int
    cantidad: int = Field(..., gt=0, le=50000, description="Cantidad > 0 y <= 50000")
    sede_id: Optional[int] = None
    cliente_id: Optional[int] = None
    precio_unit: float = 0.0
    fecha: Optional[str] = None  # ISO format
    observacion: str = ""


@api_router.post("/movimientos/salidas", tags=["Movimientos"], status_code=201)
def crear_salida(
    body: SalidaCreateRequest,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    """Registra una salida de inventario llamando al SP sp_registrar_salida."""
    tenant_id = payload["tenant_id"]

    # Convertir fecha a TIMESTAMP si se proporciona
    fecha = body.fecha if body.fecha else None
    if fecha:
        try:
            fecha_dt = datetime.fromisoformat(fecha)
            fecha = fecha_dt.isoformat()
        except ValueError:
            raise HTTPException(status_code=400, detail="Fecha inválida. Use formato ISO: YYYY-MM-DD o YYYY-MM-DDTHH:MM:SS")

    # Llamar SP
    try:
        result = db.execute(
            text("""
                SELECT sp_registrar_salida(
                    %(tenant_id)s,
                    %(producto_id)s,
                    %(cantidad)s,
                    %(sede_id)s,
                    %(cliente)s,
                    %(precio_unit)s,
                    %(fecha)s::TIMESTAMP,
                    %(observacion)s,
                    %(referencia)s
                ) AS result
            """),
            {
                "tenant_id": tenant_id,
                "producto_id": body.producto_id,
                "cantidad": body.cantidad,
                "sede_id": body.sede_id,
                "cliente": "",
                "precio_unit": body.precio_unit,
                "fecha": fecha,
                "observacion": body.observacion,
                "referencia": "",
            }
        )
        row = result.fetchone()
        if row:
            response = row[0]
            if response.get("ok"):
                return {
                    "ok": True,
                    "data": {
                        "salida_id": response.get("salida_id"),
                    }
                }
            else:
                raise HTTPException(status_code=400, detail=response.get("error", "Error al registrar salida"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al ejecutar SP: {str(e)}")


# ── Transferencias entre sedes (via Stored Procedure) ───────────────

class TransferenciaCreateRequest(BaseModel):
    producto_id: int
    cantidad: int = Field(..., gt=0, le=50000, description="Cantidad > 0 y <= 50000")
    sede_origen_id: int
    sede_destino_id: int
    observacion: str = ""


@api_router.post("/movimientos/transferencias", tags=["Movimientos"], status_code=201)
def crear_transferencia_sp(
    body: TransferenciaCreateRequest,
    payload: dict = Depends(require_jwt),
    db: Session = Depends(get_db_dep),
):
    """Transferencia de inventario entre sedes llamando al SP sp_transferir_entre_sedes."""
    tenant_id = payload["tenant_id"]

    # Llamar SP
    try:
        result = db.execute(
            text("""
                SELECT sp_transferir_entre_sedes(
                    :tenant_id,
                    :producto_id,
                    :cantidad,
                    :sede_origen_id,
                    :sede_destino_id,
                    :observacion
                ) AS result
            """),
            {
                "tenant_id": tenant_id,
                "producto_id": body.producto_id,
                "cantidad": body.cantidad,
                "sede_origen_id": body.sede_origen_id,
                "sede_destino_id": body.sede_destino_id,
                "observacion": body.observacion,
            }
        )
        row = result.fetchone()
        if row:
            response = row[0]
            if response.get("ok"):
                return {
                    "ok": True,
                    "data": {
                        "transferencia_id": response.get("transferencia_id"),
                    }
                }
            else:
                raise HTTPException(status_code=400, detail=response.get("error", "Error al transferir"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error al ejecutar SP: {str(e)}")