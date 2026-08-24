"""
backend/schemas.py
Schemas Pydantic centralizados para todos los routers del proyecto.
"""

from typing import Optional, List

from pydantic import BaseModel, field_validator

# ─── Validadores reutilizables ────────────────────────────────────────────────

def _validate_cantidad_positiva(v: int) -> int:
    if v <= 0:
        raise ValueError("La cantidad debe ser mayor a 0")
    return v


# ─── Constantes de dominio ────────────────────────────────────────────────────

_TIPOS_DOC = ("RUC", "DNI", "CE", "PASAPORTE", "SIN_DOCUMENTO")

ESTADOS_ORDEN = ["pendiente", "aprobada", "en_proceso", "recibida", "cancelada"]

METODOS_PAGO = {"efectivo", "transferencia", "tarjeta", "yape", "plin"}


# ═══════════════════════════════════════════════════════════════
# INVENTARIO — Movimientos
# ═══════════════════════════════════════════════════════════════

class EntradaRequest(BaseModel):
    producto_id:  int
    cantidad:     int
    sede_id:      int
    proveedor_id: int
    precio_unit:  Optional[float] = 0
    observacion:  Optional[str]   = ""
    referencia:   Optional[str]   = ""
    lote_codigo:  Optional[str]   = ""
    fecha_venc:   Optional[str]   = None

    _validate_cantidad = field_validator("cantidad", mode="before")(_validate_cantidad_positiva)


class SalidaRequest(BaseModel):
    producto_id: int
    cantidad:    int
    sede_id:     Optional[int]   = None
    cliente_id:  Optional[int]   = None
    precio_unit: Optional[float] = 0
    observacion: Optional[str]   = ""
    referencia:  Optional[str]   = ""

    _validate_cantidad = field_validator("cantidad", mode="before")(_validate_cantidad_positiva)


class TransferenciaRequest(BaseModel):
    producto_id:     int
    cantidad:        int
    sede_origen_id:  int
    sede_destino_id: int
    observacion:     Optional[str] = ""

    _validate_cantidad = field_validator("cantidad", mode="before")(_validate_cantidad_positiva)


class EntradaUpdateRequest(BaseModel):
    sede_id:      Optional[int]   = None
    cantidad:     Optional[int]   = None
    proveedor_id: Optional[int]   = None
    precio_unit:  Optional[float] = None
    observacion:  Optional[str]   = None
    referencia:   Optional[str]   = None


class SalidaUpdateRequest(BaseModel):
    sede_id:     Optional[int]   = None
    cantidad:    Optional[int]   = None
    precio_unit: Optional[float] = None
    observacion: Optional[str]   = None
    referencia:  Optional[str]   = None


class TransferenciaUpdateRequest(BaseModel):
    cantidad:    Optional[int] = None
    observacion: Optional[str] = None


# ═══════════════════════════════════════════════════════════════
# NEGOCIO — Clientes
# ═══════════════════════════════════════════════════════════════

class ClienteCreate(BaseModel):
    nombre:            str
    tipo_documento_id: Optional[int] = None
    numero_documento:  Optional[str] = ""
    telefono:          Optional[str] = ""
    email:             Optional[str] = ""
    direccion:         Optional[str] = ""

    @field_validator("nombre")
    @classmethod
    def nombre_no_vacio(cls, v):
        if not v.strip():
            raise ValueError("El nombre no puede estar vacío")
        if len(v) > 200:
            raise ValueError("El nombre no puede superar 200 caracteres")
        return v.strip()


class ClienteUpdate(BaseModel):
    nombre:            Optional[str] = None
    tipo_documento_id: Optional[int] = None
    numero_documento:  Optional[str] = None
    telefono:          Optional[str] = None
    email:             Optional[str] = None
    direccion:         Optional[str] = None

    @field_validator("nombre")
    @classmethod
    def nombre_valido(cls, v):
        if v is not None:
            if not v.strip():
                raise ValueError("El nombre no puede estar vacío")
            if len(v) > 200:
                raise ValueError("Nombre máximo 200 caracteres")
            return v.strip()
        return v


# ═══════════════════════════════════════════════════════════════
# INVENTARIO — Categorías
# ═══════════════════════════════════════════════════════════════

class CategoriaCreate(BaseModel):
    nombre: str

    @field_validator("nombre")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("El nombre no puede estar vacío")
        return v.strip()


class CategoriaUpdate(BaseModel):
    nombre: str

    @field_validator("nombre")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("El nombre no puede estar vacío")
        return v.strip()


# ═══════════════════════════════════════════════════════════════
# INVENTARIO — Productos
# ═══════════════════════════════════════════════════════════════

class ProductoCreate(BaseModel):
    codigo:        Optional[str]   = None
    nombre:        str
    categoria_id:  Optional[int]  = None
    unidad:        str            = "UND"
    precio_compra: float          = 0.0
    precio_venta:  float          = 0.0
    stock_min:     int            = 0

    @field_validator("nombre")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("El campo no puede estar vacío")
        return v.strip()


class ProductoUpdate(BaseModel):
    nombre:        Optional[str]   = None
    categoria_id:  Optional[int]   = None
    unidad:        Optional[str]   = None
    precio_compra: Optional[float] = None
    precio_venta:  Optional[float] = None
    stock_min:     Optional[int]   = None


# ═══════════════════════════════════════════════════════════════
# NEGOCIO — Finanzas
# ═══════════════════════════════════════════════════════════════

class ItemFactura(BaseModel):
    producto:    str
    cantidad:    float
    precio_unit: float


class ItemOrden(BaseModel):
    producto_id: Optional[int] = None
    nombre:      str
    cantidad:    float
    precio_unit: float


class FacturaCreate(BaseModel):
    cliente:           str
    items:             List[ItemFactura]
    fecha_vencimiento: Optional[str] = None

    @field_validator("cliente")
    @classmethod
    def cliente_no_vacio(cls, v):
        if not v or not v.strip():
            raise ValueError("El cliente no puede estar vacío")
        return v.strip()

    @field_validator("items")
    @classmethod
    def items_no_vacios(cls, v):
        if not v:
            raise ValueError("Debe incluir al menos un item")
        return v


class AnularFacturaBody(BaseModel):
    motivo: str

    @field_validator("motivo")
    @classmethod
    def motivo_no_vacio(cls, v):
        if not v or not v.strip():
            raise ValueError("El motivo de anulación es obligatorio")
        return v.strip()


class PagoCreate(BaseModel):
    factura_id: int
    monto:      float
    metodo:     str
    referencia: Optional[str] = ""
    fecha:      Optional[str] = None

    @field_validator("metodo")
    @classmethod
    def metodo_valido(cls, v):
        if v not in METODOS_PAGO:
            raise ValueError(f"Método inválido. Opciones: {', '.join(METODOS_PAGO)}")
        return v

    @field_validator("monto")
    @classmethod
    def monto_positivo(cls, v):
        if v <= 0:
            raise ValueError("El monto debe ser mayor a 0")
        return v


class OrdenCreate(BaseModel):
    proveedor_id:  int
    items:         List[ItemOrden]
    fecha_entrega: Optional[str] = None

    @field_validator("items")
    @classmethod
    def items_requeridos(cls, v):
        if not v:
            raise ValueError("Debe incluir al menos un item")
        return v


class OrdenEstado(BaseModel):
    estado: str

    @field_validator("estado")
    @classmethod
    def estado_valido(cls, v):
        if v not in ESTADOS_ORDEN:
            raise ValueError(f"Estado inválido. Opciones: {', '.join(ESTADOS_ORDEN)}")
        return v


class ProveedorCreate(BaseModel):
    nombre:              str
    tipo_documento_id:   Optional[int] = None
    numero_documento:    Optional[str] = ""
    contacto:            Optional[str] = ""
    telefono:            Optional[str] = ""
    email:               Optional[str] = ""
    tiempo_entrega_dias: Optional[int] = 0

    @field_validator("nombre")
    @classmethod
    def nombre_requerido(cls, v):
        if not v.strip():
            raise ValueError("El nombre no puede estar vacío")
        return v.strip()


class ProveedorUpdate(BaseModel):
    nombre:              Optional[str] = None
    tipo_documento_id:   Optional[int] = None
    numero_documento:    Optional[str] = None
    contacto:            Optional[str] = None
    telefono:            Optional[str] = None
    email:               Optional[str] = None
    tiempo_entrega_dias: Optional[int] = None
