"""
setup_wizard.py — Asistente interactivo de configuración para DistriBot Agent.

Uso:
    DistriBotAgent.exe --setup
    python agent.py --setup

El wizard guía al usuario paso a paso y genera un config.json listo para usar.
"""

import json
import sys
from pathlib import Path

# ─── Helpers de entrada ───────────────────────────────────────────────────────

def ask(prompt: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"  {prompt}{suffix}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nConfiguración cancelada.")
        sys.exit(0)
    return val if val else default


def ask_choice(prompt: str, options: list, default: str = "") -> str:
    opts_str = " / ".join(options)
    suffix   = f" [{default}]" if default else ""
    while True:
        val = ask(f"{prompt} ({opts_str})", default)
        if val in options:
            return val
        print(f"  ✗ Opción inválida. Elegí: {opts_str}")


def ask_int(prompt: str, default: int) -> int:
    while True:
        raw = ask(prompt, str(default))
        try:
            return int(raw)
        except ValueError:
            print("  ✗ Ingresá un número entero.")


def section(title: str):
    print(f"\n{'─' * 50}")
    print(f"  {title}")
    print(f"{'─' * 50}")


# ─── Detección de hojas y columnas desde Excel ───────────────────────────────

def _sheets_from_excel(path: str) -> list:
    try:
        import pandas as pd
        xl = pd.ExcelFile(path)
        return xl.sheet_names
    except Exception as e:
        print(f"  ✗ No se pudo leer el archivo: {e}")
        return []


def _columns_from_excel(path: str, sheet, skip_rows: int = 0, header_keyword: str = "") -> list:
    try:
        import pandas as pd
        if header_keyword:
            df_raw = pd.read_excel(path, sheet_name=sheet, header=None, nrows=60, dtype=str)
            kw = header_keyword.strip().lower()
            skip_rows = 0
            for idx, row in df_raw.iterrows():
                if row.astype(str).str.strip().str.lower().str.contains(kw, regex=False).any():
                    skip_rows = int(idx)
                    break
        df = pd.read_excel(path, sheet_name=sheet, skiprows=skip_rows, nrows=3, dtype=str)
        return [c.strip() for c in df.columns.tolist()]
    except Exception as e:
        print(f"  ✗ Error leyendo columnas: {e}")
        return []


# ─── Configuración del conector ───────────────────────────────────────────────

CAMPOS_BD = {
    "stock":    ["producto_id", "nombre", "categoria", "cantidad", "precio_compra", "precio_venta", "unidad"],
    "entradas": ["fecha", "producto_id", "nombre", "cantidad", "precio_unit", "proveedor", "referencia"],
    "salidas":  ["fecha", "producto_id", "nombre", "cantidad", "precio_unit", "cliente", "referencia"],
    "lotes":    ["producto_id", "nombre", "cantidad", "lote_codigo", "fecha_venc"],
}
CAMPOS_REQUERIDOS = {
    "stock": ["producto_id", "cantidad"],
    "entradas": ["producto_id", "cantidad"],
    "salidas":  ["cantidad"],   # producto_id opcional (ej: SICOVI salidas sin código)
    "lotes":    ["producto_id", "cantidad"],
}


def _map_columns_interactivo(columnas_excel: list, tabla: str) -> dict:
    """Muestra las columnas del Excel y pide al usuario que las mapee a campos DistriBot."""
    campos    = CAMPOS_BD.get(tabla, [])
    requeridos = CAMPOS_REQUERIDOS.get(tabla, [])
    mapping   = {}

    print(f"\n  Columnas detectadas en el Excel:")
    for i, c in enumerate(columnas_excel, 1):
        print(f"    {i:>2}. {c}")

    print(f"\n  Mapeá las columnas a los campos de DistriBot.")
    print(f"  (Enter para saltar un campo opcional, 0 para cancelar tabla)")

    for campo in campos:
        req = " *" if campo in requeridos else ""
        raw = ask(f"  ¿Qué columna es '{campo}'{req}? (nombre exacto o número)", "")
        if raw == "0":
            break
        if not raw:
            continue
        # Si ingresó número, convertir a nombre
        if raw.isdigit():
            idx = int(raw) - 1
            if 0 <= idx < len(columnas_excel):
                raw = columnas_excel[idx]
            else:
                print(f"  ✗ Número fuera de rango, saltando '{campo}'")
                continue
        mapping[raw] = campo

    return mapping


def _configurar_excel() -> dict:
    section("CONECTOR: Excel")
    path = ask("Ruta al archivo .xlsx (soporta * y %d.%m.%y)", "C:/Inventario/stock.xlsx")

    # Detectar hojas
    sheets = _sheets_from_excel(path) if Path(path).exists() else []
    if sheets:
        print(f"  Hojas encontradas: {sheets}")
    else:
        print("  (No se pudo abrir el archivo ahora — podés completar el config después)")

    # ¿Header variable?
    use_keyword = ask_choice(
        "¿El Excel tiene filas de cabecera antes de los datos (RUC, logo, etc.)?",
        ["s", "n"], "n"
    )
    header_keyword = ""
    skip_rows      = 0
    if use_keyword == "s":
        kw_mode = ask_choice(
            "¿Preferís detectar por keyword (recomendado) o número fijo de filas?",
            ["keyword", "numero"], "keyword"
        )
        if kw_mode == "keyword":
            header_keyword = ask("Texto que aparece en la fila del encabezado (ej: Código, Producto)", "")
        else:
            skip_rows = ask_int("¿Cuántas filas saltar antes del encabezado?", 0)

    connector = {"type": "excel", "path": path}
    if header_keyword:
        connector["header_keyword"] = header_keyword
    elif skip_rows:
        connector["skip_rows"] = skip_rows

    return connector, sheets


def _configurar_mysql() -> dict:
    section("CONECTOR: MySQL")
    host     = ask("Host", "localhost")
    port     = ask_int("Puerto", 3306)
    database = ask("Base de datos", "")
    user     = ask("Usuario", "root")
    password = ask("Contraseña", "")
    return {"type": "mysql", "host": host, "port": port,
            "database": database, "user": user, "password": password}, []


def _configurar_sqlserver() -> dict:
    section("CONECTOR: SQL Server")
    host     = ask("Host o instancia (ej: 192.168.1.10 o SERVIDOR\\\\SQLEXPRESS)", "")
    port_raw = ask("Puerto (Enter para default 1433)", "1433")
    port     = int(port_raw) if port_raw.isdigit() else 1433
    database = ask("Base de datos", "")
    user     = ask("Usuario", "")
    password = ask("Contraseña", "")
    return {"type": "sqlserver", "host": host, "port": port,
            "database": database, "user": user, "password": password}, []


def _configurar_csv() -> dict:
    section("CONECTOR: CSV")
    path      = ask("Ruta al archivo .csv", "C:/Inventario/stock.csv")
    delimiter = ask("Delimitador", ",")
    return {"type": "csv", "path": path, "delimiter": delimiter}, []


def _configurar_access() -> dict:
    section("CONECTOR: Microsoft Access")
    path = ask("Ruta al archivo .mdb / .accdb", "C:/ERP/datos.mdb")
    return {"type": "access", "path": path}, []


def _configurar_sheets() -> dict:
    section("CONECTOR: Google Sheets")
    sheet_id = ask("ID de la hoja (desde la URL de Google Sheets)", "")
    return {"type": "sheets", "sheet_id": sheet_id}, []


CONNECTORS_WIZARD = {
    "excel":     _configurar_excel,
    "mysql":     _configurar_mysql,
    "sqlserver": _configurar_sqlserver,
    "csv":       _configurar_csv,
    "access":    _configurar_access,
    "sheets":    _configurar_sheets,
}


# ─── Configuración de tablas ──────────────────────────────────────────────────

def _pedir_conector_excel_por_tabla(nombre: str, connector_base: dict) -> dict:
    """Pide una ruta de archivo alternativa para una tabla en modo multi-source."""
    path_base = connector_base.get("path", "")
    print(f"\n  Archivo para '{nombre}' (Enter para usar el mismo: {Path(path_base).name}):")
    path_nuevo = ask("  Ruta", path_base)
    conn = {**connector_base, "path": path_nuevo}

    # ¿Header keyword propio para este archivo?
    kw_base = connector_base.get("header_keyword", "")
    kw_nuevo = ask(f"  header_keyword para este archivo", kw_base)
    if kw_nuevo:
        conn["header_keyword"] = kw_nuevo
    elif "header_keyword" in conn and not kw_nuevo:
        del conn["header_keyword"]

    return conn


def _configurar_tabla_excel(nombre: str, sheets: list, connector: dict,
                             connector_override: dict | None = None) -> dict | None:
    """Configura una tabla para conector Excel: elige hoja y mapea columnas."""
    usar = ask_choice(f"¿Este cliente tiene tabla '{nombre}'?", ["s", "n"], "s")
    if usar == "n":
        return None

    conn_efectivo = connector_override if connector_override else connector

    # Elegir hoja
    path_efectivo = conn_efectivo.get("path", connector.get("path", ""))
    sheets_tabla  = _sheets_from_excel(path_efectivo) if Path(path_efectivo).exists() else sheets
    if sheets_tabla:
        print(f"  Hojas disponibles: {sheets_tabla}")
    hoja = ask(f"Nombre de la hoja para '{nombre}'", nombre.upper())

    # Intentar leer columnas
    path           = path_efectivo
    header_keyword = conn_efectivo.get("header_keyword", connector.get("header_keyword", ""))
    skip_rows      = conn_efectivo.get("skip_rows", connector.get("skip_rows", 0))
    columnas       = []
    if Path(path).exists():
        columnas = _columns_from_excel(path, hoja, skip_rows, header_keyword)

    # Modo
    modo_default = "replace" if nombre == "stock" else "append"
    modo = ask_choice(f"Modo de sync para '{nombre}'", ["replace", "append"], modo_default)

    # Mapping
    mapping = {}
    if columnas:
        mapping = _map_columns_interactivo(columnas, nombre)
    else:
        print(f"  (No se pudo leer el archivo ahora — el mapping quedará vacío, completalo después)")

    cfg: dict = {"hoja": hoja, "modo": modo}
    if mapping:
        cfg["mapping"] = mapping

    # skip_rows por tabla (override del connector)
    tabla_skip = ask("¿Esta hoja tiene skip_rows diferente al conector? (Enter para no)", "")
    if tabla_skip.isdigit() and int(tabla_skip) != skip_rows:
        cfg["skip_rows"] = int(tabla_skip)

    return cfg


def _configurar_tabla_sql(nombre: str) -> dict | None:
    """Configura una tabla para conectores SQL: solo necesita query."""
    usar = ask_choice(f"¿Este cliente tiene tabla '{nombre}'?", ["s", "n"], "s")
    if usar == "n":
        return None

    modo_default = "replace" if nombre == "stock" else "append"
    modo  = ask_choice(f"Modo de sync para '{nombre}'", ["replace", "append"], modo_default)
    query = ask(f"Query SQL para '{nombre}'", f"SELECT * FROM {nombre}")
    return {"modo": modo, "query": query, "mapping": {}}


# ─── Wizard principal ─────────────────────────────────────────────────────────

def run_setup_wizard(output_path: str = "config.json"):
    print("\n" + "=" * 50)
    print("  DistriBot Agent — Wizard de configuración")
    print("=" * 50)
    print("  Respondé las preguntas para generar tu config.json.")
    print("  Campos con [valor] usan ese valor si presionás Enter.\n")

    # ── Datos básicos ──────────────────────────────────────────────────────────
    section("DATOS DEL TENANT")
    tenant_id = ask("tenant_id (ID del cliente en DistriBot)", "")
    api_key   = ask("api_key (clave dbk_...)", "")
    api_url   = ask("URL del servidor", "https://distribot.onrender.com")
    interval  = ask_int("Intervalo de sync en minutos", 10)

    # ── Conector ───────────────────────────────────────────────────────────────
    section("TIPO DE FUENTE DE DATOS")
    tipos = list(CONNECTORS_WIZARD.keys())
    tipo  = ask_choice("Tipo de conector", tipos, "excel")
    connector, sheets = CONNECTORS_WIZARD[tipo]()

    # ── Multi-source (solo Excel) ──────────────────────────────────────────────
    es_sql        = tipo in ("mysql", "sqlserver", "sqlite", "access")
    es_multisource = False
    if not es_sql:
        resp = ask_choice(
            "\n¿Los datos están en UN solo archivo o en ARCHIVOS SEPARADOS por tabla? (ej: SICOVI exporta stock, compras y ventas en Excel distintos)",
            ["uno", "separados"], "uno"
        )
        es_multisource = resp == "separados"

    # ── Tablas ─────────────────────────────────────────────────────────────────
    section("TABLAS A SINCRONIZAR")
    print("  (* campos obligatorios)\n")

    tablas   = {}
    sources  = []

    for nombre in ["stock", "entradas", "salidas", "lotes"]:
        if es_sql:
            cfg = _configurar_tabla_sql(nombre)
            if cfg:
                tablas[nombre] = cfg

        elif es_multisource:
            usar = ask_choice(f"¿Este cliente tiene tabla '{nombre}'?", ["s", "n"], "s")
            if usar != "s":
                continue
            print(f"\n  ── Fuente para '{nombre}' ──")
            conn_tabla = _pedir_conector_excel_por_tabla(nombre, connector)
            sheets_tabla = _sheets_from_excel(conn_tabla.get("path", "")) if Path(conn_tabla.get("path", "")).exists() else []
            cfg = _configurar_tabla_excel(nombre, sheets_tabla, connector, conn_tabla)
            if cfg:
                sources.append({
                    "label":     nombre.capitalize(),
                    "connector": {k: v for k, v in conn_tabla.items() if k != "type"},
                    "tablas":    {nombre: cfg},
                })

        else:
            cfg = _configurar_tabla_excel(nombre, sheets, connector)
            if cfg:
                tablas[nombre] = cfg

    # ── Config remoto opcional ─────────────────────────────────────────────────
    section("CONFIG REMOTO (opcional)")
    print("  Permite actualizar el config del agente sin ir físicamente a la PC del cliente.")
    print("  Dejá en blanco si no lo vas a usar ahora.\n")
    remote_url = ask("URL del config remoto (Supabase Storage, S3, GitHub raw, etc.)", "")
    remote_interval = 60
    if remote_url:
        remote_interval = ask_int("Cada cuántos minutos verificar actualizaciones", 60)

    # ── sede_id opcional ───────────────────────────────────────────────────────
    sede_raw = ask("\nsede_id (si el cliente tiene múltiples locales, Enter para omitir)", "")
    sede_id  = int(sede_raw) if sede_raw.isdigit() else None

    # ── Construir config ───────────────────────────────────────────────────────
    config = {
        "tenant_id":        tenant_id,
        "api_key":          api_key,
        "api_url":          api_url,
        "interval_minutes": interval,
        "connector":        connector,
    }
    if es_multisource and sources:
        config["sources"] = sources
    else:
        config["tablas"] = tablas
    if sede_id:
        config["sede_id"] = sede_id
    if remote_url:
        config["remote_config_url"]            = remote_url
        config["remote_config_check_minutes"]  = remote_interval

    # ── Guardar ────────────────────────────────────────────────────────────────
    section("GUARDAR CONFIG")
    out = ask("Guardar como", output_path)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)

    print(f"\n  ✓ config.json guardado en: {Path(out).resolve()}")
    print("  Revisalo antes de instalar el agente.")
    print("  Para probar sin enviar datos: DistriBotAgent.exe --config config.json --dry-run")
    print("=" * 50 + "\n")
