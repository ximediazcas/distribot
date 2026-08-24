"""
backend/agents/orchestrator.py
Orquestador — solo usado por el rol 'admin'.
Clasifica el mensaje y delega al agente correcto.
"""

import json
import logging
import re

from backend.agents.agent_context import (
    AgentContext, add_message, call_llm, set_last_agent, get_last_agent,
)

log = logging.getLogger("DistriBotOrchestrator")

# Palabras que indican confirmación o cancelación de una acción pendiente
_CONFIRMATION_WORDS = {
    "sí", "si", "confirmo", "ok", "dale", "adelante", "correcto", "va",
    "no", "cancelar", "cancela", "cancelado", "negativo",
}

_AGENTES_VALIDOS = ("financial", "logistics", "commercial", "analytics", "orchestrator")

# Saludos y charla general: los atiende el orquestador, sin gastar una llamada
# al LLM para clasificar algo que ya sabemos.
_SMALL_TALK = re.compile(
    r"^(hola|holi|buenas|buenos d[ií]as|buenas tardes|buenas noches|hey|qu[eé] tal|"
    r"c[oó]mo est[aá]s|gracias|muchas gracias|adi[oó]s|chau|hasta luego|ok gracias)"
    r"[\s!¡.,¿?]*$",
    re.IGNORECASE,
)
_AYUDA = re.compile(
    r"(qu[eé] puedes hacer|qu[eé] sabes hacer|en qu[eé] (me )?puedes ayudar|"
    r"para qu[eé] sirves|qu[eé] eres|ayuda|c[oó]mo funciona|qu[eé] agentes)",
    re.IGNORECASE,
)

_CLASSIFICATION_PROMPT = """Eres un clasificador de intenciones para un sistema de gestión empresarial.
Tu única tarea es analizar el mensaje del usuario y devolver JSON en el bloque delimitado.

Agentes disponibles:
- "financial"  → facturas, pagos, cobros, contabilidad, RUC, IGV, balance, cuentas por cobrar/pagar
- "logistics"  → gestión interna de inventario, órdenes de compra, proveedores, reponer stock, transferencias entre sedes, entradas y salidas de almacén
- "commercial" → pedidos de venta, clientes, disponibilidad de productos para vender, precios de venta, cross-selling. TAMBIÉN incluye consultas de stock cuando el contexto es de ventas (ej: "¿hay stock de X?", "¿cuánto hay de X?", "¿puedo vender X?")
- "analytics"  → reportes, KPIs, estadísticas, análisis, tendencias, dashboard ejecutivo
- "orchestrator" → saludos, despedidas, agradecimientos, charla general, preguntas sobre qué puede hacer el sistema o cómo funciona. NO delegar esto a ningún agente de dominio.

REGLAS IMPORTANTES:
- "hola", "buenas", "gracias", "¿qué puedes hacer?", "ayuda" → "orchestrator"
- "¿cuánto hay de X?", "¿hay stock de X?", "¿puedo vender X?", "disponibilidad de X" → "commercial"
- "reponer X", "crear orden de compra", "registrar entrada/salida", "transferir" → "logistics"
- "stock bajo", "stock por debajo del mínimo", "productos bajo el mínimo", "alertas de inventario", "qué debo reponer", "reposición" → "logistics"
- Solo elige un agente de dominio si la intención es claramente de ese dominio. Ante la duda entre charla y dominio, elige "orchestrator".

Responde SOLO con este bloque (sin texto adicional antes ni después):
<json>{"agent": "<nombre>", "intent": "<descripción breve>", "entities": ["<entidad1>", "<entidad2>"]}</json>"""

_RESPUESTA_SALUDO = (
    "¡Hola! Soy tu asistente de DistriBot. Puedo ayudarte con el inventario, "
    "las ventas, las finanzas y los reportes de tu distribuidora. ¿Qué necesitas?"
)

_RESPUESTA_AYUDA = (
    "Puedo ayudarte con estas cuatro áreas:\n\n"
    "• **Comercial** — pedidos de venta, clientes, disponibilidad y precios de productos.\n"
    "• **Financiero** — facturas con IGV 18%, pagos, cobros y cuentas pendientes.\n"
    "• **Logística** — stock bajo mínimo, órdenes de compra, proveedores y transferencias entre sedes.\n"
    "• **Analítico** — KPIs, reportes y tendencias del negocio (solo lectura).\n\n"
    "Pregúntame en lenguaje natural, por ejemplo: «¿qué productos están bajo el mínimo?», "
    "«facturas pendientes de cobro» o «KPIs de este mes»."
)


def classify_intent(message: str, context: AgentContext) -> dict:
    """
    Clasifica el mensaje y devuelve {"agent", "intent", "entities"}.
    Saludos y preguntas de capacidades se resuelven sin llamar al LLM.
    Si la clasificación falla, se queda en el orquestador (no inventa dominio).
    """
    if _SMALL_TALK.match(message.strip()):
        return {"agent": "orchestrator", "intent": "saludo o charla general", "entities": []}
    if _AYUDA.search(message):
        return {"agent": "orchestrator", "intent": "consulta de capacidades", "entities": []}

    try:
        response = call_llm(
            system_prompt=_CLASSIFICATION_PROMPT,
            messages=[{"role": "user", "content": message}],
            max_tokens=200,
        )
        # Extraer JSON del bloque <json>...</json>; fallback a búsqueda directa
        match = re.search(r'<json>(.*?)</json>', response, re.DOTALL)
        if match:
            data = json.loads(match.group(1).strip())
        else:
            # Fallback: el LLM no usó el delimitador — intentar parsear directo
            raw   = response.strip()
            start = raw.find("{")
            end   = raw.rfind("}") + 1
            if start == -1 or end == 0:
                raise ValueError("No se encontró JSON en la respuesta del clasificador")
            data = json.loads(raw[start:end])

        agent = data.get("agent", "orchestrator")
        if agent not in _AGENTES_VALIDOS:
            agent = "orchestrator"
        result = {
            "agent":    agent,
            "intent":   data.get("intent", ""),
            "entities": data.get("entities", []),
        }
        log.info("intent_classified", extra={
            "event":     "intent_classified",
            "agent":     agent,
            "intent":    result["intent"],
            "tenant_id": context.tenant_id,
            "user_id":   context.user_id,
        })
        return result
    except Exception as e:
        log.error("classify_intent_error", extra={
            "event":     "classify_intent_error",
            "tenant_id": context.tenant_id,
            "error_msg": str(e),
        })

    return {"agent": "orchestrator", "intent": "consulta general", "entities": []}


async def _self_handle(message: str, context: AgentContext, db) -> dict:
    """Responde el propio orquestador: saludos, despedidas y capacidades.
    No toca la DB ni llama al LLM."""
    texto = _RESPUESTA_AYUDA if _AYUDA.search(message) else _RESPUESTA_SALUDO
    add_message(context.tenant_id, context.user_id, "user", message)
    add_message(context.tenant_id, context.user_id, "assistant", texto)
    return {
        "agent_used":    "orchestrator",
        "response":      texto,
        "data":          None,
        "actions_taken": [],
    }


async def route_to_agent(classification: dict, context: AgentContext, db) -> dict:
    """
    Delega al agente correcto según la clasificación.
    Retorna el resultado del agente: {agent_used, response, data?, actions_taken?}
    """
    from backend.agents.financial_agent  import handle as financial_handle
    from backend.agents.logistics_agent  import handle as logistics_handle
    from backend.agents.commercial_agent import handle as commercial_handle
    from backend.agents.analytics_agent  import handle as analytics_handle

    agent = classification.get("agent", "orchestrator")

    _handlers = {
        "financial":    financial_handle,
        "logistics":    logistics_handle,
        "commercial":   commercial_handle,
        "analytics":    analytics_handle,
        "orchestrator": _self_handle,
    }

    handler = _handlers.get(agent, _self_handle)
    log.info("agent_routed", extra={
        "event":     "agent_routed",
        "agent":     agent,
        "intent":    classification.get("intent"),
        "tenant_id": context.tenant_id,
        "user_id":   context.user_id,
    })

    result = await handler(
        message=classification.get("_original_message", ""),
        context=context,
        db=db,
    )
    result["agent_used"] = agent
    return result


def _is_confirmation(message: str) -> bool:
    """Devuelve True si el mensaje es solo una confirmación o cancelación."""
    return message.strip().lower() in _CONFIRMATION_WORDS


async def handle(message: str, context: AgentContext, db) -> dict:
    """
    Punto de entrada para el rol admin.
    Clasifica + delega + gestiona historial.
    Nota: add_message lo maneja cada sub-agente; no duplicar aquí.
    """
    # Si el mensaje es una confirmación/cancelación y hay un agente previo,
    # enrutar directamente sin reclasificar para no romper el flujo PROPONER→ACCION.
    if _is_confirmation(message):
        last = get_last_agent(context.tenant_id, context.user_id)
        if last:
            log.info("confirmation_reuse", extra={
                "event":     "confirmation_reuse",
                "agent":     last,
                "tenant_id": context.tenant_id,
                "user_id":   context.user_id,
            })
            classification = {
                "agent": last,
                "intent": "confirmación de acción pendiente",
                "entities": [],
                "_original_message": message,
            }
            result = await route_to_agent(classification, context, db)
            result["classified_as"] = last
            result["intent"] = classification["intent"]
            return result

    classification = classify_intent(message, context)
    classification["_original_message"] = message

    result = await route_to_agent(classification, context, db)

    # Guardar el agente de dominio que respondió, para rutear confirmaciones
    # futuras. El propio orquestador no es destino de una confirmación.
    agente = classification.get("agent", "orchestrator")
    if agente != "orchestrator":
        set_last_agent(context.tenant_id, context.user_id, agente)

    result["classified_as"] = classification.get("agent")
    result["intent"]        = classification.get("intent")
    return result
