"""
connectors/access_connector.py
Lee archivos Microsoft Access (.mdb / .accdb) usando pyodbc.

Requiere:
  - Microsoft Access Database Engine 2016 Redistributable
    https://www.microsoft.com/en-us/download/details.aspx?id=54920
    IMPORTANTE: instalar la misma arquitectura (32-bit o 64-bit) que Python.
  - pip install pyodbc

Config esperada:
{
    "connector": {
        "type": "access",
        "path": "C:/ERP/datos.mdb"
    },
    "tablas": {
        "stock": {
            "modo":  "replace",
            "query": "SELECT CodProd AS producto_id, Descripcion AS nombre, Categoria AS categoria, StkActual AS cantidad FROM Productos WHERE Activo = True",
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
  - SQL de Access usa True/False (no 1/0), DateAdd, CDate, Format, etc.
  - Si "path" usa fecha dinámica: "C:/ERP/datos_%d%m%y.mdb"
"""

import logging
import pandas as pd
from connectors.base import BaseConnector

log = logging.getLogger("DistriBotAgent")


class AccessConnector(BaseConnector):

    def _get_connection(self):
        try:
            import pyodbc
        except ImportError:
            raise ImportError(
                "pyodbc no instalado. Ejecuta: pip install pyodbc\n"
                "También necesitas instalar: Microsoft Access Database Engine 2016 Redistributable"
            )

        path = self.config["path"]
        driver = self._find_access_driver()
        if not driver:
            raise RuntimeError(
                "No se encontró el driver de Microsoft Access.\n"
                "Descarga e instala: Microsoft Access Database Engine 2016 Redistributable\n"
                "https://www.microsoft.com/en-us/download/details.aspx?id=54920"
            )

        conn_str = f"DRIVER={{{driver}}};DBQ={path};ReadOnly=1;"
        log.debug(f"[Access] Conectando con driver: {driver}")
        import pyodbc
        return pyodbc.connect(conn_str)

    def _find_access_driver(self) -> str | None:
        """Busca un driver Access disponible en el sistema."""
        try:
            import pyodbc
            drivers = [d for d in pyodbc.drivers() if "Access" in d]
            if not drivers:
                return None
            # Preferir versiones más nuevas
            for preferred in ["Microsoft Access Driver (*.mdb, *.accdb)",
                              "Microsoft Access Driver (*.mdb)"]:
                if preferred in drivers:
                    return preferred
            return drivers[0]
        except Exception:
            return None

    def extract(self) -> pd.DataFrame:
        query   = self.config.get("query", "")
        mapping = self.config.get("mapping", {})

        if not query:
            raise ValueError("[Access] Se requiere 'query' en la config de la tabla")

        log.info(f"[Access] Ejecutando query en '{self.config.get('path')}'")
        conn = self._get_connection()
        try:
            df = pd.read_sql(query, conn)
        finally:
            conn.close()

        df.columns = df.columns.str.strip()

        if mapping:
            df = self.apply_mapping(df, mapping)

        df = df.fillna("").astype(str)
        log.info(f"[Access] {len(df)} filas extraídas")
        return df

    def test_connection(self) -> bool:
        try:
            conn = self._get_connection()
            conn.close()
            log.info(f"[Access] Conexión OK → {self.config.get('path')}")
            return True
        except Exception as e:
            log.error(f"[Access] test_connection falló: {e}")
            return False
