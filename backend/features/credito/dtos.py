from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator


class CreditoClienteDTO(BaseModel):
    id:               int
    cliente_id:       int
    limite_credito:   Decimal
    dias_credito:     int
    saldo_actual:     Decimal
    saldo_disponible: Decimal
    estado:           str

    model_config = {"from_attributes": True}


class CreditoClienteUpdateDTO(BaseModel):
    limite_credito: Optional[Decimal] = None
    dias_credito:   Optional[int] = None


class SuspenderCreditoDTO(BaseModel):
    motivo: str


class CuentaCobrarDTO(BaseModel):
    id:                int
    cliente_id:        int
    factura_id:        int
    monto_original:    Decimal
    monto_cobrado:     Decimal
    saldo_pendiente:   Decimal
    fecha_emision:     datetime
    fecha_vencimiento: datetime
    estado:            str
    dias_vencido:      int

    model_config = {"from_attributes": True}


class GestionCobranzaCreateDTO(BaseModel):
    cuenta_cobrar_id: int
    tipo_contacto:    str
    resultado:        str
    promesa_fecha:    Optional[date] = None
    promesa_monto:    Optional[Decimal] = None
    nota:             Optional[str] = None

    @field_validator("tipo_contacto")
    @classmethod
    def validar_tipo_contacto(cls, v: str) -> str:
        opciones = {"llamada", "visita", "email", "whatsapp", "otro"}
        if v not in opciones:
            raise ValueError(f"tipo_contacto debe ser uno de {sorted(opciones)}")
        return v

    @field_validator("resultado")
    @classmethod
    def validar_resultado(cls, v: str) -> str:
        opciones = {"contactado", "no_contacto", "promesa_pago", "rechazo"}
        if v not in opciones:
            raise ValueError(f"resultado debe ser uno de {sorted(opciones)}")
        return v


class GestionCobranzaDTO(BaseModel):
    id:               int
    cuenta_cobrar_id: int
    usuario_id:       Optional[int]
    tipo_contacto:    str
    resultado:        str
    promesa_fecha:    Optional[date]
    promesa_monto:    Optional[Decimal]
    nota:             Optional[str]
    created_at:       Optional[datetime]

    model_config = {"from_attributes": True}


class CreditoCheckDTO(BaseModel):
    disponible:              bool
    saldo_disponible:        Decimal
    limite:                  Decimal
    saldo_actual:            Decimal
    estado:                  str
    requiere_override_admin: bool


class AlertaCreditoDTO(BaseModel):
    cliente_id:      int
    nombre_cliente:  str
    tipo:            str  # limite_80pct | vencido_sin_gestion
    detalle:         str
    saldo_actual:    Decimal
    limite_credito:  Decimal
    porcentaje_uso:  float
