from sqlalchemy import (
    Boolean, Column, DateTime, ForeignKey, Index, Integer, Numeric, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.database.models import AuditableModel, _JsonB


class HistorialPrecioProveedor(AuditableModel):
    __tablename__ = "historial_precios_proveedor"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    proveedor_id    = Column(Integer, ForeignKey("proveedores.id"), nullable=False)
    producto_id     = Column(Integer, ForeignKey("productos.id"), nullable=False)
    precio_unit     = Column(Numeric(12, 2), nullable=False)
    orden_compra_id = Column(Integer, ForeignKey("ordenes_compra.id"), nullable=True)
    fecha           = Column(DateTime, nullable=False, default=func.now())
    variacion_pct   = Column(Numeric(6, 3), nullable=True)

    __table_args__ = (
        Index("ix_hist_precios_tenant_producto",  "tenant_id", "producto_id"),
        Index("ix_hist_precios_tenant_proveedor", "tenant_id", "proveedor_id"),
        Index("ix_hist_precios_fecha",            "fecha"),
    )

    proveedor    = relationship("Proveedor")
    producto     = relationship("Producto")
    orden_compra = relationship("OrdenCompra")


class ReordenConfig(AuditableModel):
    __tablename__ = "reorden_config"

    id                     = Column(Integer, primary_key=True, autoincrement=True)
    producto_id            = Column(Integer, ForeignKey("productos.id"), nullable=False)
    auto_reorden           = Column(Boolean, nullable=False, default=False)
    cantidad_reorden       = Column(Integer, nullable=True)
    proveedor_preferido_id = Column(Integer, ForeignKey("proveedores.id"), nullable=True)
    descuento_volumen      = Column(_JsonB, nullable=True)
    alerta_aumento_pct     = Column(Numeric(5, 2), nullable=False, default=10)

    __table_args__ = (
        UniqueConstraint("tenant_id", "producto_id", name="uq_reorden_config_tenant_producto"),
        Index("ix_reorden_config_tenant_producto", "tenant_id", "producto_id"),
    )

    producto            = relationship("Producto")
    proveedor_preferido = relationship("Proveedor", foreign_keys=[proveedor_preferido_id])
