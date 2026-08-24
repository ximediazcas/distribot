"""
BaseNormalizer — clase abstracta para normalizar datos sucios de clientes.

Patrón de uso:
    1. Subclasear BaseNormalizer
    2. Sobreescribir normalize_stock, normalize_entradas, normalize_salidas
    3. Ejecutar con run_normalizer.py --normalizer <nombre>

El normalizer NO conoce la API del backend ni credenciales.
Trabaja únicamente con archivos locales (source → staging/).
"""

import logging
import re
from abc import ABC, abstractmethod
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = {
    "stock": {"producto_id", "cantidad"},
    "entradas": {"producto_id", "cantidad"},
    "salidas": {"producto_id", "cantidad"},
    "lotes": {"producto_id"},
}


class NormalizerError(Exception):
    """Error de validación o transformación en el normalizer."""


class BaseNormalizer(ABC):
    """
    Clase base para normalizers de datos de clientes.

    Subclases deben sobreescribir:
        - normalize_stock(df) -> pd.DataFrame
        - normalize_entradas(df) -> pd.DataFrame
        - normalize_salidas(df) -> pd.DataFrame
    Opcionalmente:
        - normalize_lotes(df) -> pd.DataFrame  (default: pass-through)
    """

    # Subclases pueden sobreescribir para leer hojas distintas
    SHEET_STOCK = "STOCK"
    SHEET_ENTRADAS = "ENTRADAS"
    SHEET_SALIDAS = "SALIDAS"
    SHEET_LOTES = "LOTES"

    def __init__(self, config_path: str | None = None):
        """
        Args:
            config_path: Ruta opcional a un JSON de configuración específica
                         del normalizer (distinto al config.json del agente).
        """
        self.config: dict = {}
        if config_path:
            import json
            path = Path(config_path)
            if path.exists():
                with open(path, encoding="utf-8") as f:
                    self.config = json.load(f)
                logger.debug("Config del normalizer cargada desde %s", config_path)

    # ------------------------------------------------------------------
    # Métodos abstractos — DEBEN sobreescribirse
    # ------------------------------------------------------------------

    @abstractmethod
    def normalize_stock(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Transforma el DataFrame crudo de stock al esquema DistriBot.

        Columnas mínimas requeridas en el output:
            - producto_id (str)
            - cantidad (numeric)
        """

    @abstractmethod
    def normalize_entradas(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Transforma el DataFrame crudo de entradas al esquema DistriBot.

        Columnas mínimas requeridas en el output:
            - producto_id (str)
            - cantidad (numeric)
        """

    @abstractmethod
    def normalize_salidas(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Transforma el DataFrame crudo de salidas al esquema DistriBot.

        Columnas mínimas requeridas en el output:
            - producto_id (str)
            - cantidad (numeric)
        """

    # ------------------------------------------------------------------
    # Método opcional — se puede sobreescribir
    # ------------------------------------------------------------------

    def normalize_lotes(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Transforma el DataFrame crudo de lotes. Por defecto: pass-through.
        Sobreescribir si el cliente tiene formatos especiales de fecha/lote.
        """
        return df.copy()

    # ------------------------------------------------------------------
    # Método concreto principal
    # ------------------------------------------------------------------

    def run(self, source_path: str, staging_dir: str) -> dict[str, int]:
        """
        Orquesta la normalización completa: lee fuente → transforma → guarda en staging.

        Args:
            source_path: Ruta al archivo Excel/CSV crudo del cliente.
            staging_dir: Directorio donde se guardan los CSV limpios.

        Returns:
            Dict con conteo de registros por tabla: {"stock": N, ...}

        Raises:
            NormalizerError: Si el output de alguna tabla falta columnas requeridas.
            FileNotFoundError: Si source_path no existe.
        """
        source = Path(source_path)
        staging = Path(staging_dir)

        if not source.exists():
            raise FileNotFoundError(f"Archivo fuente no encontrado: {source}")

        staging.mkdir(parents=True, exist_ok=True)

        raw = self._read_source(source)
        results: dict[str, int] = {}

        tables = {
            "stock": (self.SHEET_STOCK, self.normalize_stock),
            "entradas": (self.SHEET_ENTRADAS, self.normalize_entradas),
            "salidas": (self.SHEET_SALIDAS, self.normalize_salidas),
            "lotes": (self.SHEET_LOTES, self.normalize_lotes),
        }

        for table_name, (sheet_key, normalize_fn) in tables.items():
            df_raw = raw.get(sheet_key)
            if df_raw is None:
                logger.warning("Tabla '%s' no encontrada en la fuente — omitida.", table_name)
                continue

            input_rows = len(df_raw)
            df_clean = normalize_fn(df_raw)
            output_rows = len(df_clean)

            self._validate_output(df_clean, table_name)

            dest = staging / f"{table_name}.csv"
            df_clean.to_csv(dest, index=False, encoding="utf-8")

            logger.info(
                "%-10s | entrada: %4d filas → salida: %4d filas → %s",
                table_name,
                input_rows,
                output_rows,
                dest,
            )
            results[table_name] = output_rows

        return results

    # ------------------------------------------------------------------
    # Helpers internos
    # ------------------------------------------------------------------

    def _read_source(self, source: Path) -> dict[str, pd.DataFrame]:
        """
        Lee el archivo fuente y retorna un dict {nombre_hoja: DataFrame}.
        Soporta .xlsx, .xls y .csv.
        """
        suffix = source.suffix.lower()

        if suffix == ".csv":
            df = pd.read_csv(source, encoding="utf-8", dtype=str)
            # Para CSV asumimos que es stock; subclase puede sobreescribir _read_source
            return {self.SHEET_STOCK: df}

        if suffix in (".xlsx", ".xls"):
            xl = pd.ExcelFile(source, engine="openpyxl" if suffix == ".xlsx" else None)
            sheets: dict[str, pd.DataFrame] = {}
            for sheet in xl.sheet_names:
                sheets[sheet] = xl.parse(sheet, dtype=str)
            return sheets

        raise NormalizerError(f"Formato no soportado: {suffix}. Use .xlsx, .xls o .csv.")

    def _validate_output(self, df: pd.DataFrame, table_name: str) -> None:
        """Verifica que el DataFrame tenga las columnas mínimas requeridas."""
        required = REQUIRED_COLUMNS.get(table_name, set())
        missing = required - set(df.columns)
        if missing:
            raise NormalizerError(
                f"Tabla '{table_name}': el output no contiene las columnas requeridas: "
                f"{sorted(missing)}. Columnas presentes: {sorted(df.columns.tolist())}"
            )

    # ------------------------------------------------------------------
    # Utilidades disponibles para subclases
    # ------------------------------------------------------------------

    @staticmethod
    def clean_precio(valor: str | float | None) -> float | None:
        """
        Convierte un precio en texto peruano a float.
        Ejemplos: "S/. 12.50" → 12.5 | "1,250.00" → 1250.0 | None → None
        """
        if pd.isna(valor) or valor is None:
            return None
        s = str(valor).strip()
        s = re.sub(r"[Ss]/\.?\s*", "", s)   # quitar "S/." o "s/."
        s = s.replace(",", "")               # quitar separador de miles
        try:
            return float(s)
        except ValueError:
            return None

    @staticmethod
    def parse_fecha_ddmmyyyy(valor: str | None) -> pd.Timestamp | None:
        """Parsea "DD/MM/YYYY" o "DD-MM-YYYY" a Timestamp. Retorna None si falla."""
        if pd.isna(valor) or not valor:
            return None
        for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"):
            try:
                return pd.to_datetime(str(valor).strip(), format=fmt)
            except (ValueError, TypeError):
                continue
        return None

    @staticmethod
    def parse_fecha_mmyy(valor: str | None) -> pd.Timestamp | None:
        """
        Parsea "MM/YY" o "MM/YYYY" al primer día del mes.
        Ejemplo: "03/26" → Timestamp("2026-03-01")
        """
        if pd.isna(valor) or not valor:
            return None
        s = str(valor).strip()
        for fmt in ("%m/%y", "%m/%Y", "%m-%y", "%m-%Y"):
            try:
                ts = pd.to_datetime(s, format=fmt)
                return ts.replace(day=1)
            except (ValueError, TypeError):
                continue
        return None
