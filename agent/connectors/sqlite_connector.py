"""
connectors/sqlite_connector.py
Lee una base de datos SQLite (.db, .sqlite, .sqlite3) — sin dependencias externas.

Config esperada:
{
    "connector": {
        "type": "sqlite",
        "path": "C:/ERP/datos.db"
    },
    "tablas": {
        "stock": {
            "modo":  "replace",
            "query": "SELECT codigo AS producto_id, nombre, categoria, stock AS cantidad FROM productos WHERE activo = 1",
            "mapping": {
                "producto_id": "producto_id",
                "nombre":      "nombre",
                "categoria":   "categoria",
                "cantidad":    "cantidad"
            }
        }
    }
}

NOTAS:
  - SQL usa sintaxis SQLite: strftime(), datetime('now'), julianday(), etc.
  - No necesita drivers adicionales — sqlite3 viene incluido con Python.
  - "path" soporta strftime y glob igual que otros conectores de archivo.
"""

import logging
import pandas as pd
from connectors.base import BaseConnector

log = logging.getLogger("DistriBotAgent")


class SqliteConnector(BaseConnector):

    def _get_connection(self):
        import sqlite3
        path = self.config["path"]
        log.debug(f"[SQLite] Abriendo: {path}")
        conn = sqlite3.connect(path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def extract(self) -> pd.DataFrame:
        query   = self.config.get("query", "")
        mapping = self.config.get("mapping", {})

        if not query:
            raise ValueError("[SQLite] Se requiere 'query' en la config de la tabla")

        log.info(f"[SQLite] Ejecutando query en '{self.config.get('path')}'")
        conn = self._get_connection()
        try:
            df = pd.read_sql_query(query, conn)
        finally:
            conn.close()

        df.columns = df.columns.str.strip()

        if mapping:
            df = self.apply_mapping(df, mapping)

        df = df.fillna("").astype(str)
        log.info(f"[SQLite] {len(df)} filas extraídas")
        return df

    def test_connection(self) -> bool:
        try:
            conn = self._get_connection()
            conn.execute("SELECT 1")
            conn.close()
            log.info(f"[SQLite] Conexión OK → {self.config.get('path')}")
            return True
        except Exception as e:
            log.error(f"[SQLite] test_connection falló: {e}")
            return False
