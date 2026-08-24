from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.features.pos.dtos import (
    AbrirSesionDTO,
    CerrarSesionDTO,
    POSVentaResultDTO,
    ProductoPOSDTO,
    ResumenCajaDTO,
    SesionCajaDTO,
    VentaPOSDTO,
)
from backend.features.pos.services import CajaService, VentaPOSService
from backend.middleware.role_guard import require_role

router = APIRouter(prefix="/api/pos", tags=["pos"])

_caja_svc  = CajaService()
_venta_svc = VentaPOSService()

_ROLES_POS = ("admin", "ventas", "operador")


@router.post("/sesiones", response_model=SesionCajaDTO, status_code=201)
def abrir_sesion(
    body:    AbrirSesionDTO,
    payload: dict          = Depends(require_role(*_ROLES_POS)),
    db:      Session       = Depends(get_db_dep),
):
    return _caja_svc.abrir_sesion(db, payload["tenant_id"], body, payload["user_id"])


@router.get("/sesiones/activa", response_model=Optional[SesionCajaDTO])
def get_sesion_activa(
    payload: dict    = Depends(require_role(*_ROLES_POS)),
    db:      Session = Depends(get_db_dep),
):
    return _caja_svc.get_sesion_activa(db, payload["tenant_id"], payload["user_id"])


@router.post("/sesiones/{sesion_id}/cerrar", response_model=SesionCajaDTO)
def cerrar_sesion(
    sesion_id: int,
    body:      CerrarSesionDTO,
    payload:   dict          = Depends(require_role(*_ROLES_POS)),
    db:        Session       = Depends(get_db_dep),
):
    return _caja_svc.cerrar_sesion(
        db, payload["tenant_id"], sesion_id, body, payload["user_id"]
    )


@router.get("/sesiones/{sesion_id}/resumen", response_model=ResumenCajaDTO)
def get_resumen_sesion(
    sesion_id: int,
    payload:   dict    = Depends(require_role(*_ROLES_POS)),
    db:        Session = Depends(get_db_dep),
):
    return _caja_svc.get_resumen(db, payload["tenant_id"], sesion_id)


@router.post("/ventas", response_model=POSVentaResultDTO, status_code=201)
def procesar_venta(
    body:    VentaPOSDTO,
    payload: dict        = Depends(require_role(*_ROLES_POS)),
    db:      Session     = Depends(get_db_dep),
):
    return _venta_svc.procesar_venta(db, payload["tenant_id"], body, payload["user_id"])


@router.get("/ventas/{pos_venta_id}/recibo", response_class=HTMLResponse)
def get_recibo(
    pos_venta_id: int,
    payload:      dict    = Depends(require_role(*_ROLES_POS)),
    db:           Session = Depends(get_db_dep),
):
    html = _venta_svc.get_recibo_html(db, payload["tenant_id"], pos_venta_id)
    return HTMLResponse(content=html)


@router.get("/productos/buscar", response_model=list[ProductoPOSDTO])
def buscar_productos(
    sede_id: int,
    q:       str     = Query(default="", max_length=100),
    payload: dict    = Depends(require_role(*_ROLES_POS)),
    db:      Session = Depends(get_db_dep),
):
    return _venta_svc.buscar_productos(db, payload["tenant_id"], q, sede_id)
