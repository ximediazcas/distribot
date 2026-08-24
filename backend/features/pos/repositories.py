from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session

from backend.database.models import Producto, Stock
from backend.features.pos.models import PosVenta, SesionCaja
from backend.repositories.base_repository import BaseRepository


class SesionCajaRepository(BaseRepository[SesionCaja]):
    model = SesionCaja

    def get_activa_por_usuario(self, usuario_id: int) -> Optional[SesionCaja]:
        return (
            self._base_query()
            .filter(
                SesionCaja.usuario_id == usuario_id,
                SesionCaja.estado == "abierta",
            )
            .first()
        )

    def get_activa_por_sede(self, sede_id: int) -> Optional[SesionCaja]:
        return (
            self._base_query()
            .filter(
                SesionCaja.sede_id == sede_id,
                SesionCaja.estado == "abierta",
            )
            .first()
        )

    def hay_sesion_abierta(self, usuario_id: int) -> bool:
        return self.get_activa_por_usuario(usuario_id) is not None


class PosVentaRepository(BaseRepository[PosVenta]):
    model = PosVenta

    def list_by_sesion(self, sesion_caja_id: int) -> list[PosVenta]:
        return (
            self._base_query()
            .filter(PosVenta.sesion_caja_id == sesion_caja_id)
            .order_by(PosVenta.created_at)
            .all()
        )

    def total_por_sesion(self, sesion_caja_id: int, db: Session) -> Decimal:
        """Suma los totales de todos los pedidos_venta de una sesión."""
        from backend.database.models import PedidoVenta

        ids = [
            pv.pedido_venta_id
            for pv in self._base_query()
            .filter(PosVenta.sesion_caja_id == sesion_caja_id)
            .all()
        ]
        if not ids:
            return Decimal("0")
        total = (
            db.query(PedidoVenta)
            .filter(PedidoVenta.id.in_(ids))
            .with_entities(PedidoVenta.total)
            .all()
        )
        return sum((Decimal(str(t.total)) for t in total), Decimal("0"))


class StockPOSRepository:
    """Acceso a stock con lock para ventas POS."""

    def __init__(self, db: Session, tenant_id: str):
        self._db = db
        self._tenant_id = tenant_id

    def get_for_update(self, producto_id: int, sede_id: int) -> Optional[Stock]:
        return (
            self._db.query(Stock)
            .filter(
                Stock.tenant_id == self._tenant_id,
                Stock.producto_id == producto_id,
                Stock.sede_id == sede_id,
            )
            .with_for_update()
            .first()
        )

    def buscar_productos(self, q: str, sede_id: int) -> list[dict]:
        """Devuelve productos activos con stock disponible para la sede."""
        rows = (
            self._db.query(Producto, Stock)
            .join(Stock, (Stock.producto_id == Producto.id) & (Stock.sede_id == sede_id))
            .filter(
                Producto.tenant_id == self._tenant_id,
                Producto.activo == True,  # noqa: E712
                Producto.nombre.ilike(f"%{q}%") if q else True,
            )
            .order_by(Producto.nombre)
            .limit(50)
            .all()
        )
        return [
            {
                "producto_id":      p.id,
                "codigo":           p.codigo,
                "nombre":           p.nombre,
                "precio_venta":     Decimal(str(p.precio_venta)),
                "stock_disponible": s.cantidad,
                "unidad":           p.unidad,
            }
            for p, s in rows
        ]
