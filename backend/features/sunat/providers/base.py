from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CDRResponse:
    estado: str            # aceptado | rechazado | en_proceso
    codigo_cdr: Optional[str]
    mensaje: Optional[str]
    pdf_bytes: bytes = field(default=b"")


@dataclass
class RucLookupResponse:
    ruc: str
    razon_social: str
    direccion: str
    activo: bool


class SunatProvider(ABC):
    """Interfaz Strategy para proveedores de facturación electrónica SUNAT."""

    @abstractmethod
    def send_document(self, xml: str, serie: str, correlativo: int) -> CDRResponse:
        """Envía un documento UBL al proveedor y retorna el CDR."""
        ...

    @abstractmethod
    def get_pdf(self, ticket_id: str) -> bytes:
        """Descarga el PDF del documento desde el proveedor."""
        ...

    @abstractmethod
    def validate_ruc(self, ruc: str) -> RucLookupResponse:
        """Consulta datos de un RUC en el padrón SUNAT."""
        ...
