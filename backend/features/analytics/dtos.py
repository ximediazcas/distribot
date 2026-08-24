from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel


class PeriodoForecastDTO(BaseModel):
    periodo: int
    proyeccion_qty: float
    confianza: float  # 0.0 – 1.0


class ForecastDTO(BaseModel):
    producto_id: int
    producto_nombre: str
    sede_id: Optional[int] = None
    periodos: list[PeriodoForecastDTO]
    from_cache: bool
    computed_at: datetime

    class Config:
        from_attributes = True


class EstacionalidadDTO(BaseModel):
    producto_id: int
    producto_nombre: str
    tiene_estacionalidad: Optional[bool] = None   # None = datos insuficientes (<12 meses)
    pico_mes: Optional[int] = None                # 1–12
    valle_mes: Optional[int] = None               # 1–12
    indices_estacionalidad: dict[str, float] = {} # {"1": 0.8, "2": 1.2, ...}
    from_cache: bool
    computed_at: datetime

    class Config:
        from_attributes = True


class TopProductoDTO(BaseModel):
    producto_id: int
    producto_nombre: str
    criterio: str   # volumen | margen | rotacion
    valor: float
    unidad: str     # unidades | S/ | veces/año


class TendenciaDTO(BaseModel):
    periodo: str        # "2026-05" | "2026-W20" | "2026-05-09"
    fecha_inicio: date
    total_qty: float
    total_monto: float


class CacheInvalidarResultDTO(BaseModel):
    invalidated: int
