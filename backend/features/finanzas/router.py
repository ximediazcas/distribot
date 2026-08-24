from typing import Optional

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.core.dependencies import require_jwt, require_role
from backend.core.responses import ok
from backend.database.connection import get_db_dep
from backend.database.models import TipoDocumento
from backend.limiter import limiter

from .dtos import (
    AnularFacturaDTO,
    FacturaCreateDTO,
    OrdenCreateDTO,
    OrdenEstadoDTO,
    OrdenUpdateDTO,
    PagoCreateDTO,
    ProveedorCreateDTO,
    ProveedorUpdateDTO,
    VincularProductosDTO,
)
from .services import FacturasService, OrdenesService, PagosService, ProveedoresService

router = APIRouter(prefix="/api/finanzas", tags=["finanzas"])

_ROL_FINANZAS   = ("admin", "finanzas")
_ROL_LOGISTICA  = ("admin", "finanzas", "logistica")


# ── Facturas ───────────────────────────────────────────────────────────────────

@router.get("/facturas")
def listar_facturas(
    estado:      Optional[str] = None,
    cliente_id:  Optional[int] = None,
    fecha_desde: Optional[str] = None,
    fecha_hasta: Optional[str] = None,
    page: int = 1,
    payload: dict = Depends(require_role(*_ROL_FINANZAS)),
    db: Session   = Depends(get_db_dep),
):
    svc  = FacturasService(db, payload["tenant_id"])
    return ok(data=svc.listar(estado, cliente_id, fecha_desde, fecha_hasta, page))


@router.post("/facturas")
@limiter.limit("100/hour")
def crear_factura(
    request: Request,
    body: FacturaCreateDTO,
    payload: dict = Depends(require_role(*_ROL_FINANZAS)),
    db: Session   = Depends(get_db_dep),
):
    factura = FacturasService(db, payload["tenant_id"]).crear(body, payload["user_id"])
    return ok(data=factura.model_dump(), message="Factura creada correctamente")


@router.put("/facturas/{factura_id}/anular")
def anular_factura(
    factura_id: int,
    body: AnularFacturaDTO,
    payload: dict = Depends(require_role(*_ROL_FINANZAS)),
    db: Session   = Depends(get_db_dep),
):
    factura = FacturasService(db, payload["tenant_id"]).anular(factura_id, body, payload["user_id"])
    return ok(data=factura.model_dump(), message="Factura anulada")


# ── Pagos ──────────────────────────────────────────────────────────────────────

@router.get("/pagos")
def listar_pagos(
    factura_id:  Optional[int] = None,
    metodo:      Optional[str] = None,
    fecha_desde: Optional[str] = None,
    fecha_hasta: Optional[str] = None,
    page: int = 1,
    payload: dict = Depends(require_role(*_ROL_FINANZAS)),
    db: Session   = Depends(get_db_dep),
):
    svc = PagosService(db, payload["tenant_id"])
    return ok(data=svc.listar(factura_id, metodo, fecha_desde, fecha_hasta, page))


@router.post("/pagos")
@limiter.limit("200/hour")
def registrar_pago(
    request: Request,
    body: PagoCreateDTO,
    payload: dict = Depends(require_role(*_ROL_FINANZAS)),
    db: Session   = Depends(get_db_dep),
):
    pago = PagosService(db, payload["tenant_id"]).registrar(body, payload["user_id"])
    return ok(data=pago.model_dump(), message="Pago registrado correctamente")


# ── Órdenes de compra ─────────────────────────────────────────────────────────

@router.get("/ordenes")
def listar_ordenes(
    estado:       Optional[str] = None,
    proveedor_id: Optional[int] = None,
    fecha_desde:  Optional[str] = None,
    fecha_hasta:  Optional[str] = None,
    page: int = 1,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    svc = OrdenesService(db, payload["tenant_id"])
    return ok(data=svc.listar(estado, proveedor_id, fecha_desde, fecha_hasta, page))


@router.post("/ordenes")
@limiter.limit("50/hour")
def crear_orden(
    request: Request,
    body: OrdenCreateDTO,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    orden = OrdenesService(db, payload["tenant_id"]).crear(body, payload["user_id"])
    return ok(data=orden.model_dump(), message="Orden de compra creada")


@router.put("/ordenes/{orden_id}")
@limiter.limit("50/hour")
def actualizar_orden(
    request: Request,
    orden_id: int,
    body: OrdenUpdateDTO,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    orden = OrdenesService(db, payload["tenant_id"]).actualizar(orden_id, body, payload["user_id"])
    return ok(data=orden.model_dump(), message="Orden actualizada")


@router.put("/ordenes/{orden_id}/estado")
def actualizar_estado_orden(
    orden_id: int,
    body: OrdenEstadoDTO,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    orden = OrdenesService(db, payload["tenant_id"]).actualizar_estado(
        orden_id, body, payload["user_id"], payload.get("rol", "")
    )
    return ok(data=orden.model_dump(), message=f"Estado actualizado a '{body.estado}'")


# ── Proveedores ───────────────────────────────────────────────────────────────

@router.get("/proveedores")
def listar_proveedores(
    nombre:           Optional[str]  = None,
    numero_documento: Optional[str]  = None,
    activo:           Optional[bool] = True,
    page:             int            = 1,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    svc = ProveedoresService(db, payload["tenant_id"])
    return ok(data=svc.listar(nombre, numero_documento, activo, page))


@router.post("/proveedores")
@limiter.limit("20/hour")
def crear_proveedor(
    request: Request,
    body: ProveedorCreateDTO,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    prov = ProveedoresService(db, payload["tenant_id"]).crear(body, payload["user_id"])
    return ok(data=prov.model_dump(), message="Proveedor creado correctamente")


@router.put("/proveedores/{proveedor_id}")
@limiter.limit("50/hour")
def actualizar_proveedor(
    request: Request,
    proveedor_id: int,
    body: ProveedorUpdateDTO,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    prov = ProveedoresService(db, payload["tenant_id"]).actualizar(proveedor_id, body, payload["user_id"])
    return ok(data=prov.model_dump(), message="Proveedor actualizado")


@router.delete("/proveedores/{proveedor_id}")
@limiter.limit("20/hour")
def desactivar_proveedor(
    request: Request,
    proveedor_id: int,
    payload: dict = Depends(require_role(*_ROL_FINANZAS)),
    db: Session   = Depends(get_db_dep),
):
    ProveedoresService(db, payload["tenant_id"]).desactivar(proveedor_id, payload["user_id"])
    return ok(message="Proveedor desactivado correctamente")


@router.get("/proveedores/{proveedor_id}/productos")
def listar_productos_proveedor(
    proveedor_id: int,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    data = ProveedoresService(db, payload["tenant_id"]).listar_productos(proveedor_id)
    return ok(data=data)


@router.post("/proveedores/{proveedor_id}/productos")
@limiter.limit("30/hour")
def vincular_productos_proveedor(
    request: Request,
    proveedor_id: int,
    body: VincularProductosDTO,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    data = ProveedoresService(db, payload["tenant_id"]).vincular_productos(
        proveedor_id, body.producto_ids
    )
    return ok(data=data, message=f"{data['added']} producto(s) vinculado(s)")


@router.delete("/proveedores/{proveedor_id}/productos/{producto_id}")
def desvincular_producto_proveedor(
    proveedor_id: int,
    producto_id:  int,
    payload: dict = Depends(require_role(*_ROL_LOGISTICA)),
    db: Session   = Depends(get_db_dep),
):
    ProveedoresService(db, payload["tenant_id"]).desvincular_producto(proveedor_id, producto_id)
    return ok(message="Producto desvinculado")


# ── Tipos de documento (catálogo global) ──────────────────────────────────────

@router.get("/tipos-documentos")
def listar_tipos_documentos(
    payload: dict = Depends(require_jwt),
    db: Session   = Depends(get_db_dep),
):
    rows = db.query(TipoDocumento).filter(TipoDocumento.activo).order_by(TipoDocumento.nombre).all()
    return ok(data=[{"id": t.id, "nombre": t.nombre} for t in rows])
