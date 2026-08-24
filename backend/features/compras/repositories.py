from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, func
from sqlalchemy.orm import Session

from backend.database.models import OrdenCompra, OrdenCompraItem, Producto, Proveedor, Salida, Stock
from backend.features.compras.models import HistorialPrecioProveedor, ReordenConfig
from backend.repositories.base_repository import BaseRepository


class HistorialPreciosRepository(BaseRepository[HistorialPrecioProveedor]):
    model = HistorialPrecioProveedor

    def get_ultimo_precio(self, proveedor_id: int, producto_id: int) -> Optional[HistorialPrecioProveedor]:
        return (
            self._base_query()
            .filter(
                HistorialPrecioProveedor.proveedor_id == proveedor_id,
                HistorialPrecioProveedor.producto_id == producto_id,
            )
            .order_by(HistorialPrecioProveedor.fecha.desc())
            .first()
        )

    def registrar(
        self,
        proveedor_id: int,
        producto_id: int,
        precio_unit: float,
        orden_compra_id: Optional[int] = None,
    ) -> HistorialPrecioProveedor:
        ultimo = self.get_ultimo_precio(proveedor_id, producto_id)
        variacion_pct = None
        if ultimo:
            prev = float(ultimo.precio_unit)
            if prev > 0:
                variacion_pct = round((precio_unit - prev) / prev * 100, 3)

        entry = HistorialPrecioProveedor(
            tenant_id=self._tenant_id,
            proveedor_id=proveedor_id,
            producto_id=producto_id,
            precio_unit=precio_unit,
            orden_compra_id=orden_compra_id,
            variacion_pct=variacion_pct,
            fecha=datetime.utcnow(),
        )
        return self.save(entry)

    def listar(
        self,
        producto_id: Optional[int],
        proveedor_id: Optional[int],
        page: int,
        per_page: int = 20,
    ) -> tuple[list, int]:
        q = self._base_query()
        if producto_id is not None:
            q = q.filter(HistorialPrecioProveedor.producto_id == producto_id)
        if proveedor_id is not None:
            q = q.filter(HistorialPrecioProveedor.proveedor_id == proveedor_id)
        total = q.count()
        items = (
            q.order_by(HistorialPrecioProveedor.fecha.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return items, total

    def get_alertas(self, alerta_pct: float = 10.0) -> list[HistorialPrecioProveedor]:
        """Entradas recientes con variacion_pct >= alerta_pct (solo aumentos)."""
        return (
            self._base_query()
            .filter(HistorialPrecioProveedor.variacion_pct >= alerta_pct)
            .order_by(HistorialPrecioProveedor.fecha.desc())
            .limit(200)
            .all()
        )


class ReordenConfigRepository(BaseRepository[ReordenConfig]):
    model = ReordenConfig

    def get_by_producto(self, producto_id: int) -> Optional[ReordenConfig]:
        return (
            self._base_query()
            .filter(ReordenConfig.producto_id == producto_id)
            .first()
        )

    def upsert(self, producto_id: int, data: dict) -> ReordenConfig:
        existing = self.get_by_producto(producto_id)
        if existing:
            for key, value in data.items():
                setattr(existing, key, value)
            self._db.flush()
            self._db.refresh(existing)
            return existing
        config = ReordenConfig(tenant_id=self._tenant_id, producto_id=producto_id, **data)
        return self.save(config)


class ComprasQueryRepository:
    """Queries de solo lectura para gestión de abastecimiento."""

    def __init__(self, db: Session, tenant_id: str) -> None:
        self._db = db
        self._tenant_id = tenant_id

    def get_productos_bajo_stock_min(self) -> list[tuple]:
        """Retorna [(Producto, stock_actual)] donde stock < stock_min."""
        stock_sq = (
            self._db.query(
                Stock.producto_id.label("producto_id"),
                func.coalesce(func.sum(Stock.cantidad), 0).label("stock_total"),
            )
            .filter(Stock.tenant_id == self._tenant_id)
            .group_by(Stock.producto_id)
            .subquery()
        )
        return (
            self._db.query(
                Producto,
                func.coalesce(stock_sq.c.stock_total, 0).label("stock_actual"),
            )
            .outerjoin(stock_sq, Producto.id == stock_sq.c.producto_id)
            .filter(
                Producto.tenant_id == self._tenant_id,
                Producto.activo.is_(True),
                Producto.stock_min > 0,
                func.coalesce(stock_sq.c.stock_total, 0) < Producto.stock_min,
            )
            .all()
        )

    def get_productos_con_orden_activa_7d(self) -> set[int]:
        """IDs de productos con OrdenCompra pendiente/aprobada en los últimos 7 días."""
        cutoff = datetime.utcnow() - timedelta(days=7)
        rows = (
            self._db.query(OrdenCompraItem.producto_id)
            .join(OrdenCompra, OrdenCompraItem.orden_compra_id == OrdenCompra.id)
            .filter(
                OrdenCompra.tenant_id == self._tenant_id,
                OrdenCompra.estado.in_(["pendiente", "aprobada"]),
                OrdenCompra.fecha_creacion >= cutoff,
                OrdenCompraItem.producto_id.isnot(None),
            )
            .distinct()
            .all()
        )
        return {row.producto_id for row in rows}

    def get_best_proveedor_for_producto(self, producto_id: int) -> Optional[int]:
        """Proveedor con mayor rating que tenga precio registrado en los últimos 90 días."""
        cutoff = datetime.utcnow() - timedelta(days=90)
        row = (
            self._db.query(Proveedor.id)
            .join(
                HistorialPrecioProveedor,
                and_(
                    HistorialPrecioProveedor.proveedor_id == Proveedor.id,
                    HistorialPrecioProveedor.tenant_id == self._tenant_id,
                    HistorialPrecioProveedor.producto_id == producto_id,
                    HistorialPrecioProveedor.fecha >= cutoff,
                ),
            )
            .filter(
                Proveedor.tenant_id == self._tenant_id,
                Proveedor.activo.is_(True),
            )
            .order_by(Proveedor.rating.desc())
            .first()
        )
        return row.id if row else None

    def get_proveedor(self, proveedor_id: int) -> Optional[Proveedor]:
        return (
            self._db.query(Proveedor)
            .filter(
                Proveedor.tenant_id == self._tenant_id,
                Proveedor.id == proveedor_id,
                Proveedor.activo.is_(True),
            )
            .first()
        )

    def get_producto(self, producto_id: int) -> Optional[Producto]:
        return (
            self._db.query(Producto)
            .filter(
                Producto.tenant_id == self._tenant_id,
                Producto.id == producto_id,
                Producto.activo.is_(True),
            )
            .first()
        )

    def get_daily_qty_30d(self, producto_id: int) -> list[float]:
        """Cantidades diarias vendidas en los últimos 30 días (para WMA de demanda)."""
        cutoff = datetime.utcnow() - timedelta(days=30)
        rows = (
            self._db.query(
                func.date(Salida.fecha).label("dia"),
                func.sum(Salida.cantidad).label("total_qty"),
            )
            .filter(
                Salida.tenant_id == self._tenant_id,
                Salida.producto_id == producto_id,
                Salida.fecha >= cutoff,
            )
            .group_by(func.date(Salida.fecha))
            .order_by(func.date(Salida.fecha))
            .all()
        )
        return [float(row.total_qty) for row in rows]

    def get_ultimo_auto_reorden(self) -> Optional[OrdenCompra]:
        """Última OrdenCompra automática en las últimas 24h (para cooldown)."""
        cutoff = datetime.utcnow() - timedelta(hours=24)
        return (
            self._db.query(OrdenCompra)
            .filter(
                OrdenCompra.tenant_id == self._tenant_id,
                OrdenCompra.es_automatica.is_(True),
                OrdenCompra.fecha_creacion >= cutoff,
            )
            .order_by(OrdenCompra.fecha_creacion.desc())
            .first()
        )
