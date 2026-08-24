from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import func, desc
from sqlalchemy.orm import Session

from backend.database.models import Producto, Salida, Stock
from backend.features.analytics.models import AnalyticsCache
from backend.repositories.base_repository import BaseRepository


class AnalyticsCacheRepository(BaseRepository[AnalyticsCache]):
    model = AnalyticsCache

    def get_valid(self, cache_key: str) -> Optional[AnalyticsCache]:
        now = datetime.utcnow()
        return (
            self._base_query()
            .filter(
                AnalyticsCache.cache_key == cache_key,
                AnalyticsCache.expires_at > now,
            )
            .first()
        )

    def upsert(self, cache_key: str, resultado: dict, expires_at: datetime) -> None:
        existing = (
            self._base_query()
            .filter(AnalyticsCache.cache_key == cache_key)
            .first()
        )
        now = datetime.utcnow()
        if existing:
            existing.resultado  = resultado
            existing.computed_at = now
            existing.expires_at  = expires_at
            self._db.flush()
        else:
            self._db.add(
                AnalyticsCache(
                    tenant_id=self._tenant_id,
                    cache_key=cache_key,
                    resultado=resultado,
                    computed_at=now,
                    expires_at=expires_at,
                )
            )
            self._db.flush()

    def invalidar(self, producto_id: Optional[int] = None) -> int:
        q = self._base_query()
        if producto_id is not None:
            q = q.filter(AnalyticsCache.cache_key.contains(f":pid{producto_id}:"))
        rows = q.all()
        for row in rows:
            self._db.delete(row)
        self._db.flush()
        return len(rows)


class SalidasAnalyticsRepository:
    """Queries de solo lectura sobre salidas para analytics."""

    def __init__(self, db: Session, tenant_id: str) -> None:
        self._db = db
        self._tenant_id = tenant_id

    def get_daily_qty_90d(
        self, producto_id: int, sede_id: Optional[int] = None
    ) -> list:
        """Devuelve [(dia: date, total_qty: int)] últimos 90 días, ASC."""
        cutoff = datetime.utcnow() - timedelta(days=90)
        q = (
            self._db.query(
                func.date(Salida.fecha).label("dia"),
                func.sum(Salida.cantidad).label("total_qty"),
            )
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.producto_id == producto_id,
                Salida.fecha >= cutoff,
            )
        )
        if sede_id is not None:
            q = q.filter(Salida.sede_id == sede_id)
        return (
            q.group_by(func.date(Salida.fecha))
            .order_by(func.date(Salida.fecha))
            .all()
        )

    def get_monthly_qty_12m(self, producto_id: int) -> list:
        """Devuelve [(anio, mes, total_qty)] últimos 12 meses, ASC."""
        cutoff = datetime.utcnow() - timedelta(days=366)
        return (
            self._db.query(
                func.extract("year",  Salida.fecha).label("anio"),
                func.extract("month", Salida.fecha).label("mes"),
                func.sum(Salida.cantidad).label("total_qty"),
            )
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.producto_id == producto_id,
                Salida.fecha >= cutoff,
            )
            .group_by(
                func.extract("year",  Salida.fecha),
                func.extract("month", Salida.fecha),
            )
            .order_by(
                func.extract("year",  Salida.fecha),
                func.extract("month", Salida.fecha),
            )
            .all()
        )

    def get_top_volumen(self, fecha_desde: datetime, fecha_hasta: datetime, n: int) -> list:
        return (
            self._db.query(
                Salida.producto_id,
                func.sum(Salida.cantidad).label("valor"),
            )
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.fecha >= fecha_desde,
                Salida.fecha <= fecha_hasta,
            )
            .group_by(Salida.producto_id)
            .order_by(desc("valor"))
            .limit(n)
            .all()
        )

    def get_top_margen(self, fecha_desde: datetime, fecha_hasta: datetime, n: int) -> list:
        margen_expr = func.sum(
            Salida.cantidad * (Salida.precio_unit - Producto.precio_compra)
        ).label("valor")
        return (
            self._db.query(Salida.producto_id, margen_expr)
            .join(Producto, Salida.producto_id == Producto.id)
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.fecha >= fecha_desde,
                Salida.fecha <= fecha_hasta,
                Salida.precio_unit > 0,
            )
            .group_by(Salida.producto_id)
            .order_by(desc("valor"))
            .limit(n)
            .all()
        )

    def get_top_rotacion(
        self, fecha_desde: datetime, fecha_hasta: datetime, n: int
    ) -> list:
        periodo_dias = max((fecha_hasta.date() - fecha_desde.date()).days, 1)

        ventas_sq = (
            self._db.query(
                Salida.producto_id.label("producto_id"),
                func.sum(Salida.cantidad).label("ventas_qty"),
            )
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.fecha >= fecha_desde,
                Salida.fecha <= fecha_hasta,
            )
            .group_by(Salida.producto_id)
            .subquery("ventas")
        )

        stock_sq = (
            self._db.query(
                Stock.producto_id.label("producto_id"),
                func.avg(Stock.cantidad).label("avg_stock"),
            )
            .filter(Stock.tenant_id == self._tenant_id)
            .group_by(Stock.producto_id)
            .having(func.avg(Stock.cantidad) > 0)
            .subquery("stock_avg")
        )

        rotacion_col = (
            ventas_sq.c.ventas_qty / stock_sq.c.avg_stock * 365.0 / periodo_dias
        ).label("valor")

        return (
            self._db.query(ventas_sq.c.producto_id, rotacion_col)
            .join(stock_sq, ventas_sq.c.producto_id == stock_sq.c.producto_id)
            .order_by(rotacion_col.desc())
            .limit(n)
            .all()
        )

    def get_tendencia_dia(self, fecha_desde: datetime, fecha_hasta: datetime) -> list:
        return (
            self._db.query(
                func.date(Salida.fecha).label("periodo"),
                func.sum(Salida.cantidad).label("total_qty"),
                func.sum(Salida.cantidad * Salida.precio_unit).label("total_monto"),
            )
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.fecha >= fecha_desde,
                Salida.fecha <= fecha_hasta,
            )
            .group_by(func.date(Salida.fecha))
            .order_by(func.date(Salida.fecha))
            .all()
        )

    def get_tendencia_semana(self, fecha_desde: datetime, fecha_hasta: datetime) -> list:
        return (
            self._db.query(
                func.extract("year", Salida.fecha).label("anio"),
                func.extract("week", Salida.fecha).label("semana"),
                func.min(func.date(Salida.fecha)).label("fecha_inicio"),
                func.sum(Salida.cantidad).label("total_qty"),
                func.sum(Salida.cantidad * Salida.precio_unit).label("total_monto"),
            )
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.fecha >= fecha_desde,
                Salida.fecha <= fecha_hasta,
            )
            .group_by(
                func.extract("year", Salida.fecha),
                func.extract("week", Salida.fecha),
            )
            .order_by(
                func.extract("year", Salida.fecha),
                func.extract("week", Salida.fecha),
            )
            .all()
        )

    def get_tendencia_mes(self, fecha_desde: datetime, fecha_hasta: datetime) -> list:
        return (
            self._db.query(
                func.extract("year",  Salida.fecha).label("anio"),
                func.extract("month", Salida.fecha).label("mes"),
                func.min(func.date(Salida.fecha)).label("fecha_inicio"),
                func.sum(Salida.cantidad).label("total_qty"),
                func.sum(Salida.cantidad * Salida.precio_unit).label("total_monto"),
            )
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.fecha >= fecha_desde,
                Salida.fecha <= fecha_hasta,
            )
            .group_by(
                func.extract("year",  Salida.fecha),
                func.extract("month", Salida.fecha),
            )
            .order_by(
                func.extract("year",  Salida.fecha),
                func.extract("month", Salida.fecha),
            )
            .all()
        )
