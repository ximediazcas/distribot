from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import AuditLog, Factura, FacturaItem, Pago, PedidoVenta
from backend.events.event_bus import bus
from backend.events.base_event import BaseEvent
from backend.features.pos.dtos import (
    AbrirSesionDTO,
    CerrarSesionDTO,
    POSVentaResultDTO,
    ProductoPOSDTO,
    ResumenCajaDTO,
    ResumenCajaPagoDTO,
    SesionCajaDTO,
    VentaPOSDTO,
)
from backend.features.pos.models import PosVenta, SesionCaja
from backend.features.pos.repositories import (
    PosVentaRepository,
    SesionCajaRepository,
    StockPOSRepository,
)

_UMBRAL_SUPERVISION = Decimal("50")
_IGV_RATE           = Decimal("0.18")
_METODOS_VALIDOS    = {"efectivo", "yape", "plin", "tarjeta", "transferencia"}


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _sesion_to_dto(s: SesionCaja) -> SesionCajaDTO:
    return SesionCajaDTO(
        id=s.id,
        sede_id=s.sede_id,
        usuario_id=s.usuario_id,
        estado=s.estado,
        monto_apertura=s.monto_apertura,
        monto_cierre_esperado=s.monto_cierre_esperado,
        monto_cierre_real=s.monto_cierre_real,
        diferencia=s.diferencia,
        requiere_supervision=s.requiere_supervision,
        fecha_apertura=s.fecha_apertura,
        fecha_cierre=s.fecha_cierre,
        observacion_cierre=s.observacion_cierre,
    )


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
            fuente="crud",
        )
    )


def _calcular_numero_factura(db: Session, tenant_id: str) -> str:
    from sqlalchemy import func as sa_func

    seq = db.query(sa_func.count(Factura.id)).filter(Factura.tenant_id == tenant_id).scalar() or 0
    return f"B001-{(seq + 1):06d}"


class CajaService:

    def abrir_sesion(
        self,
        db: Session,
        tenant_id: str,
        data: AbrirSesionDTO,
        usuario_id: int,
    ) -> SesionCajaDTO:
        repo = SesionCajaRepository(db, tenant_id)

        if repo.hay_sesion_abierta(usuario_id):
            raise HTTPException(
                status_code=400,
                detail="El usuario ya tiene una sesión de caja abierta",
            )

        sesion = SesionCaja(
            tenant_id=tenant_id,
            sede_id=data.sede_id,
            usuario_id=usuario_id,
            monto_apertura=data.monto_apertura,
            fecha_apertura=_now(),
        )
        repo.save(sesion)
        db.flush()
        _audit(db, tenant_id, usuario_id, "abrir", "sesiones_caja", sesion.id,
               datos_nue={"sede_id": data.sede_id, "monto_apertura": str(data.monto_apertura)})
        db.commit()
        db.refresh(sesion)
        return _sesion_to_dto(sesion)

    def cerrar_sesion(
        self,
        db: Session,
        tenant_id: str,
        sesion_id: int,
        data: CerrarSesionDTO,
        usuario_id: int,
    ) -> SesionCajaDTO:
        repo = SesionCajaRepository(db, tenant_id)
        sesion = repo.get_by_id(sesion_id)
        if not sesion:
            raise HTTPException(status_code=404, detail="Sesión de caja no encontrada")
        if sesion.estado != "abierta":
            raise HTTPException(status_code=400, detail="La sesión ya está cerrada")

        venta_repo = PosVentaRepository(db, tenant_id)
        total_ventas = venta_repo.total_por_sesion(sesion_id, db)
        esperado = sesion.monto_apertura + total_ventas
        diferencia = data.monto_cierre_real - esperado

        sesion.monto_cierre_esperado = esperado
        sesion.monto_cierre_real     = data.monto_cierre_real
        sesion.diferencia            = diferencia
        sesion.requiere_supervision  = abs(diferencia) > _UMBRAL_SUPERVISION
        sesion.estado                = "cerrada"
        sesion.fecha_cierre          = _now()
        sesion.observacion_cierre    = data.observacion

        repo.save(sesion)
        _audit(db, tenant_id, usuario_id, "cerrar", "sesiones_caja", sesion_id,
               datos_nue={
                   "monto_cierre_real": str(data.monto_cierre_real),
                   "diferencia":        str(diferencia),
                   "requiere_supervision": sesion.requiere_supervision,
               })
        db.commit()
        db.refresh(sesion)
        return _sesion_to_dto(sesion)

    def get_sesion_activa(
        self, db: Session, tenant_id: str, usuario_id: int
    ) -> Optional[SesionCajaDTO]:
        repo = SesionCajaRepository(db, tenant_id)
        sesion = repo.get_activa_por_usuario(usuario_id)
        return _sesion_to_dto(sesion) if sesion else None

    def get_resumen(
        self, db: Session, tenant_id: str, sesion_id: int
    ) -> ResumenCajaDTO:
        repo    = SesionCajaRepository(db, tenant_id)
        sesion  = repo.get_by_id(sesion_id)
        if not sesion:
            raise HTTPException(status_code=404, detail="Sesión de caja no encontrada")

        venta_repo = PosVentaRepository(db, tenant_id)
        ventas     = venta_repo.list_by_sesion(sesion_id)

        total_ventas      = Decimal("0")
        totales_por_metodo: dict[str, Decimal] = {}
        for pos_venta in ventas:
            for mp in (pos_venta.metodos_pago or []):
                metodo = mp.get("metodo", "otro")
                monto  = Decimal(str(mp.get("monto", "0")))
                total_ventas += monto
                totales_por_metodo[metodo] = totales_por_metodo.get(metodo, Decimal("0")) + monto

        return ResumenCajaDTO(
            sesion_id=sesion_id,
            num_ventas=len(ventas),
            total_ventas=total_ventas,
            ventas_por_metodo=[
                ResumenCajaPagoDTO(metodo=m, total=t)
                for m, t in totales_por_metodo.items()
            ],
            monto_apertura=sesion.monto_apertura,
            monto_cierre_esperado=sesion.monto_cierre_esperado,
            diferencia=sesion.diferencia,
            requiere_supervision=sesion.requiere_supervision,
        )


class VentaPOSService:

    def procesar_venta(
        self,
        db: Session,
        tenant_id: str,
        data: VentaPOSDTO,
        usuario_id: int,
    ) -> POSVentaResultDTO:
        # 1. Verificar sesión activa
        sesion_repo = SesionCajaRepository(db, tenant_id)
        sesion      = sesion_repo.get_by_id(data.sesion_caja_id)
        if not sesion or sesion.tenant_id != tenant_id:
            raise HTTPException(status_code=404, detail="Sesión de caja no encontrada")
        if sesion.estado != "abierta":
            raise HTTPException(status_code=400, detail="La sesión de caja está cerrada")
        if sesion.usuario_id != usuario_id:
            raise HTTPException(status_code=403, detail="La sesión pertenece a otro usuario")

        # 2. Calcular total del pedido
        items_json: list[dict] = []
        total_items = Decimal("0")
        for item in data.items:
            subtotal    = item.cantidad * item.precio_unit
            total_items += subtotal
            items_json.append({
                "producto_id": item.producto_id,
                "nombre":      item.nombre,
                "cantidad":    item.cantidad,
                "precio_unit": str(item.precio_unit),
                "subtotal":    str(subtotal),
            })

        # 3. Validar que la suma de pagos cubre el total (se admite overpayment en efectivo)
        total_pagado = sum(Decimal(str(p.monto)) for p in data.pagos)
        if total_pagado < total_items - Decimal("0.01"):
            raise HTTPException(
                status_code=400,
                detail=(
                    f"La suma de pagos ({total_pagado}) no cubre el total ({total_items}). "
                    f"Falta: {total_items - total_pagado}"
                ),
            )

        # 4. Bloquear y validar stock con SELECT FOR UPDATE
        stock_repo = StockPOSRepository(db, tenant_id)
        locks: list = []
        for item in data.items:
            stock = stock_repo.get_for_update(item.producto_id, sesion.sede_id)
            if not stock or stock.cantidad < item.cantidad:
                disponible = stock.cantidad if stock else 0
                raise HTTPException(
                    status_code=409,
                    detail=(
                        f"Stock insuficiente para '{item.nombre}': "
                        f"disponible={disponible}, solicitado={item.cantidad}"
                    ),
                )
            locks.append((stock, item.cantidad))

        # 5. Decrementar stock
        for stock, cant in locks:
            stock.cantidad -= cant
            db.add(stock)

        # 6. Crear PedidoVenta
        pedido = PedidoVenta(
            tenant_id=tenant_id,
            cliente_id=data.cliente_id,
            items=items_json,
            total=total_items,
            estado="entregado",
            fecha=_now(),
            vendedor_id=usuario_id,
            sede_id=sesion.sede_id,
        )
        db.add(pedido)
        db.flush()

        # 7. Crear Factura si se solicita comprobante
        factura_id: Optional[int] = None
        if data.emitir_comprobante:
            numero_fac = _calcular_numero_factura(db, tenant_id)
            subtotal   = total_items / (1 + _IGV_RATE)
            igv        = total_items - subtotal
            factura    = Factura(
                tenant_id=tenant_id,
                cliente_id=data.cliente_id,
                numero=numero_fac,
                subtotal=subtotal.quantize(Decimal("0.01")),
                igv=igv.quantize(Decimal("0.01")),
                total=total_items,
                estado="pagada",
                fecha=_now(),
                es_credito=False,
            )
            db.add(factura)
            db.flush()
            factura_id = factura.id

            # Crear FacturaItems
            for item in data.items:
                db.add(FacturaItem(
                    tenant_id=tenant_id,
                    factura_id=factura_id,
                    producto_id=item.producto_id,
                    producto=item.nombre,
                    cantidad=Decimal(str(item.cantidad)),
                    precio_unit=item.precio_unit,
                    subtotal=item.cantidad * item.precio_unit,
                ))

            # Crear Pago records (uno por método)
            for mp in data.pagos:
                db.add(Pago(
                    tenant_id=tenant_id,
                    factura_id=factura_id,
                    monto=mp.monto,
                    metodo=mp.metodo,
                    fecha=_now(),
                ))

        # 8. Crear PosVenta
        pos_venta = PosVenta(
            tenant_id=tenant_id,
            sesion_caja_id=data.sesion_caja_id,
            pedido_venta_id=pedido.id,
            factura_id=factura_id,
            metodos_pago=[{"metodo": p.metodo, "monto": str(p.monto)} for p in data.pagos],
            numero_recibo="TEMP",
        )
        db.add(pos_venta)
        db.flush()

        # 9. Fijar numero_recibo con el ID real
        numero_recibo         = f"REC-{_now().strftime('%Y%m%d')}-{pos_venta.id:06d}"
        pos_venta.numero_recibo = numero_recibo
        db.add(pos_venta)

        _audit(db, tenant_id, usuario_id, "crear", "pos_ventas", pos_venta.id,
               datos_nue={
                   "sesion_caja_id": data.sesion_caja_id,
                   "total":          str(total_items),
                   "num_items":      len(data.items),
               })
        db.commit()

        # 10. Publicar evento (fire & forget — no bloquea el commit)
        try:
            bus.publish(BaseEvent(
                tenant_id=tenant_id,
                user_id=str(usuario_id),
                event_type="venta_pos_completada",
                payload={
                    "pos_venta_id":  pos_venta.id,
                    "numero_recibo": numero_recibo,
                    "total":         str(total_items),
                    "sesion_id":     data.sesion_caja_id,
                },
            ))
        except Exception:
            pass

        cambio = total_pagado - total_items
        return POSVentaResultDTO(
            pos_venta_id=pos_venta.id,
            numero_recibo=numero_recibo,
            factura_id=factura_id,
            total=total_items,
            cambio=max(Decimal("0"), cambio),
        )

    def get_recibo_html(
        self, db: Session, tenant_id: str, pos_venta_id: int
    ) -> str:
        from backend.database.models import PedidoVenta as PV

        venta = (
            db.query(PosVenta)
            .filter(PosVenta.tenant_id == tenant_id, PosVenta.id == pos_venta_id)
            .first()
        )
        if not venta:
            raise HTTPException(status_code=404, detail="Venta POS no encontrada")

        pedido: PV = db.query(PV).filter(PV.id == venta.pedido_venta_id).first()
        fecha_str  = venta.created_at.strftime("%d/%m/%Y %H:%M") if venta.created_at else "—"
        total      = Decimal(str(pedido.total)) if pedido else Decimal("0")
        metodos    = venta.metodos_pago or []
        items      = (pedido.items or []) if pedido else []

        filas_items = "".join(
            f"<tr><td>{i['nombre']}</td><td>{i['cantidad']}</td>"
            f"<td style='text-align:right'>S/ {Decimal(str(i['subtotal'])):.2f}</td></tr>"
            for i in items
        )
        filas_pagos = "".join(
            f"<tr><td><b>{p['metodo'].upper()}</b></td>"
            f"<td style='text-align:right'>S/ {Decimal(str(p['monto'])):.2f}</td></tr>"
            for p in metodos
        )

        return f"""<!DOCTYPE html>
<html><head><meta charset='utf-8'>
<title>Recibo {venta.numero_recibo}</title>
<style>
  body{{font-family:monospace;width:300px;margin:0 auto;font-size:12px}}
  h2{{text-align:center;margin:4px 0}}
  hr{{border:1px dashed #000}}
  table{{width:100%;border-collapse:collapse}}
  td{{padding:2px 4px}}
  .total{{font-size:16px;font-weight:bold}}
</style></head>
<body>
  <h2>DistriBot POS</h2>
  <p style='text-align:center'>Recibo: {venta.numero_recibo}<br>{fecha_str}</p>
  <hr>
  <table>{filas_items}</table>
  <hr>
  <p class='total' style='text-align:right'>TOTAL: S/ {total:.2f}</p>
  <hr>
  <table>{filas_pagos}</table>
  <hr>
  <p style='text-align:center'>¡Gracias por su compra!</p>
</body></html>"""

    def buscar_productos(
        self, db: Session, tenant_id: str, q: str, sede_id: int
    ) -> list[ProductoPOSDTO]:
        repo    = StockPOSRepository(db, tenant_id)
        results = repo.buscar_productos(q, sede_id)
        return [ProductoPOSDTO(**r) for r in results]
