import logging
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import AuditLog, Cliente, Stock, TipoDocumento
from backend.features.comprobantes.dtos import (
    AnularDTO,
    AnularResultadoDTO,
    ComprobanteResultadoDTO,
    DevolucionDTO,
    DevolucionResultadoDTO,
    EmitirBoletaDTO,
    EmitirGuiaRemisionDTO,
    EnviarEmailDTO,
    EnviarEmailResultadoDTO,
    GuiaRemisionResultadoDTO,
)
from backend.features.comprobantes.models import GuiaRemision
from backend.features.comprobantes.repositories import (
    ComprobanteEnvioRepository,
    GuiaRemisionRepository,
)
from backend.features.sunat.dtos import NotaCreditoDTO, NotaDebitoDTO
from backend.features.sunat.dtos import ItemNotaCreditoDTO
from backend.features.sunat.models import SunatDocumento
from backend.features.sunat.repositories import SunatConfigRepository, SunatDocRepository
from backend.features.sunat.services import SunatService

logger = logging.getLogger(__name__)

_IGV_RATE = Decimal("0.18")
_sunat_svc = SunatService()


def _audit(
    db: Session,
    tenant_id: str,
    usuario_id: Optional[int],
    accion: str,
    tabla: str,
    registro_id: int,
    datos_nue: Optional[dict] = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            usuario_id=usuario_id,
            accion=accion,
            tabla=tabla,
            registro_id=registro_id,
            datos_nuevos=datos_nue,
            fuente="ia_chat",
        )
    )


def _cliente_tiene_ruc(db: Session, cliente: Cliente) -> bool:
    """True si el cliente tiene RUC como tipo de documento (11 dígitos)."""
    if cliente.tipo_documento_id is not None:
        tipo = db.query(TipoDocumento).filter(TipoDocumento.id == cliente.tipo_documento_id).first()
        if tipo and tipo.nombre.upper() == "RUC":
            return True
    # Fallback: número de 11 dígitos es RUC en el sistema peruano
    doc = cliente.numero_documento or ""
    return doc.isdigit() and len(doc) == 11


def _restaurar_stock(
    db: Session,
    tenant_id: str,
    producto_id: int,
    sede_id: Optional[int],
    cantidad: int,
) -> None:
    stock = (
        db.query(Stock)
        .filter(
            Stock.tenant_id == tenant_id,
            Stock.producto_id == producto_id,
            Stock.sede_id == sede_id,
        )
        .first()
    )
    if stock:
        stock.cantidad = (stock.cantidad or 0) + cantidad
        stock.fecha_actualizacion = datetime.now(timezone.utc)
    else:
        db.add(Stock(
            tenant_id=tenant_id,
            producto_id=producto_id,
            sede_id=sede_id,
            cantidad=cantidad,
            fecha_actualizacion=datetime.now(timezone.utc),
        ))


class ComprobanteService:

    # ─── Boleta ───────────────────────────────────────────────────────────────

    def emit_boleta(
        self,
        db: Session,
        tenant_id: str,
        data: EmitirBoletaDTO,
        user_id: Optional[int],
    ) -> ComprobanteResultadoDTO:
        cliente = (
            db.query(Cliente)
            .filter(Cliente.tenant_id == tenant_id, Cliente.id == data.cliente_id)
            .first()
        )
        if cliente is None:
            raise HTTPException(status_code=404, detail="Cliente no encontrado")

        if _cliente_tiene_ruc(db, cliente):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"El cliente '{cliente.nombre}' tiene RUC como tipo de documento. "
                    "Las boletas son para consumidores finales. Use una factura (tipo_doc=01)."
                ),
            )

        resultado = _sunat_svc.emit_factura(
            db,
            tenant_id=tenant_id,
            factura_id=data.factura_id,
            tipo_doc="03",
            modo=data.modo,
            user_id=user_id,
        )
        return ComprobanteResultadoDTO(
            sunat_doc_id=resultado.sunat_doc_id,
            numero=resultado.numero_completo,
            estado=resultado.estado_sunat,
        )

    # ─── Guía de Remisión ─────────────────────────────────────────────────────

    def emit_guia_remision(
        self,
        db: Session,
        tenant_id: str,
        data: EmitirGuiaRemisionDTO,
        user_id: Optional[int],
    ) -> GuiaRemisionResultadoDTO:
        if data.sede_origen_id == data.sede_destino_id:
            raise HTTPException(
                status_code=400,
                detail="sede_origen_id y sede_destino_id no pueden ser iguales",
            )

        cfg_repo = SunatConfigRepository(db, tenant_id)

        # Guía de remisión usa correlativo de factura (serie GR01)
        correlativo, config = cfg_repo.increment_correlativo("09")
        serie = "GR01"
        numero_completo = f"{serie}-{correlativo:08d}"

        # Montos en cero — guía no es comprobante de pago
        sunat_doc = SunatDocumento(
            tenant_id=tenant_id,
            tipo_doc="09",
            serie=serie,
            correlativo=correlativo,
            numero_completo=numero_completo,
            estado_sunat="aceptado",
            provider_code=config.provider_code if data.modo == "produccion" else "mock",
            codigo_cdr=f"CDR-GR-{correlativo:08d}",
            monto_base=Decimal("0"),
            igv=Decimal("0"),
            total=Decimal("0"),
        )
        db.add(sunat_doc)
        db.flush()
        db.refresh(sunat_doc)

        guia_repo = GuiaRemisionRepository(db, tenant_id)
        guia = GuiaRemision(
            tenant_id=tenant_id,
            sunat_doc_id=sunat_doc.id,
            sede_origen_id=data.sede_origen_id,
            sede_destino_id=data.sede_destino_id,
            transferencia_id=data.transferencia_id,
            transportista_ruc=data.transportista_ruc,
            placa_vehiculo=data.placa_vehiculo,
            fecha_traslado=data.fecha_traslado,
            motivo_traslado=data.motivo_traslado,
            items=[item.model_dump() for item in data.items],
        )
        guia_repo.save(guia)

        _audit(
            db, tenant_id, user_id,
            accion="emitir_guia_remision",
            tabla="guias_remision",
            registro_id=guia.id,
            datos_nue={
                "numero": numero_completo,
                "sede_origen": data.sede_origen_id,
                "sede_destino": data.sede_destino_id,
            },
        )
        db.commit()

        return GuiaRemisionResultadoDTO(
            guia_remision_id=guia.id,
            sunat_doc_id=sunat_doc.id,
            numero=numero_completo,
            estado="aceptado",
        )

    # ─── Devolución ───────────────────────────────────────────────────────────

    def devolucion(
        self,
        db: Session,
        tenant_id: str,
        sunat_doc_id: int,
        data: DevolucionDTO,
        user_id: Optional[int],
    ) -> DevolucionResultadoDTO:
        doc_repo = SunatDocRepository(db, tenant_id)
        doc_orig = doc_repo.get_by_id(sunat_doc_id)
        if doc_orig is None:
            raise HTTPException(status_code=404, detail="Documento SUNAT no encontrado")
        if doc_orig.estado_sunat != "aceptado":
            raise HTTPException(
                status_code=400,
                detail=f"Solo se pueden devolver documentos aceptados (estado actual: {doc_orig.estado_sunat})",
            )
        if data.monto_total > doc_orig.total:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"El monto de devolución (S/{data.monto_total}) supera "
                    f"el total del documento (S/{doc_orig.total})"
                ),
            )

        nota_dto = NotaCreditoDTO(
            sunat_doc_id_ref=sunat_doc_id,
            motivo=data.motivo,
            items=[
                ItemNotaCreditoDTO(
                    descripcion=item.descripcion,
                    cantidad=item.cantidad,
                    precio_unit=item.precio_unit,
                )
                for item in data.items
            ],
            monto_total=data.monto_total,
        )
        resultado = _sunat_svc.emit_nota_credito(db, tenant_id, nota_dto, user_id)

        # Restaurar stock solo si la nota crédito fue aceptada
        if resultado.estado_sunat == "aceptado":
            for item in data.items:
                if item.producto_id is not None:
                    _restaurar_stock(
                        db,
                        tenant_id,
                        producto_id=item.producto_id,
                        sede_id=item.sede_id,
                        cantidad=int(item.cantidad),
                    )

        # SunatService ya hizo commit — solo sincronizamos
        return DevolucionResultadoDTO(
            nota_credito_doc_id=resultado.sunat_doc_id,
            numero=resultado.numero_completo,
        )

    # ─── Anulación ────────────────────────────────────────────────────────────

    def anular(
        self,
        db: Session,
        tenant_id: str,
        sunat_doc_id: int,
        data: AnularDTO,
        user_id: Optional[int],
    ) -> AnularResultadoDTO:
        doc_repo = SunatDocRepository(db, tenant_id)
        doc_orig = doc_repo.get_by_id(sunat_doc_id)
        if doc_orig is None:
            raise HTTPException(status_code=404, detail="Documento SUNAT no encontrado")
        if doc_orig.estado_sunat != "aceptado":
            raise HTTPException(
                status_code=400,
                detail=f"Solo se pueden anular documentos aceptados (estado actual: {doc_orig.estado_sunat})",
            )

        nota_dto = NotaDebitoDTO(
            sunat_doc_id_ref=sunat_doc_id,
            motivo=data.motivo,
            monto=data.monto,
        )
        resultado = _sunat_svc.emit_nota_debito(db, tenant_id, nota_dto, user_id)

        return AnularResultadoDTO(
            nota_debito_doc_id=resultado.sunat_doc_id,
            numero=resultado.numero_completo,
        )

    # ─── Envío por email ──────────────────────────────────────────────────────

    def enviar_email(
        self,
        db: Session,
        tenant_id: str,
        sunat_doc_id: int,
        data: EnviarEmailDTO,
        user_id: Optional[int],
    ) -> EnviarEmailResultadoDTO:
        doc_repo = SunatDocRepository(db, tenant_id)
        doc = doc_repo.get_by_id(sunat_doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Documento SUNAT no encontrado")

        envio_repo = ComprobanteEnvioRepository(db, tenant_id)
        if not envio_repo.puede_enviar(sunat_doc_id):
            raise HTTPException(
                status_code=429,
                detail="Se alcanzó el límite de 3 intentos de envío por email en 24 horas",
            )

        try:
            # Aquí iría la integración con SendGrid / SES. Por ahora se simula.
            logger.info(
                "Enviando comprobante %s a %s (tenant=%s)",
                doc.numero_completo, data.destinatario, tenant_id,
            )
            envio = envio_repo.registrar_intento(
                sunat_doc_id=sunat_doc_id,
                destinatario=data.destinatario,
                estado="enviado",
            )
            db.commit()
            return EnviarEmailResultadoDTO(
                enviado=True,
                intento_num=envio.intento_num,
                mensaje=f"Comprobante {doc.numero_completo} enviado a {data.destinatario}",
            )
        except Exception as exc:
            envio_repo.registrar_intento(
                sunat_doc_id=sunat_doc_id,
                destinatario=str(data.destinatario),
                estado="error",
                error_msg=str(exc),
            )
            db.commit()
            logger.error("Error enviando email comprobante %s: %s", sunat_doc_id, exc)
            raise HTTPException(
                status_code=503,
                detail="Error al enviar el email. Intenta nuevamente más tarde.",
            ) from exc

    # ─── PDF / XML ────────────────────────────────────────────────────────────

    def get_pdf(self, db: Session, tenant_id: str, sunat_doc_id: int) -> bytes:
        return _sunat_svc.get_pdf(db, tenant_id, sunat_doc_id)

    def get_xml(self, db: Session, tenant_id: str, sunat_doc_id: int) -> str:
        return _sunat_svc.get_xml(db, tenant_id, sunat_doc_id)
