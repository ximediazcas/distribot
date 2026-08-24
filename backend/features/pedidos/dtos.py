from typing import Literal, Optional

from pydantic import BaseModel, field_validator

ESTADOS_PEDIDO = ["pendiente", "confirmado", "entregado", "cancelado"]


class ItemPedidoDTO(BaseModel):
    producto_id: int
    cantidad:    float
    precio_unit: Optional[float] = None

    @field_validator("cantidad")
    @classmethod
    def cantidad_positiva(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("La cantidad debe ser mayor a 0")
        return v


class PedidoCreateDTO(BaseModel):
    cliente_id: int
    items:      list[ItemPedidoDTO]

    @field_validator("items")
    @classmethod
    def items_no_vacios(cls, v: list) -> list:
        if not v:
            raise ValueError("items no puede estar vacio")
        return v


class PedidoUpdateDTO(BaseModel):
    """Edición de un pedido abierto: ítems y, opcionalmente, cliente."""
    items:      list[ItemPedidoDTO]
    cliente_id: Optional[int] = None

    @field_validator("items")
    @classmethod
    def items_no_vacios(cls, v: list) -> list:
        if not v:
            raise ValueError("items no puede estar vacio")
        return v


class CambiarEstadoDTO(BaseModel):
    estado: Literal["pendiente", "confirmado", "entregado", "cancelado"]


class ClienteResumenDTO(BaseModel):
    id:               int
    nombre:           str
    numero_documento: str


class VendedorResumenDTO(BaseModel):
    id:       int
    username: str


class PedidoDTO(BaseModel):
    id:         int
    cliente_id: int
    cliente:    Optional[ClienteResumenDTO]
    items:      list
    total:      float
    estado:     str
    fecha:      Optional[str]
    vendedor_id: Optional[int]
    vendedor:   Optional[VendedorResumenDTO]
    created_at: Optional[str]
