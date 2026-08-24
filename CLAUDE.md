# DistriBot — Instrucciones para Claude

## Descripción del proyecto

SaaS vertical de gestión de inventario para distribuidoras peruanas.
Chatbot con IA que responde consultas en lenguaje natural sobre stock, entradas, salidas y reportes.

**Demo:** https://distribot.onrender.com

## Stack

| Capa | Tecnología |
|------|-----------|
| Backend | Python 3.11, FastAPI, SQLAlchemy 2.x |
| Base de datos | PostgreSQL (Supabase, São Paulo) |
| Migraciones | Alembic |
| IA primaria | Claude Haiku 4.5 (`claude-haiku-4-5-20251001`, override con `ANTHROPIC_MODEL`) |
| IA fallback | Groq `llama-3.3-70b-versatile` (automático si falla Anthropic) |
| Auth | bcrypt + PyJWT (HS256), 8h de vigencia |
| Frontend | HTML5 + CSS3 + JavaScript Vanilla ES6 modules — sin build step en runtime |
| Tests | pytest (backend) + Vitest/jsdom (frontend) |
| Lint | ruff (`select = E4, E7, E9, F`, line-length 120) |
| Deploy | Render.com (runtime docker) |
| Agente sync | Python + pandas + openpyxl → .exe (PyInstaller) |

Las llamadas a IA pasan **siempre** por `backend/services/llm_service.py`. Nunca invocar los SDK de Anthropic o Groq directamente desde agentes o features.

## Arquitectura del backend

Código nuevo va en **features verticales**: `backend/features/<nombre>/` con cuatro archivos.

```
dtos.py          # Pydantic: entrada y salida
repositories.py  # acceso a datos (hereda de backend/repositories/base_repository.py)
services.py      # lógica de negocio, sin FastAPI
router.py        # APIRouter: valida → llama servicio → responde
```

Referencia a copiar: `backend/features/pedidos/`.
Features existentes: `analytics, categorias, chat, clientes, compras, comprobantes, credito, crm, finanzas, panels, pedidos, pos, productos, reportes, sunat, super_admin, trazabilidad`.

**Puntos únicos de importación** (no importar del módulo de origen):

```python
from backend.core.dependencies import require_jwt, require_api_key, get_tenant_flexible, \
                                      require_tenant_admin, require_role, require_module, require_quota
from backend.core.responses import ok, fail, PagedResponse
from backend.core.exceptions import ...
```

## Arquitectura de agentes IA

El sistema tiene 4 agentes especializados más un orquestador (`backend/agents/`):

- **Orquestador** — solo `admin`: clasifica intención y delega al agente correcto
- **AgenteComercial** — rol `ventas`: pedidos, stock disponible, cross-selling
- **AgenteFinanciero** — rol `finanzas`: facturas con IGV 18%, pagos, cuentas
- **AgenteLogístico** — rol `logistica`: stock bajo, órdenes de compra, proveedores
- **AgenteAnalítico** — rol `gerencia`: KPIs, reportes, solo lectura, nunca escribe en DB

Endpoint unificado: `POST /api/agents/chat`. Convenciones detalladas en [.claude/rules/agentes-ia.md](.claude/rules/agentes-ia.md).

## Convenciones críticas

- **Multi-tenant**: todos los modelos tienen `tenant_id`. Nunca omitirlo en queries. Un query sin filtro de tenant es un bug de seguridad.
- **Respuestas API**: `{ success: bool, data: any, message: str }` vía `ok()` / `fail()`. Errores con `HTTPException`, nunca `success: false` con HTTP 200.
- **Auth**: JWT en cookie httpOnly o `Authorization: Bearer <token>`. API Key en `x-api-key` + `x-tenant-id`.
- **Endpoints**: RESTful bajo `/api/`. Documentación en `/docs` (requiere `ENABLE_DOCS=true`).
- **Migraciones**: siempre Alembic. Columnas nuevas sobre tablas existentes: `nullable=True`.
- **XSS**: en el frontend, todo dato dinámico dentro de `innerHTML` pasa por `escapeHtml()`. El CI falla el build si no. El guard cubre `frontend/js`, `frontend/pages` y `frontend/legal`.
- **AgenteAnalítico**: solo lectura. Jamás INSERT/UPDATE/DELETE desde ese agente.
- **Planes**: los slugs son `starter`, `comercial`, `professional` y `empresarial`, iguales en JWT, backend y frontend. El gating se hace con `planAlMenos()` de [frontend/js/data/planes.js](frontend/js/data/planes.js) o su gemela `plan_al_menos()` en [backend/services/admin_service.py](backend/services/admin_service.py) — no comparar slugs a mano ni reintroducir `basico`/`pro`.
- **Precios y límites**: los publica [frontend/js/data/planes.js](frontend/js/data/planes.js) como fuente única; la landing los escribe en HTML estático y 49 tests fallan si ambos se desvían.
- **Documentos legales**: viven en `frontend/legal/*.html` y se publican en `/terminos`, `/privacidad`, `/cookies` y `/sla`. Los `.md` de `docs/administrativo/` son stubs — editar el HTML, nunca el `.md`. El contrato fija el orden de prelación entre ellos.

## Lo que NO tocar

- Endpoints de inventario y almacenes existentes (`/api/stock`, `/api/movimientos/*`)
- Sistema de auth JWT actual (`backend/api/routes_auth.py`)
- Agente de sincronización Windows (`agent/`)
- Esquema de tablas actuales de inventario (stock, movimientos, lotes, transferencias)

## Git workflow

Ramas base: **`main`** (producción) y **`develop`** (integración). No existe `master`.
Cada fix o feature va en su propia rama corta, saliendo de `develop`:

```bash
git checkout develop && git pull
git checkout -b fix/descripcion   # o feat/descripcion
# ... cambios ...
git add <archivos>
git commit -m "tipo(scope): descripción"
git push -u origin fix/descripcion
```

- Sincronizar con `git rebase develop`, no con merge.
- **No borrar ramas** (locales ni remotas) sin pedido explícito del usuario.
- El cuerpo del PR va en **ASCII puro, sin tildes** — PowerShell mangla UTF-8 al pasar por `gh`.
- Al terminar, recordar al usuario que puede abrir el PR.

## CI — [.github/workflows/ci.yml](.github/workflows/ci.yml)

Corre en push a cualquier rama y en PR a `main`/`develop`:

| Job | Comando |
|-----|---------|
| `backend-lint` | `ruff check backend/` |
| `backend-tests` | `pytest tests/ -v` (SQLite en memoria + secretos dummy) |
| `frontend-tests` | `npm ci && npm test` en `frontend/` |
| `security-checks` | grep de `innerHTML` con interpolación sin escapar |

## Comandos útiles

```bash
# Servidor local
uvicorn backend.main:app --reload --port 8000

# Migraciones
.venv/Scripts/python.exe -m alembic upgrade head
.venv/Scripts/python.exe -m alembic revision --autogenerate -m "descripcion"

# Tests y lint (antes de cualquier push)
pytest tests/ -q
ruff check backend/
cd frontend && npm test

# Seed de datos de demo
python scripts/seed_demo.py

# Crear tenant + usuario
python scripts/create_tenant.py --tenant cliente_xyz --username admin --password Pass123
```

## Subagentes disponibles

En [.claude/agents/](.claude/agents/): `agente-backend`, `agente-frontend`, `agente-devops`, `agente-seguridad`, `agente-testing`, `agente-ventas`, `agente-legal`.
Cada uno lleva las reglas específicas de su dominio; se invocan pidiéndolos por nombre.

## Próximas features / backlog

- **Borrado de datos de tenant al terminar el contrato** — no existe. Hoy se ejecuta a mano, mientras la Política de Privacidad ya promete eliminarlos dentro de los 30 días siguientes al plazo de gracia. `POST /admin/cleanup` solo borra `auth_logs` y tampoco tiene cron.
- **Tope de CPE en el plan Empresarial** — `planes.js` publica `cpeSunatMes: ILIMITADO` y el contrato dice "ilimitado". Cada comprobante tiene costo variable con el OSE/PSE: es el mismo cheque en blanco que ya se cerró en consultas IA.
- **Proveedor OSE/PSE para SUNAT** — sin contratar, con "SUNAT incluido en todos los planes" ya publicado en la landing y en los Términos. Bloqueante comercial, no técnico: la abstracción `SunatProvider` ya existe y solo tiene `MockProvider`.

Ya hechos (estuvieron en esta lista sin tacharse — verificar antes de "implementarlos" otra vez): cache de `get_ai_context()` con TTL de 5 min en [backend/agents/context_store.py](backend/agents/context_store.py), ventana histórica del contexto IA en 30 días y 15 registros en [backend/database/queries.py](backend/database/queries.py), y `ALLOWED_ORIGINS` fuera del repo con `sync: false`.

---

## Estructura clave

```
backend/
  features/<nombre>/  ← dtos.py, repositories.py, services.py, router.py (código nuevo va aquí)
  core/               ← dependencies, responses, exceptions, config, logging_config, documentos
  agents/             ← Agentes IA (orchestrator + 4 especializados)
  services/           ← transversales: llm_service, ai_service, auth_service, kpi_service, subscription_service
  repositories/       ← base_repository.py
  api/                ← rutas legacy de inventario/auth (routes.py, routes_auth.py, routes_sync.py…)
  database/           ← models.py, queries.py, connection.py
  middleware/         ← role_guard.py, quota_guard.py
  events/             ← event_bus.py, handlers/
  routers/            ← movimientos.py
agent/                ← Agente sync Windows (.exe)
frontend/             ← Frontend vanilla JS (js/, css/, pages/, legal/) + vitest
tests/                ← backend/, frontend/, agents/, events/, features/, repositories/
alembic/versions/     ← Migraciones numeradas
```
