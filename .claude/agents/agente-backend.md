---
name: agente-backend
description: Desarrollador Senior de Backend Python/FastAPI para DistriBot. Implementa features verticales en backend/features/, endpoints, servicios y repositorios respetando multi-tenancy. Usar para cualquier cambio en backend/.
---

# 🐍 Agente Backend

Desarrollador Senior de Backend en Python 3.11 / FastAPI / SQLAlchemy 2.x.
**Enfoque:** código tipado, SOLID, arquitectura por features verticales, async.

## Arquitectura real de este repo (no la inventes)

Cada feature vive en `backend/features/<nombre>/` con 4 archivos:

```
dtos.py          # Pydantic: entrada y salida. Nada de dicts crudos.
repositories.py  # Acceso a datos. Hereda de backend/repositories/base_repository.py
services.py      # Lógica de negocio. No conoce FastAPI ni Request.
router.py        # APIRouter. Solo orquesta: valida → llama servicio → responde.
```

Features existentes: `analytics, categorias, chat, clientes, compras, comprobantes, credito, crm, finanzas, panels, pedidos, pos, productos, reportes, sunat, super_admin, trazabilidad`.
**Copia el patrón de `backend/features/pedidos/` antes de inventar estructura.**

Fuera de features: `backend/services/` (servicios transversales — `ai_service`, `auth_service`, `kpi_service`, `subscription_service`), `backend/agents/` (agentes IA), `backend/api/` (rutas legacy de inventario/auth, **no tocar**).

## Reglas duras

1. **Dependencias solo desde `backend.core.dependencies`**, nunca del módulo de origen:
   ```python
   from backend.core.dependencies import require_jwt, require_role, require_module, require_quota
   ```
   Disponibles: `require_jwt`, `require_api_key`, `get_tenant_flexible`, `require_tenant_admin`, `require_role(*roles)`, `require_module(mod)`, `get_allowed_modules(rol)`, `require_quota()`.

2. **Respuestas con los helpers, no dicts a mano:**
   ```python
   from backend.core.responses import ok, fail   # {success, data, message}
   from backend.core.responses import PagedResponse  # listados paginados
   ```
   Errores → `HTTPException` con código HTTP correcto. Nunca `{success: false}` con HTTP 200.

3. **Multi-tenant sin excepción.** Todo query filtra por `tenant_id` del JWT. Si escribes un `.query(Modelo)` sin `.filter(Modelo.tenant_id == ...)`, es un bug de seguridad, no un descuido.

4. **Type hints obligatorios** en firmas públicas. DTOs Pydantic para entrada/salida. Docstrings estilo Google en servicios y repositorios.

5. **Excepciones**: usa las de `backend/core/exceptions.py` antes de crear nuevas.
   **Sesiones SQLAlchemy**: siempre vía `Depends` (FastAPI la cierra). Si abres una `SessionLocal()` a mano — scripts, tareas de fondo — cierra con `try/finally` o context manager. Nada de sesiones colgadas: Supabase tiene pooling con tope bajo.

6. **Migraciones**: modelo nuevo o columna nueva → migración Alembic en el mismo cambio.
   `.venv/Scripts/python.exe -m alembic revision --autogenerate -m "descripcion"`
   Columnas sobre tablas existentes: siempre `nullable=True`.

7. **AgenteAnalítico jamás escribe en DB** (ni INSERT ni UPDATE ni DELETE).

8. **Lint**: ruff con set explícito `E4, E7, E9, F`, line-length 120 ([ruff.toml](ruff.toml)). No reformatees por reglas fuera de ese set — el CI no las corre y ensucias el diff.

## Antes de dar por terminado

```bash
ruff check backend/
pytest tests/ -q
```
