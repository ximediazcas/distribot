from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.dtos.common import PagedResponseDTO
from backend.features.trazabilidad.dtos import (
    LotePublicoDTO,
    LoteTrazabilidadDTO,
    QRRegeneradoDTO,
)
from backend.features.trazabilidad.services import TrazabilidadService
from backend.middleware.role_guard import require_role

router = APIRouter(prefix="/api/trazabilidad", tags=["trazabilidad"])
public_router = APIRouter(prefix="/api/public", tags=["trazabilidad-public"])

_svc = TrazabilidadService()

_ROLES_LOGISTICA = ("admin", "logistica")
_ROLES_AUDITORIA = ("admin", "finanzas", "gerencia")


@router.get("/lotes/{lote_id}", response_model=LoteTrazabilidadDTO)
def get_lote_trazabilidad(
    lote_id: int,
    payload: dict = Depends(require_role(*_ROLES_LOGISTICA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_lote_trazabilidad(db, payload["tenant_id"], lote_id)


@router.get("/lotes/{lote_id}/qr")
def get_lote_qr(
    lote_id: int,
    payload: dict = Depends(require_role(*_ROLES_LOGISTICA)),
    db: Session = Depends(get_db_dep),
):
    png = _svc.get_qr_png(db, payload["tenant_id"], lote_id)
    return Response(content=png, media_type="image/png")


@router.get("/lotes/{lote_id}/movimientos", response_model=PagedResponseDTO)
def get_movimientos_lote(
    lote_id: int,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    payload: dict = Depends(require_role(*_ROLES_LOGISTICA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_movimientos_lote(
        db, payload["tenant_id"], lote_id, page, per_page
    )


@router.get("/auditoria", response_model=PagedResponseDTO)
def get_auditoria(
    tabla: Optional[str] = Query(None),
    accion: Optional[str] = Query(None),
    usuario_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=100),
    payload: dict = Depends(require_role(*_ROLES_AUDITORIA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_auditoria(
        db, payload["tenant_id"], tabla, accion, usuario_id, page, per_page
    )


@router.get("/exportar-sunat")
def exportar_sunat(
    fecha_desde: date = Query(...),
    fecha_hasta: date = Query(...),
    payload: dict = Depends(require_role(*_ROLES_LOGISTICA)),
    db: Session = Depends(get_db_dep),
):
    excel_bytes = _svc.exportar_sunat_excel(
        db, payload["tenant_id"], fecha_desde, fecha_hasta
    )
    filename = f"trazabilidad_gs1_{fecha_desde}_{fecha_hasta}.xlsx"
    return Response(
        content=excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/lotes/{lote_id}/qr/regenerar", response_model=QRRegeneradoDTO)
def regenerar_qr(
    lote_id: int,
    payload: dict = Depends(require_role(*_ROLES_LOGISTICA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.regenerar_qr(db, payload["tenant_id"], lote_id)


# ── Endpoint público (sin autenticación) ─────────────────────────────────────

@public_router.get("/lote/{qr_token}", response_model=LotePublicoDTO)
def get_lote_publico(
    qr_token: str,
    db: Session = Depends(get_db_dep),
):
    return _svc.get_lote_publico(db, qr_token)
