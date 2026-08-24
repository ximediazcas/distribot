from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.features.analytics.dtos import (
    CacheInvalidarResultDTO,
    EstacionalidadDTO,
    ForecastDTO,
    TendenciaDTO,
    TopProductoDTO,
)
from backend.features.analytics.services import AnalyticsService
from backend.limiter import limiter
from backend.middleware.role_guard import require_role

router = APIRouter(prefix="/api/analytics", tags=["analytics"])
_svc = AnalyticsService()

_ROLES = ("admin", "gerencia", "ventas", "finanzas")


@router.get("/forecast", response_model=ForecastDTO)
@limiter.limit("30/minute")
def get_forecast(
    request: Request,
    producto_id: int = Query(..., description="ID del producto a proyectar"),
    periodos: int = Query(3, ge=1, le=12, description="Número de períodos (meses) a proyectar"),
    sede_id: Optional[int] = Query(None, description="Filtrar por sede (null = todas)"),
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_forecast(db, payload["tenant_id"], producto_id, periodos, sede_id)


@router.get("/estacionalidad", response_model=EstacionalidadDTO)
def get_estacionalidad(
    producto_id: int = Query(..., description="ID del producto"),
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_estacionalidad(db, payload["tenant_id"], producto_id)


@router.get("/top-productos", response_model=list[TopProductoDTO])
@limiter.limit("60/minute")
def get_top_productos(
    request: Request,
    criterio: str = Query("volumen", description="volumen | margen | rotacion"),
    n: int = Query(10, ge=1, le=50, description="Cantidad de productos a retornar"),
    fecha_desde: Optional[date] = Query(None),
    fecha_hasta: Optional[date] = Query(None),
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_top_productos(
        db, payload["tenant_id"], criterio, n, fecha_desde, fecha_hasta
    )


@router.get("/tendencia-ventas", response_model=list[TendenciaDTO])
def get_tendencia_ventas(
    granularidad: str = Query("mes", description="dia | semana | mes"),
    fecha_desde: Optional[date] = Query(None),
    fecha_hasta: Optional[date] = Query(None),
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_tendencia_ventas(
        db, payload["tenant_id"], granularidad, fecha_desde, fecha_hasta
    )


@router.post("/cache/invalidar", response_model=CacheInvalidarResultDTO)
def invalidar_cache(
    producto_id: Optional[int] = Query(None, description="Invalidar solo claves de este producto (null = todo el tenant)"),
    payload: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db_dep),
):
    return _svc.invalidar_cache(db, payload["tenant_id"], producto_id)
