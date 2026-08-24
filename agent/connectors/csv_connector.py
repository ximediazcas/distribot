"""
connectors/csv_connector.py
Lee archivos CSV y aplica mapping de columnas.

Config esperada:
{
  "connector": "csv",
  "connector_config": {
    "path": "C:/Sistema/stock_export.csv",
    "mapping": {
      "COD":   "producto_id",
      "DESC":  "nombre",
      "STOCK": "cantidad"
    },
    "separator": ",",     (opcional, default ",")
    "encoding": "utf-8"   (opcional, default "utf-8". Probar "latin-1" si hay errores)
  }
}
"""

import logging
import pandas as pd
from connectors.base import BaseConnector

log = logging.getLogger("DistriBotAgent")


class CsvConnector(BaseConnector):

    def extract(self) -> pd.DataFrame:
        path      = self.config["path"]
        mapping   = self.config.get("mapping", {})
        sep       = self.config.get("separator", ",")
        encoding  = self.config.get("encoding", "utf-8")

        log.debug(f"[CSV] Leyendo {path}")

        try:
            df = pd.read_csv(path, sep=sep, encoding=encoding, dtype=str)
        except UnicodeDecodeError:
            # Fallback automático a latin-1 (común en exports de sistemas peruanos)
            log.warning(f"[CSV] UTF-8 falló, intentando latin-1...")
            df = pd.read_csv(path, sep=sep, encoding="latin-1", dtype=str)

        df.columns = df.columns.str.strip()

        if mapping:
            df = self.apply_mapping(df, mapping)

        df = df.dropna(how="all").fillna("")
        log.debug(f"[CSV] {len(df)} filas extraídas")
        return df

    def test_connection(self) -> bool:
        try:
            path = self.config["path"]
            encoding = self.config.get("encoding", "utf-8")
            pd.read_csv(path, encoding=encoding, nrows=1)
            return True
        except Exception as e:
            log.error(f"[CSV] test_connection falló: {e}")
            return False