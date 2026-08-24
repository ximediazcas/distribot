from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class MovimientoLoteDTO(BaseModel):
    id:               int
    evento:           str
    cantidad:         int
    sede_id:          Optional[int]
    sede_nombre:      Optional[str]
    sede_destino_id:  Optional[int]
    sede_destino_nombre: Optional[str]
    referencia_tabla: Optional[str]
    referencia_id:    Optional[int]
    usuario_id:       Optional[int]
    usuario_nombre:   Optional[str]
    created_at:       datetime

    class Config:
        from_attributes = True


class LoteTrazabilidadDTO(BaseModel):
    id:                    int
    lote_codigo:           str
    producto_id:           int
    producto_nombre:       str
    sede_id:               Optional[int]
    sede_nombre:           Optional[str]
    cantidad:              int
    fecha_venc:            Optional[datetime]
    activo:                bool
    qr_token:              Optional[str]
    qr_url:                Optional[str]
    sunat_codigo_producto: Optional[str]
    created_at:            datetime
    movimientos:           list[MovimientoLoteDTO]

    class Config:
        from_attributes = True


class LotePublicoDTO(BaseModel):
    """Información pública del lote expuesta sin auth. Sin precio ni datos del tenant."""
    lote_codigo:           str
    producto_nombre:       str
    cantidad:              int
    fecha_venc:            Optional[datetime]
    activo:                bool
    sunat_codigo_producto: Optional[str]
    created_at:            datetime
    movimientos_count:     int

    class Config:
        from_attributes = True


class AuditLogDTO(BaseModel):
    id:               int
    usuario_id:       Optional[int]
    usuario_nombre:   Optional[str]
    accion:           str
    tabla:            str
    registro_id:      Optional[int]
    datos_anteriores: Optional[dict]
    datos_nuevos:     Optional[dict]
    fuente:           str
    created_at:       datetime

    class Config:
        from_attributes = True


class QRRegeneradoDTO(BaseModel):
    qr_token: str
    qr_url:   str
