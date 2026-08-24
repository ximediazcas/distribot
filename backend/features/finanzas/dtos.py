from typing import List, Optional

from pydantic import BaseModel, field_validator

METODOS_PAGO  = {"efectivo", "transferencia", "tarjeta", "yape", "plin"}
ESTADOS_ORDEN = ["pendiente", "aprobada", "en_proceso", "recibida", "cancelada"]

# ── Facturas ───────────────────────────────────────────────────────────────────

class ItemFacturaDTO(BaseModel):
    producto:    str
    cantidad:    float
    precio_unit: float


class FacturaCreateDTO(BaseModel):
    # cliente_id, no el nombre: con nombre libre se creaba un cliente nuevo por
    # cada variante de tipeo ("Bodega El Tigre" / "bodega el tigre" / "Bodgea...").
    cliente_id:        int
    items:             List[ItemFacturaDTO]
    fecha_vencimiento: Optional[str] = None

    @field_validator("cliente_id")
    @classmethod
    def cliente_id_valido(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Debe seleccionar un cliente")
        return v

    @field_validator("items")
    @classmethod
    def items_no_vacios(cls, v: list) -> list:
        if not v:
            raise ValueError("Debe incluir al menos un item")
        return v


class AnularFacturaDTO(BaseModel):
    motivo: str

    @field_validator("motivo")
    @classmethod
    def motivo_no_vacio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("El motivo de anulacion es obligatorio")
        return v.strip()


class FacturaDTO(BaseModel):
    id:         int
    numero:     str
    cliente:    str
    cliente_id: Optional[int]
    items:      list
    subtotal:   float
    igv:        float
    total:      float
    estado:     str
    fecha:      Optional[str]


# ── Pagos ──────────────────────────────────────────────────────────────────────

class PagoCreateDTO(BaseModel):
    factura_id: int
    monto:      float
    metodo:     str
    referencia: Optional[str] = ""
    fecha:      Optional[str] = None

    @field_validator("metodo")
    @classmethod
    def metodo_valido(cls, v: str) -> str:
        if v not in METODOS_PAGO:
            raise ValueError(f"Metodo invalido. Opciones: {', '.join(METODOS_PAGO)}")
        return v

    @field_validator("monto")
    @classmethod
    def monto_positivo(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("El monto debe ser mayor a 0")
        return v


class PagoDTO(BaseModel):
    id:         int
    factura_id: int
    monto:      float
    metodo:     str
    referencia: str
    fecha:      Optional[str]


# ── Órdenes de compra ─────────────────────────────────────────────────────────

class ItemOrdenDTO(BaseModel):
    producto_id: Optional[int] = None
    nombre:      str
    cantidad:    float
    precio_unit: float


class OrdenCreateDTO(BaseModel):
    proveedor_id:  int
    items:         List[ItemOrdenDTO]
    fecha_entrega: Optional[str] = None

    @field_validator("items")
    @classmethod
    def items_requeridos(cls, v: list) -> list:
        if not v:
            raise ValueError("Debe incluir al menos un item")
        return v


class OrdenUpdateDTO(BaseModel):
    """Edición de una orden abierta: ítems y/o fecha de entrega."""
    items:         List[ItemOrdenDTO]
    fecha_entrega: Optional[str] = None

    @field_validator("items")
    @classmethod
    def items_requeridos(cls, v: list) -> list:
        if not v:
            raise ValueError("Debe incluir al menos un item")
        return v


class OrdenEstadoDTO(BaseModel):
    estado: str

    @field_validator("estado")
    @classmethod
    def estado_valido(cls, v: str) -> str:
        if v not in ESTADOS_ORDEN:
            raise ValueError(f"Estado invalido. Opciones: {', '.join(ESTADOS_ORDEN)}")
        return v


class OrdenDTO(BaseModel):
    id:             int
    proveedor_id:   int
    proveedor:      str
    items:          list
    total:          float
    estado:         str
    fecha_creacion: Optional[str]
    fecha_entrega:  Optional[str]


# ── Proveedores ───────────────────────────────────────────────────────────────

class ProveedorCreateDTO(BaseModel):
    nombre:              str
    tipo_documento_id:   Optional[int] = None
    numero_documento:    Optional[str] = ""
    contacto:            Optional[str] = ""
    telefono:            Optional[str] = ""
    email:               Optional[str] = ""
    tiempo_entrega_dias: Optional[int] = 0

    @field_validator("nombre")
    @classmethod
    def nombre_requerido(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("El nombre no puede estar vacio")
        return v.strip()


class ProveedorUpdateDTO(BaseModel):
    nombre:              Optional[str] = None
    tipo_documento_id:   Optional[int] = None
    numero_documento:    Optional[str] = None
    contacto:            Optional[str] = None
    telefono:            Optional[str] = None
    email:               Optional[str] = None
    tiempo_entrega_dias: Optional[int] = None


class ProveedorDTO(BaseModel):
    id:                  int
    nombre:              str
    tipo_documento_id:   Optional[int]
    tipo_documento:      Optional[str]
    numero_documento:    str
    contacto:            str
    telefono:            str
    email:               str
    tiempo_entrega_dias: int
    rating:              float
    activo:              bool
    created_at:          Optional[str]


class VincularProductosDTO(BaseModel):
    producto_ids: List[int]
