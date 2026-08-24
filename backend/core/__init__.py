"""
backend/core — Infraestructura compartida de DistriBot.

Módulos disponibles:
  config       → settings (variables de entorno centralizadas)
  dependencies → require_jwt, require_role, require_quota, ...
  exceptions   → jerarquía de errores de dominio
  logging_config → setup_logging()
  responses    → ok(), fail(), ApiResponse
"""

from .exceptions import (
    CategoriaNoEncontradoError,
    DatabaseError,
    DistriBotError,
    ProductoNoEncontradoError,
    ProveedorNoEncontradoError,
    SedeNoEncontradaError,
    StockInsuficienteError,
    TransferenciaError,
    ValidationError,
)
from .config import settings
from .responses import ok, fail, ApiResponse, PagedResponse

__all__ = [
    # Excepciones
    "DistriBotError",
    "ValidationError",
    "StockInsuficienteError",
    "ProveedorNoEncontradoError",
    "ProductoNoEncontradoError",
    "CategoriaNoEncontradoError",
    "DatabaseError",
    "SedeNoEncontradaError",
    "TransferenciaError",
    # Config
    "settings",
    # Responses
    "ok",
    "fail",
    "ApiResponse",
    "PagedResponse",
]
