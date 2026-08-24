import logging
from datetime import datetime
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import OrdenCompra, OrdenCompraItem
from backend.features.compras.dtos import (
    AlertaPrecioDTO,
    AprobacionItemDTO,
    AprobarResultDTO,
    EjecutarReordenResultDTO,
    PrecioHistorialDTO,
    ReordenConfigDTO,
    ReordenConfigUpdateDTO,
    SugerenciaReordenDTO,
)
from backend.features.compras.models import ReordenConfig
from backend.features.compras.repositories import (
    ComprasQueryRepository,
    HistorialPreciosRepository,
    ReordenConfigRepository,
)

logger = logging.getLogger(__name__)


# ── Algoritmos ────────────────────────────────────────────────────────────────

def _wma(qtys: list[float]) -> float:
    """Weighted Moving Average con pesos proporcionales a recencia."""
    n = len(qtys)
    if n == 0:
        return 0.0
    weights = list(range(1, n + 1))
    total_w = sum(weights)
    return sum(q * w for q, w in zip(qtys, weights)) / total_w


def _apply_descuento(cantidad: int, descuento_volumen: list | None) -> float:
    """Retorna % de descuento aplicable según cantidad. 0.0 = sin descuento."""
    if not descuento_volumen:
        return 0.0
    for tramo in sorted(descuento_volumen, key=lambda x: x["cantidad_min"], reverse=True):
        if cantidad >= tramo["cantidad_min"]:
            return float(tramo.get("descuento_pct", 0))
    return 0.0


# ── Service ───────────────────────────────────────────────────────────────────

class AutoReorderService:

    def get_sugerencias(self, db: Session, tenant_id: str) -> list[SugerenciaReordenDTO]:
        qr       = ComprasQueryRepository(db, tenant_id)
        hist_repo = HistorialPreciosRepository(db, tenant_id)
        cfg_repo  = ReordenConfigRepository(db, tenant_id)

        candidatos       = qr.get_productos_bajo_stock_min()
        con_orden_activa = qr.get_productos_con_orden_activa_7d()

        result = []
        for producto, stock_actual in candidatos:
            stock_actual_int = int(stock_actual)
            deficit = producto.stock_min - stock_actual_int
            config: ReordenConfig | None = cfg_repo.get_by_producto(producto.id)

            cantidad_sugerida = deficit
            if config and config.cantidad_reorden and config.cantidad_reorden > deficit:
                cantidad_sugerida = config.cantidad_reorden

            # Proveedor
            proveedor_id: int | None = None
            if config and config.proveedor_preferido_id:
                proveedor_id = config.proveedor_preferido_id
            else:
                proveedor_id = qr.get_best_proveedor_for_producto(producto.id)

            proveedor = qr.get_proveedor(proveedor_id) if proveedor_id else None

            # Precio estimado del historial
            precio_unit_estimado: float | None = None
            if proveedor_id:
                ultimo = hist_repo.get_ultimo_precio(proveedor_id, producto.id)
                if ultimo:
                    precio_unit_estimado = float(ultimo.precio_unit)

            # Descuento por volumen
            descuento_pct = 0.0
            if config:
                descuento_pct = _apply_descuento(cantidad_sugerida, config.descuento_volumen)

            total_estimado: float | None = None
            if precio_unit_estimado is not None:
                precio_neto = precio_unit_estimado * (1 - descuento_pct / 100)
                total_estimado = round(precio_neto * cantidad_sugerida, 2)

            # Demanda WMA 30 días
            daily_qtys = qr.get_daily_qty_30d(producto.id)
            demand_forecast = round(_wma(daily_qtys), 2) if daily_qtys else None

            result.append(
                SugerenciaReordenDTO(
                    producto_id=producto.id,
                    producto_nombre=producto.nombre,
                    stock_actual=stock_actual_int,
                    stock_min=producto.stock_min,
                    deficit=deficit,
                    cantidad_sugerida=cantidad_sugerida,
                    proveedor_id=proveedor_id,
                    proveedor_nombre=proveedor.nombre if proveedor else None,
                    precio_unit_estimado=precio_unit_estimado,
                    total_estimado=total_estimado,
                    descuento_pct=descuento_pct,
                    demand_forecast_30d=demand_forecast,
                    tiene_orden_activa=producto.id in con_orden_activa,
                )
            )
        return result

    def aprobar_sugerencias(
        self,
        db: Session,
        tenant_id: str,
        usuario_id: int,
        items: list[AprobacionItemDTO],
    ) -> AprobarResultDTO:
        qr        = ComprasQueryRepository(db, tenant_id)
        hist_repo = HistorialPreciosRepository(db, tenant_id)
        ordenes_creadas: list[int] = []

        for item in items:
            producto  = qr.get_producto(item.producto_id)
            proveedor = qr.get_proveedor(item.proveedor_id)
            if not producto:
                raise HTTPException(404, f"Producto {item.producto_id} no encontrado")
            if not proveedor:
                raise HTTPException(404, f"Proveedor {item.proveedor_id} no encontrado")
            if item.cantidad <= 0:
                raise HTTPException(400, f"Cantidad inválida para producto {item.producto_id}")
            if item.precio_unit <= 0:
                raise HTTPException(400, f"Precio inválido para producto {item.producto_id}")

            subtotal = round(item.cantidad * item.precio_unit, 2)
            orden = OrdenCompra(
                tenant_id=tenant_id,
                proveedor_id=item.proveedor_id,
                total=subtotal,
                estado="pendiente",
                es_automatica=False,
                fecha_creacion=datetime.utcnow(),
            )
            db.add(orden)
            db.flush()

            db.add(OrdenCompraItem(
                tenant_id=tenant_id,
                orden_compra_id=orden.id,
                producto_id=item.producto_id,
                nombre=producto.nombre,
                cantidad=item.cantidad,
                precio_unit=item.precio_unit,
                subtotal=subtotal,
            ))
            db.flush()

            hist_repo.registrar(
                proveedor_id=item.proveedor_id,
                producto_id=item.producto_id,
                precio_unit=item.precio_unit,
                orden_compra_id=orden.id,
            )
            ordenes_creadas.append(orden.id)

        db.commit()
        return AprobarResultDTO(ordenes_creadas=ordenes_creadas)

    def get_historial_precios(
        self,
        db: Session,
        tenant_id: str,
        producto_id: Optional[int],
        proveedor_id: Optional[int],
        page: int,
    ) -> tuple[list[PrecioHistorialDTO], int]:
        repo = HistorialPreciosRepository(db, tenant_id)
        items, total = repo.listar(producto_id, proveedor_id, page)
        dtos = [
            PrecioHistorialDTO(
                id=h.id,
                producto_id=h.producto_id,
                producto_nombre=h.producto.nombre if h.producto else "",
                proveedor_id=h.proveedor_id,
                proveedor_nombre=h.proveedor.nombre if h.proveedor else "",
                precio_unit=float(h.precio_unit),
                variacion_pct=float(h.variacion_pct) if h.variacion_pct is not None else None,
                orden_compra_id=h.orden_compra_id,
                fecha=h.fecha,
            )
            for h in items
        ]
        return dtos, total

    def get_alertas_precio(self, db: Session, tenant_id: str) -> list[AlertaPrecioDTO]:
        repo     = HistorialPreciosRepository(db, tenant_id)
        cfg_repo = ReordenConfigRepository(db, tenant_id)

        alertas_raw = repo.get_alertas(alerta_pct=10.0)
        seen: set[tuple] = set()
        result: list[AlertaPrecioDTO] = []

        for h in alertas_raw:
            key = (h.proveedor_id, h.producto_id)
            if key in seen:
                continue
            seen.add(key)

            variacion = float(h.variacion_pct)
            config = cfg_repo.get_by_producto(h.producto_id)
            threshold = float(config.alerta_aumento_pct) if config else 10.0
            if variacion < threshold:
                continue

            precio_actual = float(h.precio_unit)
            # precio_anterior = precio_actual / (1 + variacion/100)
            precio_anterior = round(precio_actual / (1 + variacion / 100), 2)

            result.append(
                AlertaPrecioDTO(
                    producto_id=h.producto_id,
                    producto_nombre=h.producto.nombre if h.producto else "",
                    proveedor_id=h.proveedor_id,
                    proveedor_nombre=h.proveedor.nombre if h.proveedor else "",
                    precio_anterior=precio_anterior,
                    precio_actual=precio_actual,
                    variacion_pct=variacion,
                    fecha=h.fecha,
                )
            )
        return result

    def get_config(self, db: Session, tenant_id: str, producto_id: int) -> ReordenConfigDTO:
        qr = ComprasQueryRepository(db, tenant_id)
        if not qr.get_producto(producto_id):
            raise HTTPException(404, f"Producto {producto_id} no encontrado")
        cfg_repo = ReordenConfigRepository(db, tenant_id)
        config = cfg_repo.get_by_producto(producto_id)
        if not config:
            return ReordenConfigDTO(producto_id=producto_id, auto_reorden=False)
        return ReordenConfigDTO(
            producto_id=config.producto_id,
            auto_reorden=config.auto_reorden,
            cantidad_reorden=config.cantidad_reorden,
            proveedor_preferido_id=config.proveedor_preferido_id,
            descuento_volumen=config.descuento_volumen,
            alerta_aumento_pct=float(config.alerta_aumento_pct),
        )

    def update_config(
        self,
        db: Session,
        tenant_id: str,
        producto_id: int,
        data: ReordenConfigUpdateDTO,
    ) -> ReordenConfigDTO:
        qr = ComprasQueryRepository(db, tenant_id)
        if not qr.get_producto(producto_id):
            raise HTTPException(404, f"Producto {producto_id} no encontrado")
        if data.proveedor_preferido_id and not qr.get_proveedor(data.proveedor_preferido_id):
            raise HTTPException(404, "Proveedor preferido no encontrado")

        cfg_repo = ReordenConfigRepository(db, tenant_id)
        config = cfg_repo.upsert(
            producto_id,
            {
                "auto_reorden":           data.auto_reorden,
                "cantidad_reorden":       data.cantidad_reorden,
                "proveedor_preferido_id": data.proveedor_preferido_id,
                "descuento_volumen":      data.descuento_volumen,
                "alerta_aumento_pct":     data.alerta_aumento_pct,
            },
        )
        db.commit()
        return ReordenConfigDTO(
            producto_id=config.producto_id,
            auto_reorden=config.auto_reorden,
            cantidad_reorden=config.cantidad_reorden,
            proveedor_preferido_id=config.proveedor_preferido_id,
            descuento_volumen=config.descuento_volumen,
            alerta_aumento_pct=float(config.alerta_aumento_pct),
        )

    def ejecutar_reorden(
        self, db: Session, tenant_id: str, usuario_id: int
    ) -> EjecutarReordenResultDTO:
        qr = ComprasQueryRepository(db, tenant_id)

        # Cooldown: máx 1 ejecución automática por 24h
        if qr.get_ultimo_auto_reorden():
            raise HTTPException(
                400,
                "Ya se ejecutó un reorden automático en las últimas 24 horas. "
                "Espera antes de volver a ejecutar.",
            )

        sugerencias = self.get_sugerencias(db, tenant_id)
        cfg_repo    = ReordenConfigRepository(db, tenant_id)
        hist_repo   = HistorialPreciosRepository(db, tenant_id)

        ordenes_creadas:          list[int] = []
        sugerencias_pendientes:   int       = 0
        omitidos_por_orden_activa: int      = 0

        for sug in sugerencias:
            if sug.tiene_orden_activa:
                omitidos_por_orden_activa += 1
                continue

            config = cfg_repo.get_by_producto(sug.producto_id)
            if not (config and config.auto_reorden):
                sugerencias_pendientes += 1
                continue

            if not sug.proveedor_id or not sug.precio_unit_estimado:
                logger.warning(
                    "Reorden automático: producto %s sin proveedor/precio — omitido",
                    sug.producto_id,
                )
                sugerencias_pendientes += 1
                continue

            subtotal = round(sug.cantidad_sugerida * sug.precio_unit_estimado, 2)
            orden = OrdenCompra(
                tenant_id=tenant_id,
                proveedor_id=sug.proveedor_id,
                total=subtotal,
                estado="pendiente",
                es_automatica=True,
                fecha_creacion=datetime.utcnow(),
            )
            db.add(orden)
            db.flush()

            db.add(OrdenCompraItem(
                tenant_id=tenant_id,
                orden_compra_id=orden.id,
                producto_id=sug.producto_id,
                nombre=sug.producto_nombre,
                cantidad=sug.cantidad_sugerida,
                precio_unit=sug.precio_unit_estimado,
                subtotal=subtotal,
            ))
            db.flush()

            hist_repo.registrar(
                proveedor_id=sug.proveedor_id,
                producto_id=sug.producto_id,
                precio_unit=sug.precio_unit_estimado,
                orden_compra_id=orden.id,
            )
            ordenes_creadas.append(orden.id)
            logger.info(
                "Reorden automático: tenant=%s producto=%s orden=%s",
                tenant_id, sug.producto_id, orden.id,
            )

        db.commit()
        return EjecutarReordenResultDTO(
            ordenes_creadas=ordenes_creadas,
            sugerencias_pendientes=sugerencias_pendientes,
            omitidos_por_orden_activa=omitidos_por_orden_activa,
        )
