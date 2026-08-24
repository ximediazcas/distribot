"""
connectors/base.py
Interfaz base que todos los conectores deben implementar.
"""

import logging
from abc import ABC, abstractmethod
import pandas as pd

_log = logging.getLogger("DistriBotAgent")


class BaseConnector(ABC):
    """
    Todos los conectores heredan de aquí.
    El agente solo llama extract() — no sabe de dónde viene la data.
    """

    def __init__(self, config: dict):
        """
        config: el bloque "connector_config" del config.json del cliente.
        Cada conector define qué campos espera.
        """
        self.config = config

    @abstractmethod
    def extract(self) -> pd.DataFrame:
        """
        Lee la fuente de datos y retorna un DataFrame normalizado.
        Las columnas ya deben estar renombradas según el mapping.
        """
        raise NotImplementedError

    def test_connection(self) -> bool:
        """
        Verifica que la fuente de datos esté accesible.
        Override opcional — por defecto intenta un extract() de prueba.
        """
        try:
            df = self.extract()
            return df is not None
        except Exception:
            return False

    @staticmethod
    def apply_mapping(df: pd.DataFrame, mapping: dict) -> pd.DataFrame:
        """
        Aplica mapping de columnas con soporte para alias pipe-separados.

        Formato normal:   "COLUMNA":          "campo_bd"
        Con alias:        "COLUMNA|COL|COD":  "campo_bd"

        Para cada campo destino, prueba las alternativas en orden y usa la primera
        que exista en el DataFrame. Registra advertencia para campos no encontrados.
        """
        if not mapping:
            return df

        rename      = {}
        target_cols = list(dict.fromkeys(mapping.values()))  # únicos, orden de inserción
        mapped      = set()

        for src_raw, dest in mapping.items():
            if dest in mapped:
                continue  # ya resuelto por un alias anterior
            for alt in (a.strip() for a in str(src_raw).split("|")):
                if alt in df.columns:
                    rename[alt] = dest
                    mapped.add(dest)
                    break

        if rename:
            df = df.rename(columns=rename)

        missing = [t for t in target_cols if t not in df.columns]
        if missing:
            _log.warning(
                f"Campos no encontrados tras mapping: {missing}. "
                f"Columnas disponibles: {list(df.columns)}"
            )

        return df[[t for t in target_cols if t in df.columns]]

    def __repr__(self):
        return f"{self.__class__.__name__}(config={self.config})"
