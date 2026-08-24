"""
connectors/sheets_connector.py
Conector Google Sheets — lee hojas de cálculo de Google Sheets.

Soporta dos modos:
  1. Hoja pública (sheet_id + gid, sin autenticación)
  2. Hoja privada con Service Account (credentials_json)

Config esperado:
    {
        "type": "sheets",
        "sheet_id": "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms",
        "sheet_name": "Stock",       // nombre de la pestaña (opcional, usa primera si no se especifica)
        "gid": "0",                  // gid de la pestaña (alternativa a sheet_name)
        "skip_rows": 0,
        "mapping": { "NOMBRE": "producto_id", "STOCK": "cantidad" },

        // Opcional — para hojas privadas con Service Account:
        "credentials_json": "C:/ruta/service_account.json"
    }
"""

import logging
import io
import pandas as pd
import requests

from connectors.base import BaseConnector

log = logging.getLogger("DistriBotSheets")

# URL para exportar hoja como CSV (funciona con hojas públicas)
_CSV_EXPORT_URL = "https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"
# URL cuando se usa nombre de pestaña
_CSV_BY_NAME_URL = "https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={sheet_name}"


class SheetsConnector(BaseConnector):
    """
    Lee una hoja de Google Sheets y la retorna como DataFrame normalizado.

    Prioridad de autenticación:
    1. credentials_json (Service Account) — para hojas privadas
    2. Sin auth — solo funciona con hojas compartidas públicamente
    """

    def extract(self) -> pd.DataFrame:
        sheet_id    = self.config.get("sheet_id", "")
        sheet_name  = self.config.get("sheet_name", "")
        gid         = str(self.config.get("gid", "0"))
        skip_rows   = int(self.config.get("skip_rows", 0))
        mapping     = self.config.get("mapping", {})
        creds_path  = self.config.get("credentials_json", "")

        if not sheet_id:
            raise ValueError("sheets connector requiere 'sheet_id'")

        if creds_path:
            df = self._extract_with_service_account(sheet_id, sheet_name, gid, creds_path)
        elif sheet_name:
            url = _CSV_BY_NAME_URL.format(sheet_id=sheet_id, sheet_name=sheet_name)
            df  = self._fetch_csv(url, sheet_name)
        else:
            url = _CSV_EXPORT_URL.format(sheet_id=sheet_id, gid=gid)
            df  = self._fetch_csv(url, gid)

        if skip_rows > 0:
            df = df.iloc[skip_rows:].reset_index(drop=True)

        if df.empty:
            return df

        # Aplicar mapping de columnas (soporta alias pipe-separados: "COL1|COL2": "campo_bd")
        if mapping:
            df = self.apply_mapping(df, mapping)

        # Filtrar filas sub-encabezado (donde la primera columna == nombre de la columna)
        if not df.empty:
            first_col = df.columns[0]
            df = df[df[first_col] != first_col]

        # Filtrar filas con < 2 celdas no vacías (títulos de sección)
        if not df.empty:
            df = df[df.apply(lambda r: r.astype(str).str.strip().ne("").sum() >= 2, axis=1)]

        return df.reset_index(drop=True)

    def _fetch_csv(self, url: str, label: str) -> pd.DataFrame:
        log.info(f"[Sheets] Descargando hoja '{label}' desde Google Sheets...")
        resp = requests.get(url, timeout=30)
        if resp.status_code == 401 or resp.status_code == 403:
            raise PermissionError(
                "Google Sheets: acceso denegado. "
                "Asegúrate de que la hoja esté compartida públicamente o usa credentials_json."
            )
        resp.raise_for_status()
        df = pd.read_csv(io.StringIO(resp.text))
        log.info(f"[Sheets] {len(df)} filas descargadas")
        return df

    def _extract_with_service_account(self, sheet_id: str, sheet_name: str,
                                       gid: str, creds_path: str) -> pd.DataFrame:
        """Lee con Service Account usando gspread (requiere: pip install gspread)."""
        try:
            import gspread
            from google.oauth2.service_account import Credentials
        except ImportError:
            raise ImportError(
                "Para hojas privadas instala: pip install gspread google-auth\n"
                "O usa una hoja pública sin credentials_json."
            )

        scopes = ["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
        creds  = Credentials.from_service_account_file(creds_path, scopes=scopes)
        client = gspread.authorize(creds)
        sh     = client.open_by_key(sheet_id)
        ws     = sh.worksheet(sheet_name) if sheet_name else sh.get_worksheet(int(gid))
        data   = ws.get_all_records()
        log.info(f"[Sheets] {len(data)} filas desde Service Account")
        return pd.DataFrame(data)
