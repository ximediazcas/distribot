"""
backend/core/responses.py
Helpers para el formato estándar de respuesta API:
    { "success": bool, "data": any, "message": str }

Uso rápido en routers:
    from backend.core.responses import ok, fail

    return ok(data=clientes, message="Clientes obtenidos")
    return fail("Cliente no encontrado")
"""

from typing import Any, Generic, Optional, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


# ── Modelo tipado (opcional, para documentación OpenAPI) ───────────────────────

class ApiResponse(BaseModel, Generic[T]):
    """Modelo Pydantic del contrato estándar de respuesta."""
    success: bool
    data: Optional[T] = None
    message: str = ""


class PagedResponse(BaseModel, Generic[T]):
    """Respuesta paginada estándar."""
    success: bool = True
    message: str = ""
    items: list[T]
    total: int
    page: int
    per_page: int
    pages: int

    model_config = {"arbitrary_types_allowed": True}


# ── Helpers de construcción rápida ─────────────────────────────────────────────

def ok(data: Any = None, message: str = "") -> dict:
    """Respuesta exitosa: { success: True, data: ..., message: ... }"""
    return {"success": True, "data": data, "message": message}


def fail(message: str, data: Any = None) -> dict:
    """Respuesta de error de negocio (no levanta excepción HTTP).
    Para errores HTTP usar HTTPException directamente.
    """
    return {"success": False, "data": data, "message": message}


