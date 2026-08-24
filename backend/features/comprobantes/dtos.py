from datetime import datetime
from decimal import Decimal
from typing import Optional

import re

from pydantic import BaseModel, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ─── Boleta ───────────────────────────────────────────────────────────────────

class EmitirBoletaDTO(BaseModel):
    factura_id: int
    cliente_id: int
    # testing | produccion
    modo: str = "testing"

    @field_validator("modo")
    @classmethod
    def validate_modo(cls, v: str) -> str:
        if v not in ("testing", "produccion"):
            raise ValueError("modo debe ser 'testing' o 'produccion'")
        return v


# ─── Guía de Remisión ─────────────────────────────────────────────────────────

class ItemGuiaDTO(BaseModel):
    producto_id: int
    descripcion: str
    cantidad: Decimal
    unidad_medida: str = "NIU"

    @field_validator("cantidad")
    @classmethod
    def validate_cantidad(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("cantidad debe ser mayor a 0")
        return v


class EmitirGuiaRemisionDTO(BaseModel):
    sede_origen_id: int
    sede_destino_id: int
    transportista_ruc: str
    placa_vehiculo: str
    fecha_traslado: datetime
    motivo_traslado: str
    transferencia_id: Optional[int] = None
    items: list[ItemGuiaDTO]
    modo: str = "testing"

    @field_validator("transportista_ruc")
    @classmethod
    def validate_ruc(cls, v: str) -> str:
        if not v.isdigit() or len(v) != 11:
            raise ValueError("transportista_ruc debe tener exactamente 11 dígitos")
        return v

    @field_validator("items")
    @classmethod
    def validate_items(cls, v: list) -> list:
        if not v:
            raise ValueError("items no puede estar vacío")
        return v


# ─── Devolución ───────────────────────────────────────────────────────────────

class ItemDevolucionDTO(BaseModel):
    descripcion: str
    cantidad: Decimal
    precio_unit: Decimal
    producto_id: Optional[int] = None
    sede_id: Optional[int] = None

    @field_validator("cantidad", "precio_unit")
    @classmethod
    def validate_positivo(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("cantidad y precio_unit deben ser mayores a 0")
        return v


class DevolucionDTO(BaseModel):
    motivo: str
    items: list[ItemDevolucionDTO]
    monto_total: Decimal

    @field_validator("monto_total")
    @classmethod
    def validate_monto(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("monto_total debe ser mayor a 0")
        return v

    @field_validator("items")
    @classmethod
    def validate_items(cls, v: list) -> list:
        if not v:
            raise ValueError("items no puede estar vacío")
        return v


# ─── Anulación ────────────────────────────────────────────────────────────────

class AnularDTO(BaseModel):
    motivo: str
    monto: Decimal

    @field_validator("monto")
    @classmethod
    def validate_monto(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("monto debe ser mayor a 0")
        return v


# ─── Envío por email ──────────────────────────────────────────────────────────

class EnviarEmailDTO(BaseModel):
    destinatario: str

    @field_validator("destinatario")
    @classmethod
    def validate_email(cls, v: str) -> str:
        if not _EMAIL_RE.match(v):
            raise ValueError("destinatario debe ser un email válido")
        return v.lower()


# ─── Respuestas ───────────────────────────────────────────────────────────────

class ComprobanteResultadoDTO(BaseModel):
    sunat_doc_id: int
    numero: str
    estado: str

    model_config = {"from_attributes": True}


class GuiaRemisionResultadoDTO(BaseModel):
    guia_remision_id: int
    sunat_doc_id: int
    numero: str
    estado: str

    model_config = {"from_attributes": True}


class DevolucionResultadoDTO(BaseModel):
    nota_credito_doc_id: int
    numero: str

    model_config = {"from_attributes": True}


class AnularResultadoDTO(BaseModel):
    nota_debito_doc_id: int
    numero: str

    model_config = {"from_attributes": True}


class EnviarEmailResultadoDTO(BaseModel):
    enviado: bool
    intento_num: int
    mensaje: str

    model_config = {"from_attributes": True}
