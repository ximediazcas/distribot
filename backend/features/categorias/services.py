from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .dtos import CategoriaCreateDTO, CategoriaDTO, CategoriaUpdateDTO
from .repositories import CategoriaRepository


class CategoriaService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = CategoriaRepository(db, tenant_id)

    def listar(self, solo_activas: bool = True) -> list[CategoriaDTO]:
        return [CategoriaDTO.model_validate(c) for c in self._repo.listar(solo_activas)]

    def crear(self, dto: CategoriaCreateDTO, usuario_id: int) -> dict:
        try:
            cat = self._repo.crear(dto.nombre)
        except IntegrityError:
            raise HTTPException(status_code=400, detail="Ya existe una categoria con ese nombre")
        self._repo.auditar(usuario_id, "crear", cat.id, dto.model_dump())
        return {"categoria_id": cat.id}

    def actualizar(self, categoria_id: int, dto: CategoriaUpdateDTO, usuario_id: int) -> None:
        try:
            cat = self._repo.actualizar(categoria_id, dto.nombre)
        except IntegrityError:
            raise HTTPException(status_code=400, detail="Ya existe una categoria con ese nombre")
        if not cat:
            raise HTTPException(status_code=404, detail="Categoria no encontrada")
        self._repo.auditar(usuario_id, "editar", categoria_id, dto.model_dump())

    def desactivar(self, categoria_id: int, usuario_id: int) -> None:
        cat = self._repo.desactivar(categoria_id)
        if not cat:
            raise HTTPException(status_code=404, detail="Categoria no encontrada o ya inactiva")
        self._repo.auditar(usuario_id, "desactivar", categoria_id, {})
