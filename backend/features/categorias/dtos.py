from pydantic import BaseModel, field_validator


class CategoriaCreateDTO(BaseModel):
    nombre: str

    @field_validator("nombre")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("El nombre no puede estar vacio")
        return v.strip()


class CategoriaUpdateDTO(BaseModel):
    nombre: str

    @field_validator("nombre")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("El nombre no puede estar vacio")
        return v.strip()


class CategoriaDTO(BaseModel):
    id: int
    nombre: str
    activo: bool

    model_config = {"from_attributes": True}
