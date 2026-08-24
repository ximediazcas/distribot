from sqlalchemy import (
    Boolean,
    Column,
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

from backend.database.models import AuditableModel, _JsonB


class CrmSegmento(AuditableModel):
    __tablename__ = "crm_segmentos"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    nombre     = Column(String(100), nullable=False)
    # volumen | margen | frecuencia | compuesto
    criterio   = Column(String(20), nullable=False)
    parametros = Column(_JsonB, nullable=True)
    activo     = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "nombre", name="uq_crm_segmentos_tenant_nombre"),
        Index("ix_crm_segmentos_tenant", "tenant_id"),
    )

    asignaciones = relationship("ClienteSegmento", back_populates="segmento")


class ClienteSegmento(AuditableModel):
    __tablename__ = "cliente_segmentos"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id     = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    segmento_id    = Column(Integer, ForeignKey("crm_segmentos.id"), nullable=False)
    valor_metrica  = Column(Numeric(14, 2), nullable=True)
    asignado_en    = Column(DateTime, nullable=False, default=func.now())

    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "cliente_id", "segmento_id",
            name="uq_cliente_segmento_tenant",
        ),
        Index("ix_cliente_segmentos_tenant_cliente", "tenant_id", "cliente_id"),
        Index("ix_cliente_segmentos_tenant_segmento", "tenant_id", "segmento_id"),
    )

    cliente  = relationship("Cliente", foreign_keys=[cliente_id])
    segmento = relationship("CrmSegmento", back_populates="asignaciones")


class ClienteContacto(AuditableModel):
    __tablename__ = "cliente_contactos"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id   = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    nombre       = Column(String(200), nullable=False)
    cargo        = Column(String(100), nullable=True)
    telefono     = Column(String(30), nullable=True)
    email        = Column(String(200), nullable=True)
    es_principal = Column(Boolean, nullable=False, default=False)
    activo       = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        Index("ix_cliente_contactos_tenant_cliente", "tenant_id", "cliente_id"),
    )

    cliente = relationship("Cliente", foreign_keys=[cliente_id])


class CrmAnotacion(AuditableModel):
    __tablename__ = "crm_anotaciones"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    # nota | visita | llamada | propuesta | seguimiento
    tipo       = Column(String(20), nullable=False)
    contenido  = Column(Text, nullable=False)

    __table_args__ = (
        Index("ix_crm_anotaciones_tenant_cliente", "tenant_id", "cliente_id"),
        Index("ix_crm_anotaciones_tenant_created", "tenant_id", "created_at"),
    )

    cliente = relationship("Cliente", foreign_keys=[cliente_id])
    usuario = relationship("User", foreign_keys=[usuario_id])
