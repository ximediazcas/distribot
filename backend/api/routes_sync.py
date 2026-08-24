"""
backend/api/routes_sync.py
Endpoints que reciben datos del agente instalado en la PC del cliente.

Flujo correcto de upsert:
  Stock:
    1. Upsert en productos (tenant_id, codigo → nombre, categoria)
    2. Upsert en stock (tenant_id, producto_id → cantidad, synced_at)

  Entradas / Salidas:
    1. Upsert en productos
    2. Insert en entradas/salidas solo si no existe (tenant_id, fecha, producto_id, referencia)
"""

import logging
import threading
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Depends
from backend.services import alert_service
from pydantic import BaseModel
from sqlalchemy.dialects.postgresql import insert as pg_insert

from backend.database.connection import get_db_dep
from sqlalchemy.orm import Session
from backend.database.models import Producto, Stock, Entrada, Salida, Lote, Categoria, Proveedor, Cliente
from backend.api.routes_auth import require_api_key, get_tenant_flexible
from backend.shared import heartbeat_cache

log = logging.getLogger("DistriBotSync")
router = APIRouter(prefix="/api/sync", tags=["sync"])

# ─── Rate limiting sync: 200 syncs/hora por tenant ────────────────────────────
_sync_attempts: dict[str, deque] = defaultdict(deque)
_sync_rl_lock = threading.Lock()
_SYNC_HOURLY_LIMIT = int(__import__("os").getenv("SYNC_HOURLY_LIMIT", "200"))

def _check_sync_rate(tenant_id: str) -> bool:
    now    = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=1)
    with _sync_rl_lock:
        dq = _sync_attempts[tenant_id]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= _SYNC_HOURLY_LIMIT:
            return False
        dq.append(now)
        return True


# ─── Modelos ──────────────────────────────────────────────────────────────────

class SyncPayload(BaseModel):
    records: list[dict]
    timestamp: str


# ─── Helpers internos ─────────────────────────────────────────────────────────

def _to_float(val) -> float:
    try:
        return float(str(val).replace(",", ".").replace("S/", "").strip())
    except (ValueError, TypeError):
        return 0.0

def _to_int(val) -> int:
    try:
        return int(float(str(val).replace(",", "").strip()))
    except (ValueError, TypeError):
        return 0

# Formatos de fecha/hora que puede enviar el agente desde Excel/CSV
_FECHA_FMTS = [
    "%Y-%m-%dT%H:%M:%S",   # ISO con T
    "%Y-%m-%d %H:%M:%S",   # ISO con espacio
    "%Y-%m-%dT%H:%M",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",             # solo fecha → hora 00:00:00
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%d-%m-%Y %H:%M:%S",
    "%d-%m-%Y",
]

def _parse_fecha(val) -> datetime:
    """Convierte cualquier string/date/datetime del agente a datetime.
    Fallback: medianoche del día actual con warning."""
    if isinstance(val, datetime):
        return val
    s = str(val).strip().split(".")[0]  # elimina microsegundos si los hay
    for fmt in _FECHA_FMTS:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    log.warning(f"[Sync] No se pudo parsear fecha '{val}', usando ahora()")
    return datetime.now(timezone.utc)

def _resolve_categoria_id(db, tenant_id: str, cat_name: str) -> int | None:
    """Busca o crea una categoría por nombre y retorna su ID."""
    cat_name = (cat_name or "").strip()
    if not cat_name:
        return None
    cat = db.query(Categoria).filter(
        Categoria.tenant_id == tenant_id,
        Categoria.nombre == cat_name,
    ).first()
    if cat:
        return cat.id
    cat = Categoria(tenant_id=tenant_id, nombre=cat_name)
    db.add(cat)
    db.flush()
    return cat.id


def _upsert_producto(db, tenant_id: str, codigo: str, nombre: str,
                     categoria: str, unidad: str = "UND") -> int:
    cat_id = _resolve_categoria_id(db, tenant_id, categoria or "General")
    stmt = (
        pg_insert(Producto)
        .values(
            tenant_id    = tenant_id,
            codigo       = codigo,
            nombre       = nombre or codigo,
            categoria_id = cat_id,
            unidad       = unidad or "UND",
        )
        .on_conflict_do_update(
            constraint = "uq_productos_tenant_codigo",
            set_       = {"nombre": nombre or codigo, "categoria_id": cat_id},
        )
        .returning(Producto.id)
    )
    return db.execute(stmt).scalar()


def _resolve_proveedor_id(db, tenant_id: str, nombre: str) -> int | None:
    """Busca un proveedor activo por nombre (case-insensitive). Retorna su ID o None."""
    nombre = (nombre or "").strip()
    if not nombre:
        return None
    prov = db.query(Proveedor).filter(
        Proveedor.tenant_id == tenant_id,
        Proveedor.activo,
        Proveedor.nombre.ilike(nombre),
    ).first()
    return prov.id if prov else None


def _resolve_cliente_id(db, tenant_id: str, nombre: str) -> int | None:
    """Busca un cliente activo por nombre (case-insensitive). Retorna su ID o None."""
    nombre = (nombre or "").strip()
    if not nombre:
        return None
    cli = db.query(Cliente).filter(
        Cliente.tenant_id == tenant_id,
        Cliente.activo,
        Cliente.nombre.ilike(nombre),
    ).first()
    return cli.id if cli else None


def _bulk_upsert_productos(db, tenant_id: str, records: list[dict],
                           codigo_key: str = "producto_id") -> dict[str, int]:
    """Upserta todos los productos únicos del batch en una sola query.
    Retorna {codigo: producto_id}."""
    unique: dict[str, dict] = {}
    for r in records:
        c = str(r.get(codigo_key, "")).strip()
        if c and c not in unique:
            unique[c] = {
                "nombre":    str(r.get("nombre", "")).strip() or c,
                "categoria": str(r.get("categoria", "")).strip() or "General",
            }
    if not unique:
        return {}

    # Resolve all category names to IDs
    cat_cache: dict[str, int | None] = {}
    for v in unique.values():
        cn = v["categoria"]
        if cn not in cat_cache:
            cat_cache[cn] = _resolve_categoria_id(db, tenant_id, cn)

    values = [
        {"tenant_id": tenant_id, "codigo": c, "nombre": v["nombre"],
         "categoria_id": cat_cache.get(v["categoria"]), "unidad": "UND"}
        for c, v in unique.items()
    ]
    stmt = (
        pg_insert(Producto)
        .values(values)
        .on_conflict_do_update(
            constraint = "uq_productos_tenant_codigo",
            set_       = {"nombre": pg_insert(Producto).excluded.nombre,
                          "categoria_id": pg_insert(Producto).excluded.categoria_id},
        )
        .returning(Producto.id, Producto.codigo)
    )
    rows = db.execute(stmt).all()
    return {row.codigo: row.id for row in rows}


# ─── Health ───────────────────────────────────────────────────────────────────

@router.get("/health")
async def health():
    return {"status": "ok", "timestamp": datetime.now(timezone.utc).isoformat()}


# ─── Heartbeat (agente → servidor) ────────────────────────────────────────────

class HeartbeatPayload(BaseModel):
    version:    Optional[str] = None
    hostname:   Optional[str] = None
    last_error: Optional[str] = None

@router.post("/heartbeat")
async def heartbeat(
    payload: HeartbeatPayload = HeartbeatPayload(),
    creds: dict = Depends(require_api_key),
):
    """El agente llama este endpoint al inicio de cada ciclo.
    La validación de API key actualiza api_keys.last_used automáticamente."""
    tenant_id = creds["tenant_id"]
    heartbeat_cache[tenant_id] = {
        "ts":         datetime.now(timezone.utc),
        "version":    payload.version,
        "hostname":   payload.hostname,
        "last_error": payload.last_error,
    }
    log.info(f"[Heartbeat] {tenant_id} | v={payload.version} host={payload.hostname}")
    return {
        "status":    "ok",
        "tenant_id": tenant_id,
        "server_ts": datetime.now(timezone.utc).isoformat(),
    }


# ─── Stock (replace) ──────────────────────────────────────────────────────────

@router.post("/stock")
async def sync_stock(
    payload: SyncPayload,
    background_tasks: BackgroundTasks,
    creds: dict = Depends(require_api_key),
    db: Session = Depends(get_db_dep),
):
    tenant_id = creds["tenant_id"]
    sede_id   = creds["sede_id"]
    if not _check_sync_rate(tenant_id):
        raise HTTPException(status_code=429, detail=f"Límite de {_SYNC_HOURLY_LIMIT} syncs/hora alcanzado.")
    try:
        inserted = skipped = 0
        synced_at = datetime.now(timezone.utc)

        # Bulk fetch existing prices before the loop (1 SELECT total)
        incoming_codigos = [
            str(r.get("producto_id", "")).strip()
            for r in payload.records
            if str(r.get("producto_id", "")).strip()
        ]
        if incoming_codigos:
            {
                row.codigo: {"compra": row.precio_compra, "venta": row.precio_venta}
                for row in db.query(
                    Producto.codigo, Producto.precio_compra, Producto.precio_venta
                ).filter(
                    Producto.tenant_id == tenant_id,
                    Producto.codigo.in_(incoming_codigos),
                ).all()
            }

        # Track producto_id per codigo for historial insert
        codigo_to_product_id: dict[str, int] = {}

        for r in payload.records:
            codigo = str(r.get("producto_id", "")).strip()
            if not codigo:
                skipped += 1
                continue

            nombre    = str(r.get("nombre", "")).strip()
            categoria = str(r.get("categoria", "")).strip()
            unidad    = str(r.get("unidad", "UND")).strip()

            # 1. Upsert producto
            producto_id = _upsert_producto(db, tenant_id, codigo, nombre, categoria, unidad)
            codigo_to_product_id[codigo] = producto_id

            # 2. Upsert stock por sede
            stmt = (
                pg_insert(Stock)
                .values(
                    tenant_id           = tenant_id,
                    sede_id             = sede_id,
                    producto_id         = producto_id,
                    cantidad            = _to_int(r.get("cantidad")),
                    fecha_actualizacion = synced_at,
                    synced_at           = synced_at,
                )
                .on_conflict_do_update(
                    constraint = "uq_stock_tenant_sede_producto",
                    set_       = {
                        "cantidad":            _to_int(r.get("cantidad")),
                        "fecha_actualizacion": synced_at,
                        "synced_at":           synced_at,
                    },
                )
            )
            db.execute(stmt)
            inserted += 1

        db.commit()
        log.info(f"[Sync] Stock {tenant_id}/sede={sede_id}: +{inserted} upserted, {skipped} skipped")
        background_tasks.add_task(alert_service.check_and_fire, tenant_id, sede_id)
        return {"status": "ok", "inserted": inserted, "skipped": skipped}

    except Exception as e:
        db.rollback()
        log.error(f"[Sync] Error stock {tenant_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── Entradas (append-only) ───────────────────────────────────────────────────

@router.post("/entradas")
async def sync_entradas(
    payload: SyncPayload,
    creds: dict = Depends(require_api_key),
    db: Session = Depends(get_db_dep),
):
    tenant_id = creds["tenant_id"]
    sede_id   = creds["sede_id"]
    if not _check_sync_rate(tenant_id):
        raise HTTPException(status_code=429, detail=f"Límite de {_SYNC_HOURLY_LIMIT} syncs/hora alcanzado.")
    try:
        synced_at = datetime.now(timezone.utc)

        # 1. Bulk upsert productos (1 query)
        codigo_map = _bulk_upsert_productos(db, tenant_id, payload.records)

        # 2. Obtener referencias ya existentes (1 query)
        referencias_existentes = set(
            db.query(Entrada.referencia)
            .filter(Entrada.tenant_id == tenant_id)
            .all()
        )
        refs_set = {r[0] for r in referencias_existentes}

        # 3. Filtrar e insertar solo nuevas
        nuevas = []
        skipped = 0
        for r in payload.records:
            fecha_raw  = r.get("fecha", "")
            codigo     = str(r.get("producto_id", "")).strip()
            referencia = str(r.get("referencia", "")).strip()

            if not codigo or referencia in refs_set:
                skipped += 1
                continue

            producto_id = codigo_map.get(codigo)
            if not producto_id:
                skipped += 1
                continue

            if not fecha_raw:
                log.warning(f"[Sync] Entrada sin fecha para '{codigo}', usando synced_at")

            prov_id = _resolve_proveedor_id(db, tenant_id, str(r.get("proveedor", "")).strip())
            if not prov_id:
                skipped += 1
                continue

            nuevas.append(Entrada(
                tenant_id   = tenant_id,
                sede_id     = sede_id,
                producto_id = producto_id,
                fecha       = _parse_fecha(fecha_raw) if fecha_raw else synced_at,
                cantidad    = _to_int(r.get("cantidad")),
                proveedor_id = prov_id,
                precio_unit = _to_float(r.get("precio_unit")),
                referencia  = referencia,
                synced_at   = synced_at,
            ))
            refs_set.add(referencia)

        if nuevas:
            db.add_all(nuevas)
        db.commit()
        log.info(f"[Sync] Entradas {tenant_id}/sede={sede_id}: +{len(nuevas)} inserted, {skipped} skipped")
        return {"status": "ok", "inserted": len(nuevas), "skipped": skipped}

    except Exception as e:
        db.rollback()
        log.error(f"[Sync] Error entradas {tenant_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── Salidas (append-only) ────────────────────────────────────────────────────

@router.post("/salidas")
async def sync_salidas(
    payload: SyncPayload,
    creds: dict = Depends(require_api_key),
    db: Session = Depends(get_db_dep),
):
    tenant_id = creds["tenant_id"]
    sede_id   = creds["sede_id"]
    if not _check_sync_rate(tenant_id):
        raise HTTPException(status_code=429, detail=f"Límite de {_SYNC_HOURLY_LIMIT} syncs/hora alcanzado.")
    try:
        synced_at = datetime.now(timezone.utc)

        # 1. Bulk upsert productos (1 query)
        codigo_map = _bulk_upsert_productos(db, tenant_id, payload.records)

        # 2. Obtener referencias ya existentes (1 query)
        referencias_existentes = set(
            db.query(Salida.referencia)
            .filter(Salida.tenant_id == tenant_id)
            .all()
        )
        refs_set = {r[0] for r in referencias_existentes}

        # 3. Filtrar e insertar solo nuevas
        nuevas = []
        skipped = 0
        for r in payload.records:
            fecha_raw  = r.get("fecha", "")
            codigo     = str(r.get("producto_id", "")).strip()
            referencia = str(r.get("referencia", "")).strip()

            if not codigo or referencia in refs_set:
                skipped += 1
                continue

            producto_id = codigo_map.get(codigo)
            if not producto_id:
                skipped += 1
                continue

            if not fecha_raw:
                log.warning(f"[Sync] Salida sin fecha para '{codigo}', usando synced_at")

            cli_id = _resolve_cliente_id(db, tenant_id, str(r.get("cliente", "")).strip())

            nuevas.append(Salida(
                tenant_id   = tenant_id,
                sede_id     = sede_id,
                producto_id = producto_id,
                fecha       = _parse_fecha(fecha_raw) if fecha_raw else synced_at,
                cantidad    = _to_int(r.get("cantidad")),
                cliente_id  = cli_id,
                precio_unit = _to_float(r.get("precio_unit")),
                referencia  = referencia,
                synced_at   = synced_at,
            ))
            refs_set.add(referencia)

        if nuevas:
            db.add_all(nuevas)
        db.commit()
        log.info(f"[Sync] Salidas {tenant_id}/sede={sede_id}: +{len(nuevas)} inserted, {skipped} skipped")
        return {"status": "ok", "inserted": len(nuevas), "skipped": skipped}

    except Exception as e:
        db.rollback()
        log.error(f"[Sync] Error salidas {tenant_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── Lotes (append-only, dedup por lote_codigo+producto) ─────────────────────

@router.post("/lotes")
async def sync_lotes(
    payload: SyncPayload,
    creds: dict = Depends(require_api_key),
    db: Session = Depends(get_db_dep),
):
    """Recibe lotes con fecha de vencimiento desde el agente.
    Dedup: si lote_codigo+producto_id+sede_id ya existe, se omite.
    Si lote_codigo está vacío, siempre se inserta."""
    tenant_id = creds["tenant_id"]
    sede_id   = creds["sede_id"]
    if not _check_sync_rate(tenant_id):
        raise HTTPException(status_code=429, detail=f"Límite de {_SYNC_HOURLY_LIMIT} syncs/hora alcanzado.")
    try:
        synced_at = datetime.now(timezone.utc)

        # 1. Bulk upsert productos
        codigo_map = _bulk_upsert_productos(db, tenant_id, payload.records)

        # 2. Recopilar (lote_codigo, producto_id) existentes para dedup
        existentes = set(
            db.query(Lote.lote_codigo, Lote.producto_id)
            .filter(Lote.tenant_id == tenant_id, Lote.sede_id == sede_id)
            .all()
        )

        nuevos = []
        skipped = 0
        for r in payload.records:
            codigo      = str(r.get("producto_id", "")).strip()
            lote_codigo = str(r.get("lote_codigo", "")).strip()
            cantidad    = _to_int(r.get("cantidad", 0))

            if not codigo or cantidad <= 0:
                skipped += 1
                continue

            producto_id = codigo_map.get(codigo)
            if not producto_id:
                skipped += 1
                continue

            # Dedup: si lote_codigo no vacío y ya existe, omitir
            if lote_codigo and (lote_codigo, producto_id) in existentes:
                skipped += 1
                continue

            fecha_venc_raw = r.get("fecha_venc") or r.get("vencimiento") or r.get("expiry")
            fecha_venc = _parse_fecha(fecha_venc_raw) if fecha_venc_raw else None

            nuevos.append(Lote(
                tenant_id   = tenant_id,
                sede_id     = sede_id,
                producto_id = producto_id,
                lote_codigo = lote_codigo,
                cantidad    = cantidad,
                fecha_venc  = fecha_venc,
                activo      = True,
                created_at  = synced_at,
            ))
            if lote_codigo:
                existentes.add((lote_codigo, producto_id))

        if nuevos:
            db.add_all(nuevos)
        db.commit()
        log.info(f"[Sync] Lotes {tenant_id}/sede={sede_id}: +{len(nuevos)} inserted, {skipped} skipped")
        return {"status": "ok", "inserted": len(nuevos), "skipped": skipped}

    except Exception as e:
        db.rollback()
        log.error(f"[Sync] Error lotes {tenant_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── Status ───────────────────────────────────────────────────────────────────

def _ago(dt: datetime | None) -> str | None:
    """Convierte un datetime UTC a texto relativo: '3 min', '2 h', etc."""
    if not dt:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    diff = int((datetime.now(timezone.utc) - dt).total_seconds())
    if diff < 60:
        return "justo ahora"
    if diff < 3600:
        return f"{diff // 60} min"
    if diff < 86400:
        return f"{diff // 3600} h"
    return f"{diff // 86400} d"


@router.get("/status")
async def sync_status(
    tenant_id: str = Depends(get_tenant_flexible),
    db: Session = Depends(get_db_dep),
):
    """Estado del agente — accesible con JWT (chatbot) o API key (agente)."""
    from sqlalchemy import func
    try:
        stock_row = db.query(
            func.max(Stock.synced_at), func.count(Stock.id)
        ).filter(Stock.tenant_id == tenant_id).first()
        last_stock      = stock_row[0]
        total_productos = stock_row[1] or 0

        ent_row = db.query(
            func.max(Entrada.synced_at), func.count(Entrada.id)
        ).filter(Entrada.tenant_id == tenant_id).first()
        last_entradas  = ent_row[0]
        total_entradas = ent_row[1] or 0

        sal_row = db.query(
            func.max(Salida.synced_at), func.count(Salida.id)
        ).filter(Salida.tenant_id == tenant_id).first()
        last_salidas  = sal_row[0]
        total_salidas = sal_row[1] or 0

        hb = heartbeat_cache.get(tenant_id)
        online = False
        if hb:
            secs = (datetime.now(timezone.utc) - hb["ts"]).total_seconds()
            online = secs < 900  # online si heartbeat < 15 min

        return {
            "tenant_id":    tenant_id,
            "agent_online": online,
            "last_heartbeat":     hb["ts"].isoformat() if hb else None,
            "last_heartbeat_ago": _ago(hb["ts"]) if hb else None,
            "agent_version":      hb.get("version")    if hb else None,
            "agent_hostname":     hb.get("hostname")   if hb else None,
            "agent_last_error":   hb.get("last_error") if hb else None,
            "last_sync": {
                "stock":    last_stock.isoformat()    if last_stock    else None,
                "entradas": last_entradas.isoformat() if last_entradas else None,
                "salidas":  last_salidas.isoformat()  if last_salidas  else None,
                "stock_ago":    _ago(last_stock),
                "entradas_ago": _ago(last_entradas),
                "salidas_ago":  _ago(last_salidas),
            },
            "totales": {
                "productos": total_productos,
                "entradas":  total_entradas,
                "salidas":   total_salidas,
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
