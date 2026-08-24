"""
POST /api/wizard/detect
Detecta columnas, muestra y metadatos de un CSV o Excel. Requiere JWT.
"""
import io
from typing import Any

import pandas as pd
from fastapi import APIRouter, File, Form, UploadFile, HTTPException, Depends
from backend.api.routes_auth import require_jwt

router = APIRouter(prefix="/api/wizard", tags=["Wizard"])

ALLOWED_TYPES = {
    "text/csv",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
MAX_SIZE_MB = 10
PREVIEW_ROWS = 5
LOAD_ROWS = 10  # pandas lee solo esto para no levantar el archivo completo


def _read_csv(raw: bytes) -> pd.DataFrame:
    for enc in ("utf-8", "latin-1", "cp1252"):
        try:
            return pd.read_csv(io.BytesIO(raw), nrows=LOAD_ROWS, encoding=enc, dtype=str)
        except UnicodeDecodeError:
            continue
    raise HTTPException(400, "No se pudo decodificar el CSV (probá guardarlo como UTF-8).")


def _read_excel(raw: bytes, sheet: str | None = None) -> tuple[pd.DataFrame, list[str]]:
    try:
        xf = pd.ExcelFile(io.BytesIO(raw))
        sheets = xf.sheet_names
        target = sheet if (sheet and sheet in sheets) else sheets[0]
        df = xf.parse(target, nrows=LOAD_ROWS, dtype=str)
        return df, sheets
    except Exception as e:
        raise HTTPException(400, f"No se pudo leer el Excel: {e}")


def _total_rows_csv(raw: bytes) -> int:
    """Cuenta líneas sin cargar el df completo."""
    try:
        lines = raw.decode("utf-8", errors="replace").splitlines()
        return max(0, len(lines) - 1)  # descuenta header
    except Exception:
        return -1


def _total_rows_excel(raw: bytes, sheet: str) -> int:
    try:
        df_full = pd.read_excel(io.BytesIO(raw), sheet_name=sheet, dtype=str, usecols=[0])
        return len(df_full)
    except Exception:
        return -1


_TOTAL_KEYWORDS = {"total", "subtotal", "suma", "grand total", "totales", "total general"}


def _analyze_columns(df: pd.DataFrame) -> dict[str, str]:
    """Detecta problemas de tipo de dato por columna.
    Retorna { col_name: tipo } donde tipo puede ser:
      "date_serial"    — enteros en rango 40000-50000 (fechas Excel sin parsear)
      "comma_decimal"  — números con coma como separador decimal ("1,5")
      "total_rows"     — columna con filas que parecen subtotales
    """
    col_types: dict[str, str] = {}

    for col in df.columns:
        series = df[col].dropna().astype(str).str.strip()
        if series.empty:
            continue

        # Fechas como número serial de Excel (40000–50000 → años 2009-2036)
        numeric_vals = pd.to_numeric(series, errors="coerce").dropna()
        if len(numeric_vals) > 0 and numeric_vals.between(40000, 50000).mean() > 0.5:
            col_types[col] = "date_serial"
            continue

        # Números con coma decimal: "1,5" o "1.200,50"
        comma_matches = series.str.match(r"^\d{1,3}(\.\d{3})*(,\d+)?$|^\d+,\d+$")
        if comma_matches.mean() > 0.4:
            col_types[col] = "comma_decimal"
            continue

    # Detectar filas de TOTAL en la primera columna
    first_col = df.columns[0] if len(df.columns) > 0 else None
    if first_col:
        total_rows = df[first_col].astype(str).str.strip().str.lower().isin(_TOTAL_KEYWORDS)
        if total_rows.any():
            col_types["__rows__"] = "total_rows"

    return col_types


def _build_warnings(df: pd.DataFrame, encoding_fallback: str | None) -> list[str]:
    warnings: list[str] = []

    # Columnas duplicadas
    seen, dupes = set(), set()
    for col in df.columns:
        if col in seen:
            dupes.add(col)
        seen.add(col)
    if dupes:
        warnings.append(f"Columnas duplicadas: {', '.join(dupes)}")

    # Columnas sin nombre (Unnamed)
    unnamed = [c for c in df.columns if str(c).startswith("Unnamed:")]
    if unnamed:
        warnings.append(f"{len(unnamed)} columna(s) sin encabezado detectadas.")

    # Encoding fallback
    if encoding_fallback:
        warnings.append(
            f"Encoding detectado como '{encoding_fallback}' (no UTF-8). "
            "Guardá el archivo en UTF-8 para mayor compatibilidad."
        )

    # Columnas completamente vacías
    empty_cols = [c for c in df.columns if df[c].isna().all()]
    if empty_cols:
        warnings.append(f"Columnas vacías: {', '.join(str(c) for c in empty_cols)}")

    # Columnas con >50% de valores vacíos (parcialmente)
    partial_empty = [
        c for c in df.columns
        if not df[c].isna().all() and df[c].isna().mean() > 0.5
    ]
    if partial_empty:
        warnings.append(
            f"Columnas con >50% de valores vacíos: {', '.join(str(c) for c in partial_empty)}. "
            "Verificá que sea la columna correcta."
        )

    return warnings


def _sanitize(val: Any) -> Any:
    """Convierte NaN/NaT a None para JSON limpio."""
    if pd.isna(val) if not isinstance(val, (list, dict)) else False:
        return None
    return val


@router.post("/detect")
async def detect_columns(
    file: UploadFile = File(...),
    sheet: str | None = Form(None),
    _: dict = Depends(require_jwt),
):
    # ── Validaciones básicas ──────────────────────────────────────────
    content_type = (file.content_type or "").split(";")[0].strip()
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if content_type not in ALLOWED_TYPES and ext not in ("csv", "xls", "xlsx"):
        raise HTTPException(415, "Solo se aceptan archivos CSV o Excel (.xls/.xlsx).")

    raw = await file.read()
    if len(raw) > MAX_SIZE_MB * 1_048_576:
        raise HTTPException(413, f"Archivo demasiado grande (máx {MAX_SIZE_MB} MB).")
    if len(raw) == 0:
        raise HTTPException(400, "El archivo está vacío.")

    # ── Lectura ───────────────────────────────────────────────────────
    sheets: list[str] = []
    encoding_used: str | None = None
    is_excel = ext in ("xls", "xlsx") or "spreadsheet" in content_type or "ms-excel" in content_type

    if is_excel:
        df, sheets = _read_excel(raw, sheet=sheet)
        active_sheet = sheet if (sheet and sheets and sheet in sheets) else (sheets[0] if sheets else "")
        total_rows = _total_rows_excel(raw, active_sheet)
    else:
        # Detectar encoding con fallback
        for enc in ("utf-8", "latin-1", "cp1252"):
            try:
                df = pd.read_csv(io.BytesIO(raw), nrows=LOAD_ROWS, encoding=enc, dtype=str)
                encoding_used = None if enc == "utf-8" else enc
                break
            except UnicodeDecodeError:
                continue
        else:
            raise HTTPException(400, "No se pudo decodificar el CSV.")
        total_rows = _total_rows_csv(raw)

    # ── Columnas y preview ────────────────────────────────────────────
    columns = [str(c) for c in df.columns]
    preview = [
        {str(col): _sanitize(val) for col, val in row.items()}
        for row in df.head(PREVIEW_ROWS).to_dict(orient="records")
    ]

    col_types = _analyze_columns(df)

    return {
        "filename":     filename,
        "total_rows":   total_rows,
        "columns":      columns,
        "preview":      preview,
        "sheets":       sheets,                 # vacío para CSV
        "active_sheet": active_sheet if is_excel else "",
        "warnings":     _build_warnings(df, encoding_used),
        "col_types":    col_types,              # { col: "date_serial"|"comma_decimal"|"total_rows" }
    }
