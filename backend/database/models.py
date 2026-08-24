"""
backend/database/models.py
Modelos SQLAlchemy — reemplaza database/schema.sql
Compatible con PostgreSQL (Supabase) y SQLite (desarrollo local)
"""

from sqlalchemy import (
    Column, Integer, String, Float, Text, BigInteger,
    Boolean, DateTime, ForeignKey, UniqueConstraint, Index, Numeric, JSON
)
from sqlalchemy.dialects.postgresql import JSONB as _JSONB

# JSONB en PostgreSQL (producción), JSON en otros dialectos (SQLite en tests)
_JsonB = _JSONB().with_variant(JSON(), "sqlite")
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func, text

Base = declarative_base()


# ─── ABSTRACT BASE MODELS ────────────────────────────────────────────────────────

class TenantAwareModel(Base):
    """Clase base para modelos multi-tenant."""
    __abstract__ = True
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)


class AuditableModel(TenantAwareModel):
    """Clase base para modelos auditables."""
    __abstract__ = True
    created_at = Column(DateTime, nullable=False, default=func.now())
    updated_at = Column(DateTime, nullable=True, default=func.now(), onupdate=func.now())


# ─── TENANTS ──────────────────────────────────────────────────────────────────

class Tenant(Base):
    __tablename__ = "tenants"

    id         = Column(String, primary_key=True)  # "cliente_1", "demo_cliente"
    nombre     = Column(String, nullable=False)
    activo     = Column(Boolean, nullable=False, default=True)
    plan       = Column(String, nullable=False, default="starter")  # starter | comercial | professional | empresarial
    created_at = Column(DateTime, nullable=False, default=func.now())
    webhook_url           = Column(String,   nullable=True)
    last_webhook_sent_at  = Column(DateTime, nullable=True)
    alert_email           = Column(String,   nullable=True)   # email de alertas por tenant

    # Landing pública: opt-in expreso para publicar el nombre comercial como
    # referencia. NULL == no autorizado (default falso).
    #
    # La Ley 29733 exige consentimiento *demostrable*, así que el booleano solo
    # puede activarse acompañado de cuándo y de quién lo dio del lado del
    # cliente. Al revocar, ambos campos se limpian: el consentimiento deja de
    # existir y la traza histórica queda en `audit_log`.
    permite_referencia         = Column(Boolean,  nullable=True, default=False)
    referencia_consentida_at   = Column(DateTime, nullable=True)
    referencia_consentida_por  = Column(String,   nullable=True)
    ciudad                     = Column(String,   nullable=True)

    # Relaciones
    productos   = relationship("Producto",  back_populates="tenant")
    api_keys    = relationship("ApiKey",    back_populates="tenant")
    users       = relationship("User",      back_populates="tenant")
    sedes       = relationship("Sede",      back_populates="tenant")
    proveedores = relationship("Proveedor", back_populates="tenant")
    clientes    = relationship("Cliente",   back_populates="tenant")


# ─── SEDES ────────────────────────────────────────────────────────────────────

class Sede(AuditableModel):
    __tablename__ = "sedes"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    nombre     = Column(String, nullable=False)          # "Principal", "Almacén Norte"
    direccion  = Column(String, default="")
    activo     = Column(Boolean, nullable=False, default=True)

    tenant = relationship("Tenant", back_populates="sedes")


# ─── TIPOS DE DOCUMENTO (catálogo global, sin tenant_id) ─────────────────────

class TipoDocumento(Base):
    __tablename__ = "tipos_documentos"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    nombre     = Column(String(30), nullable=False, unique=True)  # RUC, DNI, CE, PASAPORTE…
    activo     = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=func.now())


# ─── CATEGORÍAS ───────────────────────────────────────────────────────────────

class Categoria(AuditableModel):
    __tablename__ = "categorias"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    nombre     = Column(String(100), nullable=False)
    activo     = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "nombre", name="uq_categorias_tenant_nombre"),
    )

    tenant    = relationship("Tenant")
    productos = relationship("Producto", back_populates="categoria_rel")


# ─── PRODUCTOS ────────────────────────────────────────────────────────────────

class Producto(AuditableModel):
    __tablename__ = "productos"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    codigo        = Column(String, nullable=False)
    nombre        = Column(String, nullable=False)
    categoria_id  = Column(Integer, ForeignKey("categorias.id"), nullable=True)
    unidad        = Column(String, default="UND")
    precio_compra = Column(Float, default=0)
    precio_venta  = Column(Float, default=0)
    stock_min     = Column(Integer, default=0)
    activo        = Column(Boolean, default=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "codigo", name="uq_productos_tenant_codigo"),
    )

    # Relaciones
    tenant        = relationship("Tenant", back_populates="productos")
    categoria_rel = relationship("Categoria", back_populates="productos")
    stock         = relationship("Stock",   back_populates="producto", uselist=True)
    entradas      = relationship("Entrada", back_populates="producto")
    salidas       = relationship("Salida",  back_populates="producto")


# ─── STOCK ────────────────────────────────────────────────────────────────────

class Stock(TenantAwareModel):
    __tablename__ = "stock"

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    sede_id             = Column(Integer, ForeignKey("sedes.id"), nullable=True)
    producto_id         = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad            = Column(Integer, default=0)
    fecha_actualizacion = Column(DateTime, default=func.now())
    synced_at           = Column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "sede_id", "producto_id", name="uq_stock_tenant_sede_producto"),
        # PostgreSQL trata NULL != NULL, así que la UniqueConstraint no previene duplicados
        # cuando sede_id es NULL. Este índice parcial cubre ese caso.
        Index(
            "uq_stock_no_sede", "tenant_id", "producto_id",
            unique=True,
            postgresql_where=text("sede_id IS NULL"),
        ),
    )

    producto = relationship("Producto", back_populates="stock")


# ─── ENTRADAS ─────────────────────────────────────────────────────────────────

class Entrada(AuditableModel):
    __tablename__ = "entradas"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    sede_id      = Column(Integer, ForeignKey("sedes.id"), nullable=False)
    producto_id  = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad     = Column(Integer, nullable=False)
    proveedor_id = Column(Integer, ForeignKey("proveedores.id"), nullable=False)
    precio_unit  = Column(Float, default=0)
    fecha        = Column(DateTime, nullable=False)   # timestamp completo para cruce con cámaras
    observacion  = Column(Text, default="")
    referencia   = Column(String, default="")
    synced_at    = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_entradas_tenant_fecha", "tenant_id", "created_at"),
    )

    producto     = relationship("Producto", back_populates="entradas")
    proveedor_fk = relationship("Proveedor", foreign_keys=[proveedor_id])


# ─── SALIDAS ──────────────────────────────────────────────────────────────────

class Salida(AuditableModel):
    __tablename__ = "salidas"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    sede_id     = Column(Integer, ForeignKey("sedes.id"), nullable=True)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad    = Column(Integer, nullable=False)
    cliente_id  = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    precio_unit = Column(Float, default=0)
    fecha       = Column(DateTime, nullable=False)   # timestamp completo para cruce con cámaras
    observacion = Column(Text, default="")
    referencia  = Column(String, default="")
    synced_at   = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_salidas_tenant_fecha", "tenant_id", "created_at"),
    )

    producto    = relationship("Producto", back_populates="salidas")
    cliente_fk  = relationship("Cliente", foreign_keys=[cliente_id])


# ─── PROVEEDORES ──────────────────────────────────────────────────────────────

class Proveedor(AuditableModel):
    __tablename__ = "proveedores"

    id                   = Column(Integer, primary_key=True, autoincrement=True)
    nombre               = Column(String, nullable=False)
    tipo_documento_id    = Column(Integer, ForeignKey("tipos_documentos.id"), nullable=True)
    numero_documento     = Column(String, default="")
    contacto             = Column(String, default="")
    telefono             = Column(String, default="")
    email                = Column(String, default="")
    tiempo_entrega_dias  = Column(Integer, default=0)
    rating               = Column(Numeric(3, 2), default=0)   # 0.00 – 5.00
    activo               = Column(Boolean, nullable=False, default=True)

    tenant         = relationship("Tenant", back_populates="proveedores")
    tipo_documento = relationship("TipoDocumento")
    productos      = relationship("ProveedorProducto", back_populates="proveedor")


# ─── CLIENTES ─────────────────────────────────────────────────────────────────

class Cliente(AuditableModel):
    __tablename__ = "clientes"

    id                = Column(Integer, primary_key=True, autoincrement=True)
    nombre            = Column(String(200), nullable=False)
    tipo_documento_id = Column(Integer, ForeignKey("tipos_documentos.id"), nullable=True)
    numero_documento  = Column(String, nullable=False, default="")
    telefono          = Column(String(20), nullable=False, default="")
    email             = Column(String(200), nullable=False, default="")
    direccion         = Column(String(500), nullable=False, default="")
    activo            = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        Index("uq_clientes_tenant_numdoc", "tenant_id", "numero_documento",
              unique=True, postgresql_where=text("numero_documento != ''")),
    )

    tenant         = relationship("Tenant", back_populates="clientes")
    tipo_documento = relationship("TipoDocumento")


# ─── TRANSFERENCIAS ────────────────────────────────────────────────────────────

class Transferencia(AuditableModel):
    __tablename__ = "transferencias"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    sede_origen_id  = Column(Integer, ForeignKey("sedes.id"),     nullable=False)
    sede_destino_id = Column(Integer, ForeignKey("sedes.id"),     nullable=False)
    producto_id     = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad        = Column(Integer, nullable=False)
    fecha           = Column(DateTime, nullable=False, default=func.now())
    estado          = Column(String, nullable=False, default="completada")  # pendiente|completada|cancelada
    observacion     = Column(Text, default="")

    __table_args__ = (
        Index("ix_transferencias_tenant_fecha", "tenant_id", "created_at"),
    )

    tenant   = relationship("Tenant")
    producto = relationship("Producto")


# ─── FACTURAS ─────────────────────────────────────────────────────────────────

class Factura(AuditableModel):
    __tablename__ = "facturas"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    numero     = Column(String, nullable=False)          # correlativo: F001-0001
    subtotal   = Column(Numeric(10, 2), nullable=False)
    igv        = Column(Numeric(10, 2), nullable=False)  # 18% automático
    total      = Column(Numeric(10, 2), nullable=False)
    estado           = Column(String, nullable=False, default="pendiente")  # pendiente|pagada|anulada
    fecha            = Column(DateTime, nullable=False, default=func.now())
    es_credito       = Column(Boolean, nullable=True, default=False)
    cuenta_cobrar_id = Column(Integer, ForeignKey("cuentas_cobrar.id"), nullable=True)
    # SUNAT — agregados por feat_01_sunat_integration (nullable para compatibilidad)
    sunat_doc_id     = Column(Integer, ForeignKey("sunat_documentos.id"), nullable=True)
    tipo_doc_sunat   = Column(String(3), nullable=True)   # 01=Factura, 03=Boleta

    __table_args__ = (
        UniqueConstraint("tenant_id", "numero", name="uq_facturas_tenant_numero"),
        Index("ix_facturas_tenant_fecha", "tenant_id", "fecha"),
    )

    tenant     = relationship("Tenant")
    cliente    = relationship("Cliente", foreign_keys=[cliente_id])
    pagos      = relationship("Pago", back_populates="factura")
    lineas     = relationship("FacturaItem", back_populates="factura", cascade="all, delete-orphan", lazy="select")
    sunat_doc  = relationship("SunatDocumento", foreign_keys=[sunat_doc_id])


# ─── PAGOS ────────────────────────────────────────────────────────────────────

class Pago(AuditableModel):
    __tablename__ = "pagos"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    factura_id = Column(Integer, ForeignKey("facturas.id"), nullable=False)
    monto      = Column(Numeric(10, 2), nullable=False)
    metodo     = Column(String, nullable=False)  # efectivo|transferencia|tarjeta|yape|plin
    fecha      = Column(DateTime, nullable=False, default=func.now())
    referencia = Column(String, default="")

    tenant  = relationship("Tenant")
    factura = relationship("Factura", back_populates="pagos")


# ─── ÍTEMS DE FACTURA ─────────────────────────────────────────────────────────

class FacturaItem(TenantAwareModel):
    __tablename__ = "factura_items"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    factura_id  = Column(Integer, ForeignKey("facturas.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=True)
    producto    = Column(String(500), nullable=False)
    cantidad    = Column(Numeric(10, 2), nullable=False)
    precio_unit = Column(Numeric(10, 2), nullable=False)
    subtotal    = Column(Numeric(10, 2), nullable=False)
    created_at  = Column(DateTime, nullable=False, default=func.now())

    __table_args__ = (
        Index("ix_factura_items_factura_id", "factura_id"),
        Index("ix_factura_items_producto_id", "producto_id"),
    )

    factura      = relationship("Factura", back_populates="lineas")
    producto_rel = relationship("Producto", foreign_keys=[producto_id])


# ─── ÓRDENES DE COMPRA ────────────────────────────────────────────────────────

class OrdenCompra(AuditableModel):
    __tablename__ = "ordenes_compra"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    proveedor_id   = Column(Integer, ForeignKey("proveedores.id"), nullable=False)
    total          = Column(Numeric(10, 2), nullable=False)
    estado         = Column(String, nullable=False, default="pendiente")  # pendiente|aprobada|recibida|cancelada
    fecha_creacion = Column(DateTime, nullable=False, default=func.now())
    fecha_entrega  = Column(DateTime, nullable=True)
    es_automatica  = Column(Boolean, nullable=True, default=False)   # True si fue creada por AutoReorderService
    sugerencia_id  = Column(Integer, nullable=True)                  # ID interno de sugerencia de reorden

    __table_args__ = (
        Index("ix_ordenes_compra_tenant_estado", "tenant_id", "estado"),
    )

    tenant    = relationship("Tenant")
    proveedor = relationship("Proveedor")
    lineas    = relationship("OrdenCompraItem", back_populates="orden_compra", cascade="all, delete-orphan", lazy="select")


# ─── ÍTEMS DE ORDEN DE COMPRA ──────────────────────────────────────────────────

class OrdenCompraItem(TenantAwareModel):
    __tablename__ = "orden_compra_items"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    orden_compra_id = Column(Integer, ForeignKey("ordenes_compra.id"), nullable=False)
    producto_id     = Column(Integer, ForeignKey("productos.id"), nullable=True)
    nombre          = Column(String(500), nullable=False)
    cantidad        = Column(Numeric(10, 2), nullable=False)
    precio_unit     = Column(Numeric(10, 2), nullable=False)
    subtotal        = Column(Numeric(10, 2), nullable=False)
    created_at      = Column(DateTime, nullable=False, default=func.now())

    __table_args__ = (
        Index("ix_orden_compra_items_orden_id", "orden_compra_id"),
        Index("ix_orden_compra_items_producto_id", "producto_id"),
    )

    orden_compra = relationship("OrdenCompra", back_populates="lineas")
    producto_rel = relationship("Producto", foreign_keys=[producto_id])


# ─── PEDIDOS DE VENTA ─────────────────────────────────────────────────────────

class PedidoVenta(AuditableModel):
    __tablename__ = "pedidos_venta"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id  = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    items       = Column(JSON, nullable=False)  # [{producto_id, nombre, cantidad, precio_unit, subtotal}]
    total       = Column(Numeric(10, 2), nullable=False)
    estado      = Column(String, nullable=False, default="pendiente")  # pendiente|confirmado|entregado|cancelado
    fecha       = Column(DateTime, nullable=False, default=func.now())
    vendedor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    sede_id     = Column(Integer, ForeignKey("sedes.id"), nullable=True)   # sede del punto de venta (POS)

    __table_args__ = (
        Index("ix_pedidos_venta_tenant_fecha", "tenant_id", "fecha"),
    )

    tenant   = relationship("Tenant")
    cliente  = relationship("Cliente", foreign_keys=[cliente_id])
    vendedor = relationship("User")
    sede     = relationship("Sede", foreign_keys=[sede_id])


# ─── LOTES ────────────────────────────────────────────────────────────────────

class Lote(AuditableModel):
    __tablename__ = "lotes"

    id                    = Column(Integer, primary_key=True, autoincrement=True)
    sede_id               = Column(Integer, ForeignKey("sedes.id"), nullable=True)
    producto_id           = Column(Integer, ForeignKey("productos.id"), nullable=False)
    entrada_id            = Column(Integer, ForeignKey("entradas.id"), nullable=True)  # de qué entrada proviene
    lote_codigo           = Column(String, default="")    # código del proveedor
    cantidad              = Column(Integer, nullable=False)
    fecha_venc            = Column(DateTime, nullable=True)   # NULL = sin vencimiento
    activo                = Column(Boolean, nullable=False, default=True)
    qr_token              = Column(String(100), nullable=True, unique=True)   # token URL-safe para QR público
    sunat_codigo_producto = Column(String(50), nullable=True)                 # código GS1/SUNAT del producto

    producto = relationship("Producto")
    entrada  = relationship("Entrada")


# ─── AUTH ─────────────────────────────────────────────────────────────────────

class ApiKey(AuditableModel):
    __tablename__ = "api_keys"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    sede_id     = Column(Integer, ForeignKey("sedes.id"), nullable=True)  # agente asignado a esta sede
    key_hash    = Column(String, nullable=False, unique=True)  # SHA256
    descripcion = Column(String, default="")
    activa      = Column(Boolean, nullable=False, default=True)
    last_used   = Column(DateTime, nullable=True)

    tenant = relationship("Tenant", back_populates="api_keys")


class User(AuditableModel):
    __tablename__ = "users"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    sede_id       = Column(Integer, ForeignKey("sedes.id"), nullable=True)  # NULL = acceso a todas las sedes
    username      = Column(String, nullable=False)
    password_hash = Column(String, nullable=False)  # bcrypt
    nombre        = Column(String, default="")
    rol            = Column(String, nullable=False, default="operador")  # admin|ventas|finanzas|logistica|gerencia|operador
    panel_type     = Column(String(20), nullable=True)   # panel asignado al usuario
    allowed_modules = Column(JSON, nullable=True)         # {"modules": [...], "agent": "..."}
    activo         = Column(Boolean, nullable=False, default=True)
    last_login    = Column(DateTime, nullable=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "username", name="uq_users_tenant_username"),
    )

    tenant = relationship("Tenant", back_populates="users")


class AuthLog(Base):
    __tablename__ = "auth_logs"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    timestamp  = Column(DateTime, nullable=False, default=func.now())
    tenant_id  = Column(String, nullable=True)
    tipo       = Column(String, nullable=False)   # api_key | login | jwt
    resultado  = Column(String, nullable=False)   # ok | fail
    motivo     = Column(String, nullable=True)
    ip         = Column(String, nullable=True)
    user_agent = Column(String, nullable=True)


class ChatLog(AuditableModel):
    __tablename__ = "chat_logs"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    user_id    = Column(Integer, nullable=True)
    username   = Column(String, nullable=False, default="")
    session_id = Column(String, nullable=True)   # UUID agrupador de sesión
    role       = Column(String, nullable=False)   # user | assistant
    content    = Column(Text, nullable=False)
    tokens_in  = Column(Integer, nullable=True, default=0)   # tokens del prompt
    tokens_out = Column(Integer, nullable=True, default=0)   # tokens de la respuesta

    __table_args__ = (
        Index("ix_chat_logs_tenant_created", "tenant_id", "created_at"),
    )


# ─── PROVEEDOR ↔ PRODUCTO (tabla pivote) ──────────────────────────────────────

class ProveedorProducto(AuditableModel):
    __tablename__ = "proveedores_productos"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    proveedor_id = Column(Integer, ForeignKey("proveedores.id"), nullable=False)
    producto_id  = Column(Integer, ForeignKey("productos.id"),   nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "proveedor_id", "producto_id",
                         name="uq_prov_prod_tenant"),
    )

    tenant    = relationship("Tenant")
    proveedor = relationship("Proveedor", back_populates="productos")
    producto  = relationship("Producto")


# ─── AUDIT LOG DE NEGOCIO ─────────────────────────────────────────────────────

class AuditLog(AuditableModel):
    __tablename__ = "audit_log"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    usuario_id       = Column(Integer, ForeignKey("users.id"), nullable=True)
    accion           = Column(String(50), nullable=False)   # crear|actualizar|desactivar|anular
    tabla            = Column(String(50), nullable=False)   # clientes|facturas|pagos|ordenes_compra|pedidos_venta|salidas
    registro_id      = Column(Integer, nullable=True)
    datos_anteriores = Column(_JsonB, nullable=True)
    datos_nuevos     = Column(_JsonB, nullable=True)
    fuente           = Column(String(20), nullable=False, default="crud")  # crud | ia_chat

    __table_args__ = (
        Index("ix_audit_log_tenant_created", "tenant_id", "created_at"),
    )

    tenant  = relationship("Tenant")
    usuario = relationship("User", foreign_keys=[usuario_id])


# ─── SUSCRIPCIONES Y BILLING ──────────────────────────────────────────────────

class SubscriptionPlan(Base):
    """Catálogo normalizado de planes de suscripción."""
    __tablename__ = "subscription_plans"

    id                = Column(String, primary_key=True)  # starter, comercial, professional, empresarial
    nombre            = Column(String, nullable=False)
    precio_mes        = Column(Numeric(10, 2), nullable=False)
    max_usuarios      = Column(Integer, nullable=True)  # NULL = ilimitado
    max_sedes         = Column(Integer, nullable=True)
    max_agentes       = Column(Integer, nullable=True)
    max_consultas_ia  = Column(Integer, nullable=True)  # NULL = ilimitado
    incluye_sunat     = Column(Boolean, nullable=False, default=False)
    incluye_api       = Column(Boolean, nullable=False, default=False)
    incluye_sheets    = Column(Boolean, nullable=False, default=False)
    activo            = Column(Boolean, nullable=False, default=True)
    orden             = Column(Integer, nullable=False, default=0)


class TenantSubscription(AuditableModel):
    """Suscripción activa por tenant (relación 1:1 con Tenant)."""
    __tablename__ = "tenant_subscriptions"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    plan_id          = Column(String, ForeignKey("subscription_plans.id"), nullable=False)
    estado           = Column(String, nullable=False)  # activo | trial | vencido | suspendido
    fecha_inicio     = Column(DateTime, nullable=False, default=func.now())
    fecha_renovacion = Column(DateTime, nullable=False)
    ciclo            = Column(String, nullable=False, default="mensual")  # mensual | anual
    precio_pactado   = Column(Numeric(10, 2), nullable=True)  # puede diferir por descuentos
    notas            = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", name="uq_tenant_subscriptions_tenant_id"),
        Index("ix_tenant_subscriptions_estado_renovacion", "estado", "fecha_renovacion"),
    )

    plan = relationship("SubscriptionPlan")


class AddonSubscription(AuditableModel):
    """Add-ons activos por tenant."""
    __tablename__ = "addon_subscriptions"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    addon_code  = Column(String, nullable=False)  # sunat | google_sheets | sonnet_ia | sync_exe | extra_consultas | extra_sede | extra_usuarios
    activo      = Column(Boolean, nullable=False, default=True)
    precio_mes  = Column(Numeric(10, 2), nullable=False, default=0)
    limite_mes  = Column(Integer, nullable=True)  # ej: 100 para SUNAT, NULL = ilimitado
    notas       = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "addon_code", name="uq_addon_subscriptions_tenant_code"),
    )


class AIConsumptionDaily(TenantAwareModel):
    """Data Mart: consumo de IA diario agregado (tabla de hechos pre-agregada)."""
    __tablename__ = "ai_consumption_daily"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    fecha       = Column(DateTime, nullable=False)  # fecha del consumo
    agente      = Column(String, nullable=False)  # commercial | financial | logistics | analytics | orchestrator | legacy
    consultas   = Column(Integer, nullable=False, default=0)
    tokens_in   = Column(BigInteger, nullable=False, default=0)
    tokens_out  = Column(BigInteger, nullable=False, default=0)
    costo_usd   = Column(Numeric(10, 6), nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("tenant_id", "fecha", "agente", name="uq_ai_consumption_daily_tenant_fecha_agente"),
        Index("ix_ai_consumption_daily_tenant_fecha", "tenant_id", "fecha"),
        Index("ix_ai_consumption_daily_fecha", "fecha"),
    )


# ─── CHAT QUOTAS ──────────────────────────────────────────────────────────────

class ChatQuota(Base):
    """Contador mensual de mensajes de chat por tenant.
    Permite incremento atómico con ON CONFLICT DO UPDATE para evitar race conditions."""
    __tablename__ = "chat_quotas"

    id        = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    mes       = Column(Integer, nullable=False)   # número de mes: YYYYMM (ej: 202605)
    count     = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("tenant_id", "mes", name="uq_chat_quotas_tenant_mes"),
        Index("ix_chat_quotas_tenant_mes", "tenant_id", "mes"),
    )

    tenant = relationship("Tenant")


# ─── REPORTES PROGRAMADOS + DASHBOARD TOKENS ──────────────────────────────────

class ReporteProgramado(AuditableModel):
    """Reporte programado con cron expression y destinatarios por email."""
    __tablename__ = "reportes_programados"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    nombre      = Column(String(100), nullable=False)
    tipo        = Column(String(20),  nullable=False)   # ventas|inventario|finanzas|kpis|cartera
    formato     = Column(String(10),  nullable=False)   # excel|pdf
    cron_expr   = Column(String(100), nullable=False)
    emails      = Column(_JsonB,      nullable=False)   # max 5 direcciones
    filtros     = Column(_JsonB,      nullable=True)
    activo      = Column(Boolean,     nullable=False, default=True)
    ultimo_envio = Column(DateTime,   nullable=True)

    __table_args__ = (
        Index("ix_reportes_programados_tenant_activo", "tenant_id", "activo"),
    )


class DashboardToken(AuditableModel):
    """Token público para compartir un dashboard sin auth (scoped por modules)."""
    __tablename__ = "dashboard_tokens"

    id         = Column(Integer,  primary_key=True, autoincrement=True)
    token      = Column(String(100), nullable=False, unique=True)
    nombre     = Column(String(100), nullable=True)
    modules    = Column(_JsonB,   nullable=False)   # lista de módulos permitidos
    expires_at = Column(DateTime, nullable=True)
    activo     = Column(Boolean,  nullable=False, default=True)
    created_by = Column(Integer,  nullable=True)

    __table_args__ = (
        Index("ix_dashboard_tokens_tenant_activo", "tenant_id", "activo"),
        UniqueConstraint("token", name="uq_dashboard_tokens_token"),
    )


# Registrar modelos de features para que SQLAlchemy resuelva relaciones
# (ej. Factura.sunat_doc → SunatDocumento). Debe estar al final para evitar
# imports circulares — AuditableModel y Base ya están definidos arriba.
def _register_feature_models() -> None:
    import backend.features.sunat.models       # noqa: F401
    import backend.features.credito.models     # noqa: F401
    import backend.features.pos.models         # noqa: F401
    import backend.features.analytics.models   # noqa: F401
    import backend.features.comprobantes.models  # noqa: F401
    import backend.features.compras.models     # noqa: F401
    import backend.features.crm.models         # noqa: F401
    import backend.features.trazabilidad.models  # noqa: F401

_register_feature_models()