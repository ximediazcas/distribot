from backend.database.models import Categoria
from backend.repositories.base_repository import BaseRepository


class CategoriaRepository(BaseRepository[Categoria]):
    model = Categoria

    def listar(self, solo_activas: bool = True) -> list[Categoria]:
        q = self._base_query().order_by(Categoria.nombre)
        if solo_activas:
            q = q.filter(Categoria.activo.is_(True))
        return q.all()

    def crear(self, nombre: str) -> Categoria:
        cat = Categoria(tenant_id=self._tenant_id, nombre=nombre)
        self._db.add(cat)
        try:
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise
        self._db.refresh(cat)
        return cat

    def actualizar(self, categoria_id: int, nombre: str) -> Categoria | None:
        cat = self._base_query().filter(Categoria.id == categoria_id, Categoria.activo.is_(True)).first()
        if not cat:
            return None
        cat.nombre = nombre
        try:
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise
        return cat

    def desactivar(self, categoria_id: int) -> Categoria | None:
        cat = self._base_query().filter(Categoria.id == categoria_id, Categoria.activo.is_(True)).first()
        if not cat:
            return None
        cat.activo = False
        self._db.commit()
        return cat

    def auditar(self, usuario_id: int, accion: str, categoria_id: int, datos: dict) -> None:
        self.audit(usuario_id, accion, "categorias", categoria_id, datos_nue=datos)
