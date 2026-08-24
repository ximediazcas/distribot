# DistriBot Normalizer

Pipeline de limpieza de datos para clientes con exports "sucios" (columnas mal nombradas,
fechas en texto, filas de totales, precios con "S/.", etc.).

El agente DistriBot **no se modifica**. El normalizer actúa como capa previa:

```
Archivo crudo (Excel/CSV)
        │
        ▼
  run_normalizer.py
        │  lee fuente
        ▼
  <cliente>_normalizer.py   ← lógica de transformación por cliente
        │  guarda CSV limpio
        ▼
  staging/stock.csv
  staging/entradas.csv
  staging/salidas.csv
  staging/lotes.csv
        │
        ▼
  config.json → "path": "staging/stock.csv"
        │
        ▼
  DistriBotAgent (sin cambios)
```

---

## ¿Cuándo crear un normalizer?

Crea un normalizer si el cliente tiene **3 o más** de estos problemas:

| Problema | Ejemplo |
|---|---|
| Columnas con nombres distintos al esquema | `CODPROD` en vez de `producto_id` |
| Fechas como texto en formato no estándar | `"15/03/2026"` como string |
| Precios con símbolo de moneda | `"S/. 12.50"` |
| Filas de totales mezcladas con datos | Fila con `CODPROD=""` y `STKACT=SUM(...)` |
| Cantidades negativas con semántica propia | Devoluciones en la misma hoja que ventas |
| Fechas de vencimiento en formato abreviado | `"03/26"` → primer día del mes |
| Celdas combinadas (merged cells) | Encabezados que ocupan 2 filas |

Si son 1-2 transformaciones simples, considera usar el `mapping` del `config.json` del agente.

---

## Cómo crear un normalizer nuevo

### 1. Copiar el ejemplo de farmacia

```bash
cp agent/normalizer/examples/farmacia_normalizer.py \
   agent/normalizer/examples/cliente_x_normalizer.py
```

### 2. Renombrar la clase

```python
# cliente_x_normalizer.py
class ClienteXNormalizer(BaseNormalizer):
    SHEET_STOCK    = "Inventario"   # nombre de la hoja en el Excel del cliente
    SHEET_ENTRADAS = "Compras"
    SHEET_SALIDAS  = "Ventas"
    SHEET_LOTES    = "Lotes"        # omitir si no aplica
```

### 3. Sobreescribir los 3 métodos (< 50 líneas cada uno)

Regla de oro: cada método recibe un `pd.DataFrame` crudo y debe retornar
uno con al menos `producto_id` y `cantidad`.

```python
def normalize_stock(self, df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df = df.rename(columns={"COD": "producto_id", "EXIST": "cantidad"})
    df = df[df["producto_id"].notna()]
    df["cantidad"] = pd.to_numeric(df["cantidad"], errors="coerce").fillna(0)
    return df

def normalize_entradas(self, df: pd.DataFrame) -> pd.DataFrame:
    # ... igual de simple
    ...

def normalize_salidas(self, df: pd.DataFrame) -> pd.DataFrame:
    # ... igual de simple
    ...
```

**Helpers disponibles en `BaseNormalizer`:**

| Helper | Uso |
|---|---|
| `self.clean_precio(valor)` | `"S/. 12.50"` → `12.5` |
| `self.parse_fecha_ddmmyyyy(valor)` | `"15/03/2026"` → `Timestamp` |
| `self.parse_fecha_mmyy(valor)` | `"03/26"` → `Timestamp("2026-03-01")` |

### 4. No usar lotes

Si el cliente no tiene hoja de lotes, simplemente no sobreescribas `normalize_lotes`.
El método base hace pass-through y si la hoja no existe en el Excel, se omite con warning.

---

## Conectar con el config.json del agente

Después de crear el normalizer, apunta el `config.json` del agente a `staging/`:

```json
{
  "connector": {
    "type": "csv",
    "path": "staging/stock.csv"
  },
  "tablas": {
    "stock":    { "hoja": "staging/stock.csv",    "modo": "replace" },
    "entradas": { "hoja": "staging/entradas.csv", "modo": "append"  },
    "salidas":  { "hoja": "staging/salidas.csv",  "modo": "append"  },
    "lotes":    { "hoja": "staging/lotes.csv",    "modo": "append"  }
  }
}
```

> `staging/` está en `.gitignore` — los datos del cliente nunca se suben al repo.

---

## Ejecutar

### Una sola vez

```bash
cd agent/
python normalizer/run_normalizer.py \
    --normalizer farmacia \
    --source "C:/Farmawin/export.xlsx" \
    --staging staging/
```

### Modo watch (servicio paralelo al agente)

```bash
python normalizer/run_normalizer.py \
    --normalizer farmacia \
    --source "C:/Farmawin/export.xlsx" \
    --staging staging/ \
    --watch \
    --interval 60
```

`--watch` detecta cambios por `mtime` del archivo y re-normaliza automáticamente.
Detener con `Ctrl+C`.

### Opciones completas

```
--normalizer   Nombre del normalizer (ej: farmacia, ferreteria)     [requerido]
--source       Ruta al archivo crudo del cliente                     [requerido]
--staging      Directorio de salida CSV (default: staging/)
--watch        Monitorear y re-normalizar al detectar cambios
--interval     Segundos entre checks en --watch (default: 30)
--config       JSON de config extra para el normalizer
--log-level    DEBUG | INFO | WARNING | ERROR (default: INFO)
```

---

## Testing: verificar el output antes de conectar al agente

### 1. Validación básica (columnas requeridas)

El normalizer lanza `NormalizerError` si el output no tiene `producto_id` o `cantidad`.
Revisa la salida de consola:

```
2026-03-17 10:00:00  INFO      run_normalizer — stock      | entrada:  523 filas → salida:  520 filas → staging/stock.csv
2026-03-17 10:00:01  INFO      run_normalizer — entradas   | entrada:  148 filas → salida:  145 filas → staging/entradas.csv
2026-03-17 10:00:01  INFO      run_normalizer — salidas    | entrada: 1024 filas → salida:  998 filas → staging/salidas.csv
2026-03-17 10:00:01  INFO      run_normalizer — lotes      | entrada:  200 filas → salida:  200 filas → staging/lotes.csv
```

### 2. Inspección manual

```python
import pandas as pd
df = pd.read_csv("staging/stock.csv")
print(df.dtypes)
print(df.head())
assert df["producto_id"].notna().all(), "Hay producto_id nulos"
assert (df["cantidad"] >= 0).all(), "Hay cantidades negativas"
```

### 3. Señales de alerta

- `entrada: 520 filas → salida: 1 fila` → el renaming de columnas falló
- `NormalizerError: columnas requeridas: ['producto_id']` → el nombre de la columna fuente es distinto
- Fechas todas `NaT` → el formato de fecha no coincide con los parsers del helper

---

## Normalizers disponibles

| Archivo | Industria | Sistemas compatibles |
|---|---|---|
| `examples/farmacia_normalizer.py` | Farmacia / Botica | Farmawin, Excel propio |

Para agregar uno nuevo: copiar `farmacia_normalizer.py`, renombrar clase y sobreescribir métodos.
