from datetime import datetime

from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from backend.database.models import (
    AuditLog, Categoria, Cliente, Factura, OrdenCompra, Pago,
    PedidoVenta, Producto, Proveedor, Stock, Tenant, User,
)
from backend.services.subscription_service import SubscriptionService


def _fmt(v):
    """Convierte valores no-JSON-serializables a str/float."""
    if v is None:
        return None
    if hasattr(v, "isoformat"):
        return v.isoformat()
    try:
        return float(v)
    except (TypeError, ValueError):
        return str(v)


# ── PanelDataRepository ────────────────────────────────────────────────────────

class PanelDataRepository:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._db  = db
        self._tid = tenant_id

    def get_pedidos(self) -> list[dict]:
        rows = (
            self._db.query(PedidoVenta)
            .filter(PedidoVenta.tenant_id == self._tid)
            .order_by(PedidoVenta.fecha.desc())
            .limit(100)
            .all()
        )
        return [
            {
                "id":     r.id,
                "cliente": r.cliente.nombre if r.cliente else "—",
                "total":  _fmt(r.total),
                "estado": r.estado,
                "fecha":  _fmt(r.fecha),
                "items":  r.items or [],
            }
            for r in rows
        ]

    def get_clientes(self) -> list[dict]:
        rows = (
            self._db.query(
                Cliente,
                func.count(PedidoVenta.id).label("n_pedidos"),
                func.coalesce(func.sum(PedidoVenta.total), 0).label("total_compras"),
            )
            .outerjoin(
                PedidoVenta,
                (PedidoVenta.cliente_id == Cliente.id) & (PedidoVenta.tenant_id == self._tid),
            )
            .filter(Cliente.tenant_id == self._tid, Cliente.activo)
            .group_by(Cliente.id)
            .order_by(func.coalesce(func.sum(PedidoVenta.total), 0).desc())
            .limit(100)
            .all()
        )
        return [
            {
                "id":               r.Cliente.id,
                "cliente":          r.Cliente.nombre,
                "numero_documento": r.Cliente.numero_documento,
                "n_pedidos":        r.n_pedidos,
                "total_compras":    _fmt(r.total_compras),
            }
            for r in rows
        ]

    def get_productos(self) -> list[dict]:
        rows = (
            self._db.query(
                Producto.nombre,
                Categoria.nombre.label("categoria"),
                Producto.precio_venta,
                Producto.unidad,
                func.coalesce(func.sum(Stock.cantidad), 0).label("stock"),
            )
            .outerjoin(Categoria, Categoria.id == Producto.categoria_id)
            .outerjoin(
                Stock,
                (Stock.producto_id == Producto.id) & (Stock.tenant_id == self._tid),
            )
            .filter(Producto.tenant_id == self._tid, Producto.activo)
            .group_by(
                Producto.id, Producto.nombre, Categoria.nombre,
                Producto.precio_venta, Producto.unidad,
            )
            .order_by(Categoria.nombre, Producto.nombre)
            .all()
        )
        return [
            {
                "nombre":       r.nombre,
                "categoria":    r.categoria or "",
                "precio_venta": _fmt(r.precio_venta),
                "unidad":       r.unidad,
                "stock":        int(r.stock),
            }
            for r in rows
        ]

    def get_facturas(self) -> list[dict]:
        rows = (
            self._db.query(Factura)
            .filter(Factura.tenant_id == self._tid)
            .order_by(Factura.fecha.desc())
            .limit(100)
            .all()
        )
        return [
            {
                "id":         r.id,
                "numero":     r.numero,
                "cliente":    r.cliente.nombre if r.cliente else "—",
                "cliente_id": r.cliente_id,
                "subtotal":   _fmt(r.subtotal),
                "igv":        _fmt(r.igv),
                "total":      _fmt(r.total),
                "pagado":     0,
                "estado":     r.estado,
                "fecha":      _fmt(r.fecha),
            }
            for r in rows
        ]

    def get_pagos(self) -> list[dict]:
        rows = (
            self._db.query(Pago, Factura.numero.label("factura_numero"))
            .join(Factura, Factura.id == Pago.factura_id)
            .filter(Pago.tenant_id == self._tid)
            .order_by(Pago.fecha.desc())
            .limit(100)
            .all()
        )
        return [
            {
                "id":         r.Pago.id,
                "factura":    r.factura_numero,
                "monto":      _fmt(r.Pago.monto),
                "metodo":     r.Pago.metodo,
                "referencia": r.Pago.referencia,
                "fecha":      _fmt(r.Pago.fecha),
            }
            for r in rows
        ]

    def get_ordenes_compra(self) -> list[dict]:
        rows = (
            self._db.query(OrdenCompra, Proveedor.nombre.label("proveedor_nombre"))
            .join(Proveedor, Proveedor.id == OrdenCompra.proveedor_id)
            .options(joinedload(OrdenCompra.lineas))
            .filter(OrdenCompra.tenant_id == self._tid)
            .order_by(OrdenCompra.fecha_creacion.desc())
            .limit(100)
            .all()
        )
        return [
            {
                "id":             r.OrdenCompra.id,
                "proveedor":      r.proveedor_nombre,
                "total":          _fmt(r.OrdenCompra.total),
                "estado":         r.OrdenCompra.estado,
                "fecha_creacion": _fmt(r.OrdenCompra.fecha_creacion),
                "fecha_entrega":  _fmt(r.OrdenCompra.fecha_entrega),
                "items": [
                    {
                        "producto_id": li.producto_id,
                        "nombre":      li.nombre,
                        "cantidad":    float(li.cantidad),
                        "precio_unit": float(li.precio_unit),
                        "subtotal":    float(li.subtotal),
                    }
                    for li in (r.OrdenCompra.lineas or [])
                ],
            }
            for r in rows
        ]

    def get_proveedores(self) -> list[dict]:
        rows = (
            self._db.query(Proveedor)
            .filter(Proveedor.tenant_id == self._tid)
            .order_by(Proveedor.nombre)
            .all()
        )
        return [
            {
                "id":                  r.id,
                "nombre":              r.nombre,
                "numero_documento":    r.numero_documento,
                "contacto":            r.contacto,
                "telefono":            r.telefono,
                "email":               r.email,
                "tiempo_entrega_dias": r.tiempo_entrega_dias,
                "rating":              _fmt(r.rating),
            }
            for r in rows
        ]

    def get_historial(
        self,
        fecha_desde: str | None,
        fecha_hasta: str | None,
        buscar: str | None,
        page: int,
        per_page: int = 50,
    ) -> tuple[list[dict], int]:
        q = self._db.query(AuditLog).filter(AuditLog.tenant_id == self._tid)

        if fecha_desde:
            try:
                q = q.filter(AuditLog.created_at >= datetime.fromisoformat(fecha_desde))
            except ValueError:
                pass
        if fecha_hasta:
            try:
                q = q.filter(AuditLog.created_at <= datetime.fromisoformat(fecha_hasta + "T23:59:59"))
            except ValueError:
                pass
        if buscar:
            term = f"%{buscar}%"
            q = q.filter(AuditLog.accion.ilike(term) | AuditLog.tabla.ilike(term))

        total = q.count()
        rows  = q.order_by(AuditLog.created_at.desc()).offset((page - 1) * per_page).limit(per_page).all()

        uid_set = {r.usuario_id for r in rows if r.usuario_id}
        users   = (
            {u.id: u.username for u in self._db.query(User).filter(User.id.in_(uid_set)).all()}
            if uid_set else {}
        )

        items = [
            {
                "id":          r.id,
                "fecha_hora":  r.created_at.isoformat() if r.created_at else None,
                "usuario":     users.get(r.usuario_id, "sistema"),
                "accion":      r.accion,
                "tabla":       r.tabla,
                "registro_id": r.registro_id,
                "fuente":      r.fuente,
            }
            for r in rows
        ]
        return items, total


# ── UserRepository ─────────────────────────────────────────────────────────────

class UserRepository:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._db  = db
        self._tid = tenant_id

    def get_tenant(self) -> Tenant | None:
        return self._db.query(Tenant).filter(Tenant.id == self._tid).first()

    def get_users_limit(self, tenant: Tenant) -> int | None:
        if not tenant or not tenant.plan:
            return None
        plan = SubscriptionService(self._db).get_plan_limits(tenant.plan)
        return plan.max_usuarios if plan else None

    def list_users(self) -> list[User]:
        return (
            self._db.query(User)
            .filter(User.tenant_id == self._tid)
            .order_by(User.created_at)
            .all()
        )

    def count_active_users(self) -> int:
        return (
            self._db.query(func.count(User.id))
            .filter(User.tenant_id == self._tid, User.activo)
            .scalar() or 0
        )

    def get_user(self, user_id: int) -> User | None:
        return (
            self._db.query(User)
            .filter(User.id == user_id, User.tenant_id == self._tid)
            .first()
        )

    def username_exists(self, username: str) -> bool:
        return bool(
            self._db.query(User)
            .filter(User.tenant_id == self._tid, User.username == username)
            .first()
        )

    def create_user(self, username: str, password_hash: str, nombre: str, rol: str) -> User:
        u = User(
            tenant_id=self._tid,
            username=username,
            password_hash=password_hash,
            nombre=nombre or username,
            rol=rol,
        )
        self._db.add(u)
        self._db.commit()
        self._db.refresh(u)
        return u

    def update_role(self, user: User, rol: str) -> None:
        user.rol = rol
        self._db.commit()

    def toggle_activo(self, user: User) -> bool:
        user.activo = not user.activo
        self._db.commit()
        return user.activo

    def update_password(self, user: User, password_hash: str) -> None:
        user.password_hash = password_hash
        self._db.commit()
