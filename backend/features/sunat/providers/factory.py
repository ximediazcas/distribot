from typing import Type

from backend.features.sunat.providers.base import SunatProvider
from backend.features.sunat.providers.mock import MockProvider


class SunatProviderFactory:
    """
    Resuelve el proveedor concreto por provider_code del tenant.
    Nuevos proveedores se registran aquí sin tocar el servicio.
    """

    _registry: dict[str, Type[SunatProvider]] = {
        "mock": MockProvider,
        # "cloudfy":      CloudfyProvider,    # pendiente implementación
        # "apifact":      ApifactProvider,    # pendiente implementación
        # "facturaplus":  FacturaPlusProvider, # pendiente implementación
    }

    @classmethod
    def get_provider(cls, provider_code: str) -> SunatProvider:
        klass = cls._registry.get(provider_code)
        if klass is None:
            available = ", ".join(cls._registry)
            raise ValueError(
                f"Provider '{provider_code}' no soportado. Disponibles: {available}"
            )
        return klass()

    @classmethod
    def register(cls, code: str, klass: Type[SunatProvider]) -> None:
        cls._registry[code] = klass
