from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.dependencies import require_role
from backend.core.responses import ok
from backend.database.connection import get_db_dep

from .dtos import CambiarEstadoDTO, PedidoCreateDTO, PedidoUpdateDTO
from .services import PedidoService

router = APIRouter(prefix="/api/pedidos", tags=["pedidos"])

_ROLES_LECTURA  = ("admin", "ventas", "finanzas")
_ROLES_ESCRITURA = ("admin", "ventas")


def _svc(db: Session, payload: dict) -> PedidoService:
    return PedidoService(db, payload["tenant_id"])


@router.get("")
def listar_pedidos(
    estado:     Optional[str] = None,
    cliente_id: Optional[int] = None,
    page:       int           = 1,
    payload: dict  = Depends(require_role(*_ROLES_LECTURA)),
    db: Session    = Depends(get_db_dep),
):
    data = _svc(db, payload).listar(estado, cliente_id, page)
    return ok(data=data, message=f"Se encontraron {data['total']} pedidos")


@router.get("/{pedido_id}")
def obtener_pedido(
    pedido_id: int,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session   = Depends(get_db_dep),
):
    return ok(data=_svc(db, payload).obtener(pedido_id).model_dump(),
              message="Pedido obtenido correctamente")


@router.post("")
def crear_pedido(
    body: PedidoCreateDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session   = Depends(get_db_dep),
):
    pedido = _svc(db, payload).crear(body, payload["user_id"])
    return ok(data=pedido.model_dump(), message=f"Pedido #{pedido.id} creado correctamente")


@router.put("/{pedido_id}")
def actualizar_pedido(
    pedido_id: int,
    body: PedidoUpdateDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session   = Depends(get_db_dep),
):
    pedido = _svc(db, payload).actualizar(pedido_id, body, payload["user_id"])
    return ok(data=pedido.model_dump(), message=f"Pedido #{pedido.id} actualizado")


@router.patch("/{pedido_id}/estado")
def cambiar_estado_pedido(
    pedido_id: int,
    body: CambiarEstadoDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session   = Depends(get_db_dep),
):
    pedido = _svc(db, payload).cambiar_estado(pedido_id, body, payload["user_id"])
    return ok(data=pedido.model_dump(),
              message=f"Pedido #{pedido.id} actualizado a estado '{body.estado}'")
