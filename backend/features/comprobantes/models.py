from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB as _JSONB
from sqlalchemy.dialects.sqlite import JSON as _JSON
from sqlalchemy.orm import relationship

from backend.database.models import AuditableModel

_JsonB = _JSONB().with_variant(_JSON(), "sqlite")


class GuiaRemision(AuditableModel):
    __tablename__ = "guias_remision"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    sunat_doc_id     = Column(Integer, ForeignKey("sunat_documentos.id"), nullable=False)
    sede_origen_id   = Column(Integer, ForeignKey("sedes.id"), nullable=False)
    sede_destino_id  = Column(Integer, ForeignKey("sedes.id"), nullable=False)
    transferencia_id = Column(Integer, ForeignKey("transferencias.id"), nullable=True)
    transportista_ruc = Column(String(11), nullable=False)
    placa_vehiculo   = Column(String(20), nullable=False)
    fecha_traslado   = Column(DateTime, nullable=False)
    motivo_traslado  = Column(String(200), nullable=False)
    items            = Column(_JsonB, nullable=False, default=list)

    __table_args__ = (
        Index("ix_guias_remision_tenant", "tenant_id"),
        Index("ix_guias_remision_sunat_doc", "sunat_doc_id"),
        Index("ix_guias_remision_fecha", "tenant_id", "fecha_traslado"),
    )

    sunat_doc    = relationship("SunatDocumento", foreign_keys=[sunat_doc_id])
    sede_origen  = relationship("Sede", foreign_keys=[sede_origen_id])
    sede_destino = relationship("Sede", foreign_keys=[sede_destino_id])
    transferencia = relationship("Transferencia", foreign_keys=[transferencia_id])


class ComprobanteEnvio(AuditableModel):
    __tablename__ = "comprobante_envios"

    id           = Column(Integer, primary_key=True, autoincrement=True)
    sunat_doc_id = Column(Integer, ForeignKey("sunat_documentos.id"), nullable=False)
    destinatario = Column(String(200), nullable=False)
    # pendiente | enviado | error
    estado_envio = Column(String(20), nullable=False, default="pendiente")
    intento_num  = Column(Integer, nullable=False, default=1)
    error_msg    = Column(Text, nullable=True)
    enviado_at   = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_comprobante_envios_tenant", "tenant_id"),
        Index("ix_comprobante_envios_sunat_doc", "sunat_doc_id"),
    )

    sunat_doc = relationship("SunatDocumento", foreign_keys=[sunat_doc_id])
