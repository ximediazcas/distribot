from backend.database.models import Cliente, PedidoVenta, Producto
from backend.repositories.base_repository import BaseRepository


class PedidoRepository(BaseRepository[PedidoVenta]):
    model = PedidoVenta

    def listar(
        self,
        estado: str | None,
        cliente_id: int | None,
        page: int,
        per_page: int = 50,
    ) -> tuple[list[PedidoVenta], int]:
        q = self._base_query()
        if estado:
            q = q.filter(PedidoVenta.estado == estado)
        if cliente_id:
            q = q.filter(PedidoVenta.cliente_id == cliente_id)
        total = q.count()
        items = q.order_by(PedidoVenta.fecha.desc()).offset((page - 1) * per_page).limit(per_page).all()
        return items, total

    def get_by_id(self, pedido_id: int) -> PedidoVenta | None:
        return self._base_query().filter(PedidoVenta.id == pedido_id).first()

    def get_cliente(self, cliente_id: int) -> Cliente | None:
        return self._db.query(Cliente).filter(
            Cliente.id == cliente_id, Cliente.tenant_id == self._tenant_id
        ).first()

    def get_producto(self, producto_id: int) -> Producto | None:
        return self._db.query(Producto).filter(
            Producto.id == producto_id, Producto.tenant_id == self._tenant_id
        ).first()

    def auditar(
        self,
        usuario_id: int,
        accion: str,
        pedido_id: int,
        datos_ant: dict | None = None,
        datos_nue: dict | None = None,
    ) -> None:
        self.audit(usuario_id, accion, "pedidos_venta", pedido_id, datos_ant, datos_nue)
