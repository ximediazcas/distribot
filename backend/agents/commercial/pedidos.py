"""
backend/agents/commercial/pedidos.py
Creación de pedidos de venta para el AgenteComercial.
"""

from datetime import datetime, UTC

from sqlalchemy.orm import Session

from backend.agents.agent_context import AgentContext
from backend.agents.agent_utils import get_or_create_cliente
from backend.agents.commercial.queries import get_stock_producto
from backend.database.models import PedidoVenta


def ejecutar_crear_pedido(accion: dict, context: AgentContext, db: Session) -> dict:
    """Valida stock, calcula totales y persiste el pedido de venta."""
    nombre_cliente = accion.get("cliente", "").strip()
    items          = accion.get("items", [])

    if not nombre_cliente:
        return {"ok": False, "error": "Falta el nombre del cliente"}
    if not items:
        return {"ok": False, "error": "No se especificaron productos"}

    # Validar stock de cada ítem
    errores_stock = []
    for item in items:
        producto_id = item.get("producto_id")
        cantidad    = int(item.get("cantidad", 0))
        if not producto_id or cantidad <= 0:
            return {"ok": False, "error": f"Ítem inválido: {item}"}
        stock = get_stock_producto(producto_id, context.tenant_id, db)
        if stock < cantidad:
            nombre = item.get("nombre", f"producto #{producto_id}")
            errores_stock.append(f"{nombre}: solicitado={cantidad}, disponible={stock}")

    if errores_stock:
        return {"ok": False, "error": f"Stock insuficiente para: {'; '.join(errores_stock)}"}

    # Calcular subtotales y total
    for item in items:
        item["subtotal"] = round(float(item.get("cantidad", 0)) * float(item.get("precio_unit", 0)), 2)
    total = round(sum(i["subtotal"] for i in items), 2)

    cliente_id = get_or_create_cliente(nombre_cliente, context.tenant_id, db)

    pedido = PedidoVenta(
        tenant_id  = context.tenant_id,
        cliente_id = cliente_id,
        items      = items,
        total      = total,
        estado     = "confirmado",
        fecha      = datetime.now(UTC),
        vendedor_id= context.user_id,
    )
    db.add(pedido)
    db.commit()
    db.refresh(pedido)

    return {
        "ok":    True,
        "pedido": {
            "id":      pedido.id,
            "cliente": nombre_cliente,
            "items":   items,
            "total":   float(pedido.total),
            "estado":  pedido.estado,
        },
    }
