import logging
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import Producto
from backend.features.analytics.dtos import (
    CacheInvalidarResultDTO,
    EstacionalidadDTO,
    ForecastDTO,
    PeriodoForecastDTO,
    TendenciaDTO,
    TopProductoDTO,
)
from backend.features.analytics.repositories import (
    AnalyticsCacheRepository,
    SalidasAnalyticsRepository,
)

logger = logging.getLogger(__name__)

_TTL_FORECAST      = timedelta(hours=6)
_TTL_ESTACIONALIDAD = timedelta(hours=24)
_TTL_TOP            = timedelta(hours=1)
_TTL_TENDENCIA      = timedelta(hours=1)


# ── Algoritmos ────────────────────────────────────────────────────────────────

def _wma(qtys: list[float]) -> float:
    """Weighted Moving Average: pesos proporcionales a recencia (más reciente = mayor peso)."""
    n = len(qtys)
    weights = list(range(1, n + 1))
    total_w = sum(weights)
    return sum(q * w for q, w in zip(qtys, weights)) / total_w


def _calcular_confianza(n_puntos: int) -> float:
    """
    Escala de confianza basada en cobertura de datos (días con ventas).
    <7 → 0.0 | 7-13 → escala hasta 0.65 | ≥14 → escala hasta 1.0
    """
    if n_puntos < 7:
        return 0.0
    if n_puntos < 14:
        return round(0.3 + 0.35 * (n_puntos - 7) / 7, 2)
    return round(min(1.0, 0.65 + 0.35 * min(n_puntos - 14, 76) / 76), 2)


def _dt_range(fecha_desde: Optional[date], fecha_hasta: Optional[date]) -> tuple[datetime, datetime]:
    """Convierte fechas (opcionalmente None) a datetimes de inicio/fin de día."""
    hoy = date.today()
    fd = fecha_desde or (hoy - timedelta(days=90))
    fh = fecha_hasta or hoy
    return (
        datetime(fd.year,  fd.month,  fd.day, 0, 0, 0),
        datetime(fh.year,  fh.month,  fh.day, 23, 59, 59),
    )


def _get_producto_or_404(db: Session, tenant_id: str, producto_id: int) -> Producto:
    p = (
        db.query(Producto)
        .filter(Producto.tenant_id == tenant_id, Producto.id == producto_id)
        .first()
    )
    if not p:
        raise HTTPException(status_code=404, detail="Producto no encontrado")
    return p


# ── Servicio principal ────────────────────────────────────────────────────────

class AnalyticsService:

    def get_forecast(
        self,
        db: Session,
        tenant_id: str,
        producto_id: int,
        periodos: int,
        sede_id: Optional[int],
    ) -> ForecastDTO:
        cache_key = f"forecast:pid{producto_id}:s{sede_id or ''}:n{periodos}"
        cache = AnalyticsCacheRepository(db, tenant_id)

        cached = cache.get_valid(cache_key)
        if cached:
            data = dict(cached.resultado)
            data["from_cache"] = True
            return ForecastDTO.model_validate(data)

        producto = _get_producto_or_404(db, tenant_id, producto_id)
        daily = SalidasAnalyticsRepository(db, tenant_id).get_daily_qty_90d(
            producto_id, sede_id
        )
        qtys = [float(r.total_qty) for r in daily]
        n_puntos = len(qtys)

        if n_puntos == 0:
            demanda_diaria = 0.0
            confianza = 0.0
        elif n_puntos < 7:
            demanda_diaria = sum(qtys) / n_puntos
            confianza = 0.0
        else:
            demanda_diaria = _wma(qtys)
            confianza = _calcular_confianza(n_puntos)

        periodos_list = [
            PeriodoForecastDTO(
                periodo=i + 1,
                proyeccion_qty=round(demanda_diaria * 30, 2),
                confianza=confianza,
            )
            for i in range(periodos)
        ]
        now = datetime.utcnow()
        result = ForecastDTO(
            producto_id=producto_id,
            producto_nombre=producto.nombre,
            sede_id=sede_id,
            periodos=periodos_list,
            from_cache=False,
            computed_at=now,
        )
        cache.upsert(cache_key, result.model_dump(mode="json"), now + _TTL_FORECAST)
        db.commit()
        return result

    def get_estacionalidad(
        self, db: Session, tenant_id: str, producto_id: int
    ) -> EstacionalidadDTO:
        cache_key = f"estacionalidad:pid{producto_id}:"
        cache = AnalyticsCacheRepository(db, tenant_id)

        cached = cache.get_valid(cache_key)
        if cached:
            data = dict(cached.resultado)
            data["from_cache"] = True
            return EstacionalidadDTO.model_validate(data)

        producto = _get_producto_or_404(db, tenant_id, producto_id)
        monthly = SalidasAnalyticsRepository(db, tenant_id).get_monthly_qty_12m(producto_id)

        now = datetime.utcnow()

        if len(monthly) < 12:
            result = EstacionalidadDTO(
                producto_id=producto_id,
                producto_nombre=producto.nombre,
                tiene_estacionalidad=None,
                pico_mes=None,
                valle_mes=None,
                indices_estacionalidad={},
                from_cache=False,
                computed_at=now,
            )
        else:
            total = sum(float(r.total_qty) for r in monthly)
            promedio_mensual = total / len(monthly)

            indices: dict[str, float] = {}
            for r in monthly:
                idx = round(float(r.total_qty) / promedio_mensual, 4) if promedio_mensual else 0.0
                indices[str(int(r.mes))] = idx

            pico  = max(indices, key=lambda k: indices[k])
            valle = min(indices, key=lambda k: indices[k])
            max_idx = indices[pico]
            min_idx = indices[valle]
            tiene = (max_idx / min_idx) > 1.2 if min_idx > 0 else False

            result = EstacionalidadDTO(
                producto_id=producto_id,
                producto_nombre=producto.nombre,
                tiene_estacionalidad=tiene,
                pico_mes=int(pico),
                valle_mes=int(valle),
                indices_estacionalidad=indices,
                from_cache=False,
                computed_at=now,
            )

        cache.upsert(cache_key, result.model_dump(mode="json"), now + _TTL_ESTACIONALIDAD)
        db.commit()
        return result

    def get_top_productos(
        self,
        db: Session,
        tenant_id: str,
        criterio: str,
        n: int,
        fecha_desde: Optional[date],
        fecha_hasta: Optional[date],
    ) -> list[TopProductoDTO]:
        if criterio not in ("volumen", "margen", "rotacion"):
            raise HTTPException(status_code=400, detail="criterio debe ser volumen, margen o rotacion")

        fd_dt, fh_dt = _dt_range(fecha_desde, fecha_hasta)
        cache_key = f"top:{criterio}:n{n}:p{fecha_desde}:{fecha_hasta}:"
        cache = AnalyticsCacheRepository(db, tenant_id)

        cached = cache.get_valid(cache_key)
        if cached:
            return [TopProductoDTO.model_validate(item) for item in cached.resultado]

        repo = SalidasAnalyticsRepository(db, tenant_id)

        if criterio == "volumen":
            rows = repo.get_top_volumen(fd_dt, fh_dt, n)
            unidad = "unidades"
        elif criterio == "margen":
            rows = repo.get_top_margen(fd_dt, fh_dt, n)
            unidad = "S/"
        else:
            rows = repo.get_top_rotacion(fd_dt, fh_dt, n)
            unidad = "veces/año"

        producto_ids = [r.producto_id for r in rows]
        productos_map: dict[int, str] = {}
        if producto_ids:
            prods = (
                db.query(Producto.id, Producto.nombre)
                .filter(
                    Producto.tenant_id == tenant_id,
                    Producto.id.in_(producto_ids),
                )
                .all()
            )
            productos_map = {p.id: p.nombre for p in prods}

        result = [
            TopProductoDTO(
                producto_id=r.producto_id,
                producto_nombre=productos_map.get(r.producto_id, f"Producto {r.producto_id}"),
                criterio=criterio,
                valor=round(float(r.valor), 2),
                unidad=unidad,
            )
            for r in rows
        ]

        now = datetime.utcnow()
        cache.upsert(cache_key, [item.model_dump(mode="json") for item in result], now + _TTL_TOP)
        db.commit()
        return result

    def get_tendencia_ventas(
        self,
        db: Session,
        tenant_id: str,
        granularidad: str,
        fecha_desde: Optional[date],
        fecha_hasta: Optional[date],
    ) -> list[TendenciaDTO]:
        if granularidad not in ("dia", "semana", "mes"):
            raise HTTPException(status_code=400, detail="granularidad debe ser dia, semana o mes")

        fd_dt, fh_dt = _dt_range(fecha_desde, fecha_hasta)
        cache_key = f"tendencia:{granularidad}:{fecha_desde}:{fecha_hasta}:"
        cache = AnalyticsCacheRepository(db, tenant_id)

        cached = cache.get_valid(cache_key)
        if cached:
            return [TendenciaDTO.model_validate(item) for item in cached.resultado]

        repo = SalidasAnalyticsRepository(db, tenant_id)

        if granularidad == "dia":
            rows = repo.get_tendencia_dia(fd_dt, fh_dt)
            result = [
                TendenciaDTO(
                    periodo=str(r.periodo),
                    fecha_inicio=r.periodo,
                    total_qty=float(r.total_qty),
                    total_monto=round(float(r.total_monto or 0), 2),
                )
                for r in rows
            ]
        elif granularidad == "semana":
            rows = repo.get_tendencia_semana(fd_dt, fh_dt)
            result = [
                TendenciaDTO(
                    periodo=f"{int(r.anio)}-W{int(r.semana):02d}",
                    fecha_inicio=r.fecha_inicio,
                    total_qty=float(r.total_qty),
                    total_monto=round(float(r.total_monto or 0), 2),
                )
                for r in rows
            ]
        else:  # mes
            rows = repo.get_tendencia_mes(fd_dt, fh_dt)
            result = [
                TendenciaDTO(
                    periodo=f"{int(r.anio)}-{int(r.mes):02d}",
                    fecha_inicio=r.fecha_inicio,
                    total_qty=float(r.total_qty),
                    total_monto=round(float(r.total_monto or 0), 2),
                )
                for r in rows
            ]

        now = datetime.utcnow()
        cache.upsert(cache_key, [item.model_dump(mode="json") for item in result], now + _TTL_TENDENCIA)
        db.commit()
        return result

    def invalidar_cache(
        self, db: Session, tenant_id: str, producto_id: Optional[int]
    ) -> CacheInvalidarResultDTO:
        count = AnalyticsCacheRepository(db, tenant_id).invalidar(producto_id)
        db.commit()
        return CacheInvalidarResultDTO(invalidated=count)
