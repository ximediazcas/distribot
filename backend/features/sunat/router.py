from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.features.sunat.dtos import (
    EmitirFacturaDTO,
    EmitirResultadoDTO,
    FiltrosDocumentosDTO,
    NotaCreditoDTO,
    NotaDebitoDTO,
    ReenviarResultadoDTO,
    RucInfoDTO,
    SunatConfigDTO,
    SunatConfigUpdateDTO,
)
from backend.features.sunat.services import SunatConfigService, SunatService
from backend.limiter import limiter
from backend.middleware.role_guard import require_role

router = APIRouter(prefix="/api/sunat", tags=["sunat"])
_svc = SunatService()
_cfg_svc = SunatConfigService()

_ROLES_ADMIN_FIN = ("admin", "finanzas")
_ROLES_LECTURA   = ("admin", "finanzas", "ventas")


# ─── Emisión de documentos ────────────────────────────────────────────────────

@router.post(
    "/facturas/{factura_id}/emitir",
    response_model=EmitirResultadoDTO,
    status_code=201,
)
@limiter.limit("100/hour")
def emitir_factura(
    request: Request,
    factura_id: int,
    body: EmitirFacturaDTO,
    payload: dict = Depends(require_role(*_ROLES_ADMIN_FIN)),
    db: Session = Depends(get_db_dep),
):
    return _svc.emit_factura(
        db,
        tenant_id=payload["tenant_id"],
        factura_id=factura_id,
        tipo_doc=body.tipo_doc,
        modo=body.modo,
        user_id=payload.get("user_id"),
    )


@router.post("/notas-credito", response_model=EmitirResultadoDTO, status_code=201)
@limiter.limit("100/hour")
def emitir_nota_credito(
    request: Request,
    body: NotaCreditoDTO,
    payload: dict = Depends(require_role(*_ROLES_ADMIN_FIN)),
    db: Session = Depends(get_db_dep),
):
    return _svc.emit_nota_credito(
        db,
        tenant_id=payload["tenant_id"],
        data=body,
        user_id=payload.get("user_id"),
    )


@router.post("/notas-debito", response_model=EmitirResultadoDTO, status_code=201)
@limiter.limit("100/hour")
def emitir_nota_debito(
    request: Request,
    body: NotaDebitoDTO,
    payload: dict = Depends(require_role(*_ROLES_ADMIN_FIN)),
    db: Session = Depends(get_db_dep),
):
    return _svc.emit_nota_debito(
        db,
        tenant_id=payload["tenant_id"],
        data=body,
        user_id=payload.get("user_id"),
    )


# ─── Consulta y descarga de documentos ───────────────────────────────────────

@router.get("/documentos")
def get_documentos(
    tipo_doc: Optional[str] = None,
    estado: Optional[str] = None,
    fecha_desde: Optional[str] = None,
    fecha_hasta: Optional[str] = None,
    page: int = 1,
    per_page: int = 20,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    filtros = FiltrosDocumentosDTO(
        tipo_doc=tipo_doc,
        estado=estado,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        page=page,
        per_page=per_page,
    )
    data = _svc.get_documentos(db, payload["tenant_id"], filtros)
    return {"success": True, "data": data.model_dump(), "message": "OK"}


@router.get("/documentos/{sunat_doc_id}/pdf")
def get_pdf(
    sunat_doc_id: int,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    pdf_bytes = _svc.get_pdf(db, payload["tenant_id"], sunat_doc_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"inline; filename=sunat_{sunat_doc_id}.pdf"},
    )


@router.get("/documentos/{sunat_doc_id}/xml")
def get_xml(
    sunat_doc_id: int,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    xml_content = _svc.get_xml(db, payload["tenant_id"], sunat_doc_id)
    return Response(
        content=xml_content,
        media_type="application/xml",
        headers={"Content-Disposition": f"inline; filename=sunat_{sunat_doc_id}.xml"},
    )


@router.post("/documentos/{sunat_doc_id}/reenviar", response_model=ReenviarResultadoDTO)
def reenviar_documento(
    sunat_doc_id: int,
    payload: dict = Depends(require_role(*_ROLES_ADMIN_FIN)),
    db: Session = Depends(get_db_dep),
):
    return _svc.reenviar_documento(
        db, payload["tenant_id"], sunat_doc_id, payload.get("user_id")
    )


# ─── Consulta RUC ─────────────────────────────────────────────────────────────

@router.get("/ruc/{ruc}", response_model=RucInfoDTO)
@limiter.limit("60/minute")
def get_ruc_info(
    request: Request,
    ruc: str,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.validate_ruc(db, payload["tenant_id"], ruc)


# ─── Configuración ────────────────────────────────────────────────────────────

@router.get("/configuracion", response_model=SunatConfigDTO)
def get_configuracion(
    payload: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db_dep),
):
    return _cfg_svc.get_config(db, payload["tenant_id"])


@router.put("/configuracion", response_model=SunatConfigDTO)
def update_configuracion(
    body: SunatConfigUpdateDTO,
    payload: dict = Depends(require_role("admin")),
    db: Session = Depends(get_db_dep),
):
    return _cfg_svc.update_config(
        db, payload["tenant_id"], body, payload.get("user_id")
    )
