"""
Handler de trazabilidad de lotes.

Escucha eventos del EventBus y registra entradas en lote_trazabilidad.
Si falla, solo loguea (dead-letter) — nunca propaga la excepción para no
interrumpir la transacción primaria.
"""

import logging

from backend.database.connection import SessionLocal
from backend.events.base_event import BaseEvent
from backend.events.event_bus import bus

logger = logging.getLogger(__name__)


def _record_movimiento(
    tenant_id: str,
    lote_id: int,
    evento: str,
    cantidad: int,
    referencia_tabla: str | None = None,
    referencia_id: int | None = None,
    sede_id: int | None = None,
    sede_destino_id: int | None = None,
    usuario_id: int | None = None,
) -> None:
    from backend.features.trazabilidad.repositories import LoteTrazabilidadRepository

    db = SessionLocal()
    try:
        repo = LoteTrazabilidadRepository(db, tenant_id)
        repo.record(
            lote_id=lote_id,
            evento=evento,
            cantidad=cantidad,
            referencia_tabla=referencia_tabla,
            referencia_id=referencia_id,
            sede_id=sede_id,
            sede_destino_id=sede_destino_id,
            usuario_id=usuario_id,
        )
        db.commit()
    except Exception:
        db.rollback()
        logger.exception(
            "dead-letter trazabilidad: lote_id=%s evento=%s", lote_id, evento
        )
    finally:
        db.close()


def _handle_entrada(event: BaseEvent) -> None:
    p = event.payload
    lote_id = p.get("lote_id")
    if not lote_id:
        return
    _record_movimiento(
        tenant_id=event.tenant_id,
        lote_id=lote_id,
        evento="entrada",
        cantidad=p.get("cantidad", 0),
        referencia_tabla="entradas",
        referencia_id=p.get("entrada_id"),
        sede_id=p.get("sede_id"),
        usuario_id=int(event.user_id) if event.user_id else None,
    )


def _handle_salida(event: BaseEvent) -> None:
    p = event.payload
    lote_id = p.get("lote_id")
    if not lote_id:
        return
    _record_movimiento(
        tenant_id=event.tenant_id,
        lote_id=lote_id,
        evento="salida",
        cantidad=p.get("cantidad", 0),
        referencia_tabla="salidas",
        referencia_id=p.get("salida_id"),
        sede_id=p.get("sede_id"),
        usuario_id=int(event.user_id) if event.user_id else None,
    )


def _handle_transferencia(event: BaseEvent) -> None:
    p = event.payload
    lote_id = p.get("lote_id")
    if not lote_id:
        return
    _record_movimiento(
        tenant_id=event.tenant_id,
        lote_id=lote_id,
        evento="transferencia",
        cantidad=p.get("cantidad", 0),
        referencia_tabla="transferencias",
        referencia_id=p.get("transferencia_id"),
        sede_id=p.get("sede_origen_id"),
        sede_destino_id=p.get("sede_destino_id"),
        usuario_id=int(event.user_id) if event.user_id else None,
    )


def _handle_ajuste(event: BaseEvent) -> None:
    p = event.payload
    lote_id = p.get("lote_id")
    if not lote_id:
        return
    _record_movimiento(
        tenant_id=event.tenant_id,
        lote_id=lote_id,
        evento="ajuste",
        cantidad=p.get("cantidad", 0),
        referencia_tabla=p.get("referencia_tabla"),
        referencia_id=p.get("referencia_id"),
        sede_id=p.get("sede_id"),
        usuario_id=int(event.user_id) if event.user_id else None,
    )


def register_handlers() -> None:
    bus.subscribe("lote_entrada_registrada", _handle_entrada)
    bus.subscribe("lote_salida_registrada", _handle_salida)
    bus.subscribe("lote_transferencia_registrada", _handle_transferencia)
    bus.subscribe("lote_ajuste_registrado", _handle_ajuste)
