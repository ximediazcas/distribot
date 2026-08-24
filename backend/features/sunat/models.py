from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Boolean,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.database.models import AuditableModel, Base


class SunatDocumento(AuditableModel):
    __tablename__ = "sunat_documentos"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    # Tipos: 01=Factura, 03=Boleta, 07=Nota Crédito, 08=Nota Débito, 09=Guía Remisión
    tipo_doc        = Column(String(2), nullable=False)
    serie           = Column(String(4), nullable=False)   # F001, B001, FC01...
    correlativo     = Column(Integer, nullable=False)
    numero_completo = Column(String(20), nullable=False)  # F001-00000001
    # aceptado | rechazado | en_proceso | pendiente | anulado
    estado_sunat    = Column(String(20), nullable=False, default="pendiente")
    xml_content     = Column(Text, nullable=True)
    pdf_url         = Column(String(500), nullable=True)
    provider_code   = Column(String(30), nullable=False, default="mock")
    codigo_cdr      = Column(String(100), nullable=True)
    fecha_emision   = Column(DateTime, nullable=False, default=func.now())
    monto_base      = Column(Numeric(12, 2), nullable=False)
    igv             = Column(Numeric(12, 2), nullable=False)
    total           = Column(Numeric(12, 2), nullable=False)
    # nullable: notas crédito/débito no siempre tienen factura directa
    factura_id      = Column(Integer, ForeignKey("facturas.id"), nullable=True)
    # referencia al documento origen para notas crédito/débito
    sunat_doc_ref_id = Column(Integer, ForeignKey("sunat_documentos.id"), nullable=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", "numero_completo", name="uq_sunat_doc_tenant_numero"),
        Index("ix_sunat_documentos_tenant_tipo", "tenant_id", "tipo_doc"),
        Index("ix_sunat_documentos_tenant_estado", "tenant_id", "estado_sunat"),
        Index("ix_sunat_documentos_tenant_fecha", "tenant_id", "fecha_emision"),
        Index("ix_sunat_documentos_factura", "factura_id"),
    )

    factura      = relationship("Factura", foreign_keys=[factura_id])
    doc_referido = relationship("SunatDocumento", remote_side="SunatDocumento.id",
                                foreign_keys=[sunat_doc_ref_id])
    retenciones  = relationship("RetencionPercepcion", back_populates="sunat_doc")


class SunatRucCache(Base):
    """Cache global de consultas RUC (sin tenant_id — datos públicos de SUNAT)."""
    __tablename__ = "sunat_ruc_cache"

    ruc          = Column(String(11), primary_key=True)
    razon_social = Column(String(300), nullable=False)
    direccion    = Column(String(500), nullable=True)
    activo       = Column(Boolean, nullable=False, default=True)
    fetched_at   = Column(DateTime, nullable=False, default=func.now())


class SunatConfiguracion(AuditableModel):
    __tablename__ = "sunat_configuracion"

    id                               = Column(Integer, primary_key=True, autoincrement=True)
    # mock | cloudfy | apifact | facturaplus
    provider_code                    = Column(String(30), nullable=False, default="mock")
    ruc                              = Column(String(11), nullable=False)
    razon_social                     = Column(String(300), nullable=False)
    serie_factura                    = Column(String(4), nullable=False, default="F001")
    serie_boleta                     = Column(String(4), nullable=False, default="B001")
    siguiente_correlativo_factura    = Column(Integer, nullable=False, default=1)
    siguiente_correlativo_boleta     = Column(Integer, nullable=False, default=1)
    api_key_encrypted                = Column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint("tenant_id", name="uq_sunat_config_tenant"),
        Index("ix_sunat_configuracion_tenant", "tenant_id"),
    )


class RetencionPercepcion(AuditableModel):
    __tablename__ = "retencion_percepcion"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    sunat_doc_id   = Column(Integer, ForeignKey("sunat_documentos.id"), nullable=False)
    # retencion | percepcion
    tipo           = Column(String(15), nullable=False)
    porcentaje     = Column(Numeric(5, 2), nullable=False)
    base_imponible = Column(Numeric(12, 2), nullable=False)
    monto          = Column(Numeric(12, 2), nullable=False)

    __table_args__ = (
        Index("ix_retencion_percepcion_tenant", "tenant_id"),
        Index("ix_retencion_percepcion_doc", "sunat_doc_id"),
    )

    sunat_doc = relationship("SunatDocumento", back_populates="retenciones")
