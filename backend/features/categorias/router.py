from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.core.dependencies import require_role
from backend.core.responses import ok
from backend.database.connection import get_db_dep
from backend.limiter import limiter

from .dtos import CategoriaCreateDTO, CategoriaUpdateDTO
from .services import CategoriaService

router = APIRouter(prefix="/api/categorias", tags=["categorias"])

_ROLES_LECTURA = ("admin", "logistica", "operador", "ventas", "gerencia", "finanzas")
_ROLES_ESCRITURA = ("admin", "logistica")


def _svc(db: Session, payload: dict) -> CategoriaService:
    return CategoriaService(db, payload["tenant_id"])


@router.get("")
@limiter.limit("120/minute")
def listar_categorias(
    request: Request,
    solo_activas: bool = True,
    payload: dict = Depends(require_role(*_ROLES_LECTURA)),
    db: Session = Depends(get_db_dep),
):
    return ok(data=_svc(db, payload).listar(solo_activas))


@router.post("")
@limiter.limit("60/hour")
def crear_categoria(
    request: Request,
    body: CategoriaCreateDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    data = _svc(db, payload).crear(body, payload["user_id"])
    return ok(data=data, message=f"Categoria '{body.nombre}' creada correctamente")


@router.put("/{categoria_id}")
@limiter.limit("120/hour")
def actualizar_categoria(
    request: Request,
    categoria_id: int,
    body: CategoriaUpdateDTO,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    _svc(db, payload).actualizar(categoria_id, body, payload["user_id"])
    return ok(message="Categoria actualizada correctamente")


@router.delete("/{categoria_id}")
@limiter.limit("30/hour")
def desactivar_categoria(
    request: Request,
    categoria_id: int,
    payload: dict = Depends(require_role(*_ROLES_ESCRITURA)),
    db: Session = Depends(get_db_dep),
):
    _svc(db, payload).desactivar(categoria_id, payload["user_id"])
    return ok(message="Categoria desactivada correctamente")
