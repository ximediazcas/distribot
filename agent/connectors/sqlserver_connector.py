"""
connectors/sqlserver_connector.py
Conecta a Microsoft SQL Server usando pyodbc.

Requiere:
  - ODBC Driver 17 for SQL Server (o versión 18)
    https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server
  - pip install pyodbc

Config esperada:
{
    "connector": {
        "type":     "sqlserver",
        "host":     "192.168.1.10",
        "port":     1433,
        "database": "ERP_PRODUCCION",
        "user":     "distribot_readonly",
        "password": "contraseña"
    },
    "tablas": {
        "stock": {
            "modo":  "replace",
            "query": "SELECT p.CodProd AS producto_id, p.Descripcion AS nombre, s.StkActual AS cantidad FROM Productos p JOIN Stock s ON p.CodProd = s.CodProd WHERE p.Activo = 1",
            "mapping": { "producto_id": "producto_id", "nombre": "nombre", "cantidad": "cantidad" }
        }
    }
}

NOTAS:
  - Para instancia nombrada usar host: "SERVIDOR\\\\SQLEXPRESS"
  - Crear usuario con permisos SELECT únicamente (nunca usar sa)
  - Las queries usan T-SQL: GETDATE(), DATEADD, CAST(...AS DATE), etc.
  - password soporta variables de entorno: "${DB_PASSWORD}"
"""

import logging
import os
import re
import pandas as pd
from connectors.base import BaseConnector

log = logging.getLogger("DistriBotAgent")


class SqlServerConnector(BaseConnector):

    def _resolve_env(self, value: str) -> str:
        """Reemplaza ${VAR} con variables de entorno."""
        if isinstance(value, str):
            match = re.fullmatch(r"\$\{(\w+)\}", value.strip())
            if match:
                env_val = os.environ.get(match.group(1))
                if env_val is None:
                    raise ValueError(f"Variable de entorno no definida: {match.group(1)}")
                return env_val
        return value

    def _get_connection(self):
        try:
            import pyodbc
        except ImportError:
            raise ImportError(
                "pyodbc no instalado. Ejecuta: pip install pyodbc\n"
                "También necesitas instalar: ODBC Driver 17 for SQL Server\n"
                "https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server"
            )

        driver   = self._find_sqlserver_driver()
        host     = self.config.get("host", "localhost")
        port     = self.config.get("port", 1433)
        database = self.config["database"]
        user     = self.config["user"]
        password = self._resolve_env(self.config["password"])

        # Si incluye '\' es una instancia nombrada — no se usa puerto
        if "\\" in str(host) or "/" in str(host):
            server = str(host)
        else:
            server = f"{host},{port}"

        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={server};"
            f"DATABASE={database};"
            f"UID={user};PWD={password};"
            f"Connection Timeout=10;"
        )
        log.debug(f"[SQLServer] Conectando a {server}/{database}")
        import pyodbc
        return pyodbc.connect(conn_str)

    def _find_sqlserver_driver(self) -> str:
        """Busca un driver SQL Server disponible."""
        try:
            import pyodbc
            for preferred in [
                "ODBC Driver 18 for SQL Server",
                "ODBC Driver 17 for SQL Server",
                "ODBC Driver 13 for SQL Server",
                "SQL Server Native Client 11.0",
                "SQL Server",
            ]:
                if preferred in pyodbc.drivers():
                    return preferred
            raise RuntimeError(
                "No se encontró el driver ODBC para SQL Server.\n"
                "Descarga e instala: ODBC Driver 17 for SQL Server\n"
                "https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server"
            )
        except ImportError:
            raise ImportError("pyodbc no instalado. Ejecuta: pip install pyodbc")

    def extract(self) -> pd.DataFrame:
        query   = self.config.get("query", "")
        mapping = self.config.get("mapping", {})

        if not query:
            raise ValueError("[SQLServer] Se requiere 'query' en la config de la tabla")

        log.info(f"[SQLServer] Ejecutando query en '{self.config.get('database')}'")
        conn = self._get_connection()
        try:
            df = pd.read_sql(query, conn)
        finally:
            conn.close()

        df.columns = df.columns.str.strip()

        if mapping:
            df = self.apply_mapping(df, mapping)

        df = df.fillna("").astype(str)
        log.info(f"[SQLServer] {len(df)} filas extraídas")
        return df

    def test_connection(self) -> bool:
        try:
            conn = self._get_connection()
            conn.close()
            log.info(f"[SQLServer] Conexión OK → {self.config.get('database')}")
            return True
        except Exception as e:
            log.error(f"[SQLServer] test_connection falló: {e}")
            return False
