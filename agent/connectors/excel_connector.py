"""
connectors/excel_connector.py
Lee hojas de un archivo .xlsx / .xls y aplica el mapping de columnas.

Config esperada en config.json:
{
  "connector": "excel",
  "connector_config": {
    "path": "C:/Distribuidora/inventario.xlsx",
    "sheet": "Stock",
    "mapping": {
      "Cod.Prod":     "producto_id",
      "Descripcion":  "nombre",
      "Stock Actual": "cantidad"
    },
    "skip_rows": 0        (opcional, default 0)
  }
}
"""

import logging
import pandas as pd
from connectors.base import BaseConnector

log = logging.getLogger("DistriBotAgent")


class ExcelConnector(BaseConnector):

    def _detect_header_row(self, path: str, sheet, keyword: str) -> int:
        """Escanea hasta 60 filas buscando la que contiene keyword.

        Retorna el índice de fila (0-based) para usar como skiprows en read_excel.
        Lanza ValueError si no se encuentra.
        """
        df_raw = pd.read_excel(path, sheet_name=sheet, header=None, nrows=60, dtype=str)
        kw = keyword.strip().lower()
        for idx, row in df_raw.iterrows():
            if row.astype(str).str.strip().str.lower().str.contains(kw, regex=False).any():
                return int(idx)
        raise ValueError(
            f"[Excel] header_keyword '{keyword}' no encontrado en las primeras 60 filas de "
            f"'{sheet}'. Revisá el nombre exacto de la columna o usá skip_rows manual."
        )

    def extract(self) -> pd.DataFrame:
        path           = self.config["path"]
        sheet          = self.config.get("sheet", 0)
        mapping        = self.config.get("mapping", {})
        header_keyword = self.config.get("header_keyword")

        # Resolver skip_rows: header_keyword tiene prioridad sobre skip_rows fijo
        if header_keyword:
            skip_rows = self._detect_header_row(path, sheet, header_keyword)
            log.info(f"[Excel] header_keyword '{header_keyword}' → encabezado en fila {skip_rows + 1} (skip_rows={skip_rows})")
        else:
            skip_rows = self.config.get("skip_rows", 0)

        log.info(f"[Excel] Leyendo '{path}' → hoja '{sheet}' (skip_rows={skip_rows})")
        df = pd.read_excel(path, sheet_name=sheet, skiprows=skip_rows, dtype=str)
        df.columns = df.columns.str.strip()

        # Aplicar mapping (soporta alias pipe-separados: "COL1|COL2": "campo_bd")
        if mapping:
            df = self.apply_mapping(df, mapping)
            if not df.columns.tolist():
                log.error(
                    f"[Excel] Ninguna columna del mapping coincide en '{sheet}'. "
                    f"Revisa 'skip_rows' (actual={skip_rows}) o los nombres exactos en el JSON."
                )

        df = df.dropna(how="all")

        # Eliminar filas que son sub-encabezados repetidos (ej: cuando el Excel tiene
        # varias secciones con sus propios títulos de columna dentro de los datos).
        # Una fila es sub-encabezado si la primera columna contiene exactamente el
        # nombre de esa columna (pandas lo habría leído como dato).
        if not df.empty:
            first_col = df.columns[0]
            before = len(df)
            df = df[df[first_col] != first_col]
            removed = before - len(df)
            if removed:
                log.info(f"[Excel] {removed} fila(s) de sub-encabezado eliminadas")

        # Eliminar filas donde la primera columna está vacía o es NaN
        # (títulos de sección como "TIENDA DE DON PEPE" que no tienen datos en otras cols)
        if not df.empty:
            first_col = df.columns[0]
            # Quedarse solo con filas que tengan al menos 2 columnas con valor real
            df = df[df.apply(lambda r: r.astype(str).str.strip().ne("").sum() >= 2, axis=1)]

        df = df.fillna("").reset_index(drop=True)
        log.info(f"[Excel] {len(df)} filas extraídas")
        return df

    def test_connection(self) -> bool:
        try:
            path           = self.config["path"]
            sheet          = self.config.get("sheet", 0)
            header_keyword = self.config.get("header_keyword")
            if header_keyword:
                skip_rows = self._detect_header_row(path, sheet, header_keyword)
                pd.read_excel(path, sheet_name=sheet, skiprows=skip_rows, nrows=1)
            else:
                pd.read_excel(path, sheet_name=sheet, nrows=1)
            return True
        except Exception as e:
            log.error(f"[Excel] test_connection falló: {e}")
            return False