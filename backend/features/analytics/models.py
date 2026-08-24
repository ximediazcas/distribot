from sqlalchemy import Column, DateTime, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import relationship

from backend.database.models import TenantAwareModel, _JsonB
from sqlalchemy.sql import func


class AnalyticsCache(TenantAwareModel):
    """Re-exportación del modelo central para uso dentro del feature package."""
    __tablename__ = "analytics_cache"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    cache_key   = Column(String(200), nullable=False)
    resultado   = Column(_JsonB, nullable=False)
    computed_at = Column(DateTime, nullable=False, default=func.now())
    expires_at  = Column(DateTime, nullable=False)

    __table_args__ = (
        UniqueConstraint("tenant_id", "cache_key", name="uq_analytics_cache_tenant_key"),
        Index("ix_analytics_cache_tenant_key", "tenant_id", "cache_key"),
        Index("ix_analytics_cache_expires", "expires_at"),
    )

    tenant = relationship("Tenant")
