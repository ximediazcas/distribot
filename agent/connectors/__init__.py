"""
connectors/__init__.py
Registro central de conectores.
El agente importa get_connector() y no necesita saber qué clases existen.
"""

from connectors.base import BaseConnector
from connectors.excel_connector import ExcelConnector
from connectors.csv_connector import CsvConnector
from connectors.mysql_connector import MySQLConnector
from connectors.sheets_connector import SheetsConnector
from connectors.access_connector import AccessConnector
from connectors.sqlserver_connector import SqlServerConnector
from connectors.sqlite_connector import SqliteConnector

# Registro: nombre en config.json → clase
CONNECTORS: dict[str, type[BaseConnector]] = {
    "excel":     ExcelConnector,
    "csv":       CsvConnector,
    "mysql":     MySQLConnector,
    "sheets":    SheetsConnector,
    "access":    AccessConnector,
    "sqlserver": SqlServerConnector,
    "sqlite":    SqliteConnector,
    # Futuros:
    # "postgresql": PostgreSQLConnector,
}


def get_connector(connector_type: str, connector_config: dict) -> BaseConnector:
    """
    Fábrica de conectores.
    
    Uso en agent.py:
        connector = get_connector("excel", config["connector_config"])
        df = connector.extract()
    """
    cls = CONNECTORS.get(connector_type.lower())
    if cls is None:
        available = ", ".join(CONNECTORS.keys())
        raise ValueError(
            f"Conector '{connector_type}' no existe. "
            f"Disponibles: {available}"
        )
    return cls(connector_config)