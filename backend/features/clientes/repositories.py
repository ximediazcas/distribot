from sqlalchemy import func

from backend.database.models import Cliente, PedidoVenta, TipoDocumento
from backend.repositories.base_repository import BaseRepository


class ClienteRepository(BaseRepository[Cliente]):
    model = Cliente

    def listar(
        self,
        nombre: str | None,
        numero_documento: str | None,
        activo: bool | None,
        page: int,
        per_page: int = 50,
    ) -> tuple[list[Cliente], int, int]:
        q = self._base_query()
        if activo is not None:
            q = q.filter(Cliente.activo == activo)
        if nombre:
            q = q.filter(Cliente.nombre.ilike(f"%{nombre}%"))
        if numero_documento:
            q = q.filter(Cliente.numero_documento.ilike(f"%{numero_documento}%"))

        total   = q.count()
        items   = q.order_by(Cliente.nombre).offset((page - 1) * per_page).limit(per_page).all()
        activos = self._db.query(func.count(Cliente.id)).filter(
            Cliente.tenant_id == self._tenant_id, Cliente.activo
        ).scalar()
        return items, total, activos

    def contar_activos(self) -> int:
        return self._db.query(func.count(Cliente.id)).filter(
            Cliente.tenant_id == self._tenant_id, Cliente.activo
        ).scalar()

    def get_by_id_activo(self, cliente_id: int) -> Cliente | None:
        return self._base_query().filter(
            Cliente.id == cliente_id, Cliente.activo
        ).first()

    def get_by_documento(self, numero_documento: str, excluir_id: int | None = None) -> Cliente | None:
        q = self._base_query().filter(
            Cliente.numero_documento == numero_documento, Cliente.activo
        )
        if excluir_id is not None:
            q = q.filter(Cliente.id != excluir_id)
        return q.first()

    def get_tipo_documento(self, tipo_documento_id: int) -> TipoDocumento | None:
        return self._db.query(TipoDocumento).filter(
            TipoDocumento.id == tipo_documento_id, TipoDocumento.activo
        ).first()

    def contar_pedidos_activos(self, cliente_id: int) -> int:
        return self._db.query(PedidoVenta).filter(
            PedidoVenta.cliente_id == cliente_id,
            PedidoVenta.tenant_id == self._tenant_id,
            PedidoVenta.estado.in_(["pendiente", "confirmado"]),
        ).count()

    def auditar(
        self,
        usuario_id: int,
        accion: str,
        registro_id: int,
        datos_ant: dict | None = None,
        datos_nue: dict | None = None,
    ) -> None:
        self.audit(usuario_id, accion, "clientes", registro_id, datos_ant, datos_nue)
