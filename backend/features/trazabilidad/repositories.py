from typing import Optional

from backend.database.models import AuditLog, Lote
from backend.features.trazabilidad.models import LoteTrazabilidad
from backend.repositories.base_repository import BaseRepository


class LoteTrazabilidadRepository(BaseRepository[LoteTrazabilidad]):
    model = LoteTrazabilidad

    def list_by_lote(
        self, lote_id: int, page: int = 1, per_page: int = 50
    ) -> tuple[list[LoteTrazabilidad], int]:
        q = self._base_query().filter(LoteTrazabilidad.lote_id == lote_id).order_by(
            LoteTrazabilidad.created_at.desc()
        )
        total = q.count()
        items = q.offset((page - 1) * per_page).limit(per_page).all()
        return items, total

    def record(
        self,
        lote_id: int,
        evento: str,
        cantidad: int,
        referencia_tabla: Optional[str] = None,
        referencia_id: Optional[int] = None,
        sede_id: Optional[int] = None,
        sede_destino_id: Optional[int] = None,
        usuario_id: Optional[int] = None,
    ) -> LoteTrazabilidad:
        entry = LoteTrazabilidad(
            tenant_id=self._tenant_id,
            lote_id=lote_id,
            evento=evento,
            cantidad=cantidad,
            referencia_tabla=referencia_tabla,
            referencia_id=referencia_id,
            sede_id=sede_id,
            sede_destino_id=sede_destino_id,
            usuario_id=usuario_id,
        )
        return self.save(entry)


class LoteRepository(BaseRepository[Lote]):
    model = Lote

    def get_by_qr_token(self, qr_token: str) -> Optional[Lote]:
        # Búsqueda pública: sin filtro tenant (el token es único global).
        return self._db.query(Lote).filter(Lote.qr_token == qr_token).first()


class AuditLogRepository(BaseRepository[AuditLog]):
    model = AuditLog

    def list_filtered(
        self,
        tabla: Optional[str] = None,
        accion: Optional[str] = None,
        usuario_id: Optional[int] = None,
        page: int = 1,
        per_page: int = 50,
    ) -> tuple[list[AuditLog], int]:
        q = self._base_query().order_by(AuditLog.created_at.desc())
        if tabla:
            q = q.filter(AuditLog.tabla == tabla)
        if accion:
            q = q.filter(AuditLog.accion == accion)
        if usuario_id:
            q = q.filter(AuditLog.usuario_id == usuario_id)
        total = q.count()
        items = q.offset((page - 1) * per_page).limit(per_page).all()
        return items, total
