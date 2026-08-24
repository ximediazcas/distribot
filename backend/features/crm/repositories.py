from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.database.models import Cliente, Factura, Pago, PedidoVenta
from backend.features.crm.models import ClienteContacto, ClienteSegmento, CrmAnotacion, CrmSegmento
from backend.repositories.base_repository import BaseRepository


class CrmSegmentoRepository(BaseRepository[CrmSegmento]):
    model = CrmSegmento

    def get_by_nombre(self, nombre: str) -> Optional[CrmSegmento]:
        return (
            self._base_query()
            .filter(CrmSegmento.nombre == nombre)
            .first()
        )

    def list_activos(self) -> list[CrmSegmento]:
        return (
            self._base_query()
            .filter(CrmSegmento.activo.is_(True))
            .order_by(CrmSegmento.nombre)
            .all()
        )


class ClienteSegmentoRepository(BaseRepository[ClienteSegmento]):
    model = ClienteSegmento

    def get_by_cliente(self, cliente_id: int) -> list[ClienteSegmento]:
        return (
            self._base_query()
            .filter(ClienteSegmento.cliente_id == cliente_id)
            .all()
        )

    def get_by_segmento(self, segmento_id: int) -> list[ClienteSegmento]:
        return (
            self._base_query()
            .filter(ClienteSegmento.segmento_id == segmento_id)
            .all()
        )

    def upsert(self, cliente_id: int, segmento_id: int, valor: float) -> ClienteSegmento:
        existing = (
            self._base_query()
            .filter(
                ClienteSegmento.cliente_id == cliente_id,
                ClienteSegmento.segmento_id == segmento_id,
            )
            .first()
        )
        if existing:
            existing.valor_metrica = valor
            existing.asignado_en   = datetime.utcnow()
            self._db.flush()
            self._db.refresh(existing)
            return existing
        cs = ClienteSegmento(
            tenant_id=self._tenant_id,
            cliente_id=cliente_id,
            segmento_id=segmento_id,
            valor_metrica=valor,
            asignado_en=datetime.utcnow(),
        )
        return self.save(cs)

    def count_by_segmento(self, segmento_id: int) -> int:
        return (
            self._base_query()
            .filter(ClienteSegmento.segmento_id == segmento_id)
            .count()
        )

    def get_ultima_recalculacion(self) -> Optional[datetime]:
        row = (
            self._base_query()
            .order_by(ClienteSegmento.asignado_en.desc())
            .with_entities(ClienteSegmento.asignado_en)
            .first()
        )
        return row.asignado_en if row else None


class ClienteContactoRepository(BaseRepository[ClienteContacto]):
    model = ClienteContacto

    def list_by_cliente(self, cliente_id: int) -> list[ClienteContacto]:
        return (
            self._base_query()
            .filter(
                ClienteContacto.cliente_id == cliente_id,
                ClienteContacto.activo.is_(True),
            )
            .order_by(ClienteContacto.es_principal.desc(), ClienteContacto.id)
            .all()
        )

    def get_principal(self, cliente_id: int) -> Optional[ClienteContacto]:
        return (
            self._base_query()
            .filter(
                ClienteContacto.cliente_id == cliente_id,
                ClienteContacto.es_principal.is_(True),
                ClienteContacto.activo.is_(True),
            )
            .first()
        )

    def desactivar_principal(self, cliente_id: int) -> None:
        """Quita es_principal de todos los contactos del cliente."""
        (
            self._db.query(ClienteContacto)
            .filter(
                ClienteContacto.tenant_id == self._tenant_id,
                ClienteContacto.cliente_id == cliente_id,
                ClienteContacto.es_principal.is_(True),
            )
            .update({"es_principal": False}, synchronize_session=False)
        )


class CrmAnotacionRepository(BaseRepository[CrmAnotacion]):
    model = CrmAnotacion

    def list_by_cliente(self, cliente_id: int) -> list[CrmAnotacion]:
        return (
            self._base_query()
            .filter(CrmAnotacion.cliente_id == cliente_id)
            .order_by(CrmAnotacion.created_at.desc())
            .all()
        )

    def count_ultimos_7d(self) -> int:
        cutoff = datetime.utcnow() - timedelta(days=7)
        return (
            self._base_query()
            .filter(CrmAnotacion.created_at >= cutoff)
            .count()
        )


class CrmQueryRepository:
    """Queries de solo lectura para perfiles, historial y dashboard CRM."""

    def __init__(self, db: Session, tenant_id: str) -> None:
        self._db = db
        self._tenant_id = tenant_id

    def get_cliente(self, cliente_id: int) -> Optional[Cliente]:
        return (
            self._db.query(Cliente)
            .filter(
                Cliente.tenant_id == self._tenant_id,
                Cliente.id == cliente_id,
            )
            .first()
        )

    def get_all_clientes_ids(self) -> list[int]:
        rows = (
            self._db.query(Cliente.id)
            .filter(
                Cliente.tenant_id == self._tenant_id,
                Cliente.activo.is_(True),
            )
            .all()
        )
        return [r.id for r in rows]

    def get_pedidos_cliente(self, cliente_id: int, limit: int = 20) -> list[PedidoVenta]:
        return (
            self._db.query(PedidoVenta)
            .filter(
                PedidoVenta.tenant_id == self._tenant_id,
                PedidoVenta.cliente_id == cliente_id,
            )
            .order_by(PedidoVenta.fecha.desc())
            .limit(limit)
            .all()
        )

    def get_facturas_cliente(self, cliente_id: int, limit: int = 20) -> list[Factura]:
        return (
            self._db.query(Factura)
            .filter(
                Factura.tenant_id == self._tenant_id,
                Factura.cliente_id == cliente_id,
            )
            .order_by(Factura.fecha.desc())
            .limit(limit)
            .all()
        )

    def get_pagos_cliente(self, cliente_id: int, limit: int = 20) -> list[Pago]:
        return (
            self._db.query(Pago)
            .join(Factura, Pago.factura_id == Factura.id)
            .filter(
                Pago.tenant_id == self._tenant_id,
                Factura.cliente_id == cliente_id,
            )
            .order_by(Pago.fecha.desc())
            .limit(limit)
            .all()
        )

    def get_stats_cliente(self, cliente_id: int) -> dict:
        """Retorna total_compras, ticket_promedio, total_pedidos, ultimo_pedido."""
        row = (
            self._db.query(
                func.coalesce(func.sum(PedidoVenta.total), 0).label("total"),
                func.count(PedidoVenta.id).label("count"),
                func.max(PedidoVenta.fecha).label("ultimo"),
            )
            .filter(
                PedidoVenta.tenant_id == self._tenant_id,
                PedidoVenta.cliente_id == cliente_id,
                PedidoVenta.estado != "cancelado",
            )
            .one()
        )
        total   = float(row.total)
        count   = int(row.count)
        return {
            "total_compras":   total,
            "ticket_promedio": round(total / count, 2) if count else 0.0,
            "total_pedidos":   count,
            "ultimo_pedido":   row.ultimo,
        }

    # ── Métricas por criterio de segmentación (batch, sin N+1) ─────────────────

    def get_volumen_por_cliente(self, dias: int) -> dict[int, float]:
        """SUM(total) de pedidos no-cancelados por cliente en últimos `dias` días."""
        cutoff = datetime.utcnow() - timedelta(days=dias)
        rows = (
            self._db.query(
                PedidoVenta.cliente_id,
                func.coalesce(func.sum(PedidoVenta.total), 0).label("valor"),
            )
            .filter(
                PedidoVenta.tenant_id == self._tenant_id,
                PedidoVenta.fecha >= cutoff,
                PedidoVenta.estado != "cancelado",
                PedidoVenta.cliente_id.isnot(None),
            )
            .group_by(PedidoVenta.cliente_id)
            .all()
        )
        return {r.cliente_id: float(r.valor) for r in rows}

    def get_frecuencia_por_cliente(self, dias: int) -> dict[int, float]:
        """COUNT(pedidos) por cliente en últimos `dias` días."""
        cutoff = datetime.utcnow() - timedelta(days=dias)
        rows = (
            self._db.query(
                PedidoVenta.cliente_id,
                func.count(PedidoVenta.id).label("valor"),
            )
            .filter(
                PedidoVenta.tenant_id == self._tenant_id,
                PedidoVenta.fecha >= cutoff,
                PedidoVenta.estado != "cancelado",
                PedidoVenta.cliente_id.isnot(None),
            )
            .group_by(PedidoVenta.cliente_id)
            .all()
        )
        return {r.cliente_id: float(r.valor) for r in rows}

    def get_margen_por_cliente(self, dias: int) -> dict[int, float]:
        """Aproximación de margen usando total de pedidos (precio venta base).
        Para margen real se necesitaría join con salidas+productos — se usa
        total de pedidos como proxy estable y consistente con otros criterios."""
        return self.get_volumen_por_cliente(dias)

    # ── Dashboard ────────────────────────────────────────────────────────────────

    def count_clientes(self, solo_activos: bool = False) -> int:
        q = self._db.query(func.count(Cliente.id)).filter(
            Cliente.tenant_id == self._tenant_id
        )
        if solo_activos:
            q = q.filter(Cliente.activo.is_(True))
        return q.scalar() or 0

    def count_sin_actividad_30d(self) -> int:
        """Clientes activos sin pedidos en los últimos 30 días."""
        cutoff = datetime.utcnow() - timedelta(days=30)
        subq = (
            self._db.query(PedidoVenta.cliente_id)
            .filter(
                PedidoVenta.tenant_id == self._tenant_id,
                PedidoVenta.fecha >= cutoff,
            )
            .distinct()
            .subquery()
        )
        return (
            self._db.query(func.count(Cliente.id))
            .filter(
                Cliente.tenant_id == self._tenant_id,
                Cliente.activo.is_(True),
                ~Cliente.id.in_(self._db.query(subq)),
            )
            .scalar()
            or 0
        )
