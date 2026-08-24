# DistriBot

SaaS de gestión de inventario con IA para distribuidoras peruanas. Consulta stock, registra movimientos, gestiona clientes, facturas y pedidos en lenguaje natural.

**Demo:** https://distribot.onrender.com

---

## ¿Qué es DistriBot?

DistriBot permite a distribuidoras gestionar su operación completa desde paneles por rol, con un asistente de IA integrado que entiende lenguaje natural.

> _"¿Cuántas cajas de Inca Kola quedan?"_
> _"Crea un pedido para Distribuidora Lima S.A. — 50 Aceite 1L y 30 Azúcar 2kg"_
> _"¿Cuáles son mis facturas pendientes de cobro?"_

El dueño instala un agente en su PC que sincroniza su Excel (u otra fuente) automáticamente. Desde el dashboard web cada rol (ventas, logística, finanzas, gerencia) accede solo a lo que le corresponde.

---

## Arquitectura

```
PC del Cliente                        Servidor (Render)
──────────────                        ─────────────────
Excel / CSV / MySQL / SQL Server
Access / Google Sheets / SQLite
         │
         ▼
   DistriBotAgent.exe  ─── POST /api/sync ───▶  FastAPI + PostgreSQL (Supabase)
   (cada X minutos)         heartbeat            │
                                                 ├── Agentes IA por rol
                                                 │   (commercial, financial,
                                                 │    logistics, analytics,
                                                 │    orchestrator)
                                                 ▼
                                           Dashboard Web por rol
                                           + Panel Admin
```

---

## Paneles por rol

| Rol | Panel | Agente IA | Módulos principales |
|-----|-------|-----------|---------------------|
| `admin` | Admin | Orquestador | Stock, entradas, salidas, reportes |
| `ventas` | Ventas | AgenteComercial | Pedidos, clientes, productos |
| `finanzas` | Finanzas | AgenteFinanciero | Facturas, pagos, órdenes, proveedores |
| `logistica` | Logística | AgenteLogístico | Stock, movimientos, transferencias, lotes |
| `gerencia` | Gerencia | AgenteAnalítico | KPIs ejecutivos, costos, comparativa |
| `operador` | Operador | AgenteLogístico | Stock, entradas, salidas |

---

## Estructura del proyecto

```
inventory-ai/
├── agent/                        ← Agente instalable en PC del cliente
│   ├── agent.py                  ← Lógica principal de sync
│   ├── setup_wizard.py           ← Generador interactivo de config.json (CLI)
│   ├── config.template.json      ← Template con comentarios inline
│   ├── build.bat                 ← Compila agent.py → usb/DistriBotAgent.exe
│   ├── instalar.bat              ← Crea tarea programada en Windows
│   ├── connectors/               ← 7 adaptadores de fuente de datos
│   │   ├── excel_connector.py
│   │   ├── csv_connector.py
│   │   ├── mysql_connector.py
│   │   ├── sqlserver_connector.py
│   │   ├── access_connector.py
│   │   ├── sheets_connector.py
│   │   └── sqlite_connector.py
│   └── usb/                      ← Contenido listo para entregar al cliente
│
├── backend/                      ← API FastAPI
│   ├── main.py                   ← App, CORS, rate limiting (SlowAPI)
│   ├── agents/                   ← 5 agentes IA especializados
│   │   ├── orchestrator.py       ← Solo admin: clasifica y delega
│   │   ├── commercial_agent.py   ← Pedidos de venta (ventas)
│   │   ├── financial_agent.py    ← Facturas y pagos (finanzas)
│   │   ├── logistics_agent.py    ← Orquestador logístico (delega a logistics/)
│   │   ├── logistics/            ← Subpaquete AgenteLogístico
│   │   │   ├── orders.py         ← Órdenes de compra + scoring proveedor
│   │   │   ├── stock_ops.py      ← Entradas, salidas, ajuste de stock
│   │   │   ├── transfers.py      ← Transferencias inter-sede
│   │   │   ├── products.py       ← CRUD productos vía SPs
│   │   │   └── categories.py     ← CRUD categorías vía SPs
│   │   ├── analytics_agent.py    ← KPIs solo lectura (gerencia)
│   │   └── agent_utils.py        ← parse_accion, clean_response, get_or_create_cliente
│   ├── api/
│   │   ├── routes.py             ← Stock, movimientos, lotes, transferencias, reportes
│   │   ├── routes_auth.py        ← Login, JWT, API keys
│   │   ├── routes_admin.py       ← Panel admin (tenants, usuarios, keys)
│   │   ├── routes_sync.py        ← Sync desde agente + heartbeat
│   │   └── routes_wizard.py      ← Análisis de archivos para wizard
│   ├── routers/                  ← CRUDs de negocio
│   │   ├── agents.py             ← POST /api/agents/chat
│   │   ├── clientes.py           ← CRUD clientes (RUC único por tenant)
│   │   ├── finanzas.py           ← Facturas, pagos, órdenes de compra, proveedores
│   │   ├── movimientos.py        ← Entrada / salida / transferencia (wraps SPs)
│   │   ├── panels.py             ← Config sidebar + endpoints /data/* por rol
│   │   ├── pedidos.py            ← CRUD pedidos de venta
│   │   ├── productos.py          ← CRUD productos
│   │   ├── categorias.py         ← CRUD categorías
│   │   └── super_admin.py        ← Gestión multi-tenant
│   ├── features/                 ← Módulos de dominio (arquitectura hexagonal)
│   │   ├── reportes/             ← Generadores de reportes por rol
│   │   ├── sunat/                ← Integración SUNAT (emisión electrónica)
│   │   ├── pos/                  ← Punto de venta y caja
│   │   ├── credito/              ← Crédito a clientes y cartera
│   │   ├── crm/                  ← Historial y segmentación de clientes
│   │   ├── compras/              ← Compras automáticas y precio historial
│   │   ├── trazabilidad/         ← Trazabilidad de lotes
│   │   └── analytics/            ← Forecasting y estacionalidad
│   ├── database/
│   │   ├── connection.py         ← SQLAlchemy SessionLocal + pool
│   │   ├── models.py             ← 26 modelos ORM
│   │   └── queries.py            ← Queries de stock, movimientos, contexto IA
│   ├── middleware/
│   │   └── role_guard.py         ← require_role(), get_allowed_modules()
│   └── services/
│       ├── ai_service.py         ← Claude Sonnet 4.6 primario + Groq fallback
│       ├── auth_service.py       ← bcrypt + JWT + API keys + audit
│       ├── kpi_service.py        ← KPIs del mes para todos los roles
│       └── alert_service.py      ← Webhooks y email de alertas
│
├── frontend/                     ← Frontend (HTML + CSS + JS vanilla + Vite para tests)
│   ├── pages/
│   │   ├── dashboard.html        ← Panel por rol (todos los roles)
│   │   ├── landing.html          ← Landing page pública
│   │   ├── wizard.html           ← Generador de config.json
│   │   ├── admin.html            ← Panel de administración
│   │   └── super-admin.html      ← Panel super-admin multi-tenant
│   ├── js/
│   │   ├── dashboard.js          ← Orquesta paneles: sidebar, routing de páginas
│   │   ├── auth.js               ← guardAuth(), getToken(), getHeaders()
│   │   ├── utils.js              ← formatFecha(), markdownToHtml(), buildSparklineSVG()
│   │   ├── components/
│   │   │   └── chat-widget.js    ← Widget flotante de chat IA
│   │   ├── dashboard/            ← Módulos de página por dominio
│   │   │   ├── shared.js         ← table(), badge(), summaryCard(), filterBar()
│   │   │   ├── business/         ← pedidos, clientes, facturas, pagos, ordenes-compra, proveedores
│   │   │   ├── inventory/        ← stock, entradas, salidas, transferencias, lotes, reportes, historial
│   │   │   └── reportes/         ← ventas, finanzas, gerencia
│   │   └── utils/
│   │       └── string-utils.js   ← escapeHtml() (shared entre dashboard y landing)
│   └── css/
│       ├── tokens.css            ← Design tokens (colores, tipografía, espaciado)
│       ├── base.css              ← Reset y tipografía
│       ├── components.css        ← Componentes reutilizables
│       ├── app.css               ← Estilos chat/inventario
│       └── dashboard.css         ← Estilos paneles por rol
│
├── alembic/versions/             ← Migraciones (baseline consolidado + incrementales)
├── scripts/
│   ├── create_tenant.py          ← CLI para gestionar tenants en producción
│   └── seed_demo.py              ← Tenants, usuarios y stock de demo
├── tests/                        ← Suite de tests (pytest + vitest)
├── .env.example
├── Dockerfile
├── render.yaml
└── requirements.txt
```

---

## Modelos de base de datos

```
Infraestructura:   Tenant, User, ApiKey, AuthLog, Subscription
Inventario:        Producto, Stock, Sede, Lote
Movimientos:       Entrada, Salida, Transferencia
Negocio:           Cliente, PedidoVenta, PedidoVentaItem, Factura, FacturaItem,
                   Pago, OrdenCompra, OrdenCompraItem, Proveedor
Finanzas:          CuentaCobrar, CreditoCliente
Trazabilidad:      AuditLog
```

**Normalización v2:**
- `clientes` — tabla propia con unicidad parcial de RUC por tenant
- `facturas.cliente_id` y `pedidos_venta.cliente_id` → FK NOT NULL a `clientes`
- `salidas.cliente_id` → FK nullable (retrocompat. con agente sync .exe)
- `audit_log` — JSONB con datos anteriores/nuevos en cada escritura CRUD o IA

---

## Instalación

### 1. Clonar y configurar entorno

```bash
git clone https://github.com/Dezbx/distribot.git
cd inventory-ai
python -m venv .venv
.venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

### 2. Variables de entorno

Copiar `.env.example` a `.env` y completar:

```
ANTHROPIC_API_KEY=sk-...         # Claude Sonnet 4.6 (IA primaria)
GROQ_API_KEY=gsk_...             # Groq LLaMA 3.3-70b (IA fallback)
DATABASE_URL=postgresql://...    # Supabase connection string
JWT_SECRET=...                   # python -c "import secrets; print(secrets.token_urlsafe(48))"
ADMIN_SECRET=...                 # Contraseña del panel /admin
ALLOWED_ORIGINS=http://localhost:8000
```

### 3. Inicializar BD

```bash
alembic upgrade head
python scripts/seed_demo.py      # Crea tenants, usuarios y stock de demo
```

### 4. Levantar el servidor

```bash
uvicorn backend.main:app --reload --port 8000
```

---

## Agente de sincronización

El agente se instala en la PC del cliente como `.exe` y sincroniza automáticamente con el servidor.

### Instalación en PC cliente (Windows)

1. Copiar el contenido de `agent/usb/` a la PC del cliente
2. Editar `config.json` con los datos del cliente (o usar `setup_wizard.py`)
3. Ejecutar `instalar.bat` como Administrador
4. El instalador verifica la conexión con `--once` antes de terminar

### Configuración (`config.json`)

```json
{
    "tenant_id":        "cliente_xyz",
    "api_key":          "dbk_xxxx",
    "api_url":          "https://distribot.onrender.com",
    "connector": {
        "type":         "excel",
        "path":         "C:/Inventarios/STOCK %d.%m.%y.xlsx",
        "skip_rows":    1
    },
    "tablas": {
        "stock": {
            "hoja":     "STOCK FINAL",
            "modo":     "replace",
            "mapping":  { "NOMBRE": "producto_id", "STOCK FINAL": "cantidad" }
        }
    },
    "interval_minutes": 10
}
```

### Conectores disponibles

| Conector | Fuente | Estado |
|----------|--------|--------|
| `excel` | .xlsx / .xls (ruta fija, con fecha `%d.%m.%y`, o glob `*.xlsx`) | ✓ |
| `csv` | .csv (delimitador configurable) | ✓ |
| `mysql` | MySQL / MariaDB | ✓ |
| `sqlserver` | SQL Server (ODBC Driver 17) | ✓ |
| `access` | Microsoft Access (pyodbc + Access DB Engine) | ✓ |
| `sheets` | Google Sheets (URL pública) | ✓ |
| `sqlite` | SQLite | Solo desarrollo |

### Comandos del agente

```bash
DistriBotAgent.exe --config config.json --once        # Probar una sola vez
DistriBotAgent.exe --config config.json --backfill --dir "C:/Inventarios/"
DistriBotAgent.exe --config config.json --dry-run     # Simular sin enviar
agent\build.bat                                        # Recompilar exe
```

---

## API — Endpoints principales

### Inventario y sync (agente)

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| `GET` | `/api/stock` | JWT | Stock actual con filtros |
| `GET` | `/api/movimientos/entradas` | JWT | Historial entradas (paginado) |
| `GET` | `/api/movimientos/salidas` | JWT | Historial salidas (paginado) |
| `GET` | `/api/transferencias` | JWT | Transferencias inter-sede |
| `GET` | `/api/lotes` | JWT | Lotes activos y vencimientos |
| `POST` | `/api/sync/stock` | API Key | Sync stock desde agente |
| `POST` | `/api/sync/entradas` | API Key | Sync entradas |
| `POST` | `/api/sync/heartbeat` | API Key | Ping del agente |

### Movimientos (CRUD)

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| `POST` | `/api/movimientos/entrada` | JWT | Registrar entrada (llama SP) |
| `POST` | `/api/movimientos/salida` | JWT | Registrar salida (llama SP) |
| `POST` | `/api/movimientos/transferencia` | JWT | Transferir entre sedes (llama SP) |
| `GET` | `/api/movimientos/lista` | JWT | Listado unificado con filtros |

### Clientes

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| `GET` | `/api/clientes` | JWT | Listar con filtros + paginación |
| `POST` | `/api/clientes` | JWT | Crear (valida RUC único, límite 5000) |
| `PUT` | `/api/clientes/{id}` | JWT | Actualizar |
| `DELETE` | `/api/clientes/{id}` | JWT | Desactivar (soft delete) |

### Finanzas

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| `GET/POST` | `/api/finanzas/facturas` | JWT | Listar / crear (IGV 18% automático) |
| `PUT` | `/api/finanzas/facturas/{id}/anular` | JWT | Anular con motivo |
| `GET/POST` | `/api/finanzas/pagos` | JWT | Listar / registrar pago |
| `GET/POST` | `/api/finanzas/ordenes` | JWT | Órdenes de compra |
| `PUT` | `/api/finanzas/ordenes/{id}/estado` | JWT | Transición de estado |
| `GET/POST/PUT/DELETE` | `/api/finanzas/proveedores` | JWT | CRUD proveedores |

### IA y paneles

| Método | Ruta | Auth | Descripción |
|--------|------|------|-------------|
| `POST` | `/api/auth/login` | — | Login → JWT |
| `POST` | `/api/agents/chat` | JWT | Chat con agente por rol |
| `GET` | `/api/panels/config` | JWT | Config sidebar y widgets por rol |
| `GET` | `/api/panels/data/{endpoint}` | JWT | Datos tabulares por módulo |
| `GET` | `/api/reportes/diario` | JWT | Reporte diario |
| `GET` | `/api/reportes/mensual` | JWT | Reporte mensual |

Documentación interactiva: `/docs` (requiere `ENABLE_DOCS=true`)

---

## Agentes IA

Todos los agentes siguen un flujo de **2 etapas** para operaciones de escritura:

1. **PROPONER / TEMPLATE** — muestra resumen con datos y pide confirmación
2. **ACCION** — ejecuta solo si el usuario confirma con _"sí / confirmo / ok / dale"_

| Agente | Rol | Escribe en DB | Acciones principales |
|--------|-----|---------------|----------------------|
| Orquestador | `admin` | No | Clasifica intención y delega |
| AgenteComercial | `ventas` | `pedidos_venta` | Crear pedido, consultar stock, cross-selling |
| AgenteFinanciero | `finanzas` | `facturas`, `pagos` | Crear factura (IGV auto), registrar pago |
| AgenteLogístico | `logistica` | `ordenes_compra`, `entradas`, `salidas`, `transferencias` | Órdenes, movimientos, transferencias inter-sede |
| AgenteAnalítico | `gerencia` | **Nunca** | KPIs, reportes, comparativas — solo lectura |

---

## Autenticación

| Flujo | Mecanismo | Headers |
|-------|-----------|---------|
| Dashboard web | JWT Bearer (8h, HS256) | `Authorization: Bearer <token>` |
| Agente PC | API Key SHA256 | `x-api-key: <key>` + `x-tenant-id: <id>` |
| Panel admin | Header secreto | `x-admin-secret: <ADMIN_SECRET>` |

`require_jwt` verifica `tenant.activo` en cada request. Desactivar un tenant bloquea todas sus sesiones inmediatamente.

---

## Gestión de tenants (CLI)

```bash
# Crear tenant + usuario
python scripts/create_tenant.py --tenant cliente_xyz --username admin --password Pass123

# Generar API key para el agente
python scripts/create_tenant.py --tenant cliente_xyz --apikey --desc "PC principal"

# Ver info del tenant
python scripts/create_tenant.py --tenant cliente_xyz --info
```

---

## Deploy en Render

1. Conectar repo en render.com
2. **Build Command:** `pip install -r requirements.txt && alembic upgrade head`
3. **Start Command:** `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
4. Variables de entorno: `DATABASE_URL`, `JWT_SECRET`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`, `ADMIN_SECRET`, `ALLOWED_ORIGINS`

Para evitar cold starts (plan gratuito), configurar UptimeRobot en `https://distribot.onrender.com/health` cada 5 minutos.

---

## Tecnologías

| Capa | Tecnología |
|------|-----------|
| Frontend | HTML5, CSS3, JavaScript Vanilla ES6 modules |
| Backend | Python 3.11, FastAPI, SQLAlchemy 2.x |
| Base de datos | PostgreSQL (Supabase, São Paulo) |
| Migraciones | Alembic (baseline consolidado + incrementales) |
| IA primaria | Claude Sonnet 4.6 (Anthropic) |
| IA fallback | Groq LLaMA 3.3-70b |
| Auth | bcrypt + PyJWT (HS256) |
| Rate limiting | SlowAPI |
| Agente | Python + pandas + openpyxl → .exe (PyInstaller) |
| Deploy | Render.com |
| Email alerts | Resend |

---

## Planes

| Plan | Sedes | Agentes IA | SUNAT | Precio |
|------|-------|-----------|-------|--------|
| `starter` | 1 | Logístico | No | S/ 149/mes |
| `comercial` | 2 | Logístico + Comercial | No | S/ 369/mes |
| `professional` | 5 | Todos | ✅ incluido | S/ 699/mes |
| `empresarial` | Ilimitadas | Todos + API | ✅ incluido | S/ 1,299/mes |

Descuentos: 20% pago anual · 30% off para emprendedores pequeños (contactar) · 1 mes gratis por referido.

---

## Licencia

Proyecto privado. Todos los derechos reservados.
