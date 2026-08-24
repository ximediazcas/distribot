import io
import logging
import os
import secrets
from datetime import date
from typing import Optional

import qrcode
from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import AuditLog, Lote
from backend.dtos.common import PagedResponseDTO
from backend.features.trazabilidad.dtos import (
    AuditLogDTO,
    LotePublicoDTO,
    LoteTrazabilidadDTO,
    MovimientoLoteDTO,
    QRRegeneradoDTO,
)
from backend.features.trazabilidad.models import LoteTrazabilidad
from backend.features.trazabilidad.repositories import (
    AuditLogRepository,
    LoteRepository,
    LoteTrazabilidadRepository,
)

logger = logging.getLogger(__name__)

_BASE_URL = os.getenv("BASE_URL", "https://distribot.onrender.com")


def _mov_to_dto(m: LoteTrazabilidad) -> MovimientoLoteDTO:
    sede_nombre = m.sede.nombre if m.sede else None
    sede_destino_nombre = m.sede_destino.nombre if m.sede_destino else None
    usuario_nombre = m.usuario.nombre if m.usuario else None
    return MovimientoLoteDTO(
        id=m.id,
        evento=m.evento,
        cantidad=m.cantidad,
        sede_id=m.sede_id,
        sede_nombre=sede_nombre,
        sede_destino_id=m.sede_destino_id,
        sede_destino_nombre=sede_destino_nombre,
        referencia_tabla=m.referencia_tabla,
        referencia_id=m.referencia_id,
        usuario_id=m.usuario_id,
        usuario_nombre=usuario_nombre,
        created_at=m.created_at,
    )


def _audit_to_dto(a: AuditLog) -> AuditLogDTO:
    usuario_nombre = a.usuario.nombre if a.usuario else None
    return AuditLogDTO(
        id=a.id,
        usuario_id=a.usuario_id,
        usuario_nombre=usuario_nombre,
        accion=a.accion,
        tabla=a.tabla,
        registro_id=a.registro_id,
        datos_anteriores=a.datos_anteriores,
        datos_nuevos=a.datos_nuevos,
        fuente=a.fuente,
        created_at=a.created_at,
    )


class TrazabilidadService:
    def get_lote_trazabilidad(
        self, db: Session, tenant_id: str, lote_id: int
    ) -> LoteTrazabilidadDTO:
        lote = LoteRepository(db, tenant_id).get_by_id(lote_id)
        if not lote:
            raise HTTPException(status_code=404, detail="Lote no encontrado")

        movs, _ = LoteTrazabilidadRepository(db, tenant_id).list_by_lote(lote_id)
        qr_url = (
            f"{_BASE_URL}/api/public/lote/{lote.qr_token}" if lote.qr_token else None
        )
        sede_nombre = lote.sede.nombre if lote.sede else None
        producto_nombre = lote.producto.nombre if lote.producto else str(lote.producto_id)

        return LoteTrazabilidadDTO(
            id=lote.id,
            lote_codigo=lote.lote_codigo or "",
            producto_id=lote.producto_id,
            producto_nombre=producto_nombre,
            sede_id=lote.sede_id,
            sede_nombre=sede_nombre,
            cantidad=lote.cantidad,
            fecha_venc=lote.fecha_venc,
            activo=lote.activo,
            qr_token=lote.qr_token,
            qr_url=qr_url,
            sunat_codigo_producto=lote.sunat_codigo_producto,
            created_at=lote.created_at,
            movimientos=[_mov_to_dto(m) for m in movs],
        )

    def get_qr_png(self, db: Session, tenant_id: str, lote_id: int) -> bytes:
        lote = LoteRepository(db, tenant_id).get_by_id(lote_id)
        if not lote:
            raise HTTPException(status_code=404, detail="Lote no encontrado")

        if not lote.qr_token:
            lote.qr_token = secrets.token_urlsafe(16)
            db.commit()
            db.refresh(lote)

        url = f"{_BASE_URL}/api/public/lote/{lote.qr_token}"
        img = qrcode.make(url)
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def get_lote_publico(self, db: Session, qr_token: str) -> LotePublicoDTO:
        lote = LoteRepository(db, "").get_by_qr_token(qr_token)
        if not lote:
            raise HTTPException(status_code=404, detail="Lote no encontrado")

        mov_count = (
            db.query(LoteTrazabilidad)
            .filter(LoteTrazabilidad.lote_id == lote.id)
            .count()
        )
        producto_nombre = lote.producto.nombre if lote.producto else str(lote.producto_id)

        return LotePublicoDTO(
            lote_codigo=lote.lote_codigo or "",
            producto_nombre=producto_nombre,
            cantidad=lote.cantidad,
            fecha_venc=lote.fecha_venc,
            activo=lote.activo,
            sunat_codigo_producto=lote.sunat_codigo_producto,
            created_at=lote.created_at,
            movimientos_count=mov_count,
        )

    def get_movimientos_lote(
        self, db: Session, tenant_id: str, lote_id: int, page: int, per_page: int
    ) -> PagedResponseDTO:
        lote = LoteRepository(db, tenant_id).get_by_id(lote_id)
        if not lote:
            raise HTTPException(status_code=404, detail="Lote no encontrado")

        items, total = LoteTrazabilidadRepository(db, tenant_id).list_by_lote(
            lote_id, page, per_page
        )
        return PagedResponseDTO(
            items=[_mov_to_dto(m) for m in items],
            total=total,
            page=page,
            per_page=per_page,
        )

    def get_auditoria(
        self,
        db: Session,
        tenant_id: str,
        tabla: Optional[str],
        accion: Optional[str],
        usuario_id: Optional[int],
        page: int,
        per_page: int,
    ) -> PagedResponseDTO:
        items, total = AuditLogRepository(db, tenant_id).list_filtered(
            tabla, accion, usuario_id, page, per_page
        )
        return PagedResponseDTO(
            items=[_audit_to_dto(a) for a in items],
            total=total,
            page=page,
            per_page=per_page,
        )

    def exportar_sunat_excel(
        self, db: Session, tenant_id: str, fecha_desde: date, fecha_hasta: date
    ) -> bytes:
        if (fecha_hasta - fecha_desde).days > 92:
            raise HTTPException(
                status_code=400,
                detail="El rango no puede superar 3 meses para el reporte GS1/SUNAT",
            )

        from openpyxl import Workbook

        lotes_q = (
            db.query(Lote)
            .filter(
                Lote.tenant_id == tenant_id,
                Lote.created_at >= fecha_desde,
                Lote.created_at <= fecha_hasta,
            )
            .order_by(Lote.created_at)
            .all()
        )

        wb = Workbook()
        ws = wb.active
        ws.title = "Trazabilidad GS1"
        headers = [
            "Lote ID", "Codigo Lote", "Producto ID", "Producto",
            "SUNAT Codigo Producto", "Cantidad", "Sede",
            "Fecha Vencimiento", "Activo", "Fecha Creacion",
        ]
        ws.append(headers)

        for lote in lotes_q:
            producto_nombre = lote.producto.nombre if lote.producto else ""
            sede_nombre = lote.sede.nombre if lote.sede else ""
            ws.append([
                lote.id,
                lote.lote_codigo or "",
                lote.producto_id,
                producto_nombre,
                lote.sunat_codigo_producto or "",
                lote.cantidad,
                sede_nombre,
                lote.fecha_venc.strftime("%Y-%m-%d") if lote.fecha_venc else "",
                "SI" if lote.activo else "NO",
                lote.created_at.strftime("%Y-%m-%d %H:%M"),
            ])

        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def regenerar_qr(
        self, db: Session, tenant_id: str, lote_id: int
    ) -> QRRegeneradoDTO:
        lote = LoteRepository(db, tenant_id).get_by_id(lote_id)
        if not lote:
            raise HTTPException(status_code=404, detail="Lote no encontrado")

        lote.qr_token = secrets.token_urlsafe(16)
        db.commit()
        db.refresh(lote)

        qr_url = f"{_BASE_URL}/api/public/lote/{lote.qr_token}"
        return QRRegeneradoDTO(qr_token=lote.qr_token, qr_url=qr_url)
