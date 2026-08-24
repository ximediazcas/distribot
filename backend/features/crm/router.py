from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.features.crm.dtos import (
    AnotacionCreateDTO,
    AnotacionDTO,
    ClienteSegmentoDTO,
    ContactoCreateDTO,
    ContactoDTO,
    CRMDashboardDTO,
    CRMPerfilDTO,
    HistorialClienteDTO,
    RecalcularResultDTO,
    SegmentoCreateDTO,
    SegmentoDTO,
)
from backend.features.crm.services import CRMService
from backend.limiter import limiter
from backend.middleware.role_guard import require_role

router = APIRouter(prefix="/api/crm", tags=["crm"])
_svc   = CRMService()
_ROLES = ("admin", "ventas", "finanzas")


# ── Segmentos ──────────────────────────────────────────────────────────────────

@router.get("/segmentos", response_model=list[SegmentoDTO])
def list_segmentos(
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.list_segmentos(db, payload["tenant_id"])


@router.post("/segmentos", response_model=SegmentoDTO, status_code=201)
def create_segmento(
    body: SegmentoCreateDTO,
    payload: dict = Depends(require_role("admin", "ventas")),
    db: Session   = Depends(get_db_dep),
):
    return _svc.create_segmento(db, payload["tenant_id"], body)


@router.post("/segmentos/recalcular", response_model=RecalcularResultDTO)
@limiter.limit("1/hour")
def recalcular_segmentos(
    request: Request,
    payload: dict = Depends(require_role("admin", "ventas")),
    db: Session   = Depends(get_db_dep),
):
    """Recalcula asignaciones de todos los segmentos activos. Limitado a 1 vez/hora."""
    return _svc.recalcular_segmentos(db, payload["tenant_id"])


# ── Perfil e historial por cliente ─────────────────────────────────────────────

@router.get("/clientes/{cliente_id}/perfil", response_model=CRMPerfilDTO)
def get_perfil(
    cliente_id: int,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.get_perfil(db, payload["tenant_id"], cliente_id)


@router.get("/clientes/{cliente_id}/historial", response_model=HistorialClienteDTO)
def get_historial(
    cliente_id: int,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.get_historial(db, payload["tenant_id"], cliente_id)


@router.get("/clientes/{cliente_id}/segmentos", response_model=list[ClienteSegmentoDTO])
def get_cliente_segmentos(
    cliente_id: int,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.get_cliente_segmentos(db, payload["tenant_id"], cliente_id)


# ── Contactos ─────────────────────────────────────────────────────────────────

@router.get("/clientes/{cliente_id}/contactos", response_model=list[ContactoDTO])
def list_contactos(
    cliente_id: int,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.list_contactos(db, payload["tenant_id"], cliente_id)


@router.post("/clientes/{cliente_id}/contactos", response_model=ContactoDTO, status_code=201)
def create_contacto(
    cliente_id: int,
    body: ContactoCreateDTO,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.create_contacto(db, payload["tenant_id"], cliente_id, body)


# ── Anotaciones ───────────────────────────────────────────────────────────────

@router.get("/clientes/{cliente_id}/anotaciones", response_model=list[AnotacionDTO])
def list_anotaciones(
    cliente_id: int,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.list_anotaciones(db, payload["tenant_id"], cliente_id)


@router.post("/clientes/{cliente_id}/anotaciones", response_model=AnotacionDTO, status_code=201)
def create_anotacion(
    cliente_id: int,
    body: AnotacionCreateDTO,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.create_anotacion(db, payload["tenant_id"], cliente_id, payload["user_id"], body)


# ── Dashboard ─────────────────────────────────────────────────────────────────

@router.get("/dashboard", response_model=CRMDashboardDTO)
def get_dashboard(
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session   = Depends(get_db_dep),
):
    return _svc.get_dashboard(db, payload["tenant_id"])
