from datetime import datetime

from sqlalchemy import func

from backend.database.models import (
    Cliente,
    Factura,
    FacturaItem,
    OrdenCompra,
    OrdenCompraItem,
    Pago,
    Producto,
    Proveedor,
    ProveedorProducto,
    TipoDocumento,
)
from backend.repositories.base_repository import BaseRepository


# ── Facturas ───────────────────────────────────────────────────────────────────

class FacturasRepository(BaseRepository[Factura]):
    model = Factura

    def listar(
        self,
        estado: str | None,
        cliente_id: int | None,
        fecha_desde: str | None,
        fecha_hasta: str | None,
        page: int,
        per_page: int = 50,
    ) -> tuple[list[Factura], int]:
        q = self._base_query()
        if estado:
            q = q.filter(Factura.estado == estado)
        if cliente_id:
            q = q.filter(Factura.cliente_id == cliente_id)
        if fecha_desde:
            q = q.filter(Factura.fecha >= datetime.fromisoformat(fecha_desde))
        if fecha_hasta:
            q = q.filter(Factura.fecha <= datetime.fromisoformat(fecha_hasta))
        total = q.count()
        items = q.order_by(Factura.fecha.desc()).offset((page - 1) * per_page).limit(per_page).all()
        return items, total

    def get_by_id(self, factura_id: int) -> Factura | None:
        return self._base_query().filter(Factura.id == factura_id).first()

    def get_cliente(self, cliente_id: int) -> Cliente | None:
        """Filtra por tenant: un cliente_id de otro tenant no debe resolver."""
        return self._db.query(Cliente).filter(
            Cliente.id == cliente_id,
            Cliente.tenant_id == self._tenant_id,
        ).first()

    def next_numero(self) -> str:
        count = self._base_query().count()
        return f"F001-{(count + 1):04d}"

    def crear(self, factura: Factura, items_data: list) -> Factura:
        self._db.add(factura)
        self._db.flush()
        for item in items_data:
            self._db.add(FacturaItem(
                tenant_id=self._tenant_id,
                factura_id=factura.id,
                producto=item["producto"],
                cantidad=item["cantidad"],
                precio_unit=item["precio_unit"],
                subtotal=item["subtotal"],
            ))
        self._db.commit()
        self._db.refresh(factura)
        return factura

    def auditar(self, usuario_id: int, accion: str, factura_id: int,
                datos_ant: dict | None = None, datos_nue: dict | None = None) -> None:
        self.audit(usuario_id, accion, "facturas", factura_id, datos_ant, datos_nue)


# ── Pagos ──────────────────────────────────────────────────────────────────────

class PagosRepository(BaseRepository[Pago]):
    model = Pago

    def listar(
        self,
        factura_id: int | None,
        metodo: str | None,
        fecha_desde: str | None,
        fecha_hasta: str | None,
        page: int,
        per_page: int = 50,
    ) -> tuple[list[Pago], int]:
        q = self._base_query()
        if factura_id:
            q = q.filter(Pago.factura_id == factura_id)
        if metodo:
            q = q.filter(Pago.metodo == metodo)
        if fecha_desde:
            q = q.filter(Pago.fecha >= datetime.fromisoformat(fecha_desde))
        if fecha_hasta:
            q = q.filter(Pago.fecha <= datetime.fromisoformat(fecha_hasta))
        total = q.count()
        items = q.order_by(Pago.fecha.desc()).offset((page - 1) * per_page).limit(per_page).all()
        return items, total

    def auditar(self, usuario_id: int, accion: str, pago_id: int,
                datos_nue: dict | None = None) -> None:
        self.audit(usuario_id, accion, "pagos", pago_id, datos_nue=datos_nue)


# ── Órdenes de compra ─────────────────────────────────────────────────────────

class OrdenesRepository(BaseRepository[OrdenCompra]):
    model = OrdenCompra

    def listar(
        self,
        estado: str | None,
        proveedor_id: int | None,
        fecha_desde: str | None,
        fecha_hasta: str | None,
        page: int,
        per_page: int = 50,
    ) -> tuple[list[OrdenCompra], int]:
        q = self._base_query()
        if estado:
            q = q.filter(OrdenCompra.estado == estado)
        if proveedor_id:
            q = q.filter(OrdenCompra.proveedor_id == proveedor_id)
        if fecha_desde:
            q = q.filter(OrdenCompra.fecha_creacion >= datetime.fromisoformat(fecha_desde))
        if fecha_hasta:
            q = q.filter(OrdenCompra.fecha_creacion <= datetime.fromisoformat(fecha_hasta))
        total = q.count()
        items = q.order_by(OrdenCompra.fecha_creacion.desc()).offset((page - 1) * per_page).limit(per_page).all()
        return items, total

    def get_by_id(self, orden_id: int) -> OrdenCompra | None:
        return self._base_query().filter(OrdenCompra.id == orden_id).first()

    def get_proveedor(self, proveedor_id: int) -> Proveedor | None:
        return self._db.query(Proveedor).filter(
            Proveedor.id == proveedor_id,
            Proveedor.tenant_id == self._tenant_id,
            Proveedor.activo,
        ).first()

    def crear(self, orden: OrdenCompra, items_data: list) -> OrdenCompra:
        self._db.add(orden)
        self._db.flush()
        for item in items_data:
            self._db.add(OrdenCompraItem(
                tenant_id=self._tenant_id,
                orden_compra_id=orden.id,
                producto_id=item.get("producto_id"),
                nombre=item["nombre"],
                cantidad=item["cantidad"],
                precio_unit=item["precio_unit"],
                subtotal=item["subtotal"],
            ))
        self._db.commit()
        self._db.refresh(orden)
        return orden

    def reemplazar_items(self, orden: OrdenCompra, items_data: list) -> OrdenCompra:
        """Borra las líneas actuales y escribe las nuevas. Simple y suficiente:
        una orden tiene pocos ítems y no hay referencias externas a las líneas."""
        self._db.query(OrdenCompraItem).filter(
            OrdenCompraItem.tenant_id == self._tenant_id,
            OrdenCompraItem.orden_compra_id == orden.id,
        ).delete(synchronize_session=False)
        for item in items_data:
            self._db.add(OrdenCompraItem(
                tenant_id=self._tenant_id,
                orden_compra_id=orden.id,
                producto_id=item.get("producto_id"),
                nombre=item["nombre"],
                cantidad=item["cantidad"],
                precio_unit=item["precio_unit"],
                subtotal=item["subtotal"],
            ))
        self._db.commit()
        self._db.refresh(orden)
        return orden

    def auditar(self, usuario_id: int, accion: str, orden_id: int,
                datos_ant: dict | None = None, datos_nue: dict | None = None) -> None:
        self.audit(usuario_id, accion, "ordenes_compra", orden_id, datos_ant, datos_nue)


# ── Proveedores ───────────────────────────────────────────────────────────────

class ProveedoresRepository(BaseRepository[Proveedor]):
    model = Proveedor

    def listar(
        self,
        nombre: str | None,
        numero_documento: str | None,
        activo: bool | None,
        page: int,
        per_page: int = 50,
    ) -> tuple[list[Proveedor], int, int]:
        q = self._base_query()
        if activo is not None:
            q = q.filter(Proveedor.activo == activo)
        if nombre:
            q = q.filter(Proveedor.nombre.ilike(f"%{nombre}%"))
        if numero_documento:
            q = q.filter(Proveedor.numero_documento.ilike(f"%{numero_documento}%"))
        total   = q.count()
        items   = q.order_by(Proveedor.nombre).offset((page - 1) * per_page).limit(per_page).all()
        activos = self._db.query(func.count(Proveedor.id)).filter(
            Proveedor.tenant_id == self._tenant_id, Proveedor.activo
        ).scalar()
        return items, total, activos

    def contar_activos(self) -> int:
        return self._db.query(func.count(Proveedor.id)).filter(
            Proveedor.tenant_id == self._tenant_id, Proveedor.activo
        ).scalar()

    def get_by_id_activo(self, proveedor_id: int) -> Proveedor | None:
        return self._base_query().filter(
            Proveedor.id == proveedor_id, Proveedor.activo
        ).first()

    def get_by_id(self, proveedor_id: int) -> Proveedor | None:
        return self._base_query().filter(Proveedor.id == proveedor_id).first()

    def get_by_documento(self, numero_documento: str) -> Proveedor | None:
        return self._base_query().filter(
            Proveedor.numero_documento == numero_documento, Proveedor.activo
        ).first()

    def get_tipo_documento(self, tipo_documento_id: int) -> TipoDocumento | None:
        return self._db.query(TipoDocumento).filter(
            TipoDocumento.id == tipo_documento_id, TipoDocumento.activo
        ).first()

    def listar_productos(self, proveedor_id: int) -> list:
        return (
            self._db.query(ProveedorProducto, Producto)
            .join(Producto, Producto.id == ProveedorProducto.producto_id)
            .filter(
                ProveedorProducto.tenant_id == self._tenant_id,
                ProveedorProducto.proveedor_id == proveedor_id,
            )
            .order_by(Producto.nombre)
            .all()
        )

    def get_vinculo(self, proveedor_id: int, producto_id: int) -> ProveedorProducto | None:
        return self._db.query(ProveedorProducto).filter(
            ProveedorProducto.tenant_id == self._tenant_id,
            ProveedorProducto.proveedor_id == proveedor_id,
            ProveedorProducto.producto_id == producto_id,
        ).first()

    def auditar(self, usuario_id: int, accion: str, proveedor_id: int,
                datos_ant: dict | None = None, datos_nue: dict | None = None) -> None:
        self.audit(usuario_id, accion, "proveedores", proveedor_id, datos_ant, datos_nue)
