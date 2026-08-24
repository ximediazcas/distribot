"""
backend/middleware/role_guard.py
Dependencias FastAPI para control de acceso por rol.
"""

from fastapi import Depends, HTTPException, status
from backend.api.routes_auth import require_jwt

# ─── Matriz de módulos permitidos por rol ─────────────────────────────────────
# Cada módulo mapea a los endpoints/recursos que protege.
_MODULE_ACCESS: dict[str, set[str]] = {
    "admin":     {"inventario", "almacenes", "ventas", "facturas", "ordenes_compra",
                  "proveedores", "reportes", "config", "chat"},
    "ventas":    {"ventas", "reportes", "chat"},
    "finanzas":  {"facturas", "ordenes_compra", "proveedores", "reportes", "chat"},
    "logistica": {"inventario", "almacenes", "ordenes_compra", "proveedores", "chat"},
    "gerencia":  {"reportes", "chat"},
    "operador":  {"inventario", "almacenes", "chat"},
}


def get_allowed_modules(rol: str) -> set[str]:
    return _MODULE_ACCESS.get(rol, set())


def require_role(*allowed_roles: str):
    """
    Dependency factory: permite el acceso solo si el rol del JWT
    está en la lista de roles permitidos.

    Uso:
        @router.get("/ruta")
        async def endpoint(payload = Depends(require_role("admin", "finanzas"))):
            ...
    """
    def _check(payload: dict = Depends(require_jwt)) -> dict:
        if payload.get("rol") not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Acceso denegado. Se requiere uno de los roles: {', '.join(allowed_roles)}",
            )
        return payload
    return _check


def require_module(module: str):
    """
    Dependency factory: permite el acceso solo si el rol del JWT
    tiene permiso sobre el módulo indicado.

    Uso:
        @router.get("/facturas")
        async def listar_facturas(payload = Depends(require_module("facturas"))):
            ...
    """
    def _check(payload: dict = Depends(require_jwt)) -> dict:
        rol = payload.get("rol", "")
        if module not in get_allowed_modules(rol):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Tu rol '{rol}' no tiene acceso al módulo '{module}'",
            )
        return payload
    return _check
