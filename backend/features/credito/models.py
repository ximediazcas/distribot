from sqlalchemy import (
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.database.models import AuditableModel


class CreditoCliente(AuditableModel):
    __tablename__ = "credito_clientes"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id     = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    limite_credito = Column(Numeric(12, 2), nullable=False, default=0)
    dias_credito   = Column(Integer, nullable=False, default=30)
    saldo_actual   = Column(Numeric(12, 2), nullable=False, default=0)
    # activo | suspendido | bloqueado
    estado         = Column(String(20), nullable=False, default="activo")

    __table_args__ = (
        UniqueConstraint("tenant_id", "cliente_id", name="uq_credito_cliente_tenant"),
        Index("ix_credito_clientes_tenant", "tenant_id"),
    )

    cliente = relationship("Cliente", foreign_keys=[cliente_id])


class CuentaCobrar(AuditableModel):
    __tablename__ = "cuentas_cobrar"

    id                = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id        = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    factura_id        = Column(Integer, ForeignKey("facturas.id"), nullable=False)
    monto_original    = Column(Numeric(12, 2), nullable=False)
    monto_cobrado     = Column(Numeric(12, 2), nullable=False, default=0)
    saldo_pendiente   = Column(Numeric(12, 2), nullable=False)
    fecha_emision     = Column(DateTime, nullable=False, default=func.now())
    fecha_vencimiento = Column(DateTime, nullable=False)
    # pendiente | cobrado | vencido | castigado
    estado            = Column(String(20), nullable=False, default="pendiente")

    __table_args__ = (
        Index("ix_cuentas_cobrar_tenant_cliente", "tenant_id", "cliente_id"),
        Index("ix_cuentas_cobrar_tenant_estado", "tenant_id", "estado"),
    )

    cliente   = relationship("Cliente", foreign_keys=[cliente_id])
    factura   = relationship("Factura", foreign_keys=[factura_id])
    gestiones = relationship("GestionCobranza", back_populates="cuenta_cobrar")


class GestionCobranza(AuditableModel):
    __tablename__ = "gestion_cobranza"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    cuenta_cobrar_id = Column(Integer, ForeignKey("cuentas_cobrar.id"), nullable=False)
    usuario_id       = Column(Integer, ForeignKey("users.id"), nullable=True)
    # llamada | visita | email | whatsapp | otro
    tipo_contacto    = Column(String(20), nullable=False)
    # contactado | no_contacto | promesa_pago | rechazo
    resultado        = Column(String(20), nullable=False)
    promesa_fecha    = Column(Date, nullable=True)
    promesa_monto    = Column(Numeric(12, 2), nullable=True)
    nota             = Column(Text, nullable=True)

    __table_args__ = (
        Index("ix_gestion_cobranza_cuenta", "cuenta_cobrar_id"),
        Index("ix_gestion_cobranza_tenant", "tenant_id"),
    )

    cuenta_cobrar = relationship("CuentaCobrar", back_populates="gestiones")
    usuario       = relationship("User", foreign_keys=[usuario_id])
