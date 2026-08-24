from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.database.models import AuditableModel


class SesionCaja(AuditableModel):
    __tablename__ = "sesiones_caja"

    id                    = Column(Integer, primary_key=True, autoincrement=True)
    sede_id               = Column(Integer, ForeignKey("sedes.id"), nullable=False)
    usuario_id            = Column(Integer, ForeignKey("users.id"), nullable=False)
    # abierta | cerrada
    estado                = Column(String(20), nullable=False, default="abierta")
    monto_apertura        = Column(Numeric(12, 2), nullable=False, default=0)
    monto_cierre_esperado = Column(Numeric(12, 2), nullable=True)
    monto_cierre_real     = Column(Numeric(12, 2), nullable=True)
    diferencia            = Column(Numeric(12, 2), nullable=True)
    requiere_supervision  = Column(Boolean, nullable=True, default=False)
    fecha_apertura        = Column(DateTime, nullable=False, default=func.now())
    fecha_cierre          = Column(DateTime, nullable=True)
    observacion_cierre    = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_sesiones_caja_tenant_estado", "tenant_id", "estado"),
        Index("ix_sesiones_caja_usuario", "usuario_id"),
    )

    sede    = relationship("Sede")
    usuario = relationship("User")
    ventas  = relationship("PosVenta", back_populates="sesion_caja")


class PosVenta(AuditableModel):
    __tablename__ = "pos_ventas"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    sesion_caja_id  = Column(Integer, ForeignKey("sesiones_caja.id"), nullable=False)
    pedido_venta_id = Column(Integer, ForeignKey("pedidos_venta.id"), nullable=False)
    factura_id      = Column(Integer, ForeignKey("facturas.id"), nullable=True)
    # [{metodo: "efectivo"|"yape"|"plin"|"tarjeta"|"transferencia", monto: Decimal}]
    metodos_pago    = Column(JSON, nullable=False)
    numero_recibo   = Column(String(50), nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "pedido_venta_id", name="uq_pos_venta_pedido"),
        UniqueConstraint("tenant_id", "numero_recibo",   name="uq_pos_venta_recibo"),
        Index("ix_pos_ventas_sesion",  "sesion_caja_id"),
        Index("ix_pos_ventas_tenant",  "tenant_id"),
    )

    sesion_caja  = relationship("SesionCaja", back_populates="ventas")
    pedido_venta = relationship("PedidoVenta")
    factura      = relationship("Factura")
