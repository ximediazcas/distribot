# TECHNICAL_REFERENCE.md

Guía técnica completa para Claude Code y desarrolladores que trabajen en este repositorio.

## Project Overview

**DistriBot** — SaaS multi-tenant de gestión de inventario con chat IA para distribuidoras latinoamericanas (foco inicial: Trujillo, Perú). Las empresas sincronizan su Excel/DB de inventario a la nube y consultan stock, movimientos y reportes vía chatbot en lenguaje natural.

Stack: **Python 3.11 + FastAPI + SQLAlchemy 2.x + PostgreSQL (Supabase, sa-east-1) + Claude Sonnet 4.5 (primario) / Groq LLaMA 3.3-70b (fallback) + Vanilla JS ES6 modules** (sin build step). Deploy en Render.com → `distribot.onrender.com`.

---

## Common Commands

### Servidor local

```bash
.venv\Scripts\activate                          # Windows virtualenv
uvicorn backend.main:app --reload --port 8000   # Dev server
```

Rutas:
- `http://localhost:8000` → Landing page pública
- `http://localhost:8000/app` → Panel autenticado (requiere JWT)
- `http://localhost:8000/login` → Login
- `http://localhost:8000/wizard` → Generador de config.json (requiere JWT)
- `http://localhost:8000/admin?secret=<ADMIN_SECRET>` → Admin
- `http://localhost:8000/docs` → Swagger (requiere `ENABLE_DOCS=true`)

### Migraciones (Alembic)

```bash
alembic upgrade head                              # Aplicar todas las migraciones pendientes
alembic downgrade -1                              # Revertir última migración
alembic current                                   # Revisión actual
alembic revision --autogenerate -m "descripcion"  # Generar nueva migración
```

### Gestión de tenants y usuarios

```bash
python scripts/create_tenant.py --tenant <id> --username admin --password Pass123
python scripts/create_tenant.py --tenant <id> --apikey --desc "PC principal"
python scripts/create_tenant.py --tenant <id> --info
python scripts/create_tenant.py --tenant <id> --rotate-key <key_id>
```

### Compilar agente ejecutable (Windows)

```bash
cd agent/
build.bat   # Compila agent.py → usb/DistriBotAgent.exe via PyInstaller
```

No hay suite de tests ni linter configurado.

---

## Arquitectura

### Frontend routing (`backend/main.py`)

| Ruta | Archivo | Acceso |
|------|---------|--------|
| `GET /` | `landing.html` | Público — landing page de marketing |
| `GET /app` | `index.html` | Protegido — auth guard redirige a `/login` si no hay JWT |
| `GET /login` | `login.html` | Público |
| `GET /wizard` | `wizard.html` | JWT requerido (`guardAuth()` en JS) |
| `GET /admin` | `admin.html` | `?secret=<ADMIN_SECRET>` |
| `GET /static/*` | `chatbot/web/` | Static files mount |

### Backend (`backend/`)

- `main.py` — FastAPI app, CORS, SlowAPI rate limiting (120 req/min global, 5 login/min por IP)
- `api/routes.py` — Endpoints REST principales (requieren JWT)
- `api/routes_auth.py` — `/auth/*` — login 2-step multi-tenant, JWT (8h, HS256), refresh, change-password
- `api/routes_sync.py` — `/api/sync/*` — endpoints del agente (autenticación por API key)
- `api/routes_admin.py` — `/admin/*` — CRUD tenants/users/keys/sedes/proveedores (ADMIN_SECRET)
- `api/routes_wizard.py` — `/api/wizard/*` — análisis de archivos para wizard (JWT, sin DB)
- `api/controllers/chat_controller.py` — `/api/chat` — chat IA con rate limiting por tenant
- `database/models.py` — 14 modelos SQLAlchemy ORM
- `database/queries.py` — Queries ORM paginadas y constructor de contexto IA
- `database/connection.py` — `SessionLocal` + `get_db()` (Session directa) + `db_session()` (context manager `with db_session() as db:` para servicios) + `get_db_dep()` (FastAPI Depends generator)
- `shared.py` — `heartbeat_cache: dict` — estado compartido en memoria entre módulos (evita imports circulares entre `routes_sync` y `routes_admin`)
- `services/ai_service.py` — Claude Sonnet 4.5 primario (`claude-sonnet-4-5-20251001`), Groq LLaMA 3.3-70b fallback; `max_tokens=1000`
- `services/auth_service.py` — JWT, API key SHA256, bcrypt, `check_tenant_active()`
- `services/stock_service.py` — Queries de stock y cálculos KPI
- `services/alert_service.py` — Alertas de stock bajo mínimo (joins con tabla Stock)
- `services/admin_service.py` — CRUD tenants, usuarios, API keys

### Resumen de rutas API

**`routes.py`** (`/api`, JWT requerido):
- `GET /api/stock?nombre=&categoria=&sede_id=` — stock con búsqueda ILIKE
- `GET /api/resumen` — KPIs del dashboard
- `GET /api/sedes` — sedes activas del tenant
- `GET /api/movimientos/entradas?limit=500&offset=0&sede_id=` → `{total, offset, limit, items}`
- `GET /api/movimientos/salidas?limit=500&offset=0&sede_id=`
- `GET /api/lotes?producto_id=&sede_id=&solo_activos=`
- `GET /api/lotes/vencimientos?dias=30`
- `GET /api/transferencias`
- `GET /api/reportes/diario?fecha=` (Plan Pro)
- `GET /api/reportes/mensual?mes=` (Plan Pro)
- `GET /api/stock/{producto_id}/precio-historial`
- `POST /api/chat` — chat IA
- `GET /api/chat/history` — historial de chat

**`routes_wizard.py`** (`/api/wizard`, JWT requerido):
- `POST /api/wizard/detect` — sube CSV/Excel (máx 10 MB) + campo `sheet` opcional. Retorna: `columns`, `preview` (5 filas), `total_rows`, `sheets`, `active_sheet`, `warnings`, `col_types`.

**`routes_sync.py`** (`/api/sync`, API key + header `x-tenant-id`):
- `POST /api/sync/heartbeat` — ping de liveness del agente
- `GET /api/sync/status` — estado del agente (JWT o API key)
- `POST /api/sync/stock` — upsert stock (reemplaza por sede)
- `POST /api/sync/entradas` — append entradas (dedup por referencia)
- `POST /api/sync/salidas` — append salidas (dedup por referencia)
- `POST /api/sync/lotes` — append lotes (dedup por lote_codigo+producto_id)

**`routes_admin.py`** (`/admin`, ADMIN_SECRET):
- CRUD completo: tenants, users, api_keys, sedes, proveedores
- `GET /admin/agents/offline?threshold_hours=1` — dispara `OFFLINE_WEBHOOK_URL`
- Toggle activo/inactivo en todos los recursos

### Autenticación

| Cliente | Auth | Headers |
|---------|------|---------|
| Dashboard | JWT Bearer (8h, HS256) | `Authorization: Bearer <token>` |
| Agente sync | API Key (SHA256) | `x-api-key: <raw_key>` + `x-tenant-id: <tenant_id>` |
| Admin | Query param | `/admin?secret=<ADMIN_SECRET>` |

**Claims JWT:** `{tenant_id, username, user_id, plan, exp, iat}`

**`require_jwt` verifica `tenant.activo` en DB en cada request** — desactivar un tenant bloquea todas sus sesiones inmediatamente (frontend detecta HTTP 403 "suspendida" → alerta + logout).

**Login multi-tenant:** si el username existe en múltiples tenants activos → paso 1 retorna `{requires_tenant: true, tenants: [...]}` → paso 2 envía `tenant_id`.

**Post-login (Paso 3):** tras autenticación exitosa, `login.html` muestra pantalla de bienvenida con opciones "Ir al Panel" (`/app`) o "Configurar Agente" (`/wizard`). Implementado en `js/login.js` → `_showBienvenida()`.

### Planes

| Plan | Sedes | Reportes | Notas |
|------|-------|----------|-------|
| `basico` | 1 | No (banner de upgrade) | Gate en routes_admin + frontend |
| `pro` | 3 | Gráficos completos | Claim `plan` en JWT decodificado por frontend |
| `empresarial` | Ilimitadas | Completo | |

### Multi-tenancy

Todos los modelos tienen `tenant_id`. Todas las queries de servicios filtran por él. El `sede_id` de la API key determina a qué sede sincroniza el agente. `sede_id = NULL` en stock = stock global legacy (pre-multi-sede).

---

## Schema de Base de Datos (14 modelos)

**`backend/database/models.py`**

| Modelo | Tabla | Propósito | Campos clave |
|--------|-------|-----------|--------------|
| `Tenant` | `tenants` | Aislamiento multi-tenant | `id` (PK string), `nombre`, `activo`, `plan` (basico\|pro\|empresarial), `webhook_url`, `alert_email` |
| `Sede` | `sedes` | Sucursal/almacén por tenant | `id`, `tenant_id` FK, `nombre`, `direccion`, `activo` |
| `Producto` | `productos` | Ítem de inventario | `id`, `tenant_id`, `codigo`, `nombre`, `categoria`, `unidad`, `precio_compra` (Float), `precio_venta` (Float), `stock_min`, `activo` |
| `Stock` | `stock` | Inventario actual por sede | `id`, `tenant_id`, `sede_id`, `producto_id`, `cantidad`, `fecha_actualizacion`, `synced_at` |
| `Entrada` | `entradas` | Compra/recepción | `id`, `tenant_id`, `sede_id`, `producto_id`, `cantidad`, `fecha` (DateTime), `proveedor`, `proveedor_id` FK nullable, `precio_unit` (Float), `referencia`, `observacion`, `synced_at` |
| `Salida` | `salidas` | Venta/despacho | Igual que Entrada pero con `cliente` en lugar de `proveedor` |
| `Proveedor` | `proveedores` | Maestro de proveedores | `id`, `tenant_id`, `nombre`, `ruc`, `contacto`, `telefono`, `email`, `activo` |
| `Transferencia` | `transferencias` | Movimientos inter-sede | `id`, `tenant_id`, `sede_origen_id`, `sede_destino_id`, `producto_id`, `cantidad`, `fecha`, `estado` (pendiente\|completada\|cancelada) |
| `Lote` | `lotes` | Trazabilidad de lotes (vencimiento) | `id`, `tenant_id`, `sede_id`, `producto_id`, `entrada_id` FK nullable, `lote_codigo`, `cantidad`, `fecha_venc`, `activo` |
| `ApiKey` | `api_keys` | Auth del agente | `id`, `tenant_id`, `sede_id` nullable, `key_hash` (SHA256), `activa`, `last_used` |
| `User` | `users` | Usuarios del dashboard | `id`, `tenant_id`, `sede_id` nullable, `username`, `password_hash` (bcrypt), `nombre`, `rol` (admin\|operador), `activo`, `last_login` |
| `ChatLog` | `chat_logs` | Historial de chat IA | `id`, `tenant_id`, `user_id`, `username`, `session_id` UUID, `role` (user\|assistant), `content`, `tokens_in`, `tokens_out`, `created_at` |
| `AuthLog` | `auth_logs` | Auditoría de auth | `id`, `timestamp`, `tenant_id`, `tipo` (api_key\|login\|jwt), `resultado` (ok\|fail), `motivo`, `ip`, `user_agent` |
| `PrecioHistorial` | `precio_historial` | Snapshots de precios | `id`, `tenant_id`, `producto_id`, `precio` (Numeric 10,2), `tipo` (compra\|venta), `fecha` |

**Constraints clave:**
- `uq_productos_tenant_codigo` — código único por tenant
- `uq_users_tenant_username` — username único por tenant
- `uq_stock_tenant_sede_producto` — upsert target de stock
- `ix_entradas_tenant_fecha` en `(tenant_id, fecha)` — **usar siempre DateTime directo, nunca `cast(..., Date)`**

**Nota:** columnas `tokens_in`/`tokens_out` de `ChatLog` se agregan via `ADD COLUMN IF NOT EXISTS` en `init_db()` al arrancar (no via migración Alembic).

---

## Frontend (`chatbot/web/`)

HTML/CSS/Vanilla JS ES6 modules puros — sin build step, sin npm, sin bundler. FastAPI sirve los archivos estáticos. `index.html` carga `js/main.js` como `type="module"`.

### Estructura de módulos JS

```
js/
├── main.js              # Entry point — orquestación, exportación CSV ([data-export])
├── config.js            # Constantes: API_BASE, UPGRADE_URL
├── state.js             # Store centralizado: DATA {resumen, stock, entradas, salidas}, sedeId
├── auth.js              # JWT guard, getToken/getHeaders, logout, interceptor fetch (401/403), scheduleTokenRefresh()
├── utils.js             # formatFecha, escHtml, autoResize, buildSparklineSVG
├── login.js             # Flujo de login multi-tenant (2 pasos + pantalla bienvenida)
├── admin.js             # Panel admin (tenants, users, keys)
├── api/
│   ├── client.js        # apiGet / apiPost / apiPatch con headers auth
│   ├── chat.js          # sendMessage (manejo respuestas no-JSON de Render), fetchHistory
│   ├── stock.js         # fetchResumen, fetchStock, fetchSedes, fetchPrecioHistorial
│   ├── movimientos.js   # fetchEntradas, fetchSalidas
│   ├── lotes.js         # fetchLotes, fetchVencimientos
│   ├── transferencias.js # fetchTransferencias, postTransferencia
│   └── sync.js          # fetchAgentStatus
├── components/
│   ├── kpi.js           # showLoadingKPIs, renderKPIs
│   ├── sidebar.js       # initSidebar, initNav, activatePage (dispatches app:page-change)
│   ├── profile.js       # renderUserInfo, initProfile, changePassword
│   ├── agentStatus.js   # pill online/offline + banner de error en topbar
│   ├── onboarding.js    # Wizard 3 pasos cuando el agente nunca se conectó
│   └── cmdPalette.js    # Ctrl+K — búsqueda de stock + card detalle + sparkline de precios
└── pages/
    ├── chat.js          # initChat, handleSend, appendMsg, indicador de typing
    ├── stock.js         # renderStockTable, poblarCategorias, initStockFilters
    ├── movimientos.js   # renderEntradasTable, renderSalidasTable, initMovimientosFilters
    ├── lotes.js         # Trazabilidad de lotes + alertas de vencimiento
    ├── transferencias.js # UI de transferencias inter-sede
    ├── reportes.js      # Chart.js (bar/doughnut), gate Plan Pro + banner upgrade
    ├── historial.js     # Historial de chat con separadores de fecha
    └── wizard.js        # Generador de config.json en 3 pasos (JWT required)
```

`auth.js` intercepta `window.fetch` globalmente para 401 (logout) y 403 "suspendida" (alerta + logout). `activatePage()` despacha `CustomEvent("app:page-change")` — `reportes.js` escucha para el banner Pro.

### Design System del Frontend

**Siempre aplicar al crear o modificar cualquier archivo frontend (`*.html`, `*.css`, `*.js` con UI).**

**Fonts** (siempre importar — nunca usar Inter, Roboto, Arial ni fuentes del sistema):
```html
<link href="https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Mono:ital,wght@0,300;0,400;1,300&family=Instrument+Sans:ital,wght@0,400;0,500;1,400&display=swap" rel="stylesheet">
```
- `Syne` — display/títulos
- `Instrument Sans` — body text
- `DM Mono` — datos, código, burbujas de chat

**CSS Variables** (usar exclusivamente — sin colores hardcodeados):
```css
--bg: #080c12;        --bg-2: #0d1520;      --bg-3: #111c2e;
--surface: #0f1e33;   --border: rgba(99,155,255,.10);
--accent: #3b82f6;    --accent-2: #06d6a0;
--text: #e8edf5;      --text-2: #7a90b0;    --text-3: #3d5270;
```

**Reglas de estilo:**
- Estética dark fintech — nunca fondos sólidos planos; usar gradientes sutiles, textura noise o patrones geométricos
- Efectos de profundidad: `backdrop-filter`, sombras con color accent, bordes con opacidad
- Animaciones de entrada con `animation-delay` escalonado; CSS-first para transiciones
- Microinteracciones de hover sutiles (bordes, glows, transforms)
- Sin gradientes genéricos morado/blanco; sin layouts aburridos y simétricos
- Todos los estilos en archivos CSS — la lógica de `js/pages/chat.js` nunca se toca por razones estéticas

---

## Servicio IA (`backend/services/ai_service.py`)

### Modelo y fallback

- **Primario:** Claude Sonnet 4.5 (`claude-sonnet-4-5-20251001`) — si `ANTHROPIC_API_KEY` está configurada
- **Fallback:** Groq LLaMA 3.3-70b — si no hay Anthropic key o es placeholder (termina en `"..."`)
- `max_tokens=1000` — límite duro, no aumentar sin aprobación explícita

### Contexto de inventario (`get_ai_context` en `queries.py`)

El contexto que recibe el modelo incluye 6 secciones:

1. **STOCK ACTUAL** — todos los productos con `precio_compra`, `precio_venta`, estado BAJO MINIMO/OK
   - Fallback automático sin columnas de precio si la migración no fue aplicada en producción
2. **RESUMEN DIARIO ENTRADAS** — totales por día de los últimos 60 días
3. **DETALLE ENTRADAS RECIENTES** — últimos 30 registros individuales con producto, proveedor, precios
4. **RESUMEN DIARIO SALIDAS** — totales por día de los últimos 60 días
5. **DETALLE SALIDAS RECIENTES** — últimos 30 registros individuales con producto, cliente, precios
6. **LOTES CON FECHA DE VENCIMIENTO** — próximos 30 lotes activos ordenados por `fecha_venc ASC`

**Notas críticas:**
- Cada query es independiente — fallo de una no afecta las otras (`_query_safe()` + `db.rollback()`)
- `precio_unit::NUMERIC` cast obligatorio — en producción `precio_unit` es `float8`, `ROUND(float8, int)` no existe en PostgreSQL
- Errores de contexto se loguean como `[ctx:stock]`, `[ctx:entradas]`, etc. en logs de Render

### Rate limiting del chat

- `CHAT_LIMIT_PER_HOUR` (default: 50 mensajes/hora/tenant) — en memoria
- `CHAT_MONTHLY_LIMIT` (default: 500 mensajes/mes/tenant) — consulta `ChatLog` en DB
- Ambos retornan HTTP 429 con mensaje descriptivo

### Manejo de errores en frontend (`chat.js`)

- `fetch` falla (sin red) → "Sin conexión con el servidor"
- `res.json()` falla (servidor devuelve HTML — Render durmiendo) → "El servicio está iniciando (código XXX)"
- `!res.ok` con JSON → muestra `data.detail` del backend

---

## Agente de Sync (`agent/`)

Corre como `.exe` de Windows (PyInstaller) en la PC del cliente. Empuja a `/api/sync/*` con API key.

### Características clave

- `resolve_path()` — soporta patrones strftime (`%d.%m.%y`) **y** glob (`stock_*.xlsx`)
- `apply_mapping()` — aliases separados por pipe: `"CODIGO|COD": "producto_id"`
- `header_keyword` — auto-detección de fila de encabezado variable (útil para ERPs como SICOVI)
- `remote_config_url` — descarga config actualizado desde URL sin tocar la PC del cliente
- Inyección automática de `fecha` — si entradas/salidas no tienen columna fecha, inyecta fecha de hoy
- `--backfill --dir` — sube directorio histórico, inyectando fecha desde nombre de archivo
- `--dry-run` — procesa sin enviar a API; valida campos y tipos; imprime reporte por tabla
- `--once` — ejecuta un ciclo único (útil para probar)
- Cola local de fallos — batches fallidos en `agent_queue.json`, reintentos con backoff exponencial (máx 5)
- Detección de cambios — hash SHA256 de archivos; omite sync si no hubo cambios
- Tamaño de batch: 100 registros por POST
- `interval_minutes` — frecuencia configurable por cliente
- Heartbeat por ciclo — envía versión, hostname, último error al servidor

### Conectores (7 tipos)

| Conector | Tipo | Requisitos |
|----------|------|-----------|
| `excel` | `.xlsx` / `.xls` | openpyxl |
| `csv` | `.csv` | pandas, delimitador configurable |
| `mysql` | MySQL / MariaDB | `pymysql` (instalar por separado) |
| `sqlserver` | SQL Server | ODBC Driver 17 |
| `access` | Microsoft Access | pyodbc + Access DB Engine |
| `sheets` | Google Sheets | Solo hojas públicas (URL pública) |
| `sqlite` | SQLite | Solo desarrollo/testing |

### Tablas de configuración (`tablas`) — 4 endpoints

| Tabla | Endpoint | Modo | Campos obligatorios | Campos opcionales |
|-------|----------|------|---------------------|-------------------|
| `stock` | `POST /api/sync/stock` | `replace` (reemplaza por sede) | `producto_id`, `cantidad` | `nombre`, `categoria`, `unidad`, `precio_compra`, `precio_venta` |
| `entradas` | `POST /api/sync/entradas` | `append` (dedup por `referencia`) | `producto_id`, `cantidad` | `fecha`, `nombre`, `proveedor`, `precio_unit`, `referencia` |
| `salidas` | `POST /api/sync/salidas` | `append` (dedup por `referencia`) | `producto_id`, `cantidad` | `fecha`, `nombre`, `cliente`, `precio_unit`, `referencia` |
| `lotes` | `POST /api/sync/lotes` | `append` (dedup por `lote_codigo+producto_id`) | `producto_id`, `cantidad` | `nombre`, `lote_codigo`, `fecha_venc` |

### Templates de industria (`agent/templates/`)

Configs base listos para editar, organizados por industria:

| Industria | Excel | MySQL |
|-----------|-------|-------|
| `distribuidora` | ✓ | ✓ |
| `farmacia` | ✓ | ✓ |
| `ferreteria` | ✓ | ✓ |
| `restaurante` | ✓ | ✓ |
| `sicovi` | ✓ (con `header_keyword`) | — |

### Normalizer (`agent/normalizer/`)

Módulo ETL opcional para clientes con data sucia. Patrón: script Python por cliente que limpia/transforma y guarda en `agent/staging/`; el agente lee desde ahí.

- `base_normalizer.py` — clase base abstracta
- `run_normalizer.py` — runner CLI
- **Estado:** infraestructura creada, no integrada al flujo principal del agente. Requiere implementación por cliente.

---

## Constraints Críticos

### Fecha/hora en entradas y salidas

`Entrada.fecha` y `Salida.fecha` son `DateTime` completos (no `Date`). Al filtrar por fechas:

```python
# CORRECTO — usa el índice ix_entradas_tenant_fecha
Entrada.fecha >= datetime(2026, 3, 1)
Entrada.fecha <= datetime(2026, 3, 31, 23, 59, 59, 999999)

# INCORRECTO — aplica función, bloquea el índice
cast(Entrada.fecha, Date) >= "2026-03-01"
```

Los helpers `_dt_start(s)` y `_dt_end(s)` en `queries.py` encapsulan este patrón.

### Protecciones de costo IA (post-incidente de $82k con proveedor anterior)

- `max_tokens=1000` hard cap en `ai_service.py` — **no aumentar sin aprobación explícita**
- Rate limits por tenant en chat (en memoria + DB): 50 msg/hora, 500 msg/mes
- `tokens_in`/`tokens_out` logueados en `ChatLog` por cada llamada IA
- Claude es primario; Groq es fallback

### Patrón de dedup en sync

- **Stock:** `INSERT … ON CONFLICT DO UPDATE` (upsert por tenant+sede+producto)
- **Entradas/Salidas:** insertar solo si no existe `(tenant_id, fecha, producto_id, referencia)` — si `referencia` está vacío, siempre inserta (riesgo conocido de duplicados en re-sync)
- **Lotes:** dedup por `(lote_codigo, producto_id)` cuando lote_codigo no está vacío

### Precios

Siempre en soles peruanos (S/), almacenados como `Numeric(10, 2)` en `PrecioHistorial`. El prompt del sistema IA fuerza S/. **Nunca usar `ROUND(float8, int)` en PostgreSQL** — hacer cast a `::NUMERIC` primero.

---

## Variables de Entorno

Requeridas en `.env` (nunca commitear):

```
ANTHROPIC_API_KEY=sk-...         # Claude (IA primaria)
GROQ_API_KEY=gsk_...             # Groq LLaMA (IA fallback)
DATABASE_URL=postgresql://...    # Supabase Session Pooler (aws-1-sa-east-1.pooler.supabase.com:5432)
JWT_SECRET=...                   # python -c "import secrets; print(secrets.token_urlsafe(48))"
ADMIN_SECRET=...                 # Protege /admin (query param ?secret=...)
ALLOWED_ORIGINS=http://localhost:8000
```

Opcionales:
```
ENABLE_DOCS=true                 # Habilita /docs (Swagger)
OFFLINE_WEBHOOK_URL=...          # Webhook cuando agentes se van offline
CHAT_LIMIT_PER_HOUR=50          # Cap horario de chat por tenant
CHAT_MONTHLY_LIMIT=500          # Cap mensual de chat por tenant
SYNC_HOURLY_LIMIT=200           # Cap horario de syncs por tenant (stock/entradas/salidas/lotes)
CLEANUP_AUTH_LOGS_DAYS=365      # Retención de auth_logs (default 365)
CLEANUP_PRECIO_HIST_DAYS=90     # Retención de precio_historial (default 90)
RESEND_API_KEY=re_...            # Alertas email via Resend (3k emails/mes gratis)
RESEND_FROM=DistriBot <alerts@tudominio.com>
```

---

## Historial de Migraciones (8 fases)

| Archivo | Fase | Cambios |
|---------|------|---------|
| `d975c65b5633_initial_schema.py` | Initial | Crear todas las tablas base |
| `a1b2c3d4e5f6_phase0_datetime_and_rol.py` | Phase 0 | `Entrada.fecha`/`Salida.fecha` como DateTime; `User.rol` (admin\|operador) |
| `b2c3d4e5f6a1_phase1_sedes.py` | Phase 1 | Tabla `Sede`; `sede_id` en Stock, Entrada, Salida |
| `c3d4e5f6a7b8_phase2_lotes.py` | Phase 2 | Tabla `Lote` con vencimiento |
| `d4e5f6a7b8c9_phase3_proveedores_transferencias.py` | Phase 3 | Tablas `Proveedor`, `Transferencia` |
| `e5f6a7b8c9d0_phase4_webhook_precio_historial.py` | Phase 4 | `Tenant.webhook_url`, `Tenant.last_webhook_sent_at`, tabla `PrecioHistorial` |
| `f6a7b8c9d0e1_phase5_indexes_cleanup.py` | Phase 5 | 9 índices de performance |
| `g7h8i9j0k1l2_phase6_alert_email.py` | Phase 6 | `Tenant.alert_email` para alertas de stock |

**Índices aplicados (phase5):**
- `ix_entradas_tenant_fecha`, `ix_entradas_producto`
- `ix_salidas_tenant_fecha`, `ix_salidas_producto`
- `ix_productos_tenant`, `ix_lotes_tenant_fecha_venc`
- `ix_precio_hist_tenant_prod_fecha`, `ix_auth_logs_timestamp`, `ix_transferencias_tenant_fecha`

---

## Estado Actual (Marzo 2026)

**Tenant en producción:** `distribuidora_leo`

### Completado

- Multi-tenant con aislamiento completo por `tenant_id`; multi-sede con FK en todas las tablas de movimientos
- Agente PC con 7 conectores (excel, csv, mysql, sheets, sqlite, sqlserver, access), backfill, mapeo pipe-alias, cola local de fallos, `--dry-run`, `--once`
- Header auto-detect (`header_keyword`) para ERPs con encabezados variables
- Remote config (`remote_config_url`) para actualizar config sin visitar la PC del cliente
- Templates de industria: distribuidora, farmacia, ferretería, restaurante, SICOVI
- JWT 8h + API key SHA256 + rate limiting + audit log
- Planes básico/pro/empresarial con gates en sedes y reportes
- Bloqueo inmediato de sesión al desactivar tenant (check por request en DB)
- Panel admin: CRUD completo + toggle password + reveal API key (mostrada una vez) + monitor de agente offline + dashboard de costos IA
- Lotes con alertas de vencimiento; proveedores y transferencias en DB y UI
- Wizard generador de config.json v2 — multi-conector, Excel multi-hoja, acumulación de tablas, preview JSON, descarga `config.json`
- Frontend ES6 modular (refactor desde `chat.js` monolítico)
- Landing page (`GET /`) como punto de entrada público; `/app` panel autenticado
- Post-login paso 3 — pantalla de bienvenida con opciones "Ir al Panel" o "Configurar Agente"
- Onboarding wizard modal (3 pasos cuando el agente nunca se conectó)
- Pastilla de estado del agente en topbar (online/offline + tiempo último sync)
- Command palette Ctrl+K (búsqueda global de stock + card detalle + sparkline de precios)
- Exportación CSV para stock, entradas, salidas
- Price history sparkline via `/api/stock/{id}/precio-historial`
- PWA manifest + Service Worker (`sw.js`) — cache-first para estáticos, bypass para /api /auth /admin
- Transferencias UI + `POST /api/transferencias`
- Lotes UI + `POST /api/lotes` + `PATCH /api/lotes/{id}`
- Reportes valor monetario con `valor_total` en S/ por fila y totales
- Email alerts por tenant vía Resend (`alert_email` en panel admin)
- Security hardening: `JWT_SECRET` y `ADMIN_SECRET` crashean en startup si no están configurados; rate limit en login (deque + TTL, sin memory leak) para `/auth/login` y `/admin/login`; `Message.content` limitado a 4000 chars
- Rate limiting sync: `/api/sync/{stock,entradas,salidas,lotes}` limitan a `SYNC_HOURLY_LIMIT` (default 200) syncs/hora por tenant con deque en memoria
- Performance: `list_tenants` usa 1 query con subqueries (antes N+1); `sync_status` usa 3 queries (antes 6); `get_tenant_detail` usa 2 queries para stats (antes 4); `admin_service` migrado a `with db_session() as db:` eliminando 12 bloques try/finally redundantes
- `get_ai_context` dividida en sub-funciones: `_ctx_stock`, `_ctx_entradas`, `_ctx_salidas`, `_ctx_lotes` — cada sección testeable por separado
- Logs sanitizados: username no se loguea en operaciones de auth (solo `user_id` y `tenant_id`)
- Defensa contra prompt injection (3 capas): `sql_prompt.txt`, SYSTEM_PROMPT en `ai_service.py`, validación en código de `query_generator.py`
- Contexto IA robusto (`get_ai_context`): queries independientes, fallback automático de stock sin columnas de precio, cast `::NUMERIC`, resumen diario 60 días

### Pendientes / Próximas features

- **Datos de contacto oficiales** — reemplazar en `landing.html` y docs administrativos (`02_carta_bienvenida.md`, `03_guia_onboarding_cliente.md`, `06_politica_privacidad.md`, `07_sla_terminos_servicio.md`) por correo oficial y WhatsApp business de DistriBot
- **Integración del normalizer** — conectar `agent/normalizer/` al flujo del agente como paso ETL opcional antes del sync; actualmente solo es infraestructura
- **Tests automatizados** — cero tests en el proyecto; prioridad: auth, sync dedup, aislamiento multi-tenant
- **CI/CD** — configurar `.github/workflows/` para lint + tests en PRs
