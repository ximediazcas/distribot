from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import PedidoVenta

from .dtos import (
    CambiarEstadoDTO,
    ClienteResumenDTO,
    PedidoCreateDTO,
    PedidoDTO,
    PedidoUpdateDTO,
    VendedorResumenDTO,
)
from .repositories import PedidoRepository

# Matriz de transiciones. Un pedido cancelado se puede reabrir a pendiente;
# entregado es terminal.
_TRANSICIONES_PEDIDO: dict[str, set[str]] = {
    "pendiente":  {"confirmado", "cancelado"},
    "confirmado": {"entregado", "cancelado", "pendiente"},
    "cancelado":  {"pendiente"},
    "entregado":  set(),
}

# Se puede editar cliente/ítems mientras el pedido no esté entregado
_ESTADOS_PEDIDO_EDITABLE = {"pendiente", "confirmado", "cancelado"}


def _to_dto(p: PedidoVenta) -> PedidoDTO:
    return PedidoDTO(
        id=p.id,
        cliente_id=p.cliente_id,
        cliente=ClienteResumenDTO(
            id=p.cliente.id,
            nombre=p.cliente.nombre,
            numero_documento=p.cliente.numero_documento,
        ) if p.cliente else None,
        items=p.items or [],
        total=float(p.total),
        estado=p.estado,
        fecha=p.fecha.isoformat() if p.fecha else None,
        vendedor_id=p.vendedor_id,
        vendedor=VendedorResumenDTO(
            id=p.vendedor.id,
            username=p.vendedor.username,
        ) if p.vendedor else None,
        created_at=p.created_at.isoformat() if p.created_at else None,
    )


class PedidoService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = PedidoRepository(db, tenant_id)
        self._db   = db

    def listar(self, estado: str | None, cliente_id: int | None, page: int) -> dict:
        items, total = self._repo.listar(estado, cliente_id, page)
        return {
            "items":    [_to_dto(p).model_dump() for p in items],
            "total":    total,
            "page":     page,
            "per_page": 50,
        }

    def obtener(self, pedido_id: int) -> PedidoDTO:
        pedido = self._repo.get_by_id(pedido_id)
        if not pedido:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")
        return _to_dto(pedido)

    def _resolver_items(self, items) -> tuple[list[dict], float]:
        """Valida los productos y calcula subtotales y total."""
        total = 0.0
        items_enriquecidos = []
        for item in items:
            prod = self._repo.get_producto(item.producto_id)
            if not prod:
                raise HTTPException(status_code=404, detail=f"Producto {item.producto_id} no encontrado")
            precio    = item.precio_unit if item.precio_unit is not None else float(prod.precio_venta)
            subtotal  = precio * item.cantidad
            total    += subtotal
            items_enriquecidos.append({
                "producto_id": item.producto_id,
                "nombre":      prod.nombre,
                "cantidad":    item.cantidad,
                "precio_unit": precio,
                "subtotal":    subtotal,
            })
        return items_enriquecidos, total

    def crear(self, dto: PedidoCreateDTO, usuario_id: int) -> PedidoDTO:
        cliente = self._repo.get_cliente(dto.cliente_id)
        if not cliente:
            raise HTTPException(status_code=404, detail="Cliente no encontrado")

        items_enriquecidos, total = self._resolver_items(dto.items)

        pedido = PedidoVenta(
            tenant_id=self._repo._tenant_id,
            cliente_id=dto.cliente_id,
            items=items_enriquecidos,
            total=total,
            estado="pendiente",
            vendedor_id=usuario_id,
        )
        self._db.add(pedido)
        self._db.commit()
        self._db.refresh(pedido)

        self._repo.auditar(
            usuario_id, "crear", pedido.id,
            datos_nue={"total": total, "cliente_id": dto.cliente_id},
        )
        return _to_dto(pedido)

    def actualizar(self, pedido_id: int, dto: PedidoUpdateDTO, usuario_id: int) -> PedidoDTO:
        pedido = self._repo.get_by_id(pedido_id)
        if not pedido:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")
        if pedido.estado not in _ESTADOS_PEDIDO_EDITABLE:
            raise HTTPException(
                status_code=400,
                detail=f"No se puede editar un pedido en estado '{pedido.estado}'",
            )

        cliente_id = dto.cliente_id if dto.cliente_id is not None else pedido.cliente_id
        if not self._repo.get_cliente(cliente_id):
            raise HTTPException(status_code=404, detail="Cliente no encontrado")

        items_enriquecidos, total = self._resolver_items(dto.items)

        datos_ant = {"cliente_id": pedido.cliente_id, "total": float(pedido.total),
                     "items": pedido.items or []}
        pedido.cliente_id = cliente_id
        pedido.items      = items_enriquecidos
        pedido.total      = total
        self._db.commit()
        self._db.refresh(pedido)

        self._repo.auditar(
            usuario_id, "actualizar", pedido.id,
            datos_ant=datos_ant,
            datos_nue={"cliente_id": cliente_id, "total": total, "items": items_enriquecidos},
        )
        return _to_dto(pedido)

    def cambiar_estado(self, pedido_id: int, dto: CambiarEstadoDTO, usuario_id: int) -> PedidoDTO:
        pedido = self._repo.get_by_id(pedido_id)
        if not pedido:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")

        permitidos = _TRANSICIONES_PEDIDO.get(pedido.estado, set())
        if dto.estado not in permitidos:
            raise HTTPException(
                status_code=400,
                detail=f"No se puede pasar de '{pedido.estado}' a '{dto.estado}'. "
                       f"Transiciones permitidas: {', '.join(sorted(permitidos)) or 'ninguna'}",
            )

        estado_anterior = pedido.estado
        pedido.estado   = dto.estado
        self._db.commit()
        self._db.refresh(pedido)

        self._repo.auditar(
            usuario_id, "cambiar_estado", pedido.id,
            datos_ant={"estado": estado_anterior},
            datos_nue={"estado": dto.estado},
        )
        return _to_dto(pedido)
