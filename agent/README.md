# DistriBot Agent

Agente instalable en la PC del cliente. Sincroniza automáticamente su fuente de datos (Excel, CSV, MySQL, Google Sheets, SQL Server, Access) con el servidor DistriBot.

---

## Instalación rápida (Windows)

1. Compilar el exe: `build.bat` (solo en desarrollo)
2. Editar `usb\config.json` con los datos del cliente
3. Copiar la carpeta `usb\` al USB del cliente
4. En la PC del cliente: ejecutar `instalar.bat` como Administrador

El instalador:
- Copia los archivos a `C:\DistriBot\`
- Crea una tarea programada en Windows con el intervalo definido en `config.json`
- Ejecuta un ciclo de prueba y muestra el resultado

---

## Configuración (`config.json`)

```json
{
    "tenant_id":        "cliente_xyz",
    "api_key":          "dbk_xxxx",
    "api_url":          "https://distribot.onrender.com",
    "interval_minutes": 10,

    "connector": {
        "type":      "excel",
        "path":      "C:/Ruta/al/archivo.xlsx",
        "skip_rows": 0
    },

    "tablas": {
        "stock": {
            "hoja":    "Stock",
            "modo":    "replace",
            "mapping": { "Columna Excel": "campo_bd" }
        },
        "entradas": {
            "hoja":    "Entradas",
            "modo":    "append",
            "mapping": { "Columna Excel": "campo_bd" }
        },
        "salidas": {
            "hoja":    "Salidas",
            "modo":    "append",
            "mapping": { "Columna Excel": "campo_bd" }
        },
        "lotes": {
            "hoja":    "Lotes",
            "modo":    "append",
            "mapping": { "Columna Excel": "campo_bd" }
        }
    }
}
```

`interval_minutes` controla la frecuencia de sync. Se lee del `config.json` y se aplica automáticamente al instalar la tarea de Windows — no hace falta tocar el instalador.

---

## Tablas y campos disponibles

| Tabla | Endpoint | Modo | Campos obligatorios | Campos opcionales |
|-------|----------|------|---------------------|-------------------|
| `stock` | `/api/sync/stock` | `replace` | `producto_id`, `cantidad` | `nombre`, `categoria`, `unidad`, `precio_compra`, `precio_venta` |
| `entradas` | `/api/sync/entradas` | `append` | `producto_id`, `cantidad` | `fecha`, `nombre`, `proveedor`, `precio_unit`, `referencia` |
| `salidas` | `/api/sync/salidas` | `append` | `producto_id`, `cantidad` | `fecha`, `nombre`, `cliente`, `precio_unit`, `referencia` |
| `lotes` | `/api/sync/lotes` | `append` | `producto_id`, `cantidad` | `nombre`, `lote_codigo`, `fecha_venc` |

**Notas:**
- `replace` — reemplaza todo el stock de esa sede en cada sync
- `append` — solo agrega registros nuevos (dedup por `referencia` en entradas/salidas; por `lote_codigo+producto_id` en lotes)
- `referencia` vacía → siempre inserta (riesgo de duplicados en re-sync)
- Lotes sin `lote_codigo` → siempre insertan (sin dedup)
- Si no se usa una tabla, simplemente no incluirla en el JSON

---

## Conectores

### Excel (más común)

```json
"connector": {
    "type":      "excel",
    "path":      "C:/Inv/STOCK %d.%m.%y.xlsx",
    "skip_rows": 0
}
```

`path` soporta patrones de fecha (`strftime`) y glob:

| Patrón | Ejemplo config | Resultado |
|--------|----------------|-----------|
| Fecha dinámica | `stock_%d.%m.%y.xlsx` | `stock_14.03.26.xlsx` |
| Glob | `stock_*.xlsx` | El `.xlsx` modificado más recientemente |

`skip_rows`: filas a saltar antes del encabezado (logos, títulos extra). `0` = encabezado en fila 1.

**Aliases de columna** — cuando el nombre de columna puede variar, sepáralos con `|`:

```json
"mapping": {
    "Cod.Prod|CODIGO|COD":          "producto_id",
    "Stock Actual|STOCK|CANTIDAD":  "cantidad"
}
```

El agente prueba las alternativas en orden y usa la primera que encuentre en el Excel.

### CSV

```json
"connector": {
    "type":      "csv",
    "path":      "C:/exports/stock.csv",
    "delimiter": ";"
}
```

### MySQL

```json
"connector": {
    "type":     "mysql",
    "host":     "localhost",
    "port":     3306,
    "database": "mi_bd",
    "user":     "root",
    "password": "1234"
}
```

Para tablas SQL, definir la query por tabla:

```json
"tablas": {
    "stock": {
        "query":   "SELECT codigo AS producto_id, descripcion AS nombre, stock AS cantidad FROM inventario",
        "modo":    "replace",
        "mapping": {}
    }
}
```

### SQL Server

```json
"connector": {
    "type":     "sqlserver",
    "host":     "192.168.1.10",
    "port":     1433,
    "database": "ERP_PRODUCCION",
    "user":     "distribot_readonly",
    "password": "contraseña"
}
```

Para instancia nombrada: `"host": "SERVIDOR\\\\SQLEXPRESS"` (sin `port`).
Requiere: `pyodbc` + [ODBC Driver 17 for SQL Server](https://docs.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server).

### Microsoft Access

```json
"connector": {
    "type": "access",
    "path": "C:/ERP/datos.mdb"
}
```

Requiere: `pyodbc` + [Access Database Engine 2016](https://www.microsoft.com/en-us/download/details.aspx?id=54920) (misma arquitectura 32/64 bit que Python).

### Google Sheets (hoja pública)

```json
"connector": {
    "type":     "sheets",
    "sheet_id": "1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms"
}
```

La hoja debe estar compartida como "Cualquier persona con el enlace puede ver".

---

## Multi-fuente (varios locales / varios archivos)

Para clientes con múltiples locales, cada uno con su Excel:

```json
{
    "connector": { "type": "excel", "skip_rows": 0 },
    "sources": [
        {
            "label":     "Local Centro",
            "connector": { "path": "C:/Inv/centro_%d.%m.%y.xlsx" },
            "tablas":    { "stock": { "hoja": "Stock", "modo": "replace", "mapping": { ... } } }
        },
        {
            "label":     "Local Norte",
            "connector": { "path": "C:/Inv/norte_%d.%m.%y.xlsx" },
            "tablas":    { "stock": { "hoja": "Stock", "modo": "replace", "mapping": { ... } } }
        }
    ]
}
```

Ver ejemplos completos en `examples/`.

---

## Comandos CLI

```bash
# Ejecutar un ciclo y salir (lo usa la tarea de Windows)
DistriBotAgent.exe --config config.json --once

# Subir archivos históricos de una carpeta entera
DistriBotAgent.exe --config config.json --backfill --dir "C:/Inventarios/"

# Loop manual con intervalo explícito (sin tarea de Windows)
DistriBotAgent.exe --config config.json --interval 15
```

---

## Comportamiento del agente

- **Tarea de Windows** — el instalador crea una tarea que lanza el agente con `--once` cada `interval_minutes` minutos; nunca quedan instancias duplicadas acumuladas
- **Heartbeat** — envía ping al servidor cada ciclo (versión, hostname, último error)
- **Detección de cambios** — solo sincroniza si el archivo cambió (hash SHA256); si no hubo cambios, omite el ciclo sin error
- **Cola local** — si el servidor no responde, el lote fallido se guarda en `agent_queue.json` y se reintenta en el próximo ciclo (máx 5 reintentos)
- **Backoff exponencial** — en errores consecutivos, espera `min(interval × 2^n, 60)` minutos
- **Log persistente** — `distribot_agent.log` en `C:\DistriBot\`
- **Excel abierto** — si el archivo está bloqueado por Excel, omite el ciclo con advertencia y reintenta en el siguiente

---

## Recompilar el exe

Requiere Python 3.11+ con las dependencias instaladas:

```bat
cd agent\
build.bat
```

El resultado queda en `agent\usb\DistriBotAgent.exe`.

---

## Estructura

```
agent/
├── connectors/
│   ├── base.py                ← BaseConnector + apply_mapping() con aliases |
│   ├── csv_connector.py
│   ├── excel_connector.py
│   ├── mysql_connector.py
│   ├── sheets_connector.py
│   ├── access_connector.py    ← Requiere: pyodbc + Access DB Engine
│   └── sqlserver_connector.py ← Requiere: pyodbc + ODBC Driver 17
├── examples/                  ← Configs de ejemplo por conector
├── usb/                       ← Contenido listo para copiar al USB del cliente
│   ├── DistriBotAgent.exe     ← Ejecutable compilado (no editar)
│   ├── config.json            ← Completar con datos del cliente antes de entregar
│   ├── instalar.bat           ← Instalador Windows (doble clic como Admin)
│   ├── INSTALACION_Y_USO.txt  ← Guía rápida para el técnico
│   └── examples/              ← Configs de referencia
├── agent.py                   ← Lógica principal
├── config.template.json       ← Plantilla base del config
├── build.bat                  ← Compilar agent.py → usb\DistriBotAgent.exe
├── distribot.spec             ← Spec de PyInstaller
└── instalar.bat               ← Fuente del instalador (build.bat lo copia a usb\)
```
