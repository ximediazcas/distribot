from abc import ABC
from typing import Any, ClassVar, Generic, Type, TypeVar

from sqlalchemy.orm import Session

from backend.database.models import AuditLog

T = TypeVar("T")


class BaseRepository(ABC, Generic[T]):
    """
    Repositorio base multi-tenant. El tenant_id se inyecta en construcción —
    es imposible instanciar un repo sin él, lo que garantiza aislamiento por diseño.

    Uso:
        class ProductoRepository(BaseRepository[Producto]):
            model = Producto
    """

    model: ClassVar[Type]

    def __init__(self, db: Session, tenant_id: str) -> None:
        self._db = db
        self._tenant_id = tenant_id

    def _base_query(self):
        return self._db.query(self.model).filter(
            self.model.tenant_id == self._tenant_id
        )

    def get_by_id(self, id: int) -> T | None:
        return self._base_query().filter(self.model.id == id).first()

    def list(
        self, page: int = 1, per_page: int = 20, **filters: Any
    ) -> tuple[list[T], int]:
        query = self._base_query()
        for attr, value in filters.items():
            if value is not None and hasattr(self.model, attr):
                query = query.filter(getattr(self.model, attr) == value)
        total = query.count()
        items = query.offset((page - 1) * per_page).limit(per_page).all()
        return items, total

    def save(self, entity: T) -> T:
        self._db.add(entity)
        self._db.flush()
        self._db.refresh(entity)
        return entity

    def audit(
        self,
        usuario_id: int | None,
        accion: str,
        tabla: str,
        registro_id: int,
        datos_ant: dict | None = None,
        datos_nue: dict | None = None,
    ) -> None:
        self._db.add(AuditLog(
            tenant_id=self._tenant_id,
            usuario_id=usuario_id,
            accion=accion,
            tabla=tabla,
            registro_id=registro_id,
            datos_anteriores=datos_ant,
            datos_nuevos=datos_nue,
            fuente="crud",
        ))
        self._db.commit()
