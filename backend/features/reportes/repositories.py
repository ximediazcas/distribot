import secrets
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from backend.database.models import DashboardToken, ReporteProgramado
from backend.features.reportes.dtos import (
    DashboardTokenCreateDTO,
    ReporteProgramadoCreateDTO,
    ReporteProgramadoUpdateDTO,
)
from backend.repositories.base_repository import BaseRepository


class ReporteProgramadoRepository(BaseRepository[ReporteProgramado]):
    model = ReporteProgramado

    def list_activos(self) -> list[ReporteProgramado]:
        return self._base_query().filter(ReporteProgramado.activo == True).all()  # noqa: E712

    def create(self, data: ReporteProgramadoCreateDTO) -> ReporteProgramado:
        reporte = ReporteProgramado(
            tenant_id=self._tenant_id,
            nombre=data.nombre,
            tipo=data.tipo,
            formato=data.formato,
            cron_expr=data.cron_expr,
            emails=data.emails,
            filtros=data.filtros,
            activo=True,
        )
        return self.save(reporte)

    def update(self, reporte: ReporteProgramado, data: ReporteProgramadoUpdateDTO) -> ReporteProgramado:
        if data.nombre is not None:
            reporte.nombre = data.nombre
        if data.cron_expr is not None:
            reporte.cron_expr = data.cron_expr
        if data.emails is not None:
            reporte.emails = data.emails
        if data.filtros is not None:
            reporte.filtros = data.filtros
        if data.activo is not None:
            reporte.activo = data.activo
        return self.save(reporte)

    def marcar_enviado(self, reporte: ReporteProgramado) -> ReporteProgramado:
        reporte.ultimo_envio = datetime.utcnow()
        return self.save(reporte)


class DashboardTokenRepository(BaseRepository[DashboardToken]):
    model = DashboardToken

    def list_activos(self) -> list[DashboardToken]:
        return self._base_query().filter(DashboardToken.activo == True).all()  # noqa: E712

    def get_by_token(self, db: Session, token: str) -> Optional[DashboardToken]:
        return (
            db.query(DashboardToken)
            .filter(DashboardToken.token == token, DashboardToken.activo == True)  # noqa: E712
            .first()
        )

    def create(self, data: DashboardTokenCreateDTO, created_by: Optional[int]) -> DashboardToken:
        dt = DashboardToken(
            tenant_id=self._tenant_id,
            token=secrets.token_urlsafe(32),
            nombre=data.nombre,
            modules=data.modules,
            expires_at=data.expires_at,
            activo=True,
            created_by=created_by,
        )
        return self.save(dt)

    def deactivate(self, dt: DashboardToken) -> DashboardToken:
        dt.activo = False
        return self.save(dt)
