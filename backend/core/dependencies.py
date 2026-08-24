"""
backend/core/dependencies.py
Punto único de importación para todas las dependencias FastAPI del proyecto.

Las features nuevas importan desde aquí, no desde sus módulos de origen:
    from backend.core.dependencies import require_jwt, require_role

No contiene lógica propia — solo re-exporta y documenta el contrato.
"""

# ── Autenticación ──────────────────────────────────────────────────────────────
# require_jwt      → valida JWT desde cookie httpOnly o Bearer header
# require_api_key  → valida x-api-key + x-tenant-id (agente sync)
# get_tenant_flexible → acepta JWT cookie, Bearer o API key (endpoints mixtos)
# require_tenant_admin → require_jwt + rol == "admin"
from backend.api.routes_auth import (
    require_jwt,
    require_api_key,
    get_tenant_flexible,
    require_tenant_admin,
)

# ── Autorización por rol ───────────────────────────────────────────────────────
# require_role("admin", "finanzas") → permite solo esos roles
# require_module("facturas")        → usa la matriz _MODULE_ACCESS
# get_allowed_modules(rol)          → set de módulos permitidos para el rol
from backend.middleware.role_guard import (
    require_role,
    require_module,
    get_allowed_modules,
)

# ── Cuota IA ───────────────────────────────────────────────────────────────────
# require_quota() → 402 si suscripción inactiva, 429 si cuota agotada
from backend.middleware.quota_guard import require_quota

__all__ = [
    # Auth
    "require_jwt",
    "require_api_key",
    "get_tenant_flexible",
    "require_tenant_admin",
    # Roles
    "require_role",
    "require_module",
    "get_allowed_modules",
    # Cuota
    "require_quota",
]
