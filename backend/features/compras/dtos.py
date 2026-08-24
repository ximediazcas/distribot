from datetime import datetime
from typing import Optional

from pydantic import BaseModel, field_validator


class SugerenciaReordenDTO(BaseModel):
    producto_id:           int
    producto_nombre:       str
    stock_actual:          int
    stock_min:             int
    deficit:               int
    cantidad_sugerida:     int
    proveedor_id:          Optional[int]   = None
    proveedor_nombre:      Optional[str]   = None
    precio_unit_estimado:  Optional[float] = None
    total_estimado:        Optional[float] = None
    descuento_pct:         float           = 0.0
    demand_forecast_30d:   Optional[float] = None
    tiene_orden_activa:    bool            = False


class AprobacionItemDTO(BaseModel):
    producto_id: int
    cantidad:    int
    proveedor_id: int
    precio_unit: float


class AprobarSugerenciasDTO(BaseModel):
    items: list[AprobacionItemDTO]


class AprobarResultDTO(BaseModel):
    ordenes_creadas: list[int]


class PrecioHistorialDTO(BaseModel):
    id:              int
    producto_id:     int
    producto_nombre: str
    proveedor_id:    int
    proveedor_nombre: str
    precio_unit:     float
    variacion_pct:   Optional[float] = None
    orden_compra_id: Optional[int]   = None
    fecha:           datetime

    class Config:
        from_attributes = True


class AlertaPrecioDTO(BaseModel):
    producto_id:      int
    producto_nombre:  str
    proveedor_id:     int
    proveedor_nombre: str
    precio_anterior:  float
    precio_actual:    float
    variacion_pct:    float
    fecha:            datetime


class ReordenConfigDTO(BaseModel):
    producto_id:            int
    auto_reorden:           bool
    cantidad_reorden:       Optional[int]   = None
    proveedor_preferido_id: Optional[int]   = None
    descuento_volumen:      Optional[list]  = None
    alerta_aumento_pct:     float           = 10.0

    class Config:
        from_attributes = True


class ReordenConfigUpdateDTO(BaseModel):
    auto_reorden:           bool
    cantidad_reorden:       Optional[int]  = None
    proveedor_preferido_id: Optional[int]  = None
    descuento_volumen:      Optional[list] = None
    alerta_aumento_pct:     float          = 10.0

    @field_validator("descuento_volumen")
    @classmethod
    def validate_descuento_volumen(cls, v):
        if v is None:
            return v
        tramos = sorted(v, key=lambda x: x["cantidad_min"])
        for i, tramo in enumerate(tramos):
            if i > 0:
                prev = tramos[i - 1]
                prev_max = prev.get("cantidad_max")
                if prev_max is not None and tramo["cantidad_min"] <= prev_max:
                    raise ValueError("Los rangos de descuento_volumen se solapan")
        return tramos


class EjecutarReordenResultDTO(BaseModel):
    ordenes_creadas:          list[int]
    sugerencias_pendientes:   int
    omitidos_por_orden_activa: int
