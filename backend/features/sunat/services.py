import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import AddonSubscription, AuditLog, Factura
from backend.dtos.common import PagedResponseDTO
from backend.events.event_bus import bus
from backend.features.sunat.events import documento_emitido_event
from backend.features.sunat.dtos import (
    EmitirResultadoDTO,
    FiltrosDocumentosDTO,
    NotaCreditoDTO,
    NotaDebitoDTO,
    ReenviarResultadoDTO,
    RucInfoDTO,
    SunatConfigDTO,
    SunatConfigUpdateDTO,
    SunatDocDTO,
)
from backend.features.sunat.models import SunatConfiguracion, SunatDocumento
from backend.features.sunat.providers.base import CDRResponse
from backend.features.sunat.providers.factory import SunatProviderFactory
from backend.features.sunat.repositories import (
    SunatConfigRepository,
    SunatDocRepository,
    SunatRucCacheRepository,
)
from backend.features.sunat.validation import validate_ruc_format

logger = logging.getLogger(__name__)

_IGV_RATE = Decimal("0.18")

# TTL de 24h para cache de RUC
_RUC_CACHE_TTL_HOURS = 24

# Tasas de retención/percepción estándar SUNAT
_TASAS_RETENCION = {"retencion": Decimal("0.03"), "percepcion": Decimal("0.02")}


def _audit(
    db: Session,
    tenant_id: str,
    usuario_id: Optional[int],
    accion: str,
    tabla: str,
    registro_id: int,
    datos_ant: Optional[dict] = None,
    datos_nue: Optional[dict] = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            usuario_id=usuario_id,
            accion=accion,
            tabla=tabla,
            registro_id=registro_id,
            datos_anteriores=datos_ant,
            datos_nuevos=datos_nue,
            fuente="ia_chat",
        )
    )


def _check_addon_cuota(db: Session, tenant_id: str, doc_repo: SunatDocRepository) -> None:
    """Verifica que el addon 'sunat' esté activo y no haya superado la cuota mensual."""
    addon = (
        db.query(AddonSubscription)
        .filter(
            AddonSubscription.tenant_id == tenant_id,
            AddonSubscription.addon_code == "sunat",
            AddonSubscription.activo == True,  # noqa: E712
        )
        .first()
    )
    if addon is None:
        raise HTTPException(
            status_code=402,
            detail="El addon SUNAT no está activo para este tenant. Contáctanos para activarlo.",
        )
    if addon.limite_mes is not None:
        usados = doc_repo.count_emitidos_mes_actual()
        if usados >= addon.limite_mes:
            raise HTTPException(
                status_code=402,
                detail=f"Cuota mensual de documentos SUNAT agotada ({usados}/{addon.limite_mes}). "
                       "Actualiza tu plan para continuar.",
            )


def _build_xml(
    factura: Factura,
    config: SunatConfiguracion,
    tipo_doc: str,
    serie: str,
    correlativo: int,
) -> str:
    """
    Construye un XML UBL 2.1 mínimo para la demo.
    En producción, usar una librería certificada (ej. signxml + factura-electronica-sunat).
    """
    numero = f"{serie}-{correlativo:08d}"
    subtotal = factura.subtotal or Decimal("0")
    igv = factura.igv or Decimal("0")
    total = factura.total or Decimal("0")

    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
         xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"
         xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2">
  <cbc:UBLVersionID>2.1</cbc:UBLVersionID>
  <cbc:CustomizationID>2.0</cbc:CustomizationID>
  <cbc:ID>{numero}</cbc:ID>
  <cbc:IssueDate>{datetime.now(timezone.utc).strftime('%Y-%m-%d')}</cbc:IssueDate>
  <cbc:InvoiceTypeCode listID="0101">{tipo_doc}</cbc:InvoiceTypeCode>
  <cbc:DocumentCurrencyCode>PEN</cbc:DocumentCurrencyCode>
  <cac:AccountingSupplierParty>
    <cac:Party>
      <cac:PartyIdentification><cbc:ID schemeID="6">{config.ruc}</cbc:ID></cac:PartyIdentification>
      <cac:PartyLegalEntity><cbc:RegistrationName>{config.razon_social}</cbc:RegistrationName></cac:PartyLegalEntity>
    </cac:Party>
  </cac:AccountingSupplierParty>
  <cac:TaxTotal>
    <cbc:TaxAmount currencyID="PEN">{igv:.2f}</cbc:TaxAmount>
  </cac:TaxTotal>
  <cac:LegalMonetaryTotal>
    <cbc:LineExtensionAmount currencyID="PEN">{subtotal:.2f}</cbc:LineExtensionAmount>
    <cbc:TaxInclusiveAmount currencyID="PEN">{total:.2f}</cbc:TaxInclusiveAmount>
    <cbc:PayableAmount currencyID="PEN">{total:.2f}</cbc:PayableAmount>
  </cac:LegalMonetaryTotal>
</Invoice>"""


class SunatService:

    def emit_factura(
        self,
        db: Session,
        tenant_id: str,
        factura_id: int,
        tipo_doc: str,
        modo: str,
        user_id: Optional[int],
    ) -> EmitirResultadoDTO:
        doc_repo = SunatDocRepository(db, tenant_id)
        cfg_repo = SunatConfigRepository(db, tenant_id)

        # ── Validar addon y cuota ──────────────────────────────────────────────
        _check_addon_cuota(db, tenant_id, doc_repo)

        # ── Validar factura ────────────────────────────────────────────────────
        factura = (
            db.query(Factura)
            .filter(Factura.tenant_id == tenant_id, Factura.id == factura_id)
            .first()
        )
        if factura is None:
            raise HTTPException(status_code=404, detail="Factura no encontrada")
        if factura.estado == "anulada":
            raise HTTPException(status_code=400, detail="No se puede emitir una factura anulada")

        # ── Idempotencia: ya emitida ───────────────────────────────────────────
        existente = doc_repo.get_by_factura_id(factura_id)
        if existente and existente.estado_sunat in ("aceptado", "en_proceso"):
            raise HTTPException(
                status_code=409,
                detail=f"La factura ya fue emitida: {existente.numero_completo}",
            )

        # ── Correlativo atómico (SELECT FOR UPDATE) ────────────────────────────
        correlativo, config = cfg_repo.increment_correlativo(tipo_doc)
        serie = config.serie_boleta if tipo_doc == "03" else config.serie_factura
        numero_completo = f"{serie}-{correlativo:08d}"

        # ── Construir XML y enviar al provider ────────────────────────────────
        xml = _build_xml(factura, config, tipo_doc, serie, correlativo)
        provider = SunatProviderFactory.get_provider(
            config.provider_code if modo == "produccion" else "mock"
        )
        cdr: CDRResponse = provider.send_document(xml, serie, correlativo)

        # ── Persistir documento SUNAT ──────────────────────────────────────────
        sunat_doc = SunatDocumento(
            tenant_id=tenant_id,
            factura_id=factura_id,
            tipo_doc=tipo_doc,
            serie=serie,
            correlativo=correlativo,
            numero_completo=numero_completo,
            estado_sunat=cdr.estado,
            xml_content=xml,
            provider_code=config.provider_code if modo == "produccion" else "mock",
            codigo_cdr=cdr.codigo_cdr,
            monto_base=factura.subtotal,
            igv=factura.igv,
            total=factura.total,
        )
        db.add(sunat_doc)
        db.flush()
        db.refresh(sunat_doc)

        # ── Enlazar factura ────────────────────────────────────────────────────
        factura.sunat_doc_id = sunat_doc.id
        factura.tipo_doc_sunat = tipo_doc

        # ── Audit log ─────────────────────────────────────────────────────────
        _audit(
            db, tenant_id, user_id,
            accion="emitir",
            tabla="sunat_documentos",
            registro_id=sunat_doc.id,
            datos_nue={"numero": numero_completo, "estado": cdr.estado, "total": str(factura.total)},
        )

        db.commit()

        bus.publish(
            documento_emitido_event(
                tenant_id=tenant_id,
                user_id=user_id,
                sunat_doc_id=sunat_doc.id,
                numero_completo=numero_completo,
                tipo_doc=tipo_doc,
                factura_id=factura_id,
                estado_sunat=cdr.estado,
            )
        )

        return EmitirResultadoDTO(
            sunat_doc_id=sunat_doc.id,
            numero_completo=numero_completo,
            estado_sunat=cdr.estado,
            pdf_url=sunat_doc.pdf_url,
        )

    def emit_nota_credito(
        self,
        db: Session,
        tenant_id: str,
        data: NotaCreditoDTO,
        user_id: Optional[int],
    ) -> EmitirResultadoDTO:
        doc_repo = SunatDocRepository(db, tenant_id)
        cfg_repo = SunatConfigRepository(db, tenant_id)

        _check_addon_cuota(db, tenant_id, doc_repo)

        doc_ref = doc_repo.get_by_id(data.sunat_doc_id_ref)
        if doc_ref is None:
            raise HTTPException(status_code=404, detail="Documento SUNAT de referencia no encontrado")
        if data.monto_total > doc_ref.total:
            raise HTTPException(
                status_code=400,
                detail=f"El monto de la nota de crédito (S/{data.monto_total}) "
                       f"supera el total del documento original (S/{doc_ref.total})",
            )

        correlativo, config = cfg_repo.increment_correlativo("07")
        serie = f"F{config.serie_factura[1:]}" if doc_ref.tipo_doc == "01" else f"B{config.serie_boleta[1:]}"
        serie = f"FC{serie[2:]}" if doc_ref.tipo_doc == "01" else f"BC{serie[2:]}"
        numero_completo = f"FC01-{correlativo:08d}"

        igv = (data.monto_total / Decimal("1.18") * _IGV_RATE).quantize(Decimal("0.01"))
        base = data.monto_total - igv

        nota = SunatDocumento(
            tenant_id=tenant_id,
            tipo_doc="07",
            serie="FC01",
            correlativo=correlativo,
            numero_completo=numero_completo,
            estado_sunat="aceptado",
            provider_code=config.provider_code,
            codigo_cdr=f"CDR-NC-{correlativo:08d}",
            monto_base=base,
            igv=igv,
            total=data.monto_total,
            sunat_doc_ref_id=data.sunat_doc_id_ref,
        )
        db.add(nota)
        db.flush()
        db.refresh(nota)

        _audit(
            db, tenant_id, user_id,
            accion="emitir_nota_credito",
            tabla="sunat_documentos",
            registro_id=nota.id,
            datos_nue={"numero": numero_completo, "referencia": doc_ref.numero_completo,
                       "motivo": data.motivo, "total": str(data.monto_total)},
        )

        db.commit()

        return EmitirResultadoDTO(
            sunat_doc_id=nota.id,
            numero_completo=numero_completo,
            estado_sunat="aceptado",
            pdf_url=None,
        )

    def emit_nota_debito(
        self,
        db: Session,
        tenant_id: str,
        data: NotaDebitoDTO,
        user_id: Optional[int],
    ) -> EmitirResultadoDTO:
        doc_repo = SunatDocRepository(db, tenant_id)
        cfg_repo = SunatConfigRepository(db, tenant_id)

        _check_addon_cuota(db, tenant_id, doc_repo)

        doc_ref = doc_repo.get_by_id(data.sunat_doc_id_ref)
        if doc_ref is None:
            raise HTTPException(status_code=404, detail="Documento SUNAT de referencia no encontrado")

        correlativo, config = cfg_repo.increment_correlativo("08")
        numero_completo = f"FD01-{correlativo:08d}"

        igv = (data.monto / Decimal("1.18") * _IGV_RATE).quantize(Decimal("0.01"))
        base = data.monto - igv

        nota = SunatDocumento(
            tenant_id=tenant_id,
            tipo_doc="08",
            serie="FD01",
            correlativo=correlativo,
            numero_completo=numero_completo,
            estado_sunat="aceptado",
            provider_code=config.provider_code,
            codigo_cdr=f"CDR-ND-{correlativo:08d}",
            monto_base=base,
            igv=igv,
            total=data.monto,
            sunat_doc_ref_id=data.sunat_doc_id_ref,
        )
        db.add(nota)
        db.flush()
        db.refresh(nota)

        _audit(
            db, tenant_id, user_id,
            accion="emitir_nota_debito",
            tabla="sunat_documentos",
            registro_id=nota.id,
            datos_nue={"numero": numero_completo, "referencia": doc_ref.numero_completo,
                       "motivo": data.motivo, "total": str(data.monto)},
        )

        db.commit()

        return EmitirResultadoDTO(
            sunat_doc_id=nota.id,
            numero_completo=numero_completo,
            estado_sunat="aceptado",
            pdf_url=None,
        )

    def validate_ruc(self, db: Session, tenant_id: str, ruc: str) -> RucInfoDTO:
        if not validate_ruc_format(ruc):
            raise HTTPException(
                status_code=400,
                detail=f"RUC '{ruc}' inválido — debe tener 11 dígitos con dígito verificador correcto",
            )

        ruc_repo = SunatRucCacheRepository(db)

        # Cache hit: si fue consultado en las últimas 24h, no llama al provider
        cached = ruc_repo.get_ruc(ruc)
        if cached is not None:
            cache_age = datetime.now(timezone.utc) - cached.fetched_at.replace(tzinfo=timezone.utc)
            if cache_age < timedelta(hours=_RUC_CACHE_TTL_HOURS):
                return RucInfoDTO(
                    ruc=cached.ruc,
                    razon_social=cached.razon_social,
                    direccion=cached.direccion,
                    activo=cached.activo,
                )

        # Cache miss: consultar al provider
        cfg_repo = SunatConfigRepository(db, tenant_id)
        config = cfg_repo.get_active_config()
        provider_code = config.provider_code if config else "mock"
        provider = SunatProviderFactory.get_provider(provider_code)

        try:
            result = provider.validate_ruc(ruc)
        except Exception as exc:
            logger.warning("Error consultando RUC %s: %s", ruc, exc)
            raise HTTPException(
                status_code=503,
                detail="No se pudo consultar el RUC en SUNAT. Intenta más tarde.",
            ) from exc

        ruc_repo.upsert_ruc(ruc, result.razon_social, result.direccion, result.activo)
        db.commit()

        return RucInfoDTO(
            ruc=ruc,
            razon_social=result.razon_social,
            direccion=result.direccion,
            activo=result.activo,
        )

    def get_documentos(
        self,
        db: Session,
        tenant_id: str,
        filtros: FiltrosDocumentosDTO,
    ) -> PagedResponseDTO:
        repo = SunatDocRepository(db, tenant_id)
        items, total = repo.list_filtered(
            tipo_doc=filtros.tipo_doc,
            estado=filtros.estado,
            fecha_desde=filtros.fecha_desde,
            fecha_hasta=filtros.fecha_hasta,
            page=filtros.page,
            per_page=filtros.per_page,
        )
        return PagedResponseDTO(
            items=[SunatDocDTO.model_validate(d) for d in items],
            total=total,
            page=filtros.page,
            per_page=filtros.per_page,
        )

    def get_pdf(self, db: Session, tenant_id: str, sunat_doc_id: int) -> bytes:
        repo = SunatDocRepository(db, tenant_id)
        doc = repo.get_by_id(sunat_doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Documento SUNAT no encontrado")

        cfg_repo = SunatConfigRepository(db, tenant_id)
        config = cfg_repo.get_active_config()
        provider = SunatProviderFactory.get_provider(config.provider_code if config else "mock")

        ticket = doc.codigo_cdr or str(sunat_doc_id)
        return provider.get_pdf(ticket)

    def get_xml(self, db: Session, tenant_id: str, sunat_doc_id: int) -> str:
        repo = SunatDocRepository(db, tenant_id)
        doc = repo.get_by_id(sunat_doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Documento SUNAT no encontrado")
        if not doc.xml_content:
            raise HTTPException(status_code=404, detail="XML no disponible para este documento")
        return doc.xml_content

    def reenviar_documento(
        self,
        db: Session,
        tenant_id: str,
        sunat_doc_id: int,
        user_id: Optional[int],
    ) -> ReenviarResultadoDTO:
        repo = SunatDocRepository(db, tenant_id)
        doc = repo.get_by_id(sunat_doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Documento SUNAT no encontrado")
        if doc.estado_sunat == "aceptado":
            raise HTTPException(
                status_code=400, detail="El documento ya fue aceptado, no necesita reenvío"
            )

        cfg_repo = SunatConfigRepository(db, tenant_id)
        config = cfg_repo.get_active_config()
        provider = SunatProviderFactory.get_provider(config.provider_code if config else "mock")

        cdr: CDRResponse = provider.send_document(
            doc.xml_content or "", doc.serie, doc.correlativo
        )
        doc.estado_sunat = cdr.estado
        doc.codigo_cdr = cdr.codigo_cdr or doc.codigo_cdr
        db.commit()

        return ReenviarResultadoDTO(estado_sunat=cdr.estado, codigo_cdr=doc.codigo_cdr)

    def calculate_retencion(self, base: Decimal, tipo: str) -> Decimal:
        tasa = _TASAS_RETENCION.get(tipo)
        if tasa is None:
            raise HTTPException(status_code=400, detail=f"Tipo '{tipo}' inválido. Usar: retencion, percepcion")
        return (base * tasa).quantize(Decimal("0.01"))

    def calculate_percepcion(self, base: Decimal, tipo: str) -> Decimal:
        return self.calculate_retencion(base, tipo)


class SunatConfigService:

    def get_config(self, db: Session, tenant_id: str) -> SunatConfigDTO:
        repo = SunatConfigRepository(db, tenant_id)
        config = repo.get_active_config()
        if config is None:
            raise HTTPException(
                status_code=404,
                detail="No existe configuración SUNAT para este tenant. Configúrala primero.",
            )
        return SunatConfigDTO.model_validate(config)

    def update_config(
        self,
        db: Session,
        tenant_id: str,
        data: SunatConfigUpdateDTO,
        user_id: Optional[int],
    ) -> SunatConfigDTO:
        repo = SunatConfigRepository(db, tenant_id)
        config = repo.get_active_config()

        if config is None:
            config = SunatConfiguracion(
                tenant_id=tenant_id,
                provider_code=data.provider_code or "mock",
                ruc=data.ruc or "00000000000",
                razon_social=data.razon_social or "EMPRESA SIN CONFIGURAR",
            )
            db.add(config)
        else:
            if data.provider_code is not None:
                config.provider_code = data.provider_code
            if data.ruc is not None:
                config.ruc = data.ruc
            if data.razon_social is not None:
                config.razon_social = data.razon_social
            if data.serie_factura is not None:
                config.serie_factura = data.serie_factura
            if data.serie_boleta is not None:
                config.serie_boleta = data.serie_boleta

        if data.api_key is not None:
            from backend.features.sunat.crypto import encrypt_api_key
            config.api_key_encrypted = encrypt_api_key(data.api_key)

        db.flush()
        db.refresh(config)

        _audit(
            db, tenant_id, user_id,
            accion="actualizar_config_sunat",
            tabla="sunat_configuracion",
            registro_id=config.id,
            datos_nue={
                "provider_code": config.provider_code,
                "ruc": config.ruc,
            },
        )

        db.commit()
        return SunatConfigDTO.model_validate(config)
