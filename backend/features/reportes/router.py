from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.api.routes_auth import require_api_key
from backend.database.connection import get_db_dep
from backend.features.reportes.dtos import (
    BIExportDTO,
    DashboardPublicoDTO,
    DashboardTokenCreateDTO,
    DashboardTokenDTO,
    GenerarReporteDTO,
    ReporteProgramadoCreateDTO,
    ReporteProgramadoDTO,
    ReporteProgramadoUpdateDTO,
)
from backend.features.reportes.services.reportes_service import ReportesService
from backend.limiter import limiter
from backend.middleware.role_guard import require_role

router        = APIRouter(prefix="/api/reportes", tags=["reportes"])
public_router = APIRouter(prefix="/api/public",   tags=["reportes-publico"])
bi_router     = APIRouter(prefix="/api/bi",        tags=["reportes-bi"])

_svc   = ReportesService()
_ROLES = ("admin", "gerencia", "ventas", "finanzas")


# ── Generar reporte (Excel / PDF) ──────────────────────────────────────────────

@router.post("/generar")
@limiter.limit("10/hour")
def generar_reporte(
    request: Request,
    body:    GenerarReporteDTO,
    payload: dict    = Depends(require_role(*_ROLES)),
    db:      Session = Depends(get_db_dep),
):
    """Genera un reporte Excel o PDF y lo devuelve como descarga directa.
    Rango máximo: 366 días. Rate: 10 por hora."""
    content, content_type = _svc.generar(db, payload["tenant_id"], body)
    ext = "xlsx" if "spreadsheet" in content_type else "pdf"
    filename = f"reporte_{body.tipo}_{body.fecha_desde}_{body.fecha_hasta}.{ext}"

    def _iter():
        yield content

    return StreamingResponse(
        _iter(),
        media_type=content_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


# ── Reportes programados ───────────────────────────────────────────────────────

@router.get("/programados", response_model=list[ReporteProgramadoDTO])
def list_programados(
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    return _svc.list_programados(db, payload["tenant_id"])


@router.post("/programados", response_model=ReporteProgramadoDTO, status_code=201)
def create_programado(
    body:    ReporteProgramadoCreateDTO,
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    return _svc.create_programado(db, payload["tenant_id"], body)


@router.put("/programados/{reporte_id}", response_model=ReporteProgramadoDTO)
def update_programado(
    reporte_id: int,
    body:       ReporteProgramadoUpdateDTO,
    payload:    dict    = Depends(require_role("admin")),
    db:         Session = Depends(get_db_dep),
):
    return _svc.update_programado(db, payload["tenant_id"], reporte_id, body)


@router.delete("/programados/{reporte_id}", status_code=204)
def delete_programado(
    reporte_id: int,
    payload:    dict    = Depends(require_role("admin")),
    db:         Session = Depends(get_db_dep),
):
    _svc.delete_programado(db, payload["tenant_id"], reporte_id)


# ── Dashboard tokens ───────────────────────────────────────────────────────────

@router.get("/dashboard-tokens", response_model=list[DashboardTokenDTO])
def list_tokens(
    request: Request,
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    base_url = str(request.base_url).rstrip("/")
    tokens   = _svc.list_tokens(db, payload["tenant_id"])
    for t in tokens:
        t.url = f"{base_url}/api/public/dashboard/{t.token}"
    return tokens


@router.post("/dashboard-tokens", response_model=DashboardTokenDTO, status_code=201)
def create_token(
    request: Request,
    body:    DashboardTokenCreateDTO,
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    base_url = str(request.base_url).rstrip("/")
    return _svc.create_token(db, payload["tenant_id"], body, payload.get("user_id"), base_url)


@router.delete("/dashboard-tokens/{token_id}", status_code=204)
def delete_token(
    token_id: int,
    payload:  dict    = Depends(require_role("admin")),
    db:       Session = Depends(get_db_dep),
):
    _svc.delete_token(db, payload["tenant_id"], token_id)


# ── Dashboard público (sin auth) ───────────────────────────────────────────────

@public_router.get("/dashboard/{token}", response_model=DashboardPublicoDTO)
def get_dashboard_publico(token: str, db: Session = Depends(get_db_dep)):
    """Endpoint público scoped — solo devuelve los módulos autorizados por el token."""
    return _svc.get_dashboard_publico(db, token)


# ── BI Export (API key) ────────────────────────────────────────────────────────

@bi_router.get("/export/{tipo}", response_model=BIExportDTO)
@limiter.limit("1000/hour")
def bi_export(
    request:  Request,
    tipo:     str,
    page:     int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    auth:     dict = Depends(require_api_key),
    db:       Session = Depends(get_db_dep),
):
    """Exportación paginada para herramientas BI externas. Auth: x-api-key + x-tenant-id.
    Tipos: ventas, inventario, facturas, pagos. Máximo 100 items/página."""
    return _svc.bi_export(db, auth["tenant_id"], tipo, page, per_page)
