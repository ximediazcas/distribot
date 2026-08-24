from datetime import date, timedelta
from typing import Optional

from backend.features.credito.models import CreditoCliente, CuentaCobrar, GestionCobranza
from backend.repositories.base_repository import BaseRepository


class CreditoClienteRepository(BaseRepository[CreditoCliente]):
    model = CreditoCliente

    def get_by_cliente_id(self, cliente_id: int) -> Optional[CreditoCliente]:
        return (
            self._base_query()
            .filter(CreditoCliente.cliente_id == cliente_id)
            .first()
        )


class CuentaCobrarRepository(BaseRepository[CuentaCobrar]):
    model = CuentaCobrar

    def list_by_aging(
        self, tramo: str, page: int = 1, per_page: int = 20
    ) -> tuple[list[CuentaCobrar], int]:
        today = date.today()
        q = self._base_query().filter(CuentaCobrar.estado.in_(["pendiente", "vencido"]))

        if tramo == "30":
            q = q.filter(
                CuentaCobrar.fecha_vencimiento >= today - timedelta(days=30),
                CuentaCobrar.fecha_vencimiento < today,
            )
        elif tramo == "60":
            q = q.filter(
                CuentaCobrar.fecha_vencimiento >= today - timedelta(days=60),
                CuentaCobrar.fecha_vencimiento < today - timedelta(days=30),
            )
        elif tramo == "90":
            q = q.filter(
                CuentaCobrar.fecha_vencimiento >= today - timedelta(days=90),
                CuentaCobrar.fecha_vencimiento < today - timedelta(days=60),
            )
        else:  # "90+"
            q = q.filter(CuentaCobrar.fecha_vencimiento < today - timedelta(days=90))

        total = q.count()
        items = (
            q.order_by(CuentaCobrar.fecha_vencimiento)
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return items, total


class GestionCobranzaRepository(BaseRepository[GestionCobranza]):
    model = GestionCobranza

    def list_by_cuenta_cobrar(self, cuenta_cobrar_id: int) -> list[GestionCobranza]:
        return (
            self._base_query()
            .filter(GestionCobranza.cuenta_cobrar_id == cuenta_cobrar_id)
            .order_by(GestionCobranza.created_at.desc())
            .all()
        )

    def has_recent_gestion(self, cuenta_cobrar_id: int, days: int = 7) -> bool:
        cutoff = date.today() - timedelta(days=days)
        return (
            self._base_query()
            .filter(
                GestionCobranza.cuenta_cobrar_id == cuenta_cobrar_id,
                GestionCobranza.created_at >= cutoff,
            )
            .first()
        ) is not None
