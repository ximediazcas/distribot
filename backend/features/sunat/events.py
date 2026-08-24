from typing import Optional

from backend.events.base_event import BaseEvent

SUNAT_DOCUMENTO_EMITIDO = "sunat.documento_emitido"


def documento_emitido_event(
    tenant_id: str,
    user_id: Optional[int],
    sunat_doc_id: int,
    numero_completo: str,
    tipo_doc: str,
    factura_id: Optional[int],
    estado_sunat: str,
) -> BaseEvent:
    return BaseEvent(
        tenant_id=tenant_id,
        user_id=user_id,
        event_type=SUNAT_DOCUMENTO_EMITIDO,
        payload={
            "sunat_doc_id": sunat_doc_id,
            "numero_completo": numero_completo,
            "tipo_doc": tipo_doc,
            "factura_id": factura_id,
            "estado_sunat": estado_sunat,
        },
    )
