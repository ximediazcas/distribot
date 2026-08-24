"""Acceso a datos de la landing pública.

ATENCIÓN: este es el único repositorio del sistema que consulta a través de
todos los tenants, porque alimenta un endpoint sin autenticación. Por eso NO
hereda de ``BaseRepository`` — ese base fuerza un ``tenant_id`` que acá no
existe, y heredarlo daría una falsa sensación de aislamiento.

Reglas que este repositorio debe cumplir siempre:

* Solo devuelve agregados (COUNT) o el par ``(nombre, ciudad)`` de tenants que
  dieron consentimiento expreso.
* Las consultas seleccionan columnas explícitas, nunca la entidad ``Tenant``
  completa: así es imposible que un campo nuevo del modelo se filtre a la web
  pública por accidente.
"""

from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.database.models import Producto, Tenant

# Tope defensivo: el endpoint es público y anónimo, no devolvemos listas sin límite.
_MAX_REFERENCIAS = 50

# Los tenants de demo y de seed no son clientes: publicarlos en la landing
# repetiría el problema que este endpoint vino a resolver (cifras infladas).
# Se identifican por prefijo de id porque el modelo no tiene marca de demo.
# ponytail: filtro por prefijo; si algún día hay más tipos internos, poner una
# columna `es_demo` en tenants y migrar este filtro.
_PREFIJOS_EXCLUIDOS = ("demo", "test_", "seed_")


class PublicoRepository:
    """Consultas de solo lectura para la landing pública."""

    def __init__(self, db: Session) -> None:
        self._db = db

    @staticmethod
    def _excluir_internos():
        """Condiciones que dejan fuera los tenants demo, de test y de seed."""
        return [~Tenant.id.like(f"{p}%") for p in _PREFIJOS_EXCLUIDOS]

    def listar_referencias(self) -> list[tuple[str, str | None]]:
        """Devuelve los tenants que autorizaron aparecer como referencia.

        Requiere ``permite_referencia`` verdadero y ``activo`` verdadero. La
        columna es nullable, y NULL se trata como falso: el opt-in es explícito,
        el silencio nunca autoriza.

        Returns:
            Lista de tuplas ``(nombre, ciudad)``, ordenada por nombre.
        """
        filas = (
            self._db.query(Tenant.nombre, Tenant.ciudad)
            .filter(
                Tenant.permite_referencia.is_(True),
                Tenant.activo.is_(True),
                *self._excluir_internos(),
            )
            .order_by(Tenant.nombre)
            .limit(_MAX_REFERENCIAS)
            .all()
        )
        return [(nombre, ciudad) for nombre, ciudad in filas]

    def contar_distribuidoras(self) -> int:
        """Cantidad de tenants activos reales. Agregado global, sin desglose."""
        return (
            self._db.query(func.count(Tenant.id))
            .filter(Tenant.activo.is_(True), *self._excluir_internos())
            .scalar()
        ) or 0

    def contar_productos(self) -> int:
        """Productos de tenants reales y activos. Agregado global, sin desglose."""
        return (
            self._db.query(func.count(Producto.id))
            .join(Tenant, Producto.tenant_id == Tenant.id)
            .filter(Tenant.activo.is_(True), *self._excluir_internos())
            .scalar()
        ) or 0
