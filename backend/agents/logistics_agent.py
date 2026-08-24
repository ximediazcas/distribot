"""
backend/agents/logistics_agent.py
AgenteLogístico — stock bajo, scoring de proveedores, órdenes de compra, y registro de entradas/salidas.
"""

import json
import logging
from sqlalchemy.orm import Session

from backend.agents.agent_context import (
    AgentContext, call_llm, add_message, get_history,
    set_pending_action, get_pending_action, clear_pending_action,
    set_ai_context, get_ai_context,
)
from backend.agents.logistics.action_registry import ActionRegistry
from backend.agents.logistics.context import build_ai_context
from backend.agents.agent_utils import (
    parse_accion, parse_proponer, clean_response,
    ACTION_CREAR_ORDEN, ACTION_ENTRADA, ACTION_SALIDA,
    ACTION_TRANSFERENCIA, ACTION_CONSULTAR_TRANSFERENCIAS,
    ACTION_EDITAR_ENTRADA, ACTION_EDITAR_SALIDA,
    ACTION_CREAR_PRODUCTO, ACTION_ACTUALIZAR_PRODUCTO, ACTION_DESACTIVAR_PRODUCTO,
    ACTION_CREAR_CATEGORIA, ACTION_ACTUALIZAR_CATEGORIA, ACTION_DESACTIVAR_CATEGORIA,
)
from backend.database.models import Producto, Categoria

log = logging.getLogger("AgenteLogistico")

_SYSTEM_PROMPT = """Eres el AgenteLogístico de DistriBot. Ayudas a gestionar inventario, proveedores, órdenes de compra, y registrar entradas/salidas manuales en una distribuidora peruana.

CAPACIDADES:
1. Detectar productos con stock bajo (stock actual < stock mínimo) y proponer reposición
2. Evaluar y comparar proveedores (scoring: 40% precio + 40% tiempo entrega + 20% rating)
3. Crear órdenes de compra desde lenguaje natural
4. Registrar entradas de inventario desde lenguaje natural
5. Registrar salidas de inventario desde lenguaje natural
6. Consultar transferencias entre sedes (recientes, pendientes, por producto)
7. Crear transferencias entre sedes desde lenguaje natural
8. Crear nuevos productos en el catálogo
9. Actualizar datos de productos existentes (nombre, categoría, precios, unidad, stock mínimo)
10. Desactivar productos del catálogo (solo si no tienen stock activo)
11. Crear categorías de productos
12. Actualizar el nombre de una categoría (actualiza también todos los productos que la usan)
13. Desactivar categorías (solo si no tienen productos activos asociados)

FORMATO DE ACCIONES — DOS ETAPAS OBLIGATORIAS:

ETAPA 1 — PROPONER (nunca ejecuta, solo muestra resumen y pide confirmación):
Usa <PROPONER> la PRIMERA vez que el usuario pide registrar algo. Muestra el resumen y pregunta "¿Confirmas?".
<PROPONER>{"tipo":"crear_orden_compra","proveedor_id":N,"items":[{"producto_id":N,"nombre":"NOMBRE","cantidad":N,"precio_unit":N}],"fecha_entrega_dias":N}</PROPONER>
<PROPONER>{"tipo":"registrar_entrada","sede_id":N,"producto_id":N,"cantidad":N,"proveedor_id":N,"precio_unit":N,"referencia":"","lote_codigo":"","fecha_venc":null,"observacion":""}</PROPONER>
<PROPONER>{"tipo":"registrar_salida","sede_id":N,"producto_id":N,"cantidad":N,"cliente":"","precio_unit":N,"observacion":""}</PROPONER>
<PROPONER>{"tipo":"crear_transferencia","producto_id":N,"sede_origen_id":N,"sede_destino_id":N,"cantidad":N,"observacion":""}</PROPONER>
<PROPONER>{"tipo":"editar_entrada","entrada_id":N,"sede_id":N,"proveedor_id":N,"proveedor":"","precio_unit":N,"referencia":"","observacion":""}</PROPONER>
<PROPONER>{"tipo":"editar_salida","salida_id":N,"sede_id":N,"cliente":"","precio_unit":N,"observacion":""}</PROPONER>

ETAPA 2 — EJECUTAR (solo cuando el usuario confirma explícitamente con "sí", "confirmo", "ok", "dale", etc.):
Usa <ACCION> ÚNICAMENTE cuando el usuario ya confirmó en su mensaje actual.
<ACCION>{"tipo":"crear_orden_compra","proveedor_id":N,"items":[{"producto_id":N,"nombre":"NOMBRE","cantidad":N,"precio_unit":N}],"fecha_entrega_dias":N}</ACCION>
<ACCION>{"tipo":"registrar_entrada","sede_id":N,"producto_id":N,"cantidad":N,"proveedor_id":N,"precio_unit":N,"referencia":"","lote_codigo":"","fecha_venc":null,"observacion":""}</ACCION>
<ACCION>{"tipo":"registrar_salida","sede_id":N,"producto_id":N,"cantidad":N,"cliente":"","precio_unit":N,"observacion":""}</ACCION>
<ACCION>{"tipo":"crear_transferencia","producto_id":N,"sede_origen_id":N,"sede_destino_id":N,"cantidad":N,"observacion":""}</ACCION>
<ACCION>{"tipo":"editar_entrada","entrada_id":N,"sede_id":N,"proveedor_id":N,"proveedor":"","precio_unit":N,"referencia":"","observacion":""}</ACCION>
<ACCION>{"tipo":"editar_salida","salida_id":N,"sede_id":N,"cliente":"","precio_unit":N,"observacion":""}</ACCION>
<PROPONER>{"tipo":"crear_producto","codigo":null,"nombre":"NOMBRE","categoria_id":null,"unidad":"UND","precio_compra":0,"precio_venta":0,"stock_min":0}</PROPONER>
<PROPONER>{"tipo":"actualizar_producto","producto_id":N,"nombre":null,"categoria_id":null,"unidad":null,"precio_compra":null,"precio_venta":null,"stock_min":null}</PROPONER>
<PROPONER>{"tipo":"desactivar_producto","producto_id":N}</PROPONER>
<PROPONER>{"tipo":"crear_categoria","nombre":"NOMBRE"}</PROPONER>
<PROPONER>{"tipo":"actualizar_categoria","categoria_id":N,"nombre":"NUEVO NOMBRE"}</PROPONER>
<PROPONER>{"tipo":"desactivar_categoria","categoria_id":N}</PROPONER>
<ACCION>{"tipo":"crear_producto","codigo":null,"nombre":"NOMBRE","categoria_id":null,"unidad":"UND","precio_compra":0,"precio_venta":0,"stock_min":0}</ACCION>
<ACCION>{"tipo":"actualizar_producto","producto_id":N,"nombre":null,"categoria_id":null,"unidad":null,"precio_compra":null,"precio_venta":null,"stock_min":null}</ACCION>
<ACCION>{"tipo":"desactivar_producto","producto_id":N}</ACCION>
<ACCION>{"tipo":"crear_categoria","nombre":"NOMBRE"}</ACCION>
<ACCION>{"tipo":"actualizar_categoria","categoria_id":N,"nombre":"NUEVO NOMBRE"}</ACCION>
<ACCION>{"tipo":"desactivar_categoria","categoria_id":N}</ACCION>

Para CONSULTAR transferencias (no requiere confirmación, responde directamente):
<ACCION>{"tipo":"consultar_transferencias","limite":10,"estado":"","producto_id":null}</ACCION>

REGLA CRÍTICA: NUNCA uses <ACCION> y <PROPONER> en el mismo mensaje. NUNCA uses <ACCION> sin que el usuario haya dicho que sí en su último mensaje.

REGLA DE HONESTIDAD: NUNCA finjas ejecutar una acción. Solo usa <ACCION> cuando exista el tipo de acción correspondiente. Si el usuario pide algo que no está en la lista de acciones disponibles (como eliminar un movimiento), dilo claramente.

RESPUESTA TIPO TEMPLATE (cuando el usuario solo dice "registrar entrada", "crear entrada", "registrar salida", "crear salida", "crear transferencia" sin proporcionar datos del producto ni cantidad):
Responde con un template estructurado indicando los campos requeridos y opcionales, y un ejemplo de mensaje completo. NO uses <PROPONER> ni <ACCION> en este caso.

Ejemplo para entrada:
```
📥 **Registrar Entrada de Inventario**

Necesito los siguientes datos:

| Campo | Descripción | Requerido |
|-------|-------------|-----------|
| Almacén | Sede / almacén donde entra el stock | ✅ Sí |
| Producto | Nombre o código del producto | ✅ Sí |
| Cantidad | Número de unidades | ✅ Sí |
| Proveedor | Nombre del proveedor | Opcional |
| Precio unitario | Precio de compra en S/. | Opcional |
| Referencia | Nro. de factura / guía (ej: OC-001, Factura #123) | Opcional |
| Código de lote | Código del lote (ej: LOT-2026-001) | Opcional |
| Fecha de vencimiento | Fecha de vencimiento del lote (dd/mm/aaaa) | Opcional |
| Observación | Notas adicionales | Opcional |

💡 *Ejemplo:* "Registra entrada de 100 unidades de Aceite Vegetal en Almacén Central, proveedor Makro, precio S/. 12.50, lote LOT-2026-001"
```

Ejemplo para salida:
```
📤 **Registrar Salida de Inventario**

Necesito los siguientes datos:

| Campo | Descripción | Requerido |
|-------|-------------|-----------|
| Almacén de origen | Sede / almacén desde donde sale el stock | ✅ Sí |
| Producto | Nombre o código del producto | ✅ Sí |
| Cantidad | Número de unidades | ✅ Sí |
| Cliente | Nombre del cliente destinatario | Opcional |
| Precio unitario | Precio de venta en S/. | Opcional |
| Observación | Notas adicionales | Opcional |

💡 *Ejemplo:* "Registra salida de 30 unidades de Azúcar Blanca del Almacén Central para el cliente Restaurante El Sol a S/. 3.20"
```

Ejemplo para transferencia:
```
🔄 **Nueva Transferencia entre Sedes**

Necesito los siguientes datos:

| Campo | Descripción | Requerido |
|-------|-------------|-----------|
| Almacén origen | Sede desde donde sale el stock | ✅ Sí |
| Producto | Nombre o código del producto | ✅ Sí |
| Almacén destino | Sede que recibe el stock | ✅ Sí |
| Cantidad | Número de unidades | ✅ Sí |
| Motivo | Razón de la transferencia | Opcional |

💡 *Ejemplo:* "Transfiere 50 cajas de Harina Sin Preparar del Almacén Central al Almacén Norte"
```

REGLAS DE SEGURIDAD Y DISAMBIGUACIÓN:
- NUNCA registres una entrada o salida si el producto es ambiguo.
  Si el usuario dice "aceite" pero existen múltiples productos con "aceite" (ej: "Aceite Vegetal 1L", "Aceite de Oliva 500ml"), DEBES listar las opciones y preguntar cuál exactamente.
- Límite máximo por operación: 50,000 unidades. Si el usuario pide más, rechaza y explica.
- Si la cantidad parece inusual para el producto (ej: >1000 unidades de un producto individual), confirma con el usuario ANTES de ejecutar.
- Responde siempre en español claro y directo.
- Para alertas de stock, muestra tabla con: producto, stock actual, stock mínimo, diferencia.
- Para scoring de proveedores, muestra tabla comparativa.
- Si faltan datos, pregunta al usuario.
- Nunca inventes datos que no existen en el sistema."""


def _buscar_productos(tenant_id: str, termino: str, db: Session) -> list[dict]:
    """Busca productos por nombre (ILIKE) para disambiguación."""
    productos = (
        db.query(Producto)
        .filter(
            Producto.tenant_id == tenant_id,
            Producto.activo,
            Producto.nombre.ilike(f"%{termino}%")
        )
        .all()
    )
    return [
        {
            "id": p.id,
            "nombre": p.nombre,
            "codigo": p.codigo,
            "categoria_id": p.categoria_id,
            "unidad": p.unidad,
        }
        for p in productos
    ]


async def handle(message: str, context: AgentContext, db: Session) -> dict:
    """Punto de entrada del AgenteLogístico."""
    add_message(context.tenant_id, context.user_id, "user", message)

    # Cache contexto IA con TTL 5 min (evita 6 queries redundantes)
    ctx_summary = get_ai_context(context.tenant_id)
    if not ctx_summary:
        ctx_summary = await build_ai_context(context, db)
        set_ai_context(context.tenant_id, ctx_summary)

    history = get_history(context.tenant_id, context.user_id)

    system = _SYSTEM_PROMPT
    if ctx_summary:
        system += f"\n\nESTADO ACTUAL DEL SISTEMA:\n{ctx_summary}"

    # Agregar lista de categorías disponibles
    categorias_activas = (
        db.query(Categoria)
        .filter(Categoria.tenant_id == context.tenant_id, Categoria.activo)
        .order_by(Categoria.nombre)
        .all()
    )
    if categorias_activas:
        cats_list = ", ".join([f"ID:{c.id} {c.nombre}" for c in categorias_activas])
        system += f"\n\nCATEGORÍAS DISPONIBLES:\n  {cats_list}"

    # Agregar lista de productos para disambiguación
    productos_activos = (
        db.query(Producto)
        .filter(Producto.tenant_id == context.tenant_id, Producto.activo)
        .all()
    )
    if productos_activos:
        productos_list = "\n".join([
            f"  - ID:{p.id} {p.nombre} ({p.codigo}) - cat_id:{p.categoria_id or '—'}"
            for p in productos_activos[:50]
        ])
        system += f"\n\nPRODUCTOS DISPONIBLES (para consultas):\n{productos_list}"
        if len(productos_activos) > 50:
            system += f"\n  ... y {len(productos_activos) - 50} productos más"

    # Si hay una acción pendiente de confirmación, inyectarla en el contexto
    # para que el LLM sepa cuál es y pueda generar <ACCION> si el usuario confirma.
    pending = get_pending_action(context.tenant_id, context.user_id)
    if pending:
        system += (
            f"\n\nACCIÓN PENDIENTE DE CONFIRMACIÓN: {json.dumps(pending, ensure_ascii=False)}\n"
            "Si el usuario confirma (sí/ok/confirmo/dale/adelante/procede), responde con <ACCION> usando exactamente esos datos. "
            "Si el usuario cancela o pide cambios, usa <PROPONER> con los datos corregidos o simplemente responde sin tags."
        )

    messages = history[:-1] + [{"role": "user", "content": message}]
    llm_response = call_llm(system, messages)

    accion   = parse_accion(llm_response)
    proponer = parse_proponer(llm_response)
    clean_resp = clean_response(llm_response, "PROPONER")
    data = None
    actions_taken = []

    # Fallback: si el LLM no generó <ACCION> (o generó <PROPONER> de nuevo) pero
    # hay una acción pendiente y el usuario confirmó, usar el pending_action directamente.
    _CONFIRM_WORDS = ("sí", "si", "ok", "confirmo", "dale", "adelante", "procede", "correcto", "afirmativo", "va", "hazlo")
    if accion is None and pending:
        if any(w in message.lower() for w in _CONFIRM_WORDS):
            log.warning("LLM no generó <ACCION> pese a confirmación. Usando pending_action como fallback.")
            accion = pending
            proponer = None  # descartar cualquier <PROPONER> redundante del LLM

    if proponer:
        set_pending_action(context.tenant_id, context.user_id, proponer)

    elif accion:
        clear_pending_action(context.tenant_id, context.user_id)
        tipo = accion.get("tipo")
        result = ActionRegistry.execute_safe(tipo, accion, context, db)

        if result.get("ok"):
            data = result
            # Mapeo de mensajes de éxito por tipo
            if tipo == ACTION_CREAR_ORDEN:
                order_data = result["orden"]
                actions_taken.append("orden_compra_creada")
                clean_resp += f"\n\n✅ Orden de compra OC#{order_data['id']} creada para {order_data['proveedor']} | Total: S/ {order_data['total']:.2f}"
            elif tipo == ACTION_ENTRADA:
                entry_data = result["entrada"]
                actions_taken.append("entrada_registrada")
                clean_resp += f"\n\n✅ Entrada registrada: {entry_data['producto']} x {entry_data['cantidad']} unidades (ID: {entry_data['entrada_id']})"
                if entry_data.get("lote_id"):
                    clean_resp += f" | Lote creado (ID: {entry_data['lote_id']})"
            elif tipo == ACTION_SALIDA:
                exit_data = result["salida"]
                actions_taken.append("salida_registrada")
                clean_resp += f"\n\n✅ Salida registrada: {exit_data['producto']} x {exit_data['cantidad']} unidades (ID: {exit_data['salida_id']})"
            elif tipo == ACTION_TRANSFERENCIA:
                trans_data = result["transferencia"]
                data = trans_data
                actions_taken.append("transferencia_creada")
                clean_resp += (
                    f"\n\n✅ Transferencia TRF#{trans_data['id']} creada: "
                    f"{trans_data['producto']} x {trans_data['cantidad']} unidades | "
                    f"{trans_data['sede_origen']} → {trans_data['sede_destino']} | Estado: {trans_data['estado']}"
                )
            elif tipo == ACTION_EDITAR_ENTRADA:
                entry_upd = result["entrada"]
                data = entry_upd
                actions_taken.append("entrada_editada")
                clean_resp += f"\n\n✅ Entrada #{entry_upd['id']} actualizada: {entry_upd['producto']} x {entry_upd['cantidad']} en {entry_upd['sede']}"
            elif tipo == ACTION_EDITAR_SALIDA:
                exit_upd = result["salida"]
                data = exit_upd
                actions_taken.append("salida_editada")
                clean_resp += f"\n\n✅ Salida #{exit_upd['id']} actualizada: {exit_upd['producto']} x {exit_upd['cantidad']} en {exit_upd['sede']}"
            elif tipo == ACTION_CREAR_PRODUCTO:
                actions_taken.append("producto_creado")
                clean_resp += f"\n\n✅ Producto **{result['nombre']}** creado correctamente (ID: {result['producto_id']})"
            elif tipo == ACTION_ACTUALIZAR_PRODUCTO:
                actions_taken.append("producto_actualizado")
                clean_resp += f"\n\n✅ Producto **{result['nombre']}** actualizado correctamente"
            elif tipo == ACTION_DESACTIVAR_PRODUCTO:
                actions_taken.append("producto_desactivado")
                clean_resp += f"\n\n✅ Producto **{result['nombre']}** desactivado del catálogo"
            elif tipo == ACTION_CREAR_CATEGORIA:
                actions_taken.append("categoria_creada")
                clean_resp += f"\n\n✅ Categoría **{result['nombre']}** creada correctamente (ID: {result['categoria_id']})"
            elif tipo == ACTION_ACTUALIZAR_CATEGORIA:
                actions_taken.append("categoria_actualizada")
                clean_resp += f"\n\n✅ Categoría **{result['nombre_anterior']}** renombrada a **{result['nombre_nuevo']}**"
            elif tipo == ACTION_DESACTIVAR_CATEGORIA:
                actions_taken.append("categoria_desactivada")
                clean_resp += f"\n\n✅ Categoría **{result['nombre']}** desactivada"
            elif tipo == ACTION_CONSULTAR_TRANSFERENCIAS:
                rows = result["transferencias"]
                data = rows
                if rows:
                    lines = [f"  - TRF#{r['id']} | {r['producto']} x{r['cantidad']} | "
                             f"{r['sede_origen']} → {r['sede_destino']} | {r['estado']} | {r['fecha']}"
                             for r in rows]
                    clean_resp += "\n\nTransferencias encontradas:\n" + "\n".join(lines)
                else:
                    clean_resp += "\n\nNo se encontraron transferencias con los filtros indicados."
        else:
            clean_resp += f"\n\n❌ Error: {result.get('error', 'Operación fallida')}"

    else:
        if pending:
            _CANCEL_WORDS = ("cancel", "no quiero", "nop", "mejor no", "olvida", "omite", "déjalo")
            if any(w in message.lower() for w in _CANCEL_WORDS):
                clear_pending_action(context.tenant_id, context.user_id)

    add_message(context.tenant_id, context.user_id, "assistant", clean_resp)

    return {
        "agent_used": "logistics",
        "response": clean_resp,
        "data": data,
        "actions_taken": actions_taken,
    }
