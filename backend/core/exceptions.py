"""Jerarquía de excepciones para DistriBot."""


class DistriBotError(Exception):
    """Excepción base para todos los errores de DistriBot."""

    pass


class ValidationError(DistriBotError):
    """Error de validación de datos."""

    pass


class StockInsuficienteError(ValidationError):
    """No hay stock suficiente para la operación."""

    pass


class ProveedorNoEncontradoError(ValidationError):
    """Proveedor solicitado no existe o no está activo."""

    pass


class ProductoNoEncontradoError(ValidationError):
    """Producto solicitado no existe."""

    pass


class CategoriaNoEncontradoError(ValidationError):
    """Categoría solicitada no existe."""

    pass


class DatabaseError(DistriBotError):
    """Error en la operación de base de datos."""

    pass


class SedeNoEncontradaError(ValidationError):
    """Sede solicitada no existe."""

    pass


class TransferenciaError(ValidationError):
    """Error en operación de transferencia."""

    pass
