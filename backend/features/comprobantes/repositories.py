from datetime import datetime, timedelta, timezone
from typing import Optional

from backend.features.comprobantes.models import ComprobanteEnvio, GuiaRemision
from backend.repositories.base_repository import BaseRepository

_MAX_INTENTOS_EMAIL = 3
_VENTANA_EMAIL_HORAS = 24


class GuiaRemisionRepository(BaseRepository[GuiaRemision]):
    model = GuiaRemision

    def get_by_sunat_doc_id(self, sunat_doc_id: int) -> Optional[GuiaRemision]:
        return (
            self._base_query()
            .filter(GuiaRemision.sunat_doc_id == sunat_doc_id)
            .first()
        )


class ComprobanteEnvioRepository(BaseRepository[ComprobanteEnvio]):
    model = ComprobanteEnvio

    def count_intentos_recientes(self, sunat_doc_id: int) -> int:
        """Cuenta intentos de envío en las últimas 24 h para un documento."""
        corte = datetime.now(timezone.utc) - timedelta(hours=_VENTANA_EMAIL_HORAS)
        return (
            self._base_query()
            .filter(
                ComprobanteEnvio.sunat_doc_id == sunat_doc_id,
                ComprobanteEnvio.created_at >= corte,
            )
            .count()
        )

    def puede_enviar(self, sunat_doc_id: int) -> bool:
        return self.count_intentos_recientes(sunat_doc_id) < _MAX_INTENTOS_EMAIL

    def registrar_intento(
        self,
        sunat_doc_id: int,
        destinatario: str,
        estado: str,
        error_msg: Optional[str] = None,
    ) -> ComprobanteEnvio:
        intentos_previos = self.count_intentos_recientes(sunat_doc_id)
        envio = ComprobanteEnvio(
            tenant_id=self._tenant_id,
            sunat_doc_id=sunat_doc_id,
            destinatario=destinatario,
            estado_envio=estado,
            intento_num=intentos_previos + 1,
            error_msg=error_msg,
            enviado_at=datetime.now(timezone.utc) if estado == "enviado" else None,
        )
        self._db.add(envio)
        return envio
