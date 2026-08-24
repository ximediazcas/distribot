from sqlalchemy import Column, ForeignKey, Index, Integer, String
from sqlalchemy.orm import relationship

from backend.database.models import AuditableModel


class LoteTrazabilidad(AuditableModel):
    """Historial de movimientos de un lote, poblado por EventBus handlers."""

    __tablename__ = "lote_trazabilidad"

    id               = Column(Integer, primary_key=True, autoincrement=True)
    lote_id          = Column(Integer, ForeignKey("lotes.id"), nullable=False)
    # entrada | salida | transferencia | ajuste
    evento           = Column(String(20), nullable=False)
    sede_id          = Column(Integer, ForeignKey("sedes.id"), nullable=True)
    sede_destino_id  = Column(Integer, ForeignKey("sedes.id"), nullable=True)
    cantidad         = Column(Integer, nullable=False)
    referencia_tabla = Column(String(50), nullable=True)  # entradas | salidas | transferencias
    referencia_id    = Column(Integer, nullable=True)
    usuario_id       = Column(Integer, ForeignKey("users.id"), nullable=True)

    __table_args__ = (
        Index("ix_lote_trazabilidad_lote_id", "lote_id"),
        Index("ix_lote_trazabilidad_tenant_created", "tenant_id", "created_at"),
    )

    lote         = relationship("Lote", foreign_keys=[lote_id])
    sede         = relationship("Sede", foreign_keys=[sede_id])
    sede_destino = relationship("Sede", foreign_keys=[sede_destino_id])
    usuario      = relationship("User", foreign_keys=[usuario_id])
