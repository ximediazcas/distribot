"""
connectors/mysql_connector.py
Conecta a MySQL/MariaDB y ejecuta una query configurada.
Requiere: pip install pymysql

Config esperada:
{
  "connector": "mysql",
  "connector_config": {
    "host": "localhost",
    "port": 3306,
    "database": "distribuidora_db",
    "user": "root",
    "password": "tu_password",
    "query": "SELECT cod_prod AS producto_id, descripcion AS nombre, stock AS cantidad FROM productos WHERE activo = 1",
    "mapping": {}    (opcional: renombrar columnas post-query si la query no puede aliasarlas)
  }
}

NOTA DE SEGURIDAD: Nunca hardcodees el password en config.json si el repo
es público. Usar variable de entorno: "password": "${DB_PASSWORD}"
"""

import logging
import os
import re
import pandas as pd
from connectors.base import BaseConnector

log = logging.getLogger("DistriBotAgent")


class MySQLConnector(BaseConnector):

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
            import pymysql
        except ImportError:
            raise ImportError(
                "pymysql no instalado. Ejecuta: pip install pymysql"
            )

        return pymysql.connect(
            host     = self.config.get("host", "localhost"),
            port     = int(self.config.get("port", 3306)),
            database = self.config["database"],
            user     = self.config["user"],
            password = self._resolve_env(self.config["password"]),
            charset  = "utf8mb4",
            connect_timeout = 10,
        )

    def extract(self) -> pd.DataFrame:
        query   = self.config["query"]
        mapping = self.config.get("mapping", {})

        log.debug(f"[MySQL] Ejecutando query en {self.config.get('database')}")

        conn = self._get_connection()
        try:
            df = pd.read_sql(query, conn)
        finally:
            conn.close()

        df.columns = df.columns.str.strip()

        if mapping:
            df = self.apply_mapping(df, mapping)

        df = df.fillna("").astype(str)
        log.debug(f"[MySQL] {len(df)} filas extraídas")
        return df

    def test_connection(self) -> bool:
        try:
            conn = self._get_connection()
            conn.close()
            log.info(f"[MySQL] Conexión OK → {self.config.get('database')}")
            return True
        except Exception as e:
            log.error(f"[MySQL] test_connection falló: {e}")
            return False