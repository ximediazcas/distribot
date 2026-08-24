from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, field_validator


# ── Segmentos ──────────────────────────────────────────────────────────────────

class SegmentoCreateDTO(BaseModel):
    nombre:     str
    criterio:   str  # volumen | margen | frecuencia | compuesto
    parametros: Optional[dict[str, Any]] = None

    @field_validator("criterio")
    @classmethod
    def criterio_valido(cls, v: str) -> str:
        validos = {"volumen", "margen", "frecuencia", "compuesto"}
        if v not in validos:
            raise ValueError(f"criterio debe ser uno de: {', '.join(validos)}")
        return v

    @field_validator("nombre")
    @classmethod
    def nombre_no_vacio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("El nombre no puede estar vacío")
        return v.strip()


class SegmentoDTO(BaseModel):
    id:               int
    nombre:           str
    criterio:         str
    parametros:       Optional[dict[str, Any]]
    activo:           bool
    total_clientes:   int = 0
    created_at:       Optional[str]

    model_config = {"from_attributes": True}


class RecalcularResultDTO(BaseModel):
    actualizados: int


# ── Cliente-Segmento ───────────────────────────────────────────────────────────

class ClienteSegmentoDTO(BaseModel):
    segmento_id:    int
    segmento_nombre: str
    criterio:       str
    valor_metrica:  Optional[float]
    asignado_en:    datetime

    model_config = {"from_attributes": True}


# ── Contactos ─────────────────────────────────────────────────────────────────

class ContactoCreateDTO(BaseModel):
    nombre:       str
    cargo:        Optional[str] = None
    telefono:     Optional[str] = None
    email:        Optional[str] = None
    es_principal: bool = False

    @field_validator("nombre")
    @classmethod
    def nombre_no_vacio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("El nombre no puede estar vacío")
        return v.strip()


class ContactoDTO(BaseModel):
    id:           int
    cliente_id:   int
    nombre:       str
    cargo:        Optional[str]
    telefono:     Optional[str]
    email:        Optional[str]
    es_principal: bool
    activo:       bool

    model_config = {"from_attributes": True}


# ── Anotaciones ───────────────────────────────────────────────────────────────

class AnotacionCreateDTO(BaseModel):
    tipo:      str  # nota | visita | llamada | propuesta | seguimiento
    contenido: str

    @field_validator("tipo")
    @classmethod
    def tipo_valido(cls, v: str) -> str:
        validos = {"nota", "visita", "llamada", "propuesta", "seguimiento"}
        if v not in validos:
            raise ValueError(f"tipo debe ser uno de: {', '.join(validos)}")
        return v

    @field_validator("contenido")
    @classmethod
    def contenido_no_vacio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("El contenido no puede estar vacío")
        return v.strip()


class AnotacionDTO(BaseModel):
    id:           int
    cliente_id:   int
    usuario_id:   Optional[int]
    usuario_nombre: Optional[str]
    tipo:         str
    contenido:    str
    created_at:   Optional[datetime]

    model_config = {"from_attributes": True}


# ── Perfil y Historial ─────────────────────────────────────────────────────────

class CRMPerfilDTO(BaseModel):
    id:               int
    nombre:           str
    numero_documento: str
    telefono:         str
    email:            str
    direccion:        str
    activo:           bool
    total_compras:    float
    ticket_promedio:  float
    total_pedidos:    int
    ultimo_pedido:    Optional[datetime]
    segmentos:        list[ClienteSegmentoDTO]
    contacto_principal: Optional[ContactoDTO]


class HistorialClienteDTO(BaseModel):
    total_compras:  float
    ticket_promedio: float
    pedidos:        list[dict[str, Any]]
    facturas:       list[dict[str, Any]]
    pagos:          list[dict[str, Any]]


# ── Dashboard ─────────────────────────────────────────────────────────────────

class SegmentoDashboardDTO(BaseModel):
    segmento_id:    int
    nombre:         str
    cantidad:       int


class CRMDashboardDTO(BaseModel):
    total_clientes:            int
    clientes_activos:          int
    total_segmentos:           int
    top_segmentos:             list[SegmentoDashboardDTO]
    nuevas_anotaciones_7d:     int
    clientes_sin_actividad_30d: int
