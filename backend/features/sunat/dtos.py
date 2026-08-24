from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, field_validator


# ─── Emitir documentos ────────────────────────────────────────────────────────

class EmitirFacturaDTO(BaseModel):
    # 01=Factura, 03=Boleta
    tipo_doc: str = "01"
    # testing | produccion
    modo: str = "testing"

    @field_validator("tipo_doc")
    @classmethod
    def validate_tipo_doc(cls, v: str) -> str:
        if v not in ("01", "03"):
            raise ValueError("tipo_doc debe ser '01' (factura) o '03' (boleta)")
        return v

    @field_validator("modo")
    @classmethod
    def validate_modo(cls, v: str) -> str:
        if v not in ("testing", "produccion"):
            raise ValueError("modo debe ser 'testing' o 'produccion'")
        return v


class ItemNotaCreditoDTO(BaseModel):
    descripcion: str
    cantidad: Decimal
    precio_unit: Decimal


class NotaCreditoDTO(BaseModel):
    sunat_doc_id_ref: int
    motivo: str
    items: list[ItemNotaCreditoDTO]
    monto_total: Decimal

    @field_validator("monto_total")
    @classmethod
    def validate_monto(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("monto_total debe ser mayor a 0")
        return v


class NotaDebitoDTO(BaseModel):
    sunat_doc_id_ref: int
    motivo: str
    monto: Decimal

    @field_validator("monto")
    @classmethod
    def validate_monto(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("monto debe ser mayor a 0")
        return v


# ─── Respuestas de documentos ─────────────────────────────────────────────────

class SunatDocDTO(BaseModel):
    id: int
    tipo_doc: str
    serie: str
    correlativo: int
    numero_completo: str
    estado_sunat: str
    pdf_url: Optional[str]
    provider_code: str
    codigo_cdr: Optional[str]
    fecha_emision: datetime
    monto_base: Decimal
    igv: Decimal
    total: Decimal
    factura_id: Optional[int]

    model_config = {"from_attributes": True}


class EmitirResultadoDTO(BaseModel):
    sunat_doc_id: int
    numero_completo: str
    estado_sunat: str
    pdf_url: Optional[str]


# ─── RUC ──────────────────────────────────────────────────────────────────────

class RucInfoDTO(BaseModel):
    ruc: str
    razon_social: str
    direccion: Optional[str]
    activo: bool


# ─── Configuración ────────────────────────────────────────────────────────────

class SunatConfigDTO(BaseModel):
    provider_code: str
    ruc: str
    razon_social: str
    serie_factura: str
    serie_boleta: str
    siguiente_correlativo_factura: int
    siguiente_correlativo_boleta: int

    model_config = {"from_attributes": True}


class SunatConfigUpdateDTO(BaseModel):
    provider_code: Optional[str] = None
    ruc: Optional[str] = None
    razon_social: Optional[str] = None
    serie_factura: Optional[str] = None
    serie_boleta: Optional[str] = None
    api_key: Optional[str] = None

    @field_validator("ruc")
    @classmethod
    def validate_ruc(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and len(v) != 11:
            raise ValueError("RUC debe tener 11 dígitos")
        return v


# ─── Retención / Percepción ───────────────────────────────────────────────────

class RetencionDTO(BaseModel):
    tipo: str
    porcentaje: Decimal
    base_imponible: Decimal
    monto: Decimal

    model_config = {"from_attributes": True}


# ─── Filtros de listado ───────────────────────────────────────────────────────

class FiltrosDocumentosDTO(BaseModel):
    tipo_doc: Optional[str] = None
    estado: Optional[str] = None
    fecha_desde: Optional[datetime] = None
    fecha_hasta: Optional[datetime] = None
    page: int = 1
    per_page: int = 20


class ReenviarResultadoDTO(BaseModel):
    estado_sunat: str
    codigo_cdr: Optional[str]
