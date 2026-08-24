from typing import Optional

from pydantic import BaseModel, field_validator


class ClienteCreateDTO(BaseModel):
    nombre:            str
    tipo_documento_id: Optional[int] = None
    numero_documento:  Optional[str] = ""
    telefono:          Optional[str] = ""
    email:             Optional[str] = ""
    direccion:         Optional[str] = ""

    @field_validator("nombre")
    @classmethod
    def nombre_no_vacio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("El nombre no puede estar vacio")
        if len(v) > 200:
            raise ValueError("El nombre no puede superar 200 caracteres")
        return v.strip()


class ClienteUpdateDTO(BaseModel):
    nombre:            Optional[str] = None
    tipo_documento_id: Optional[int] = None
    numero_documento:  Optional[str] = None
    telefono:          Optional[str] = None
    email:             Optional[str] = None
    direccion:         Optional[str] = None

    @field_validator("nombre")
    @classmethod
    def nombre_valido(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            if not v.strip():
                raise ValueError("El nombre no puede estar vacio")
            if len(v) > 200:
                raise ValueError("El nombre no puede superar 200 caracteres")
            return v.strip()
        return v


class ClienteDTO(BaseModel):
    id:                int
    nombre:            str
    tipo_documento_id: Optional[int]
    tipo_documento:    Optional[str]
    numero_documento:  str
    telefono:          str
    email:             str
    direccion:         str
    activo:            bool
    created_at:        Optional[str]
