"""Servicio principal de reportes: orquesta generadores y dashboard público."""
from datetime import datetime
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.features.reportes.dtos import (
    BIExportDTO,
    DashboardPublicoDTO,
    DashboardTokenCreateDTO,
    DashboardTokenDTO,
    GenerarReporteDTO,
    ReporteProgramadoCreateDTO,
    ReporteProgramadoDTO,
    ReporteProgramadoUpdateDTO,
)
from backend.features.reportes.repositories import (
    DashboardTokenRepository,
    ReporteProgramadoRepository,
)


class ReportesService:

    # ── Generar reporte ────────────────────────────────────────────────────────

    def generar(
        self,
        db: Session,
        tenant_id: str,
        data: GenerarReporteDTO,
    ) -> tuple[bytes, str]:
        """Devuelve (contenido_bytes, content_type)."""
        gen = self._get_generator(data.tipo)
        fn  = gen.generate_excel if data.formato == "excel" else gen.generate_pdf

        content = fn(db, tenant_id, data.fecha_desde, data.fecha_hasta, data.filtros)

        if data.formato == "excel":
            ct = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            ct = "application/pdf"
        return content, ct

    def _get_generator(self, tipo: str):
        if tipo in ("ventas", "kpis"):
            from backend.features.reportes.services.generators import ventas_generator
            return ventas_generator
        if tipo in ("inventario", "cartera"):
            from backend.features.reportes.services.generators import inventario_generator
            return inventario_generator
        if tipo == "finanzas":
            from backend.features.reportes.services.generators import finanzas_generator
            return finanzas_generator
        raise HTTPException(status_code=400, detail=f"Tipo de reporte no soportado: {tipo}")

    # ── Reportes programados ───────────────────────────────────────────────────

    def list_programados(self, db: Session, tenant_id: str) -> list[ReporteProgramadoDTO]:
        repo  = ReporteProgramadoRepository(db, tenant_id)
        items, _ = repo.list(per_page=200)
        return [ReporteProgramadoDTO.model_validate(r) for r in items]

    def create_programado(
        self,
        db: Session,
        tenant_id: str,
        data: ReporteProgramadoCreateDTO,
    ) -> ReporteProgramadoDTO:
        repo = ReporteProgramadoRepository(db, tenant_id)
        rep  = repo.create(data)
        db.commit()
        db.refresh(rep)
        return ReporteProgramadoDTO.model_validate(rep)

    def update_programado(
        self,
        db: Session,
        tenant_id: str,
        reporte_id: int,
        data: ReporteProgramadoUpdateDTO,
    ) -> ReporteProgramadoDTO:
        repo = ReporteProgramadoRepository(db, tenant_id)
        rep  = repo.get_by_id(reporte_id)
        if not rep:
            raise HTTPException(status_code=404, detail="Reporte programado no encontrado")
        rep  = repo.update(rep, data)
        db.commit()
        db.refresh(rep)
        return ReporteProgramadoDTO.model_validate(rep)

    def delete_programado(self, db: Session, tenant_id: str, reporte_id: int) -> None:
        repo = ReporteProgramadoRepository(db, tenant_id)
        rep  = repo.get_by_id(reporte_id)
        if not rep:
            raise HTTPException(status_code=404, detail="Reporte programado no encontrado")
        repo.delete(rep)
        db.commit()

    # ── Dashboard tokens ───────────────────────────────────────────────────────

    def list_tokens(self, db: Session, tenant_id: str) -> list[DashboardTokenDTO]:
        repo  = DashboardTokenRepository(db, tenant_id)
        items = repo.list_activos()
        return [self._token_to_dto(t) for t in items]

    def create_token(
        self,
        db: Session,
        tenant_id: str,
        data: DashboardTokenCreateDTO,
        user_id: Optional[int],
        base_url: str,
    ) -> DashboardTokenDTO:
        repo = DashboardTokenRepository(db, tenant_id)
        dt   = repo.create(data, user_id)
        db.commit()
        db.refresh(dt)
        return self._token_to_dto(dt, base_url)

    def delete_token(self, db: Session, tenant_id: str, token_id: int) -> None:
        repo = DashboardTokenRepository(db, tenant_id)
        dt   = repo.get_by_id(token_id)
        if not dt:
            raise HTTPException(status_code=404, detail="Token no encontrado")
        repo.deactivate(dt)
        db.commit()

    def _token_to_dto(self, dt, base_url: str = "") -> DashboardTokenDTO:
        d   = DashboardTokenDTO.model_validate(dt)
        d.url = f"{base_url}/api/public/dashboard/{dt.token}" if base_url else ""
        return d

    # ── Dashboard público ──────────────────────────────────────────────────────

    def get_dashboard_publico(self, db: Session, token: str) -> DashboardPublicoDTO:
        from backend.database.models import DashboardToken

        dt = (
            db.query(DashboardToken)
            .filter(DashboardToken.token == token, DashboardToken.activo == True)  # noqa: E712
            .first()
        )
        if not dt:
            raise HTTPException(status_code=404, detail="Token inválido o expirado")

        if dt.expires_at and dt.expires_at < datetime.utcnow():
            raise HTTPException(status_code=403, detail="Token expirado")

        modules = dt.modules or []
        data    = self._collect_public_data(db, dt.tenant_id, modules)
        return DashboardPublicoDTO(modules=modules, data=data, generated_at=datetime.utcnow())

    def _collect_public_data(self, db: Session, tenant_id: str, modules: list[str]) -> dict[str, Any]:
        from sqlalchemy import func

        from backend.database.models import (
            Factura,
            PedidoVenta,
            Stock,
        )

        result: dict[str, Any] = {}

        if "ventas" in modules:
            total_ventas = (
                db.query(func.sum(PedidoVenta.total))
                .filter(PedidoVenta.tenant_id == tenant_id)
                .scalar() or 0
            )
            total_pedidos = (
                db.query(func.count(PedidoVenta.id))
                .filter(PedidoVenta.tenant_id == tenant_id)
                .scalar() or 0
            )
            result["ventas"] = {
                "total_ventas": float(total_ventas),
                "total_pedidos": int(total_pedidos),
            }

        if "inventario" in modules:
            total_productos = (
                db.query(func.count(Stock.id))
                .filter(Stock.tenant_id == tenant_id)
                .scalar() or 0
            )
            result["inventario"] = {"total_productos_con_stock": int(total_productos)}

        if "finanzas" in modules:
            total_facturado = (
                db.query(func.sum(Factura.total))
                .filter(Factura.tenant_id == tenant_id, Factura.estado == "pagada")
                .scalar() or 0
            )
            result["finanzas"] = {"total_facturado_pagado": float(total_facturado)}

        if "kpis" in modules:
            result["kpis"] = {
                "ventas_mes": float(
                    db.query(func.sum(PedidoVenta.total))
                    .filter(
                        PedidoVenta.tenant_id == tenant_id,
                        func.date_trunc("month", PedidoVenta.created_at) ==
                        func.date_trunc("month", func.now()),
                    )
                    .scalar() or 0
                ),
            }

        return result

    # ── BI Export ──────────────────────────────────────────────────────────────

    def bi_export(
        self,
        db: Session,
        tenant_id: str,
        tipo: str,
        page: int,
        per_page: int,
    ) -> BIExportDTO:
        from backend.database.models import Factura, Pago, PedidoVenta, Stock

        if per_page > 100:
            raise HTTPException(status_code=400, detail="El máximo de items por página es 100")
        if per_page < 1:
            per_page = 20

        offset = (page - 1) * per_page

        if tipo == "ventas":
            q     = db.query(PedidoVenta).filter(PedidoVenta.tenant_id == tenant_id)
            total = q.count()
            rows  = q.order_by(PedidoVenta.id.desc()).offset(offset).limit(per_page).all()
            items = [
                {"id": r.id, "estado": r.estado, "total": float(r.total or 0),
                 "created_at": r.created_at.isoformat() if r.created_at else None}
                for r in rows
            ]
        elif tipo == "inventario":
            q     = db.query(Stock).filter(Stock.tenant_id == tenant_id)
            total = q.count()
            rows  = q.offset(offset).limit(per_page).all()
            items = [
                {"id": r.id, "producto_id": r.producto_id,
                 "sede_id": r.sede_id, "cantidad": float(r.cantidad or 0)}
                for r in rows
            ]
        elif tipo == "facturas":
            q     = db.query(Factura).filter(Factura.tenant_id == tenant_id)
            total = q.count()
            rows  = q.order_by(Factura.id.desc()).offset(offset).limit(per_page).all()
            items = [
                {"id": r.id, "numero": getattr(r, "numero", None), "estado": r.estado,
                 "total": float(r.total or 0),
                 "created_at": r.created_at.isoformat() if r.created_at else None}
                for r in rows
            ]
        elif tipo == "pagos":
            q     = db.query(Pago).filter(Pago.tenant_id == tenant_id)
            total = q.count()
            rows  = q.order_by(Pago.id.desc()).offset(offset).limit(per_page).all()
            items = [
                {"id": r.id, "factura_id": getattr(r, "factura_id", None),
                 "monto": float(r.monto or 0), "metodo": getattr(r, "metodo", None),
                 "created_at": r.created_at.isoformat() if r.created_at else None}
                for r in rows
            ]
        else:
            raise HTTPException(
                status_code=400,
                detail="tipo debe ser uno de: ventas, inventario, facturas, pagos",
            )

        return BIExportDTO(tipo=tipo, page=page, per_page=per_page, total=total, items=items)
