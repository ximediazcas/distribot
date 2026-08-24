from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.dtos.common import PagedResponseDTO
from backend.features.compras.dtos import (
    AlertaPrecioDTO,
    AprobarResultDTO,
    AprobarSugerenciasDTO,
    EjecutarReordenResultDTO,
    PrecioHistorialDTO,
    ReordenConfigDTO,
    ReordenConfigUpdateDTO,
    SugerenciaReordenDTO,
)
from backend.features.compras.services import AutoReorderService
from backend.limiter import limiter
from backend.middleware.role_guard import require_role

router = APIRouter(prefix="/api/compras", tags=["compras"])
_svc   = AutoReorderService()
_ROLES = ("admin", "finanzas", "logistica")


@router.get("/sugerencias", response_model=list[SugerenciaReordenDTO])
def get_sugerencias(
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    """Lista productos con stock < stock_min y cantidad sugerida de reorden."""
    return _svc.get_sugerencias(db, payload["tenant_id"])


@router.post("/sugerencias/aprobar", response_model=AprobarResultDTO)
def aprobar_sugerencias(
    body: AprobarSugerenciasDTO,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    """Aprueba sugerencias y crea OrdenCompra en estado pendiente por cada ítem."""
    return _svc.aprobar_sugerencias(db, payload["tenant_id"], payload["user_id"], body.items)


@router.get("/historial-precios", response_model=PagedResponseDTO[PrecioHistorialDTO])
def get_historial_precios(
    producto_id:  Optional[int] = Query(None, description="Filtrar por producto"),
    proveedor_id: Optional[int] = Query(None, description="Filtrar por proveedor"),
    page:         int           = Query(1, ge=1),
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    """Historial de precios pagados por proveedor+producto con variación porcentual."""
    items, total = _svc.get_historial_precios(db, payload["tenant_id"], producto_id, proveedor_id, page)
    return PagedResponseDTO.from_repo(items=items, total=total, page=page, per_page=20)


@router.get("/alertas-precio", response_model=list[AlertaPrecioDTO])
def get_alertas_precio(
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    """Productos cuyo último precio registrado supera el umbral de alerta configurado."""
    return _svc.get_alertas_precio(db, payload["tenant_id"])


@router.get("/config/{producto_id}", response_model=ReordenConfigDTO)
def get_config(
    producto_id: int,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    """Retorna la configuración de reorden automático para el producto."""
    return _svc.get_config(db, payload["tenant_id"], producto_id)


@router.put("/config/{producto_id}", response_model=ReordenConfigDTO)
def update_config(
    producto_id: int,
    body: ReordenConfigUpdateDTO,
    payload: dict = Depends(require_role("admin", "logistica")),
    db: Session = Depends(get_db_dep),
):
    """Crea o actualiza la configuración de reorden automático para el producto."""
    return _svc.update_config(db, payload["tenant_id"], producto_id, body)


@router.post("/ejecutar-reorden", response_model=EjecutarReordenResultDTO)
@limiter.limit("10/hour")
def ejecutar_reorden(
    request: Request,
    payload: dict = Depends(require_role("admin", "logistica")),
    db: Session = Depends(get_db_dep),
):
    """Dispara el reorden automático para todos los productos con auto_reorden=True.
    Sujeto a cooldown de 24h por tenant."""
    return _svc.ejecutar_reorden(db, payload["tenant_id"], payload["user_id"])
