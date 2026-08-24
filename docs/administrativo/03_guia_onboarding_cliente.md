# GUÍA DE ONBOARDING — DISTRIBOT

**Para el cliente — paso a paso**

> **Nota:** los Pasos 2–5 solo aplican si contrataste la **migración de datos (S/ 300)**,
> en la que el equipo de DistriBot usa el agente de sincronización para cargar tu historial.  
> Si cargas tu inventario desde el panel web (Excel/CSV), omite los Pasos 2–5.

---

## PASO 1: PRIMER INGRESO AL SISTEMA

1. Abre tu navegador y ve a: **https://distribot.onrender.com**
2. Ingresa tu usuario y contraseña (los recibirás en la carta de bienvenida)
3. Si usas el mismo usuario en varias empresas, el sistema te pedirá seleccionar cuál empresa ingresar
4. Al ingresar por primera vez, ve al menú de perfil (esquina superior) y **cambia tu contraseña**

---

## PASO 2: INSTALAR EL AGENTE DE SINCRONIZACIÓN

El agente es un pequeño programa que lee tu inventario y lo sube al sistema automáticamente.

### Requisitos
- Windows 10 / 11
- Python 3.10 o superior instalado
- Acceso a la carpeta donde tienes tus archivos de inventario

### Instalación

```bash
# 1. Descarga el agente (te lo enviamos por correo)
# 2. Descomprime en una carpeta, ejemplo: C:\DistriBot\

# 3. Instala dependencias
pip install -r requirements.txt

# 4. Configura el archivo .env (ver Paso 3)

# 5. Ejecuta el agente
python agent.py
```

### Ejecución automática (recomendado)
Para que el agente corra solo al iniciar Windows:
1. Presiona `Win + R` → escribe `shell:startup` → Enter
2. Crea un acceso directo al script `run_agent.bat` que te proveemos

---

## PASO 3: CONFIGURAR EL ARCHIVO .env

En la carpeta del agente, edita el archivo `.env`:

```env
API_BASE=https://distribot.onrender.com
API_KEY=tu_api_key_aqui          # la recibirás del proveedor
TENANT_ID=tu_empresa_id          # la recibirás del proveedor
SOURCE_TYPE=excel                # excel | csv | mysql | sqlserver | access
SOURCE_PATH=C:\Inventario\stock.xlsx
SYNC_INTERVAL=300                # segundos entre sincronizaciones (300 = 5 min)
```

> 💡 Guarda bien tu API Key. No se puede recuperar — si la pierdes, solicita una nueva al proveedor.

---

## PASO 4: MAPEO DE COLUMNAS

Si tus columnas tienen nombres distintos a los esperados por el sistema, define el mapeo en el archivo `mapping.json`:

```json
{
  "CODIGO|COD": "producto_id",
  "DESCRIPCION|DESC": "nombre",
  "CATEGORIA": "categoria",
  "UNIDAD|UND": "unidad",
  "CANTIDAD|STOCK": "cantidad",
  "STOCK MINIMO|MIN": "stock_min"
}
```

Los nombres a la izquierda del `|` son variantes aceptadas de tu archivo.

---

## PASO 5: VERIFICAR LA SINCRONIZACIÓN

1. Ejecuta el agente y observa los logs en pantalla
2. En el sistema web, ve a **Stock** — deberías ver tus productos
3. El indicador verde en la barra lateral indica que el agente está activo

Si ves un punto amarillo o rojo, revisa que el agente esté ejecutándose en tu PC.

---

## RESOLUCIÓN DE PROBLEMAS FRECUENTES

| Problema | Solución |
|---|---|
| "Error de conexión" al iniciar | Verifica tu internet y que la URL sea correcta |
| "Credenciales incorrectas" | Confirma usuario/contraseña con el proveedor |
| El stock no se actualiza | Verifica que el agente esté corriendo en la PC |
| Los nombres de columnas no se reconocen | Revisa y ajusta el `mapping.json` |
| El agente se cierra solo | Revisa el archivo `agent.log` para ver el error |

---

## CONTACTO DE SOPORTE

📧 [tu_email@dominio.com]
📱 WhatsApp: [+51 9XX XXX XXX]
⏰ Lun–Vie 9:00–18:00 Lima

---

*Versión 1.0 — DistriBot 2026*
