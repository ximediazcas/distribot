"""Lógica de negocio de la landing pública."""

import time

from sqlalchemy.orm import Session

from .dtos import LandingDTO, LandingStatsDTO, ReferenciaDTO
from .repositories import PublicoRepository

# El endpoint es anónimo y comparte el pool de conexiones con los tenants que
# pagan: sin caché, cualquiera puede agotarlo a fuerza de refrescar. Los datos
# cambian en escala de días, así que 5 minutos de desfase son irrelevantes.
# ponytail: caché por proceso; si Render escala a varios workers cada uno
# tendrá el suyo, que es aceptable. Mover a Redis solo si eso deja de serlo.
_TTL_SEGUNDOS = 300
_cache: tuple[float, LandingDTO] | None = None


def invalidar_cache() -> None:
    """Descarta la caché. Pensado para los tests."""
    global _cache
    _cache = None


class PublicoService:
    """Arma el contenido dinámico de la landing a partir de datos reales."""

    def __init__(self, db: Session) -> None:
        self._repo = PublicoRepository(db)

    def get_landing(self) -> LandingDTO:
        """Devuelve referencias con consentimiento y estadísticas agregadas.

        Si ningún tenant autorizó aparecer, ``referencias`` viene vacía: el
        frontend oculta la sección. No se inventan placeholders ni se rellena
        con nombres de ejemplo.

        Returns:
            LandingDTO con las referencias opt-in y los contadores globales.
        """
        global _cache

        ahora = time.monotonic()
        if _cache is not None and ahora - _cache[0] < _TTL_SEGUNDOS:
            return _cache[1]

        referencias = [
            ReferenciaDTO(nombre=nombre, ciudad=ciudad)
            for nombre, ciudad in self._repo.listar_referencias()
        ]
        stats = LandingStatsDTO(
            distribuidoras=self._repo.contar_distribuidoras(),
            productos=self._repo.contar_productos(),
        )
        landing = LandingDTO(referencias=referencias, stats=stats)
        _cache = (ahora, landing)
        return landing
