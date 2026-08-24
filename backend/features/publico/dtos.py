"""DTOs de la landing pública.

Estos modelos definen el contrato de un endpoint SIN autenticación, así que
funcionan también como lista blanca: cualquier campo que no esté declarado acá
no puede salir del backend. No agregar id, tenant_id, RUC, email ni plan.
"""

from typing import Optional

from pydantic import BaseModel


class ReferenciaDTO(BaseModel):
    """Cliente que autorizó expresamente la publicación de su nombre comercial."""
    nombre: str
    ciudad: Optional[str] = None


class LandingStatsDTO(BaseModel):
    """Métricas agregadas globales. Nunca desglosadas por tenant."""
    distribuidoras: int
    productos: int


class LandingDTO(BaseModel):
    referencias: list[ReferenciaDTO]
    stats: LandingStatsDTO
