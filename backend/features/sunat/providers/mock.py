import uuid

from backend.features.sunat.providers.base import CDRResponse, RucLookupResponse, SunatProvider


class MockProvider(SunatProvider):
    """
    Proveedor simulado para desarrollo y testing.
    Siempre retorna 'aceptado' sin realizar llamadas externas.
    """

    def send_document(self, xml: str, serie: str, correlativo: int) -> CDRResponse:
        cdr_code = f"CDR-{serie}-{correlativo:08d}-{uuid.uuid4().hex[:8].upper()}"
        return CDRResponse(
            estado="aceptado",
            codigo_cdr=cdr_code,
            mensaje="Comprobante aceptado correctamente (modo simulado)",
            pdf_bytes=self._dummy_pdf(serie, correlativo),
        )

    def get_pdf(self, ticket_id: str) -> bytes:
        return self._dummy_pdf("MOCK", 0)

    def validate_ruc(self, ruc: str) -> RucLookupResponse:
        return RucLookupResponse(
            ruc=ruc,
            razon_social=f"EMPRESA DEMO RUC {ruc}",
            direccion="Av. Demo 123, Lima, Lima, Lima",
            activo=True,
        )

    @staticmethod
    def _dummy_pdf(serie: str, correlativo: int) -> bytes:
        content = f"%PDF-1.4\nMock PDF — {serie}-{correlativo:08d}\n%%EOF"
        return content.encode()
