from sqlalchemy import text

from backend.database.models import Producto
from backend.repositories.base_repository import BaseRepository


class ProductoRepository(BaseRepository[Producto]):
    model = Producto

    def get_by_id(self, producto_id: int) -> Producto | None:
        return self._base_query().filter(Producto.id == producto_id).first()

    def codigos_prd(self) -> list[str]:
        rows = self._db.execute(
            text("""
                SELECT codigo FROM productos
                WHERE tenant_id = :tid AND activo = true AND codigo LIKE 'PRD%'
            """),
            {"tid": self._tenant_id},
        ).fetchall()
        return [r[0] for r in rows]

    def crear(self, data: dict) -> Producto:
        prod = Producto(
            tenant_id=self._tenant_id,
            codigo=data["codigo"],
            nombre=data["nombre"],
            categoria_id=data.get("categoria_id"),
            unidad=data.get("unidad", "UND"),
            precio_compra=data.get("precio_compra", 0),
            precio_venta=data.get("precio_venta", 0),
            stock_min=data.get("stock_min", 0),
        )
        self._db.add(prod)
        try:
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise
        self._db.refresh(prod)
        return prod

    def actualizar(self, producto_id: int, data: dict) -> Producto | None:
        prod = self._base_query().filter(Producto.id == producto_id, Producto.activo.is_(True)).first()
        if not prod:
            return None
        for field in ("nombre", "categoria_id", "unidad", "precio_compra", "precio_venta", "stock_min"):
            if field in data and data[field] is not None:
                setattr(prod, field, data[field])
        try:
            self._db.commit()
        except Exception:
            self._db.rollback()
            raise
        return prod

    def desactivar(self, producto_id: int) -> Producto | None:
        prod = self._base_query().filter(Producto.id == producto_id, Producto.activo.is_(True)).first()
        if not prod:
            return None
        prod.activo = False
        self._db.commit()
        return prod

    def auditar(self, usuario_id: int, accion: str, producto_id: int, datos: dict) -> None:
        self.audit(usuario_id, accion, "productos", producto_id, datos_nue=datos)
