from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.features.comprobantes.dtos import (
    AnularDTO,
    AnularResultadoDTO,
    ComprobanteResultadoDTO,
    DevolucionDTO,
    DevolucionResultadoDTO,
    EmitirBoletaDTO,
    EmitirGuiaRemisionDTO,
    EnviarEmailDTO,
    EnviarEmailResultadoDTO,
    GuiaRemisionResultadoDTO,
)
from backend.features.comprobantes.services import ComprobanteService
from backend.limiter import limiter
from backend.middleware.role_guard import require_role

router = APIRouter(prefix="/api/comprobantes", tags=["comprobantes"])
_svc = ComprobanteService()

_ROLES = ("admin", "ventas", "finanzas")


@router.post("/boleta", response_model=ComprobanteResultadoDTO, status_code=201)
@limiter.limit("100/hour")
def emitir_boleta(
    request: Request,
    body: EmitirBoletaDTO,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.emit_boleta(
        db,
        tenant_id=payload["tenant_id"],
        data=body,
        user_id=payload.get("user_id"),
    )


@router.post("/guia-remision", response_model=GuiaRemisionResultadoDTO, status_code=201)
@limiter.limit("100/hour")
def emitir_guia_remision(
    request: Request,
    body: EmitirGuiaRemisionDTO,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.emit_guia_remision(
        db,
        tenant_id=payload["tenant_id"],
        data=body,
        user_id=payload.get("user_id"),
    )


@router.post("/{sunat_doc_id}/devolucion", response_model=DevolucionResultadoDTO, status_code=201)
@limiter.limit("50/hour")
def devolucion(
    request: Request,
    sunat_doc_id: int,
    body: DevolucionDTO,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.devolucion(
        db,
        tenant_id=payload["tenant_id"],
        sunat_doc_id=sunat_doc_id,
        data=body,
        user_id=payload.get("user_id"),
    )


@router.post("/{sunat_doc_id}/anular", response_model=AnularResultadoDTO, status_code=201)
@limiter.limit("50/hour")
def anular(
    request: Request,
    sunat_doc_id: int,
    body: AnularDTO,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.anular(
        db,
        tenant_id=payload["tenant_id"],
        sunat_doc_id=sunat_doc_id,
        data=body,
        user_id=payload.get("user_id"),
    )


@router.post("/{sunat_doc_id}/enviar-email", response_model=EnviarEmailResultadoDTO)
@limiter.limit("20/hour")
def enviar_email(
    request: Request,
    sunat_doc_id: int,
    body: EnviarEmailDTO,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    return _svc.enviar_email(
        db,
        tenant_id=payload["tenant_id"],
        sunat_doc_id=sunat_doc_id,
        data=body,
        user_id=payload.get("user_id"),
    )


@router.get("/{sunat_doc_id}/pdf")
@limiter.limit("200/hour")
def get_pdf(
    request: Request,
    sunat_doc_id: int,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    pdf_bytes = _svc.get_pdf(db, tenant_id=payload["tenant_id"], sunat_doc_id=sunat_doc_id)
    return Response(content=pdf_bytes, media_type="application/pdf")


@router.get("/{sunat_doc_id}/xml")
@limiter.limit("200/hour")
def get_xml(
    request: Request,
    sunat_doc_id: int,
    payload: dict = Depends(require_role(*_ROLES)),
    db: Session = Depends(get_db_dep),
):
    xml_str = _svc.get_xml(db, tenant_id=payload["tenant_id"], sunat_doc_id=sunat_doc_id)
    return Response(content=xml_str, media_type="application/xml")
