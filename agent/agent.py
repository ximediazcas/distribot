"""
DistriBot Agent v2 — Agente de sincronización multi-fuente
Instalable en la PC del cliente. Detecta cambios y sincroniza via API.
Soporta: CSV, Excel, MySQL (extensible con nuevos conectores)

Uso:
    python agent.py --config config.json
    python agent.py --config config.json --once
    python agent.py --config config.json --interval 10
"""

import os
import sys
import json

# Forzar UTF-8 en Windows (evita UnicodeEncodeError con caracteres especiales)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")
import time
import hashlib
import logging
import argparse
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional

import requests

# ─── Logging ──────────────────────────────────────────────────────────────────

LOG_FORMAT = "%(asctime)s [%(levelname)s] %(message)s"

# Directorio del ejecutable — funciona tanto en .py como en .exe (PyInstaller)
# sys.executable apunta al .exe cuando está congelado; __file__ al temp dir (incorrecto para logs)
_AGENT_DIR_EARLY = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent

logging.basicConfig(
    level=logging.INFO,
    format=LOG_FORMAT,
    handlers=[
        logging.StreamHandler(sys.stdout),
        # Ruta absoluta al directorio del .exe — evita escribir en System32
        logging.FileHandler(str(_AGENT_DIR_EARLY / "distribot_agent.log"), encoding="utf-8"),
    ],
)
log = logging.getLogger("DistriBotAgent")

# ─── Paths ────────────────────────────────────────────────────────────────────

AGENT_DIR = _AGENT_DIR_EARLY  # reutilizar el ya calculado
sys.path.insert(0, str(AGENT_DIR))

from connectors import get_connector


# ─── Utilidades de ruta ───────────────────────────────────────────────────────

def resolve_path(path: str) -> str:
    """Resuelve patrones de fecha y glob en rutas de archivo.

    Soporta dos tipos de patrones (combinables):

    1. strftime  — C:/Inv/ventas_%d.%m.%y.xlsx  →  ventas_10.03.25.xlsx
    2. glob      — C:/Inv/stock_*.xlsx            →  el .xlsx modificado más recientemente

    Si la ruta no contiene ningún patrón, se devuelve sin cambios.
    """
    import glob as _glob

    # 1. Resolver fecha dinámica
    if "%" in path:
        path = datetime.now().strftime(path)

    # 2. Resolver glob si quedan comodines
    if "*" in path or "?" in path:
        matches = _glob.glob(path)
        if matches:
            resolved = max(matches, key=os.path.getmtime)
            log.info(f"[Path] Glob → '{Path(resolved).name}'")
            return resolved
        log.warning(f"[Path] Glob sin resultados: {path}")

    return path


# ─── Config remoto ────────────────────────────────────────────────────────────

def check_remote_config(config_path: Path, config: dict) -> Optional[dict]:
    """Descarga el config remoto si está definido y retorna el nuevo config si cambió.

    Agrega 'remote_config_url' (y opcionalmente 'remote_config_check_minutes')
    al config.json del cliente para habilitar actualizaciones remotas sin
    intervención física en la PC.

    Ejemplo en config.json:
        "remote_config_url": "https://tu-servidor.com/configs/cliente_abc.json",
        "remote_config_check_minutes": 60

    La URL puede ser cualquier endpoint que devuelva el JSON del config:
    Supabase Storage, S3, GitHub raw, etc.
    """
    url = config.get("remote_config_url", "").strip()
    if not url:
        return None

    check_interval = config.get("remote_config_check_minutes", 60)
    state          = load_state()
    last_check_key = "remote_config:last_check"
    last_hash_key  = "remote_config:hash"

    # Verificar si toca revisar
    last_check = state.get(last_check_key)
    if last_check:
        elapsed = (datetime.now(timezone.utc) - datetime.fromisoformat(last_check)).total_seconds() / 60
        if elapsed < check_interval:
            return None

    log.info(f"[RemoteConfig] Verificando config remoto: {url}")
    try:
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        raw = resp.text
    except Exception as e:
        log.warning(f"[RemoteConfig] No se pudo descargar: {e}")
        state[last_check_key] = datetime.now(timezone.utc).isoformat()
        save_state(state)
        return None

    # Validar que sea JSON válido
    try:
        new_config = json.loads(raw)
    except json.JSONDecodeError as e:
        log.warning(f"[RemoteConfig] JSON inválido: {e}")
        state[last_check_key] = datetime.now(timezone.utc).isoformat()
        save_state(state)
        return None

    # Comparar hash con el config actual
    new_hash = hashlib.sha256(raw.encode()).hexdigest()
    if new_hash == state.get(last_hash_key):
        log.info("[RemoteConfig] Sin cambios.")
        state[last_check_key] = datetime.now(timezone.utc).isoformat()
        save_state(state)
        return None

    # Config cambió — respaldar el anterior y reemplazar
    backup_path = config_path.with_suffix(".backup.json")
    try:
        import shutil
        shutil.copy2(str(config_path), str(backup_path))
        with open(config_path, "w", encoding="utf-8") as f:
            f.write(raw)
        state[last_hash_key]  = new_hash
        state[last_check_key] = datetime.now(timezone.utc).isoformat()
        save_state(state)
        log.info(f"[RemoteConfig] Config actualizado. Backup en: {backup_path.name}")
        return new_config
    except Exception as e:
        log.error(f"[RemoteConfig] Error al guardar: {e}")
        return None


# ─── Estado persistente ───────────────────────────────────────────────────────

STATE_FILE = AGENT_DIR / "agent_state.json"
QUEUE_FILE = AGENT_DIR / "agent_queue.json"
MAX_RETRIES = 5


def load_state() -> dict:
    if STATE_FILE.exists():
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_state(state: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def load_queue() -> list:
    if QUEUE_FILE.exists():
        try:
            with open(QUEUE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError):
            return []
    return []


def save_queue(queue: list):
    with open(QUEUE_FILE, "w", encoding="utf-8") as f:
        json.dump(queue, f, ensure_ascii=False)


def enqueue(endpoint: str, records: list[dict]):
    """Guarda un lote fallido en la cola local para reintentar después."""
    queue = load_queue()
    queue.append({
        "endpoint":  endpoint,
        "records":   records,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "retries":   0,
    })
    save_queue(queue)
    log.info(f"  📥 Lote encolado ({len(records)} registros) → {QUEUE_FILE.name}")


# ─── Hash de archivo(s) ───────────────────────────────────────────────────────

def compute_hash(path: str) -> Optional[str]:
    """SHA256 de un archivo para detectar cambios reales."""
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                h.update(chunk)
        return h.hexdigest()
    except FileNotFoundError:
        return None


def compute_dir_hash(directory: str, extensions: list[str] = None) -> Optional[str]:
    """SHA256 combinado de todos los archivos en un directorio."""
    extensions = extensions or [".csv", ".xlsx", ".xls"]
    d = Path(directory)
    if not d.exists():
        return None
    h = hashlib.sha256()
    for f in sorted(d.iterdir()):
        if f.suffix.lower() in extensions:
            file_h = compute_hash(str(f))
            if file_h:
                h.update(file_h.encode())
    return h.hexdigest()


# ─── Sincronizador ────────────────────────────────────────────────────────────

class DistriBotSync:

    TABLA_ENDPOINTS = {
        "stock":    "/api/sync/stock",
        "entradas": "/api/sync/entradas",
        "salidas":  "/api/sync/salidas",
        "lotes":    "/api/sync/lotes",
    }

    REQUIRED_FIELDS = {
        "stock":    ["producto_id", "cantidad"],
        "entradas": ["producto_id", "cantidad"],
        "salidas":  ["producto_id", "cantidad"],
        "lotes":    ["producto_id", "cantidad"],
    }
    _NUMERIC_FIELDS = ["cantidad", "precio_compra", "precio_venta", "precio_unit"]
    _DATE_FIELDS    = ["fecha", "fecha_venc"]

    def __init__(self, config: dict, dry_run: bool = False):
        self.config    = config
        self.api_url   = config["api_url"].rstrip("/")
        self.tenant_id = config["tenant_id"]
        self.api_key   = config.get("api_key", "")
        self.tablas    = config.get("tablas", {})
        self.state     = load_state()
        self.dry_run   = dry_run

        connector_type   = config["connector"]["type"]
        connector_config = config["connector"]
        self.connector   = get_connector(connector_type, connector_config)
        log.info(f"  Conector: {connector_type.upper()}")
        self._last_error: str = None

    # ── Headers ───────────────────────────────────────────────────────────────

    def _headers(self) -> dict:
        h = {
            "Content-Type": "application/json",
            "x-tenant-id":  self.tenant_id,
        }
        if self.api_key:
            h["x-api-key"] = self.api_key
        return h

    # ── POST al backend ───────────────────────────────────────────────────────

    def _send_batch(self, endpoint: str, batch: list[dict]) -> bool:
        """Envía un lote al backend. Retorna True si OK."""
        url = f"{self.api_url}{endpoint}"
        try:
            resp = requests.post(
                url,
                json={"records": batch, "timestamp": datetime.now(timezone.utc).isoformat()},
                headers=self._headers(),
                timeout=60,
            )
            resp.raise_for_status()
            return True
        except requests.HTTPError as e:
            log.error(f"  ✗ HTTP {e.response.status_code} en {endpoint}: {e.response.text[:200]}")
        except (requests.ConnectionError, requests.Timeout) as e:
            log.error(f"  ✗ Sin conexión/timeout en {endpoint}: {type(e).__name__}")
        except Exception as e:
            log.error(f"  ✗ Error enviando a {endpoint}: {e}")
        return False

    def _post(self, endpoint: str, records: list[dict], batch_size: int = 100) -> bool:
        if not records:
            log.warning(f"  ⚠ {endpoint}: sin registros, omitiendo")
            return True

        batches = [records[i:i+batch_size] for i in range(0, len(records), batch_size)]
        log.info(f"     {len(records)} registros en {len(batches)} lote(s) de {batch_size}")

        total_inserted = 0
        all_ok = True

        for i, batch in enumerate(batches, 1):
            ok = self._send_batch(endpoint, batch)
            if ok:
                # Intentar leer contadores del último response (si aplica)
                total_inserted += len(batch)
            else:
                enqueue(endpoint, batch)
                all_ok = False

        if all_ok:
            log.info(f"  ✓ {endpoint}: ~{total_inserted} registros enviados")
        return all_ok

    def drain_queue(self):
        """Intenta reenviar los lotes pendientes en la cola local."""
        queue = load_queue()
        if not queue:
            return

        log.info(f"  📤 Reintentando cola: {len(queue)} lote(s) pendiente(s)")
        remaining = []

        for item in queue:
            if item.get("retries", 0) >= MAX_RETRIES:
                log.warning(f"  ⚠ Lote descartado tras {MAX_RETRIES} intentos: {item['endpoint']}")
                continue

            ok = self._send_batch(item["endpoint"], item["records"])
            if ok:
                log.info(f"  ✓ Lote reenviado: {item['endpoint']} ({len(item['records'])} registros)")
            else:
                item["retries"] = item.get("retries", 0) + 1
                remaining.append(item)

        save_queue(remaining)
        if remaining:
            log.warning(f"  ⚠ Quedan {len(remaining)} lote(s) en cola")

    # ── Dry-run: validación y reporte ─────────────────────────────────────────

    def _validate_records(self, df, tabla: str) -> list[dict]:
        """Valida tipos y campos requeridos. Retorna lista de problemas por fila/campo."""
        import pandas as pd
        problems  = []
        required  = self.REQUIRED_FIELDS.get(tabla, [])

        for i, (_, row) in enumerate(df.iterrows()):
            fila          = i + 2  # fila 1 = encabezado
            flagged       = set()

            # Campos requeridos
            for field in required:
                if field not in df.columns:
                    problems.append({"fila": fila, "campo": field, "motivo": "campo requerido ausente"})
                    flagged.add(field)
                    continue
                val = row[field]
                if pd.isna(val) or str(val).strip() in ("", "nan", "None"):
                    problems.append({"fila": fila, "campo": field, "motivo": "campo requerido ausente"})
                    flagged.add(field)

            # Campos numéricos
            for field in self._NUMERIC_FIELDS:
                if field in flagged or field not in df.columns:
                    continue
                val = row[field]
                if pd.isna(val):
                    continue
                converted = pd.to_numeric(pd.Series([val]), errors="coerce")
                if converted.isna().iloc[0]:
                    problems.append({"fila": fila, "campo": field, "motivo": f'valor no numerico ("{val}")'})
                    flagged.add(field)

            # Campos de fecha
            for field in self._DATE_FIELDS:
                if field in flagged or field not in df.columns:
                    continue
                val = row[field]
                if pd.isna(val):
                    continue
                converted = pd.to_datetime(pd.Series([str(val)]), errors="coerce")
                if converted.isna().iloc[0]:
                    problems.append({"fila": fila, "campo": field, "motivo": f'fecha no parseable ("{val}")'})

        return problems

    def _print_dryrun_report(self, df, tabla: str, archivo: str, problems: list[dict]):
        """Imprime el reporte de dry-run para una tabla."""
        sep          = "=" * 42
        invalid_rows = len(set(p["fila"] for p in problems))
        valid_rows   = len(df) - invalid_rows

        log.info(sep)
        log.info(f"DRY-RUN -- tabla: {tabla}")
        log.info(sep)
        log.info(f"Archivo leido:       {archivo}")
        log.info(f"Total filas:         {len(df)}")
        log.info(f"Registros validos:   {valid_rows}  OK")
        log.info(f"Registros invalidos: {invalid_rows}  FAIL")

        if problems:
            log.info("")
            log.info("Problemas encontrados:")
            for p in problems:
                log.info(f"  Fila {str(p['fila']):<6} | {p['campo']:<16} | {p['motivo']}")
        log.info(sep)

    # ── Hash de fuente de datos ───────────────────────────────────────────────

    def _source_hash(self, tabla_cfg: dict) -> Optional[str]:
        connector_type = self.config["connector"]["type"]
        if connector_type in ("csv",):
            base_path = self.config["connector"].get("path", "")
            archivo   = tabla_cfg.get("archivo", "")
            full_path = os.path.join(base_path, archivo) if archivo else base_path
            return compute_hash(full_path)
        elif connector_type in ("excel",):
            path = resolve_path(self.config["connector"].get("path", ""))
            return compute_hash(path)
        elif connector_type == "mysql":
            # Para BD: hash por timestamp — siempre sincroniza
            return datetime.now(timezone.utc).strftime("%Y-%m-%d %H")
        return None

    # ── Sync de una tabla ─────────────────────────────────────────────────────

    def sync_tabla(self, nombre: str, tabla_cfg: dict) -> bool:
        endpoint = self.TABLA_ENDPOINTS.get(nombre)
        if not endpoint:
            log.warning(f"  ⚠ Tabla '{nombre}' no tiene endpoint definido, omitiendo")
            return True

        # Detectar cambios por hash
        current_hash = self._source_hash(tabla_cfg)
        state_key    = f"{self.tenant_id}:{nombre}:hash"
        last_hash    = self.state.get(state_key)
        modo         = tabla_cfg.get("modo", "replace")

        if current_hash and current_hash == last_hash:
            log.info(f"  — {nombre}: sin cambios, omitiendo")
            return True

        log.info(f"  → {'[DRY-RUN] ' if self.dry_run else ''}Sincronizando '{nombre}' (modo: {modo})...")

        # Extraer datos usando el conector
        _source_label = nombre  # etiqueta para el reporte dry-run
        try:
            connector_type = self.config["connector"]["type"]

            if connector_type == "csv":
                # CSV: path = directorio/archivo
                base_path = self.config["connector"].get("path", "")
                archivo   = tabla_cfg.get("archivo", f"{nombre}.csv")
                full_path = os.path.join(base_path, archivo)
                _source_label = full_path
                cfg = {
                    **self.config["connector"],
                    "path":    full_path,
                    "mapping": tabla_cfg.get("mapping", {}),
                }
                conn = get_connector("csv", cfg)
                df = conn.extract()

            elif connector_type == "excel":
                # Excel: una hoja por tabla
                # resolve_path permite rutas con fecha dinámica (%d.%m.%y, etc.)
                excel_path = resolve_path(self.config["connector"].get("path", ""))
                _source_label = excel_path
                cfg = {
                    **self.config["connector"],
                    "path":      excel_path,
                    "sheet":     tabla_cfg.get("hoja", nombre),   # clave correcta para el conector
                    "mapping":   tabla_cfg.get("mapping", {}),
                    # skip_rows puede definirse por tabla o globalmente en connector
                    "skip_rows": tabla_cfg.get(
                        "skip_rows",
                        self.config["connector"].get("skip_rows", 0),
                    ),
                }
                conn = get_connector("excel", cfg)
                df = conn.extract()

            elif connector_type == "mysql":
                # MySQL: query SQL por tabla
                query = tabla_cfg.get("query", f"SELECT * FROM {nombre}")
                _source_label = f"MySQL: {query[:60]}"
                cfg = {
                    **self.config["connector"],
                    "query":   query,
                    "mapping": tabla_cfg.get("mapping", {}),
                }
                conn = get_connector("mysql", cfg)
                df = conn.extract()

            elif connector_type == "sheets":
                # Google Sheets: una pestaña por tabla
                sheet_name = tabla_cfg.get("sheet_name", tabla_cfg.get("hoja", nombre))
                _source_label = f"Sheets: {sheet_name}"
                cfg = {
                    **self.config["connector"],
                    "sheet_name": sheet_name,
                    "gid":        tabla_cfg.get("gid", "0"),
                    "mapping":    tabla_cfg.get("mapping", {}),
                    "skip_rows":  tabla_cfg.get(
                        "skip_rows",
                        self.config["connector"].get("skip_rows", 0),
                    ),
                }
                conn = get_connector("sheets", cfg)
                df = conn.extract()

            else:
                log.error(f"  ✗ Conector '{connector_type}' no soportado para tabla '{nombre}'")
                return False

        except PermissionError:
            log.warning(f"  ⚠ '{nombre}': archivo en uso (Excel abierto?), omitiendo este ciclo")
            return True  # No es error crítico, reintenta en el próximo ciclo
        except FileNotFoundError as e:
            path = str(e).split("'")[1] if "'" in str(e) else str(e)
            filename = Path(path).name if path else str(e)
            log.error(f"  ✗ Error extrayendo '{nombre}': archivo no encontrado: {filename}")
            self._last_error = f"Archivo no encontrado: {filename}"
            return False
        except Exception as e:
            log.error(f"  ✗ Error extrayendo '{nombre}': {e}")
            self._last_error = str(e)[:120]
            return False

        if df.empty:
            log.warning(f"  ⚠ '{nombre}' está vacío, omitiendo")
            return True

        log.info(f"     {len(df)} registros extraídos")

        # Rama dry-run: validar y reportar, sin enviar nada
        if self.dry_run:
            problems = self._validate_records(df, nombre)
            self._print_dryrun_report(df, nombre, _source_label, problems)
            return True  # sin actualizar state hash

        records = df.to_dict(orient="records")

        # Inyectar fecha actual si la tabla la necesita y el registro no la trae
        if nombre in ("entradas", "salidas"):
            hoy = datetime.now().strftime("%Y-%m-%d")
            sin_fecha = 0
            for r in records:
                raw = r.get("fecha", "")
                if not raw or str(raw).strip() in ("", "nan", "None"):
                    r["fecha"] = hoy
                    sin_fecha += 1
            if sin_fecha:
                log.warning(f"  ⚠ {nombre}: {sin_fecha} registro(s) sin fecha → inyectado {hoy}")

        # Enviar al backend
        ok = self._post(endpoint, records)
        if ok and current_hash:
            self.state[state_key] = current_hash
            save_state(self.state)
        return ok

    # ── Ciclo completo ────────────────────────────────────────────────────────

    def run_cycle(self):
        log.info(f"━━ Ciclo [{datetime.now().strftime('%H:%M:%S')}] — {self.tenant_id} ━━")

        if not self.dry_run:
            # Heartbeat al servidor (registra que el agente está activo + último error previo)
            self.send_heartbeat(last_error=self._last_error)
            self._last_error = None  # resetear tras enviar

            # Vaciar la cola de lotes pendientes
            self.drain_queue()

        errors = 0

        # ── Multi-source: si el config tiene "sources", iterar por cada fuente ──
        sources = self.config.get("sources")
        if sources:
            for i, source in enumerate(sources, 1):
                label = source.get("label", f"fuente {i}")
                log.info(f"  ◈ {label}")
                # Crear config temporal sobreescribiendo el connector con el de esta fuente
                source_config = {**self.config, "connector": {**self.config["connector"], **source.get("connector", {})}}
                tablas = source.get("tablas", self.tablas)
                source_syncer = DistriBotSync.__new__(DistriBotSync)
                source_syncer.config    = source_config
                source_syncer.api_url   = self.api_url
                source_syncer.tenant_id = self.tenant_id
                source_syncer.api_key   = self.api_key
                source_syncer.tablas    = tablas
                source_syncer.state     = self.state
                source_syncer.dry_run   = self.dry_run
                source_syncer._last_error = None
                source_syncer.connector = get_connector(source_config["connector"]["type"], source_config["connector"])
                for nombre, tabla_cfg in tablas.items():
                    ok = source_syncer.sync_tabla(nombre, tabla_cfg)
                    if not ok:
                        errors += 1
                self.state = source_syncer.state
        else:
            for nombre, tabla_cfg in self.tablas.items():
                ok = self.sync_tabla(nombre, tabla_cfg)
                if not ok:
                    errors += 1

        if errors:
            log.warning(f"  ⚠ Ciclo con {errors} error(es) — lotes encolados para reintentar")
        else:
            log.info("  ✓ Ciclo completado sin errores")

    # ── Health check ──────────────────────────────────────────────────────────

    def ping(self) -> bool:
        try:
            resp = requests.get(
                f"{self.api_url}/health",
                headers=self._headers(),
                timeout=10,
            )
            resp.raise_for_status()
            log.info(f"✓ Servidor OK: {self.api_url}")
            return True
        except Exception as e:
            log.error(f"✗ Servidor no disponible: {e}")
            return False

    def send_heartbeat(self, last_error: str = None):
        """Registra presencia del agente en el servidor (actualiza last_used de la API key)."""
        import socket
        try:
            payload = {"version": "2.0", "hostname": socket.gethostname()}
            if last_error:
                payload["last_error"] = last_error
            resp = requests.post(
                f"{self.api_url}/api/sync/heartbeat",
                json=payload,
                headers=self._headers(),
                timeout=10,
            )
            resp.raise_for_status()
        except Exception as e:
            log.warning(f"  ⚠ Heartbeat falló: {e}")

    # ── Backfill histórico ────────────────────────────────────────────────────

    def run_backfill(self, backfill_dir: str):
        """Sube todos los Excel históricos de un directorio.

        - Entradas/salidas (modo append): todos los archivos, inyecta fecha del nombre.
        - Stock (modo replace): solo el archivo más reciente.

        Uso:
            DistriBotAgent.exe --backfill --dir "C:/Carpeta/Excel" --config config.json
        """
        connector_type = self.config["connector"]["type"]
        if connector_type != "excel":
            log.error("✗ --backfill solo está disponible para conector tipo 'excel'")
            return

        directory = Path(backfill_dir)
        if not directory.exists():
            log.error(f"✗ Directorio no encontrado: {backfill_dir}")
            return

        path_pattern = self.config["connector"].get("path", "")
        pattern_stem = Path(path_pattern).stem  # ej: "FORMATO %d.%m.%y"

        # Buscar todos los Excel en el directorio
        all_files = sorted(directory.glob("*.xlsx")) + sorted(directory.glob("*.xls"))
        if not all_files:
            log.warning(f"⚠ No se encontraron archivos Excel en: {backfill_dir}")
            return

        # Parsear fecha del nombre de archivo usando el patrón del config
        dated = []
        for f in all_files:
            fecha_str = None
            try:
                dt = datetime.strptime(f.stem, pattern_stem)
                fecha_str = dt.strftime("%Y-%m-%d")
            except ValueError:
                log.warning(f"  ⚠ No se pudo extraer fecha de '{f.name}' — se usará sin fecha")
            dated.append((f, fecha_str))

        # Ordenar cronológicamente (sin fecha al final)
        dated.sort(key=lambda x: (x[1] is None, x[1] or ""))

        append_tablas  = {k: v for k, v in self.tablas.items() if v.get("modo", "replace") == "append"}
        replace_tablas = {k: v for k, v in self.tablas.items() if v.get("modo", "replace") == "replace"}
        latest_file    = dated[-1][0] if dated else None

        log.info("=" * 55)
        log.info(f"  BACKFILL — {len(dated)} archivo(s) en {backfill_dir}")
        log.info(f"  Tablas append:  {list(append_tablas.keys())}")
        log.info(f"  Tablas replace: {list(replace_tablas.keys())} (solo último archivo)")
        log.info("=" * 55)

        for i, (filepath, fecha) in enumerate(dated, 1):
            log.info(f"\n  [{i}/{len(dated)}] {filepath.name}  →  fecha: {fecha or '???'}")

            # ── Append (entradas/salidas): todos los archivos ──────────────────
            for nombre, tabla_cfg in append_tablas.items():
                cfg = {
                    **self.config["connector"],
                    "path":      str(filepath),
                    "sheet":     tabla_cfg.get("hoja", nombre),
                    "mapping":   tabla_cfg.get("mapping", {}),
                    "skip_rows": tabla_cfg.get(
                        "skip_rows", self.config["connector"].get("skip_rows", 0)
                    ),
                }
                try:
                    conn = get_connector("excel", cfg)
                    df   = conn.extract()
                    if df.empty:
                        log.info(f"     {nombre}: vacío")
                        continue

                    # Filtrar cantidad 0 o vacía (días sin movimiento)
                    if "cantidad" in df.columns:
                        df = df[
                            df["cantidad"].astype(str).str.strip().ne("") &
                            df["cantidad"].astype(str).str.strip().ne("0")
                        ]
                    if df.empty:
                        log.info(f"     {nombre}: sin movimientos (cantidad=0)")
                        continue

                    if self.dry_run:
                        problems = self._validate_records(df, nombre)
                        self._print_dryrun_report(df, nombre, str(filepath), problems)
                        continue

                    records = df.to_dict(orient="records")

                    # Inyectar fecha del nombre de archivo si el registro no la trae
                    if fecha:
                        for r in records:
                            if not r.get("fecha"):
                                r["fecha"] = fecha

                    log.info(f"     {nombre}: {len(records)} registros → enviando...")
                    endpoint = self.TABLA_ENDPOINTS.get(nombre)
                    if endpoint:
                        self._post(endpoint, records)

                except PermissionError:
                    log.warning(f"     {nombre}: archivo en uso, omitiendo")
                except Exception as e:
                    log.error(f"     {nombre}: ✗ {e}")

            # ── Replace (stock): solo el archivo más reciente ──────────────────
            if filepath == latest_file:
                for nombre, tabla_cfg in replace_tablas.items():
                    cfg = {
                        **self.config["connector"],
                        "path":      str(filepath),
                        "sheet":     tabla_cfg.get("hoja", nombre),
                        "mapping":   tabla_cfg.get("mapping", {}),
                        "skip_rows": tabla_cfg.get(
                            "skip_rows", self.config["connector"].get("skip_rows", 0)
                        ),
                    }
                    try:
                        conn = get_connector("excel", cfg)
                        df   = conn.extract()
                        if not df.empty:
                            if self.dry_run:
                                problems = self._validate_records(df, nombre)
                                self._print_dryrun_report(df, nombre, str(filepath), problems)
                            else:
                                log.info(f"     {nombre} (stock final): {len(df)} registros → enviando...")
                                self._post(self.TABLA_ENDPOINTS[nombre], df.to_dict(orient="records"))
                    except Exception as e:
                        log.error(f"     {nombre}: ✗ {e}")

        log.info("\n" + "=" * 55)
        log.info("  ✓ BACKFILL completado")
        log.info("=" * 55)


# ─── Validación de config ─────────────────────────────────────────────────────

def _validate_config(config: dict) -> None:
    """Valida los campos del config.json y termina con mensaje claro si algo falla."""
    errors   = []
    warnings = []

    # Campos requeridos de nivel raíz
    required = {"api_url": "URL del servidor", "tenant_id": "ID del tenant", "connector": "conector (tipo de fuente)"}
    for field, label in required.items():
        if field not in config or not config[field]:
            errors.append(f"  ✗ Falta '{field}' ({label})")

    # Validar connector.type
    if "connector" in config:
        conn = config["connector"]
        if not isinstance(conn, dict):
            errors.append("  ✗ 'connector' debe ser un objeto {type: ..., path: ...}")
        elif "type" not in conn:
            errors.append("  ✗ 'connector.type' es obligatorio (excel, csv, mysql, ...)")
        else:
            from connectors import CONNECTORS
            valid_types = set(CONNECTORS.keys())
            if conn["type"] not in valid_types:
                errors.append(f"  ✗ connector.type '{conn['type']}' desconocido. Válidos: {', '.join(sorted(valid_types))}")

        # Normalizar backslashes en path si existe
        if isinstance(conn, dict) and "path" in conn and isinstance(conn["path"], str):
            normalized = conn["path"].replace("\\", "/")
            if normalized != conn["path"]:
                log.warning(f"[Config] Ruta normalizada: '{conn['path']}' → '{normalized}'")
                conn["path"] = normalized

    # Validar interval_minutes
    intv = config.get("interval_minutes")
    if intv is not None:
        if not isinstance(intv, int) or intv < 1 or intv > 1440:
            errors.append(f"  ✗ 'interval_minutes' debe ser entero entre 1 y 1440 (actual: {intv})")

    # Validar sede_id
    sede = config.get("sede_id")
    if sede is not None and (not isinstance(sede, int) or sede < 1):
        errors.append(f"  ✗ 'sede_id' debe ser entero positivo (actual: {sede})")

    # Advertencias: referencia no mapeada en entradas/salidas
    tablas = config.get("tablas", {})
    for tabla in ("entradas", "salidas"):
        tcfg = tablas.get(tabla, {})
        mapping = tcfg.get("mapping", {})
        has_ref = "referencia" in mapping.values()
        if tcfg and not has_ref:
            warnings.append(
                f"  ⚠ Tabla '{tabla}' sin campo 'referencia' mapeado — "
                "cada re-sync puede insertar duplicados."
            )

    # Mostrar errores y advertencias
    if warnings:
        log.warning("[Config] Advertencias:")
        for w in warnings:
            log.warning(w)

    if errors:
        log.error("[Config] Errores en config.json:")
        for e in errors:
            log.error(e)
        log.error("  Corregí el config.json y volvé a iniciar el agente.")
        sys.exit(1)


# ─── Entrypoint ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="DistriBot Agent — Sincronizador multi-fuente")
    parser.add_argument("--config",   default="config.json", help="Ruta al config.json")
    parser.add_argument("--interval", type=int, default=None, help="Intervalo en minutos (default: interval_minutes del config.json)")
    parser.add_argument("--once",     action="store_true",   help="Ejecutar un ciclo y salir")
    parser.add_argument("--backfill", action="store_true",   help="Subir histórico de todos los Excel de un directorio")
    parser.add_argument("--dir",      default=None,          help="Directorio con los Excel históricos (requerido con --backfill)")
    parser.add_argument("--dry-run",  action="store_true",   help="Procesa el archivo sin enviar nada a la API")
    parser.add_argument("--setup",    action="store_true",   help="Asistente interactivo para generar config.json")
    args = parser.parse_args()

    # ── Setup wizard: no requiere config.json previo ──────────────────────────
    if args.setup:
        from setup_wizard import run_setup_wizard
        run_setup_wizard(output_path=args.config)
        return

    config_path = Path(args.config)
    if not config_path.exists():
        log.error(f"No se encontró: {args.config}")
        log.info("Copia config.template.json → config.json y completa los valores.")
        sys.exit(1)

    with open(config_path, "r", encoding="utf-8") as f:
        raw = f.read()

    try:
        config = json.loads(raw)
    except json.JSONDecodeError as e:
        # Diagnóstico amigable para el error más común: rutas con \ en lugar de \\ o /
        if "\\" in raw or e.msg == "Invalid \\escape":
            log.error(f"✗ config.json inválido (línea {e.lineno}, col {e.colno}): {e.msg}")
            log.error("  En JSON, las rutas de Windows deben usar \\\\ o / como separador.")
            log.error("  Ejemplo incorrecto: \"C:\\Inventario\\ventas.xlsx\"")
            log.error("  Ejemplo correcto:   \"C:\\\\Inventario\\\\ventas.xlsx\"")
            log.error("  Ejemplo correcto:   \"C:/Inventario/ventas.xlsx\"")
        else:
            log.error(f"✗ config.json inválido: {e}")
        sys.exit(1)

    _validate_config(config)

    dry_run = args.dry_run

    log.info("=" * 55)
    log.info(f"  DistriBot Agent v2.0{'  [DRY-RUN]' if dry_run else ''}")
    log.info(f"  Tenant:   {config['tenant_id']}")
    log.info(f"  Servidor: {config['api_url']}")
    log.info(f"  Conector: {config['connector']['type'].upper()}")
    # Intervalo: CLI arg tiene prioridad; si no se pasó, usar interval_minutes del config (default 10)
    if args.interval is None:
        args.interval = config.get("interval_minutes", 10)

    if not args.once and not dry_run:
        log.info(f"  Intervalo: {args.interval} min")
    log.info("=" * 55)

    syncer = DistriBotSync(config, dry_run=dry_run)

    if not dry_run and not syncer.ping():
        log.warning("⚠ Servidor no responde — el agente seguirá intentando...")

    if args.backfill:
        if not args.dir:
            log.error("✗ --backfill requiere --dir  (ej: --dir \"C:/Carpeta/Excel\")")
            sys.exit(1)
        syncer.run_backfill(args.dir)
        return

    if args.once:
        syncer.run_cycle()
        return

    consecutive_errors = 0
    while True:
        try:
            # Verificar si hay config remoto actualizado antes de cada ciclo
            new_config = check_remote_config(config_path, config)
            if new_config:
                log.info("[RemoteConfig] Recargando agente con nuevo config...")
                _validate_config(new_config)
                config = new_config
                syncer = DistriBotSync(config, dry_run=dry_run)

            syncer.run_cycle()
            consecutive_errors = 0  # reset tras ciclo exitoso
        except KeyboardInterrupt:
            log.info("\n👋 Agente detenido.")
            break
        except Exception as e:
            log.error(f"Error inesperado: {e}")
            consecutive_errors += 1

        # Intervalo normal; en caso de errores: backoff exponencial capeado a 60 min
        if consecutive_errors == 0:
            wait = args.interval
        else:
            wait = min(args.interval * (2 ** consecutive_errors), 60)
        if consecutive_errors > 0 and wait > args.interval:
            log.warning(f"  ⏳ Backoff: próximo ciclo en {wait} min (errores consecutivos: {consecutive_errors})")
        else:
            log.info(f"  ⏳ Próximo ciclo en {wait} min...")
        try:
            time.sleep(wait * 60)
        except KeyboardInterrupt:
            log.info("\n👋 Agente detenido.")
            break


if __name__ == "__main__":
    main()