from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .dtos import ProductoCreateDTO, ProductoDTO, ProductoUpdateDTO
from .repositories import ProductoRepository


class ProductoService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = ProductoRepository(db, tenant_id)

    def next_codigo(self) -> str:
        codigos = self._repo.codigos_prd()
        numeros = []
        for cod in codigos:
            suffix = cod[3:]
            if suffix.isdigit():
                numeros.append(int(suffix))
        siguiente = max(numeros, default=0) + 1
        return f"PRD{siguiente:03d}"

    def get_by_id(self, producto_id: int) -> ProductoDTO:
        p = self._repo.get_by_id(producto_id)
        if not p:
            raise HTTPException(status_code=404, detail="Producto no encontrado")
        return ProductoDTO(
            id=p.id,
            codigo=p.codigo,
            nombre=p.nombre,
            categoria_id=p.categoria_id,
            unidad=p.unidad,
            precio_compra=float(p.precio_compra or 0),
            precio_venta=float(p.precio_venta or 0),
            stock_min=p.stock_min,
            activo=p.activo,
        )

    def crear(self, dto: ProductoCreateDTO, usuario_id: int) -> dict:
        codigo = dto.codigo or self.next_codigo()
        try:
            prod = self._repo.crear(dto.model_dump() | {"codigo": codigo})
        except IntegrityError:
            raise HTTPException(status_code=400, detail="Ya existe un producto con ese codigo")
        self._repo.auditar(usuario_id, "crear", prod.id, dto.model_dump())
        return {"producto_id": prod.id}

    def actualizar(self, producto_id: int, dto: ProductoUpdateDTO, usuario_id: int) -> None:
        try:
            prod = self._repo.actualizar(producto_id, dto.model_dump(exclude_none=True))
        except IntegrityError:
            raise HTTPException(status_code=400, detail="Ya existe un producto con ese codigo")
        if not prod:
            raise HTTPException(status_code=404, detail="Producto no encontrado")
        self._repo.auditar(usuario_id, "editar", producto_id, dto.model_dump(exclude_none=True))

    def desactivar(self, producto_id: int, usuario_id: int) -> None:
        prod = self._repo.desactivar(producto_id)
        if not prod:
            raise HTTPException(status_code=404, detail="Producto no encontrado o ya inactivo")
        self._repo.auditar(usuario_id, "desactivar", producto_id, {})
