from typing import Optional

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.core.dependencies import require_role
from backend.core.responses import ok
from backend.database.connection import get_db_dep
from backend.limiter import limiter

from .dtos import ClienteCreateDTO, ClienteUpdateDTO
from .services import ClienteService

router = APIRouter(prefix="/api/clientes", tags=["clientes"])

_ROLES = ("admin", "ventas", "finanzas")


def _svc(db: Session, payload: dict) -> ClienteService:
    return ClienteService(db, payload["tenant_id"])


@router.get("")
def listar_clientes(
    nombre:           Optional[str]  = None,
    numero_documento: Optional[str]  = None,
    activo:           Optional[bool] = True,
    page:             int            = 1,
    payload: dict    = Depends(require_role(*_ROLES)),
    db: Session      = Depends(get_db_dep),
):
    return ok(data=_svc(db, payload).listar(nombre, numero_documento, activo, page))


@router.post("")
@limiter.limit("30/hour")
def crear_cliente(
    request: Request,
    body: ClienteCreateDTO,
    payload: dict  = Depends(require_role(*_ROLES)),
    db: Session    = Depends(get_db_dep),
):
    cliente = _svc(db, payload).crear(body, payload["user_id"])
    return ok(data=cliente.model_dump(), message="Cliente creado correctamente")


@router.put("/{cliente_id}")
@limiter.limit("50/hour")
def actualizar_cliente(
    request: Request,
    cliente_id: int,
    body: ClienteUpdateDTO,
    payload: dict  = Depends(require_role(*_ROLES)),
    db: Session    = Depends(get_db_dep),
):
    cliente = _svc(db, payload).actualizar(cliente_id, body, payload["user_id"])
    return ok(data=cliente.model_dump(), message="Cliente actualizado")


@router.delete("/{cliente_id}")
@limiter.limit("10/hour")
def desactivar_cliente(
    request: Request,
    cliente_id: int,
    payload: dict = Depends(require_role("admin", "ventas")),
    db: Session   = Depends(get_db_dep),
):
    _svc(db, payload).desactivar(cliente_id, payload["user_id"])
    return ok(message="Cliente desactivado correctamente")
