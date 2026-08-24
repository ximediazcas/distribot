from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator


# ─── REQUEST DTOs ─────────────────────────────────────────────────────────────

class AbrirSesionDTO(BaseModel):
    sede_id:        int
    monto_apertura: Decimal = Decimal("0")


class CerrarSesionDTO(BaseModel):
    monto_cierre_real: Decimal
    observacion:       Optional[str] = None


class VentaPOSItemDTO(BaseModel):
    producto_id: int
    nombre:      str
    cantidad:    int
    precio_unit: Decimal

    @field_validator("cantidad")
    @classmethod
    def cantidad_positiva(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("La cantidad debe ser mayor a 0")
        return v

    @field_validator("precio_unit")
    @classmethod
    def precio_positivo(cls, v: Decimal) -> Decimal:
        if v < Decimal("0"):
            raise ValueError("El precio unitario no puede ser negativo")
        return v


class PagoItemDTO(BaseModel):
    metodo: str   # efectivo | yape | plin | tarjeta | transferencia
    monto:  Decimal

    @field_validator("monto")
    @classmethod
    def monto_positivo(cls, v: Decimal) -> Decimal:
        if v <= Decimal("0"):
            raise ValueError("El monto de pago debe ser mayor a 0")
        return v

    @field_validator("metodo")
    @classmethod
    def metodo_valido(cls, v: str) -> str:
        validos = {"efectivo", "yape", "plin", "tarjeta", "transferencia"}
        if v not in validos:
            raise ValueError(f"Método de pago inválido. Opciones: {validos}")
        return v


class VentaPOSDTO(BaseModel):
    sesion_caja_id:    int
    cliente_id:        int
    items:             list[VentaPOSItemDTO]
    pagos:             list[PagoItemDTO]
    emitir_comprobante: bool = True

    @field_validator("items")
    @classmethod
    def items_no_vacios(cls, v: list) -> list:
        if not v:
            raise ValueError("La venta debe tener al menos un ítem")
        return v

    @field_validator("pagos")
    @classmethod
    def pagos_no_vacios(cls, v: list) -> list:
        if not v:
            raise ValueError("La venta debe tener al menos un método de pago")
        return v


# ─── RESPONSE DTOs ────────────────────────────────────────────────────────────

class SesionCajaDTO(BaseModel):
    id:                    int
    sede_id:               int
    usuario_id:            int
    estado:                str
    monto_apertura:        Decimal
    monto_cierre_esperado: Optional[Decimal]
    monto_cierre_real:     Optional[Decimal]
    diferencia:            Optional[Decimal]
    requiere_supervision:  Optional[bool]
    fecha_apertura:        datetime
    fecha_cierre:          Optional[datetime]
    observacion_cierre:    Optional[str]

    model_config = {"from_attributes": True}


class POSVentaResultDTO(BaseModel):
    pos_venta_id:   int
    numero_recibo:  str
    factura_id:     Optional[int]
    total:          Decimal
    cambio:         Decimal


class ResumenCajaPagoDTO(BaseModel):
    metodo: str
    total:  Decimal


class ResumenCajaDTO(BaseModel):
    sesion_id:          int
    num_ventas:         int
    total_ventas:       Decimal
    ventas_por_metodo:  list[ResumenCajaPagoDTO]
    monto_apertura:     Decimal
    monto_cierre_esperado: Optional[Decimal]
    diferencia:         Optional[Decimal]
    requiere_supervision: Optional[bool]


class ProductoPOSDTO(BaseModel):
    producto_id:       int
    codigo:            str
    nombre:            str
    precio_venta:      Decimal
    stock_disponible:  int
    unidad:            str
