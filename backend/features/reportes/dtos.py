from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, field_validator, model_validator


# ── Generar reporte ────────────────────────────────────────────────────────────

TIPOS_VALIDOS   = {"ventas", "inventario", "finanzas", "kpis", "cartera"}
FORMATOS_VALIDOS = {"excel", "pdf"}


class GenerarReporteDTO(BaseModel):
    tipo:        str
    formato:     str
    fecha_desde: date
    fecha_hasta: date
    filtros:     Optional[dict[str, Any]] = None

    @field_validator("tipo")
    @classmethod
    def tipo_valido(cls, v: str) -> str:
        if v not in TIPOS_VALIDOS:
            raise ValueError(f"tipo debe ser uno de: {', '.join(sorted(TIPOS_VALIDOS))}")
        return v

    @field_validator("formato")
    @classmethod
    def formato_valido(cls, v: str) -> str:
        if v not in FORMATOS_VALIDOS:
            raise ValueError(f"formato debe ser uno de: {', '.join(sorted(FORMATOS_VALIDOS))}")
        return v

    @model_validator(mode="after")
    def validate_rango(self) -> "GenerarReporteDTO":
        delta = (self.fecha_hasta - self.fecha_desde).days
        if delta < 0:
            raise ValueError("fecha_hasta debe ser igual o posterior a fecha_desde")
        if delta > 366:
            raise ValueError("El rango de fechas no puede superar 366 días")
        return self


# ── Reportes programados ───────────────────────────────────────────────────────

class ReporteProgramadoCreateDTO(BaseModel):
    nombre:    str
    tipo:      str
    formato:   str
    cron_expr: str
    emails:    list[str]
    filtros:   Optional[dict[str, Any]] = None

    @field_validator("tipo")
    @classmethod
    def tipo_valido(cls, v: str) -> str:
        if v not in TIPOS_VALIDOS:
            raise ValueError(f"tipo debe ser uno de: {', '.join(sorted(TIPOS_VALIDOS))}")
        return v

    @field_validator("formato")
    @classmethod
    def formato_valido(cls, v: str) -> str:
        if v not in FORMATOS_VALIDOS:
            raise ValueError(f"formato debe ser uno de: {', '.join(sorted(FORMATOS_VALIDOS))}")
        return v

    @field_validator("emails")
    @classmethod
    def max_5_emails(cls, v: list[str]) -> list[str]:
        if len(v) == 0:
            raise ValueError("Debe indicar al menos un email")
        if len(v) > 5:
            raise ValueError("Máximo 5 emails por reporte programado")
        return v

    @field_validator("nombre")
    @classmethod
    def nombre_no_vacio(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("El nombre no puede estar vacío")
        return v.strip()


class ReporteProgramadoUpdateDTO(BaseModel):
    nombre:    Optional[str]           = None
    cron_expr: Optional[str]           = None
    emails:    Optional[list[str]]     = None
    filtros:   Optional[dict[str, Any]] = None
    activo:    Optional[bool]          = None

    @field_validator("emails")
    @classmethod
    def max_5_emails(cls, v: Optional[list[str]]) -> Optional[list[str]]:
        if v is not None and len(v) > 5:
            raise ValueError("Máximo 5 emails por reporte programado")
        return v


class ReporteProgramadoDTO(BaseModel):
    id:          int
    nombre:      str
    tipo:        str
    formato:     str
    cron_expr:   str
    emails:      list[str]
    filtros:     Optional[dict[str, Any]]
    activo:      bool
    ultimo_envio: Optional[datetime]
    created_at:  Optional[datetime]

    model_config = {"from_attributes": True}


# ── Dashboard tokens ───────────────────────────────────────────────────────────

MODULES_VALIDOS = {"ventas", "inventario", "finanzas", "kpis", "cartera"}


class DashboardTokenCreateDTO(BaseModel):
    nombre:     Optional[str]       = None
    modules:    list[str]
    expires_at: Optional[datetime]  = None

    @field_validator("modules")
    @classmethod
    def modules_validos(cls, v: list[str]) -> list[str]:
        invalidos = set(v) - MODULES_VALIDOS
        if invalidos:
            raise ValueError(f"Módulos no válidos: {', '.join(invalidos)}. Válidos: {', '.join(sorted(MODULES_VALIDOS))}")
        if not v:
            raise ValueError("Debe especificar al menos un módulo")
        return v


class DashboardTokenDTO(BaseModel):
    id:         int
    token:      str
    nombre:     Optional[str]
    modules:    list[str]
    expires_at: Optional[datetime]
    activo:     bool
    created_at: Optional[datetime]
    url:        str = ""

    model_config = {"from_attributes": True}


# ── Dashboard público ──────────────────────────────────────────────────────────

class DashboardPublicoDTO(BaseModel):
    modules:      list[str]
    data:         dict[str, Any]
    generated_at: datetime


# ── BI Export ─────────────────────────────────────────────────────────────────

class BIExportDTO(BaseModel):
    tipo:     str
    page:     int
    per_page: int
    total:    int
    items:    list[dict[str, Any]]
