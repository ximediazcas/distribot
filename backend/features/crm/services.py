import logging
from abc import ABC, abstractmethod
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.features.crm.dtos import (
    AnotacionCreateDTO,
    AnotacionDTO,
    ClienteSegmentoDTO,
    ContactoCreateDTO,
    ContactoDTO,
    CRMDashboardDTO,
    CRMPerfilDTO,
    HistorialClienteDTO,
    RecalcularResultDTO,
    SegmentoDashboardDTO,
    SegmentoCreateDTO,
    SegmentoDTO,
)
from backend.features.crm.models import CrmAnotacion, ClienteContacto
from backend.features.crm.repositories import (
    ClienteContactoRepository,
    ClienteSegmentoRepository,
    CrmAnotacionRepository,
    CrmQueryRepository,
    CrmSegmentoRepository,
)

logger = logging.getLogger(__name__)


# ── Strategy de Segmentación ───────────────────────────────────────────────────

class SegmentacionStrategy(ABC):
    """Calcula un score por cliente dado un mapa de métricas pre-computadas."""

    @abstractmethod
    def calcular(
        self,
        query_repo: CrmQueryRepository,
        parametros: dict[str, Any] | None,
    ) -> dict[int, float]:
        """Retorna {cliente_id: valor_metrica} para todos los clientes del tenant."""


class VolumenStrategy(SegmentacionStrategy):
    def calcular(self, query_repo, parametros):
        dias = int((parametros or {}).get("dias_lookback", 90))
        return query_repo.get_volumen_por_cliente(dias)


class MargenStrategy(SegmentacionStrategy):
    def calcular(self, query_repo, parametros):
        dias = int((parametros or {}).get("dias_lookback", 90))
        return query_repo.get_margen_por_cliente(dias)


class FrecuenciaStrategy(SegmentacionStrategy):
    def calcular(self, query_repo, parametros):
        dias = int((parametros or {}).get("dias_lookback", 90))
        return query_repo.get_frecuencia_por_cliente(dias)


class CompuestoStrategy(SegmentacionStrategy):
    """Promedio normalizado de volumen, frecuencia y margen."""

    def calcular(self, query_repo, parametros):
        dias = int((parametros or {}).get("dias_lookback", 90))
        volumen    = query_repo.get_volumen_por_cliente(dias)
        frecuencia = query_repo.get_frecuencia_por_cliente(dias)
        margen     = query_repo.get_margen_por_cliente(dias)

        todos = set(volumen) | set(frecuencia) | set(margen)
        if not todos:
            return {}

        max_vol  = max(volumen.values(),    default=1) or 1
        max_freq = max(frecuencia.values(), default=1) or 1
        max_mar  = max(margen.values(),     default=1) or 1

        result: dict[int, float] = {}
        for cid in todos:
            v_norm = volumen.get(cid, 0)    / max_vol
            f_norm = frecuencia.get(cid, 0) / max_freq
            m_norm = margen.get(cid, 0)     / max_mar
            result[cid] = round((v_norm + f_norm + m_norm) / 3 * 100, 2)
        return result


class SegmentacionStrategyFactory:
    _map: dict[str, SegmentacionStrategy] = {
        "volumen":    VolumenStrategy(),
        "margen":     MargenStrategy(),
        "frecuencia": FrecuenciaStrategy(),
        "compuesto":  CompuestoStrategy(),
    }

    @classmethod
    def resolve(cls, criterio: str) -> SegmentacionStrategy:
        strategy = cls._map.get(criterio)
        if not strategy:
            raise HTTPException(400, f"Criterio de segmentación desconocido: {criterio}")
        return strategy


# ── CRM Service ────────────────────────────────────────────────────────────────

class CRMService:

    # ── Segmentos ────────────────────────────────────────────────────────────────

    def list_segmentos(self, db: Session, tenant_id: str) -> list[SegmentoDTO]:
        seg_repo = CrmSegmentoRepository(db, tenant_id)
        cs_repo  = ClienteSegmentoRepository(db, tenant_id)
        segmentos = seg_repo.list_activos()
        result = []
        for s in segmentos:
            result.append(
                SegmentoDTO(
                    id=s.id,
                    nombre=s.nombre,
                    criterio=s.criterio,
                    parametros=s.parametros,
                    activo=s.activo,
                    total_clientes=cs_repo.count_by_segmento(s.id),
                    created_at=s.created_at.isoformat() if s.created_at else None,
                )
            )
        return result

    def create_segmento(
        self, db: Session, tenant_id: str, data: SegmentoCreateDTO
    ) -> SegmentoDTO:
        seg_repo = CrmSegmentoRepository(db, tenant_id)
        if seg_repo.get_by_nombre(data.nombre):
            raise HTTPException(409, f"Ya existe un segmento con nombre '{data.nombre}'")
        from backend.features.crm.models import CrmSegmento
        seg = CrmSegmento(
            tenant_id=tenant_id,
            nombre=data.nombre,
            criterio=data.criterio,
            parametros=data.parametros,
            activo=True,
        )
        seg_repo.save(seg)
        db.commit()
        db.refresh(seg)
        return SegmentoDTO(
            id=seg.id,
            nombre=seg.nombre,
            criterio=seg.criterio,
            parametros=seg.parametros,
            activo=seg.activo,
            total_clientes=0,
            created_at=seg.created_at.isoformat() if seg.created_at else None,
        )

    def recalcular_segmentos(self, db: Session, tenant_id: str) -> RecalcularResultDTO:
        """Recalcula todas las asignaciones de segmentos con batch queries (sin N+1)."""
        cs_repo  = ClienteSegmentoRepository(db, tenant_id)
        seg_repo = CrmSegmentoRepository(db, tenant_id)
        qr       = CrmQueryRepository(db, tenant_id)

        segmentos = seg_repo.list_activos()
        if not segmentos:
            return RecalcularResultDTO(actualizados=0)

        total_actualizados = 0
        for seg in segmentos:
            strategy = SegmentacionStrategyFactory.resolve(seg.criterio)
            metricas = strategy.calcular(qr, seg.parametros)

            for cliente_id, valor in metricas.items():
                cs_repo.upsert(cliente_id, seg.id, valor)
                total_actualizados += 1

            logger.info(
                "CRM recalcular: tenant=%s segmento=%s actualizados=%d",
                tenant_id, seg.nombre, len(metricas),
            )

        db.commit()
        return RecalcularResultDTO(actualizados=total_actualizados)

    # ── Perfil e historial ────────────────────────────────────────────────────────

    def get_perfil(self, db: Session, tenant_id: str, cliente_id: int) -> CRMPerfilDTO:
        qr      = CrmQueryRepository(db, tenant_id)
        cliente = qr.get_cliente(cliente_id)
        if not cliente:
            raise HTTPException(404, "Cliente no encontrado")

        stats         = qr.get_stats_cliente(cliente_id)
        cs_repo       = ClienteSegmentoRepository(db, tenant_id)
        contacto_repo = ClienteContactoRepository(db, tenant_id)
        seg_repo      = CrmSegmentoRepository(db, tenant_id)

        asignaciones = cs_repo.get_by_cliente(cliente_id)
        segmentos_dto: list[ClienteSegmentoDTO] = []
        for a in asignaciones:
            seg = seg_repo.get_by_id(a.segmento_id)
            if seg:
                segmentos_dto.append(
                    ClienteSegmentoDTO(
                        segmento_id=seg.id,
                        segmento_nombre=seg.nombre,
                        criterio=seg.criterio,
                        valor_metrica=float(a.valor_metrica) if a.valor_metrica is not None else None,
                        asignado_en=a.asignado_en,
                    )
                )

        contacto_principal = contacto_repo.get_principal(cliente_id)
        contacto_dto: ContactoDTO | None = None
        if contacto_principal:
            contacto_dto = ContactoDTO(
                id=contacto_principal.id,
                cliente_id=contacto_principal.cliente_id,
                nombre=contacto_principal.nombre,
                cargo=contacto_principal.cargo,
                telefono=contacto_principal.telefono,
                email=contacto_principal.email,
                es_principal=contacto_principal.es_principal,
                activo=contacto_principal.activo,
            )

        return CRMPerfilDTO(
            id=cliente.id,
            nombre=cliente.nombre,
            numero_documento=cliente.numero_documento,
            telefono=cliente.telefono,
            email=cliente.email,
            direccion=cliente.direccion,
            activo=cliente.activo,
            total_compras=stats["total_compras"],
            ticket_promedio=stats["ticket_promedio"],
            total_pedidos=stats["total_pedidos"],
            ultimo_pedido=stats["ultimo_pedido"],
            segmentos=segmentos_dto,
            contacto_principal=contacto_dto,
        )

    def get_historial(
        self, db: Session, tenant_id: str, cliente_id: int
    ) -> HistorialClienteDTO:
        qr = CrmQueryRepository(db, tenant_id)
        if not qr.get_cliente(cliente_id):
            raise HTTPException(404, "Cliente no encontrado")

        stats    = qr.get_stats_cliente(cliente_id)
        pedidos  = qr.get_pedidos_cliente(cliente_id)
        facturas = qr.get_facturas_cliente(cliente_id)
        pagos    = qr.get_pagos_cliente(cliente_id)

        return HistorialClienteDTO(
            total_compras=stats["total_compras"],
            ticket_promedio=stats["ticket_promedio"],
            pedidos=[
                {
                    "id":     p.id,
                    "fecha":  p.fecha.isoformat() if p.fecha else None,
                    "total":  float(p.total),
                    "estado": p.estado,
                }
                for p in pedidos
            ],
            facturas=[
                {
                    "id":     f.id,
                    "numero": f.numero,
                    "fecha":  f.fecha.isoformat() if f.fecha else None,
                    "total":  float(f.total),
                    "estado": f.estado,
                }
                for f in facturas
            ],
            pagos=[
                {
                    "id":         pg.id,
                    "fecha":      pg.fecha.isoformat() if pg.fecha else None,
                    "monto":      float(pg.monto),
                    "metodo":     pg.metodo,
                    "referencia": pg.referencia,
                }
                for pg in pagos
            ],
        )

    # ── Segmentos de un cliente ───────────────────────────────────────────────────

    def get_cliente_segmentos(
        self, db: Session, tenant_id: str, cliente_id: int
    ) -> list[ClienteSegmentoDTO]:
        qr = CrmQueryRepository(db, tenant_id)
        if not qr.get_cliente(cliente_id):
            raise HTTPException(404, "Cliente no encontrado")

        cs_repo  = ClienteSegmentoRepository(db, tenant_id)
        seg_repo = CrmSegmentoRepository(db, tenant_id)
        result   = []
        for a in cs_repo.get_by_cliente(cliente_id):
            seg = seg_repo.get_by_id(a.segmento_id)
            if seg:
                result.append(
                    ClienteSegmentoDTO(
                        segmento_id=seg.id,
                        segmento_nombre=seg.nombre,
                        criterio=seg.criterio,
                        valor_metrica=float(a.valor_metrica) if a.valor_metrica is not None else None,
                        asignado_en=a.asignado_en,
                    )
                )
        return result

    # ── Contactos ────────────────────────────────────────────────────────────────

    def list_contactos(
        self, db: Session, tenant_id: str, cliente_id: int
    ) -> list[ContactoDTO]:
        qr = CrmQueryRepository(db, tenant_id)
        if not qr.get_cliente(cliente_id):
            raise HTTPException(404, "Cliente no encontrado")
        repo = ClienteContactoRepository(db, tenant_id)
        return [
            ContactoDTO(
                id=c.id,
                cliente_id=c.cliente_id,
                nombre=c.nombre,
                cargo=c.cargo,
                telefono=c.telefono,
                email=c.email,
                es_principal=c.es_principal,
                activo=c.activo,
            )
            for c in repo.list_by_cliente(cliente_id)
        ]

    def create_contacto(
        self,
        db: Session,
        tenant_id: str,
        cliente_id: int,
        data: ContactoCreateDTO,
    ) -> ContactoDTO:
        qr = CrmQueryRepository(db, tenant_id)
        if not qr.get_cliente(cliente_id):
            raise HTTPException(404, "Cliente no encontrado")

        repo = ClienteContactoRepository(db, tenant_id)
        if data.es_principal:
            repo.desactivar_principal(cliente_id)

        contacto = ClienteContacto(
            tenant_id=tenant_id,
            cliente_id=cliente_id,
            nombre=data.nombre,
            cargo=data.cargo,
            telefono=data.telefono,
            email=data.email,
            es_principal=data.es_principal,
            activo=True,
        )
        repo.save(contacto)
        db.commit()
        db.refresh(contacto)
        return ContactoDTO(
            id=contacto.id,
            cliente_id=contacto.cliente_id,
            nombre=contacto.nombre,
            cargo=contacto.cargo,
            telefono=contacto.telefono,
            email=contacto.email,
            es_principal=contacto.es_principal,
            activo=contacto.activo,
        )

    # ── Anotaciones ───────────────────────────────────────────────────────────────

    def list_anotaciones(
        self, db: Session, tenant_id: str, cliente_id: int
    ) -> list[AnotacionDTO]:
        qr = CrmQueryRepository(db, tenant_id)
        if not qr.get_cliente(cliente_id):
            raise HTTPException(404, "Cliente no encontrado")
        repo = CrmAnotacionRepository(db, tenant_id)
        return [
            AnotacionDTO(
                id=a.id,
                cliente_id=a.cliente_id,
                usuario_id=a.usuario_id,
                usuario_nombre=a.usuario.nombre if a.usuario else None,
                tipo=a.tipo,
                contenido=a.contenido,
                created_at=a.created_at,
            )
            for a in repo.list_by_cliente(cliente_id)
        ]

    def create_anotacion(
        self,
        db: Session,
        tenant_id: str,
        cliente_id: int,
        usuario_id: int,
        data: AnotacionCreateDTO,
    ) -> AnotacionDTO:
        qr = CrmQueryRepository(db, tenant_id)
        if not qr.get_cliente(cliente_id):
            raise HTTPException(404, "Cliente no encontrado")

        repo = CrmAnotacionRepository(db, tenant_id)
        nota = CrmAnotacion(
            tenant_id=tenant_id,
            cliente_id=cliente_id,
            usuario_id=usuario_id,
            tipo=data.tipo,
            contenido=data.contenido,
        )
        repo.save(nota)
        db.commit()
        db.refresh(nota)
        return AnotacionDTO(
            id=nota.id,
            cliente_id=nota.cliente_id,
            usuario_id=nota.usuario_id,
            usuario_nombre=nota.usuario.nombre if nota.usuario else None,
            tipo=nota.tipo,
            contenido=nota.contenido,
            created_at=nota.created_at,
        )

    # ── Dashboard ────────────────────────────────────────────────────────────────

    def get_dashboard(self, db: Session, tenant_id: str) -> CRMDashboardDTO:
        qr       = CrmQueryRepository(db, tenant_id)
        seg_repo = CrmSegmentoRepository(db, tenant_id)
        cs_repo  = ClienteSegmentoRepository(db, tenant_id)
        an_repo  = CrmAnotacionRepository(db, tenant_id)

        segmentos = seg_repo.list_activos()
        top_segmentos = [
            SegmentoDashboardDTO(
                segmento_id=s.id,
                nombre=s.nombre,
                cantidad=cs_repo.count_by_segmento(s.id),
            )
            for s in segmentos
        ]
        top_segmentos.sort(key=lambda x: x.cantidad, reverse=True)

        return CRMDashboardDTO(
            total_clientes=qr.count_clientes(solo_activos=False),
            clientes_activos=qr.count_clientes(solo_activos=True),
            total_segmentos=len(segmentos),
            top_segmentos=top_segmentos[:5],
            nuevas_anotaciones_7d=an_repo.count_ultimos_7d(),
            clientes_sin_actividad_30d=qr.count_sin_actividad_30d(),
        )
