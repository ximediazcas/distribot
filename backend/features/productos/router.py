from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.core.dependencies import require_role
from backend.core.responses import ok
from backend.database.connection import get_db_dep
from backend.limiter import limiter

from .dtos import ProductoCreateDTO, ProductoUpdateDTO
from .services import ProductoService

router = APIRouter(prefix="/api/productos", tags=["productos"])

_ROLES_LECTURA  = ("admin", "logistica", "operador", "ventas", "gerencia", "finanzas")
_ROLES_ESCRITURA = ("admin", "logistica")


def _svc(db: Session, payload: dict) -> ProductoService:
    return ProductoService(db, payload["tenant_id"])


@router.get("/next-codigo")
@limiter.limit("120/minute")
def next_codigo(
    request: Request,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    codigo = _svc(db, payload).next_codigo()
    return ok(data={"codigo": codigo})


@router.get("/{producto_id}")
@limiter.limit("120/minute")
def get_producto(
    request: Request,
    producto_id: int,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    return ok(data=_svc(db, payload).get_by_id(producto_id).model_dump())


@router.post("")
@limiter.limit("60/hour")
def crear_producto(
    request: Request,
    body: ProductoCreateDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    data = _svc(db, payload).crear(body, payload["user_id"])
    return ok(data=data, message=f"Producto '{body.nombre}' creado correctamente")


@router.put("/{producto_id}")
@limiter.limit("120/hour")
def actualizar_producto(
    request: Request,
    producto_id: int,
    body: ProductoUpdateDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    _svc(db, payload).actualizar(producto_id, body, payload["user_id"])
    return ok(message="Producto actualizado correctamente")


@router.delete("/{producto_id}")
@limiter.limit("30/hour")
def desactivar_producto(
    request: Request,
    producto_id: int,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    _svc(db, payload).desactivar(producto_id, payload["user_id"])
    return ok(message="Producto desactivado correctamente")
