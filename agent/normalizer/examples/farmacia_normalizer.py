"""
FarmaciaNormalizer — normalizer concreto para farmacias peruanas.

Casos de datos sucios que maneja:
    Stock   : "CODPROD" → producto_id, "STKACT" → cantidad, precios con "S/."
    Entradas: filas de totales (CODPROD vacío) → descartadas
    Salidas : fechas "DD/MM/YYYY" en texto, devoluciones (cantidad < 0) → descartadas
    Lotes   : "fecha_venc" en formato "MM/YY" → primer día del mes

Uso:
    from examples.farmacia_normalizer import FarmaciaNormalizer
    n = FarmaciaNormalizer()
    n.run("C:/Farmawin/export.xlsx", "staging/")
"""

import logging

import pandas as pd

from normalizer.base_normalizer import BaseNormalizer

logger = logging.getLogger(__name__)


class FarmaciaNormalizer(BaseNormalizer):
    """
    Normalizer para farmacias peruanas con exports de Farmawin u hojas Excel propias.

    Columnas fuente esperadas (el agente acepta variantes por el mapping del config):
        Stock    : CODPROD, DESCPROD, STKACT, PCOMPRA, PVENTA, UM
        Entradas : FECHA, CODPROD, DESCPROD, CANTIDAD, PUNIT, PROVEEDOR, FACTURA
        Salidas  : FECHA, CODPROD, DESCPROD, CANTIDAD, PVENTA, PACIENTE, BOLETA
        Lotes    : CODPROD, DESCPROD, LOTE, CANTLOTE, FECVENC
    """

    # Hojas del Excel de Farmawin
    SHEET_STOCK = "STOCK"
    SHEET_ENTRADAS = "ENTRADAS"
    SHEET_SALIDAS = "SALIDAS"
    SHEET_LOTES = "LOTES"

    # ------------------------------------------------------------------
    # Stock
    # ------------------------------------------------------------------

    def normalize_stock(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        CODPROD → producto_id
        DESCPROD → nombre
        STKACT → cantidad (numérico, vacíos → 0)
        PCOMPRA, PVENTA → float limpiando "S/."
        UM → unidad
        """
        df = df.copy()

        # Renombrar columnas fuente → esquema DistriBot
        col_map = {
            "CODPROD":  "producto_id",
            "DESCPROD": "nombre",
            "STKACT":   "cantidad",
            "PCOMPRA":  "precio_compra",
            "PVENTA":   "precio_venta",
            "UM":       "unidad",
        }
        df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

        # Descartar filas sin producto_id (encabezados repetidos, totales, etc.)
        df = df[df["producto_id"].notna() & (df["producto_id"].astype(str).str.strip() != "")]

        # Cantidad: rellenar vacíos con 0 y convertir a numérico
        df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce").fillna(0)

        # Precios: limpiar "S/." y convertir
        for col in ("precio_compra", "precio_venta"):
            if col in df.columns:
                df[col] = df[col].apply(self.clean_precio)

        # producto_id siempre como string limpio
        df["producto_id"] = df["producto_id"].astype(str).str.strip().str.upper()

        logger.debug("Stock: %d productos después de limpiar.", len(df))
        return df

    # ------------------------------------------------------------------
    # Entradas
    # ------------------------------------------------------------------

    def normalize_entradas(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Descarta filas de totales (CODPROD vacío o con texto "TOTAL").
        Normaliza fechas y precios unitarios.
        """
        df = df.copy()

        col_map = {
            "FECHA":     "fecha",
            "CODPROD":   "producto_id",
            "DESCPROD":  "nombre",
            "CANTIDAD":  "cantidad",
            "PUNIT":     "precio_unit",
            "PROVEEDOR": "proveedor",
            "FACTURA":   "referencia",
        }
        df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

        # Descartar filas de totales: producto_id vacío o contiene "TOTAL"
        mask_valido = (
            df["producto_id"].notna()
            & (df["producto_id"].astype(str).str.strip() != "")
            & (~df["producto_id"].astype(str).str.upper().str.contains("TOTAL"))
        )
        descartadas = (~mask_valido).sum()
        if descartadas:
            logger.info("Entradas: %d filas de totales/encabezados descartadas.", descartadas)
        df = df[mask_valido].copy()

        # Fecha DD/MM/YYYY → datetime
        if "fecha" in df.columns:
            df["fecha"] = df["fecha"].apply(self.parse_fecha_ddmmyyyy)

        # Cantidad y precio
        df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce").fillna(0)
        if "precio_unit" in df.columns:
            df["precio_unit"] = df["precio_unit"].apply(self.clean_precio)

        df["producto_id"] = df["producto_id"].astype(str).str.strip().str.upper()

        return df

    # ------------------------------------------------------------------
    # Salidas
    # ------------------------------------------------------------------

    def normalize_salidas(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Fecha "DD/MM/YYYY" en texto → datetime.
        Descarta devoluciones: filas con cantidad negativa.
        """
        df = df.copy()

        col_map = {
            "FECHA":    "fecha",
            "CODPROD":  "producto_id",
            "DESCPROD": "nombre",
            "CANTIDAD": "cantidad",
            "PVENTA":   "precio_unit",
            "PACIENTE": "cliente",
            "BOLETA":   "referencia",
        }
        df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

        # Descartar filas sin producto
        df = df[df["producto_id"].notna() & (df["producto_id"].astype(str).str.strip() != "")]

        # Fecha DD/MM/YYYY → datetime
        if "fecha" in df.columns:
            df["fecha"] = df["fecha"].apply(self.parse_fecha_ddmmyyyy)

        # Cantidad numérica
        df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce").fillna(0)

        # Descartar devoluciones (cantidad negativa)
        devoluciones = (df["cantidad"] < 0).sum()
        if devoluciones:
            logger.info("Salidas: %d devoluciones (cantidad < 0) descartadas.", devoluciones)
        df = df[df["cantidad"] >= 0].copy()

        if "precio_unit" in df.columns:
            df["precio_unit"] = df["precio_unit"].apply(self.clean_precio)

        df["producto_id"] = df["producto_id"].astype(str).str.strip().str.upper()

        return df

    # ------------------------------------------------------------------
    # Lotes (sobreescribir para parsear "MM/YY")
    # ------------------------------------------------------------------

    def normalize_lotes(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Parsea "FECVENC" en formato "MM/YY" → primer día del mes.
        Requerido por DIGEMID (Ley 29459 — trazabilidad de lotes).
        """
        df = df.copy()

        col_map = {
            "CODPROD":  "producto_id",
            "DESCPROD": "nombre",
            "LOTE":     "lote_codigo",
            "CANTLOTE": "cantidad",
            "FECVENC":  "fecha_venc",
        }
        df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})

        # Descartar filas sin producto
        df = df[df["producto_id"].notna() & (df["producto_id"].astype(str).str.strip() != "")]

        # fecha_venc "MM/YY" → primer día del mes
        if "fecha_venc" in df.columns:
            df["fecha_venc"] = df["fecha_venc"].apply(self.parse_fecha_mmyy)

        if "cantidad" in df.columns:
            df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce").fillna(0)

        df["producto_id"] = df["producto_id"].astype(str).str.strip().str.upper()

        logger.debug("Lotes: %d registros después de normalizar.", len(df))
        return df
