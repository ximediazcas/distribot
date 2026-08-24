from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.features.sunat.models import (
    RetencionPercepcion,
    SunatConfiguracion,
    SunatDocumento,
    SunatRucCache,
)
from backend.repositories.base_repository import BaseRepository


class SunatDocRepository(BaseRepository[SunatDocumento]):
    model = SunatDocumento

    def get_by_factura_id(self, factura_id: int) -> Optional[SunatDocumento]:
        return (
            self._base_query()
            .filter(SunatDocumento.factura_id == factura_id)
            .first()
        )

    def get_by_numero_completo(self, numero_completo: str) -> Optional[SunatDocumento]:
        return (
            self._base_query()
            .filter(SunatDocumento.numero_completo == numero_completo)
            .first()
        )

    def count_emitidos_mes_actual(self) -> int:
        """Cuenta documentos emitidos en el mes calendario actual (para cuota addon)."""
        now = datetime.now(timezone.utc)
        inicio_mes = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        return (
            self._base_query()
            .filter(SunatDocumento.fecha_emision >= inicio_mes)
            .count()
        )

    def list_filtered(
        self,
        tipo_doc: Optional[str],
        estado: Optional[str],
        fecha_desde: Optional[datetime],
        fecha_hasta: Optional[datetime],
        page: int,
        per_page: int,
    ) -> tuple[list[SunatDocumento], int]:
        q = self._base_query()
        if tipo_doc:
            q = q.filter(SunatDocumento.tipo_doc == tipo_doc)
        if estado:
            q = q.filter(SunatDocumento.estado_sunat == estado)
        if fecha_desde:
            q = q.filter(SunatDocumento.fecha_emision >= fecha_desde)
        if fecha_hasta:
            q = q.filter(SunatDocumento.fecha_emision <= fecha_hasta)
        total = q.count()
        items = (
            q.order_by(SunatDocumento.fecha_emision.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )
        return items, total


class SunatRucCacheRepository:
    """Sin tenant_id — los datos de RUC son públicos y globales."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_ruc(self, ruc: str) -> Optional[SunatRucCache]:
        return self._db.query(SunatRucCache).filter(SunatRucCache.ruc == ruc).first()

    def upsert_ruc(
        self,
        ruc: str,
        razon_social: str,
        direccion: str,
        activo: bool,
    ) -> SunatRucCache:
        cache = self._db.query(SunatRucCache).filter(SunatRucCache.ruc == ruc).first()
        if cache:
            cache.razon_social = razon_social
            cache.direccion = direccion
            cache.activo = activo
            cache.fetched_at = func.now()
        else:
            cache = SunatRucCache(
                ruc=ruc,
                razon_social=razon_social,
                direccion=direccion,
                activo=activo,
            )
            self._db.add(cache)
        self._db.flush()
        self._db.refresh(cache)
        return cache


class SunatConfigRepository(BaseRepository[SunatConfiguracion]):
    model = SunatConfiguracion

    def get_active_config(self) -> Optional[SunatConfiguracion]:
        return self._base_query().first()

    def get_config_for_update(self) -> Optional[SunatConfiguracion]:
        """SELECT FOR UPDATE — bloquea la fila para incremento atómico de correlativo."""
        return (
            self._base_query()
            .with_for_update()
            .first()
        )

    def increment_correlativo(self, tipo_doc: str) -> tuple[int, SunatConfiguracion]:
        """
        Incrementa el correlativo de forma atómica usando SELECT FOR UPDATE.
        Retorna (correlativo_asignado, config_actualizada).
        """
        config = self.get_config_for_update()
        if config is None:
            raise ValueError("No existe configuración SUNAT para este tenant")

        if tipo_doc == "03":
            correlativo = config.siguiente_correlativo_boleta
            config.siguiente_correlativo_boleta += 1
        else:
            correlativo = config.siguiente_correlativo_factura
            config.siguiente_correlativo_factura += 1

        self._db.flush()
        return correlativo, config


class RetencionPercepcionRepository(BaseRepository[RetencionPercepcion]):
    model = RetencionPercepcion

    def get_by_sunat_doc(self, sunat_doc_id: int) -> list[RetencionPercepcion]:
        return (
            self._base_query()
            .filter(RetencionPercepcion.sunat_doc_id == sunat_doc_id)
            .all()
        )
