from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database.connection import get_db_dep
from backend.features.credito.dtos import (
    AlertaCreditoDTO,
    CreditoCheckDTO,
    CreditoClienteDTO,
    CreditoClienteUpdateDTO,
    GestionCobranzaCreateDTO,
    GestionCobranzaDTO,
    SuspenderCreditoDTO,
)
from backend.features.credito.services import CreditoService
from backend.middleware.role_guard import require_role

router = APIRouter(prefix="/api/credito", tags=["credito"])
_svc = CreditoService()

_ROLES_LECTURA  = ("admin", "finanzas", "ventas")
_ROLES_ESCRITURA = ("admin", "finanzas")


@router.get("/clientes/{cliente_id}", response_model=CreditoClienteDTO)
def get_credito_cliente(
    cliente_id: int,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_credito_cliente(db, payload["tenant_id"], cliente_id)


@router.put("/clientes/{cliente_id}", response_model=CreditoClienteDTO)
def update_credito_cliente(
    cliente_id: int,
    body: CreditoClienteUpdateDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.update_credito_cliente(
        db, payload["tenant_id"], cliente_id,
        body.limite_credito, body.dias_credito, payload.get("user_id"),
    )


@router.post("/clientes/{cliente_id}/suspender", response_model=CreditoClienteDTO)
def suspender_credito(
    cliente_id: int,
    body: SuspenderCreditoDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.suspender_credito(
        db, payload["tenant_id"], cliente_id, body.motivo, payload.get("user_id"),
    )


@router.post("/clientes/{cliente_id}/reactivar", response_model=CreditoClienteDTO)
def reactivar_credito(
    cliente_id: int,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.reactivar_credito(
        db, payload["tenant_id"], cliente_id, payload.get("user_id"),
    )


@router.get("/cartera")
def get_cartera(
    tramo: str = "30",
    page: int = 1,
    per_page: int = 20,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    if tramo not in ("30", "60", "90", "90+"):
        raise HTTPException(status_code=400, detail="tramo debe ser 30, 60, 90 o 90+")
    data = _svc.get_cartera_aging(db, payload["tenant_id"], tramo, page, per_page)
    return {"success": True, "data": data.model_dump(), "message": "OK"}


@router.get("/cuentas-cobrar")
def get_cuentas_cobrar(
    cliente_id: Optional[int] = None,
    estado: Optional[str] = None,
    page: int = 1,
    per_page: int = 20,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    data = _svc.get_cuentas_cobrar(db, payload["tenant_id"], cliente_id, estado, page, per_page)
    return {"success": True, "data": data.model_dump(), "message": "OK"}


@router.post("/cobranza", status_code=201, response_model=GestionCobranzaDTO)
def registrar_gestion(
    body: GestionCobranzaCreateDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.registrar_gestion(db, payload["tenant_id"], body, payload.get("user_id"))


@router.get("/cobranza/{cuenta_cobrar_id}", response_model=list[GestionCobranzaDTO])
def get_gestiones(
    cuenta_cobrar_id: int,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_gestiones(db, payload["tenant_id"], cuenta_cobrar_id)


@router.get("/alertas", response_model=list[AlertaCreditoDTO])
def get_alertas(
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.get_alertas_credito(db, payload["tenant_id"])


# Endpoint de utilidad para check desde POS/ventas (no escribe en DB)
@router.get("/check/{cliente_id}", response_model=CreditoCheckDTO)
def check_credito(
    cliente_id: int,
    monto: Decimal = Decimal("0"),
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    return _svc.check_credito_disponible(db, payload["tenant_id"], cliente_id, monto)
