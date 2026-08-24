# Guía de Instalación — DistriBotAgent

## ¿Qué es el agente?

El agente es un programa que se instala en la PC del negocio y sincroniza automáticamente el inventario (stock, entradas, salidas) hacia la plataforma DistriBot en la nube. Una vez configurado, trabaja en segundo plano sin intervención.

---

## Requisitos

- Windows 10/11 (64-bit)
- Archivo de inventario accesible desde la PC (Excel, CSV, MySQL, etc.)
- Conexión a internet

---

## Instalación

1. Copia la carpeta `dist/usb/` a la PC del cliente (USB, Google Drive, correo).
2. Edita el archivo `config.json` con los datos del cliente (ver sección siguiente).
3. Ejecuta `DistriBotAgent.exe` una primera vez para verificar la conexión.
4. Configura la ejecución automática (ver **Inicio automático**).

---

## Configuración: `config.json`

```json
{
  "tenant_id": "nombre_negocio",
  "api_key":   "dbk_XXXXXXXXXXXX",
  "api_url":   "https://distribot.onrender.com",
  "connector": {
    "type": "excel",
    "path": "C:/Inventarios/STOCK %d.%m.%y.xlsx",
    "skip_rows": 1
  },
  "tablas": {
    "stock": {
      "hoja":   "STOCK FINAL",
      "modo":   "replace",
      "mapping": {
        "NOMBRE":      "producto_id",
        "STOCK FINAL": "cantidad"
      }
    },
    "entradas": {
      "hoja":   "ENTRADAS",
      "modo":   "append",
      "mapping": {
        "NOMBRE":   "producto_id",
        "CANTIDAD": "cantidad",
        "FECHA":    "fecha"
      }
    },
    "salidas": {
      "hoja":   "SALIDAS",
      "modo":   "append",
      "mapping": {
        "NOMBRE":   "producto_id",
        "CANTIDAD": "cantidad",
        "FECHA":    "fecha"
      }
    }
  },
  "interval_minutes": 10
}
```

### Campos obligatorios

| Campo | Descripción |
|-------|-------------|
| `tenant_id` | ID de la empresa en DistriBot (te lo da el administrador) |
| `api_key` | Clave secreta del agente (generada en el panel admin) |
| `api_url` | URL del servidor: `https://distribot.onrender.com` |
| `connector.type` | Tipo de fuente: `excel`, `csv`, `mysql`, `sheets`, `sqlserver`, `access` |
| `connector.path` | Ruta al archivo o cadena de conexión |

### Patrones de fecha en el nombre del archivo

Si el archivo se llama diferente cada día (ej: `STOCK 12.03.26.xlsx`):

```
"path": "C:/Inventarios/STOCK %d.%m.%y.xlsx"
```

| Patrón | Valor |
|--------|-------|
| `%d` | Día (01–31) |
| `%m` | Mes (01–12) |
| `%y` | Año corto (26) |
| `%Y` | Año largo (2026) |

También se soportan patrones glob: `"path": "C:/Inv/stock_*.xlsx"` (toma el más reciente).

### Alias de columnas

Si el Excel tiene varios nombres posibles para la misma columna, sepáralos con `|`:

```json
"mapping": {
  "NOMBRE|PRODUCTO|DESCRIPCION": "producto_id",
  "STOCK|CANTIDAD FINAL":        "cantidad"
}
```

### Modo de sincronización (`modo`)

| Modo | Comportamiento |
|------|----------------|
| `replace` | Reemplaza todo el stock de la sede en cada sync |
| `append` | Solo inserta registros nuevos (dedup por `referencia`) |

---

## Tipos de conector

### Excel / CSV

```json
"connector": { "type": "excel", "path": "C:/Inv/stock.xlsx", "skip_rows": 1 }
```

`skip_rows`: filas a ignorar al inicio (encabezados extra).

### MySQL / MariaDB

```json
"connector": {
  "type":  "mysql",
  "host":  "localhost",
  "port":  3306,
  "user":  "root",
  "password": "tu_password",
  "database": "tu_bd"
}
```

Más en `agent/examples/config_mysql.json`.

### Google Sheets (pública)

```json
"connector": {
  "type": "sheets",
  "url":  "https://docs.google.com/spreadsheets/d/ID/export?format=csv&gid=0"
}
```

### SQL Server

```json
"connector": {
  "type":   "sqlserver",
  "server": "localhost\\SQLEXPRESS",
  "database": "Inventario",
  "trusted_connection": true
}
```

---

## Múltiples fuentes (multi-source)

Si el inventario está dividido en varios archivos:

```json
{
  "tenant_id": "...",
  "api_key":   "...",
  "api_url":   "...",
  "sources": [
    {
      "connector": { "type": "excel", "path": "C:/Inv/stock_A.xlsx" },
      "tablas": { "stock": { ... } }
    },
    {
      "connector": { "type": "excel", "path": "C:/Inv/stock_B.xlsx" },
      "tablas": { "entradas": { ... } }
    }
  ],
  "interval_minutes": 15
}
```

---

## Ejecución

```
# Sincronización continua (loop cada interval_minutes)
DistriBotAgent.exe --config config.json

# Ejecutar una sola vez y salir
DistriBotAgent.exe --config config.json --once

# Cargar histórico de un directorio
DistriBotAgent.exe --config config.json --backfill --dir "C:/Inv/historico/"
```

---

## Inicio automático (Windows)

### Opción A — Carpeta de inicio

1. Abre `Ejecutar` → `shell:startup`
2. Copia un acceso directo a `DistriBotAgent.exe` con el parámetro `--config config.json`

### Opción B — Tarea programada

```
Nombre: DistriBotAgent
Programa: C:\DistriBot\DistriBotAgent.exe
Argumentos: --config config.json
Iniciar en: C:\DistriBot\
Desencadenador: Al iniciar sesión
```

---

## Errores comunes

| Mensaje | Solución |
|---------|----------|
| `API key inválida` | Verifica `api_key` en `config.json` y que esté activa en el panel admin |
| `Archivo no encontrado` | Verifica la ruta en `connector.path`; usa barras `/` o `\\` |
| `Columna X no mapeada` | Agrega la columna al `mapping` con su nombre exacto del Excel |
| `HTTP 429` | El servidor limitó las peticiones; el agente reintentará automáticamente |
| `Sin internet` | El agente guardará los datos en cola local y los enviará cuando vuelva la conexión |

---

## Logs

Los logs se guardan en la misma carpeta del ejecutable: `distribot_agent.log`.

---

*DistriBot — Gestión de inventario con IA · Soporte: [tu_email@dominio.com]*
