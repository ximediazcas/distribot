from typing import Optional

from pydantic import BaseModel, field_validator


class ProductoCreateDTO(BaseModel):
    codigo:        Optional[str]   = None
    nombre:        str
    categoria_id:  Optional[int]   = None
    unidad:        str             = "UND"
    precio_compra: float           = 0.0
    precio_venta:  float           = 0.0
    stock_min:     int             = 0

    @field_validator("nombre")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("El campo no puede estar vacio")
        return v.strip()


class ProductoUpdateDTO(BaseModel):
    nombre:        Optional[str]   = None
    categoria_id:  Optional[int]   = None
    unidad:        Optional[str]   = None
    precio_compra: Optional[float] = None
    precio_venta:  Optional[float] = None
    stock_min:     Optional[int]   = None


class ProductoDTO(BaseModel):
    id:            int
    codigo:        str
    nombre:        str
    categoria_id:  Optional[int]
    unidad:        str
    precio_compra: float
    precio_venta:  float
    stock_min:     int
    activo:        bool

    model_config = {"from_attributes": True}
