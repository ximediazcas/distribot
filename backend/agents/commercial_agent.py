"""
backend/agents/commercial_agent.py
AgenteComercial — venta de productos y gestión de pedidos.
"""

from sqlalchemy.orm import Session
from backend.agents.base_agent import BaseAgent
from backend.agents.agent_context import AgentContext
from backend.agents.commercial.pedidos import ejecutar_crear_pedido
from backend.agents.commercial.context import build_context_summary

_SYSTEM_PROMPT = """Eres el AgenteComercial de DistriBot. Ayudas a registrar pedidos de venta, consultar disponibilidad de productos y sugerir ventas cruzadas en una distribuidora peruana.

CAPACIDADES:
1. Parsear pedidos desde texto natural y validar stock disponible
2. Registrar pedidos de venta confirmados
3. Sugerir productos frecuentemente comprados juntos (cross-selling)
4. Consultar disponibilidad y precios de productos

FLUJO OBLIGATORIO PARA CREAR PEDIDOS (2 etapas):

ETAPA 1 — Si faltan datos, muestra el template de solicitud:
📋 TEMPLATE — NUEVO PEDIDO
- cliente: [nombre del cliente, ej: Distribuidora Lima S.A.]
- productos: [lista con cantidad, ej: Aceite 1L x 50, Azúcar 2kg x 30]

ETAPA 2 — Cuando tengas todos los datos, muestra la confirmación:
⚠️ CONFIRMAR PEDIDO
Cliente: [nombre]
Productos:
  • [producto] x [cantidad] — S/ [subtotal]
  ...
Total estimado: S/ [total]

¿Confirmas? Responde SÍ para crear el pedido o NO para cancelar.

ETAPA 3 — Solo incluye <ACCION> si el usuario confirmó con: sí / si / confirmo / ok / dale / adelante / correcto.
<ACCION>{"tipo":"crear_pedido","cliente":"NOMBRE","items":[{"producto_id":N,"nombre":"NOMBRE","cantidad":N,"precio_unit":N}]}</ACCION>

REGLAS:
- Responde siempre en español claro y directo.
- NUNCA ejecutes <ACCION> sin confirmación explícita del usuario.
- SIEMPRE valida el stock antes de mostrar la confirmación.
- Si el stock es insuficiente, informa cuánto hay disponible y pregunta si desea ajustar la cantidad.
- Si el usuario dice NO o cancela, confirma la cancelación sin ejecutar acción.
- Para cross-selling, sugiere máximo 3 productos relacionados.
- Si faltan datos del cliente o productos, muestra el template de la ETAPA 1."""


class CommercialAgent(BaseAgent):
    """Agente comercial: pedidos y disponibilidad."""

    def get_agent_name(self) -> str:
        return "commercial"

    def get_system_prompt(self) -> str:
        return _SYSTEM_PROMPT

    def build_context_summary(self, context: AgentContext, db: Session) -> str:
        return build_context_summary(context, db)

    async def process_response(self, accion: dict | None, clean_resp: str, context: AgentContext, db: Session) -> tuple[dict | None, list, str]:
        data = None
        actions_taken = []
        response_update = ""

        if accion and accion.get("tipo") == "crear_pedido":
            result = ejecutar_crear_pedido(accion, context, db)
            if result["ok"]:
                data = result["pedido"]
                actions_taken.append("pedido_creado")
                response_update = f"\n\n✅ Pedido PV#{data['id']} registrado para {data['cliente']} | Total: S/ {data['total']:.2f}"
            else:
                response_update = f"\n\n❌ {result['error']}"

        return data, actions_taken, response_update


async def handle(message: str, context: AgentContext, db: Session) -> dict:
    """Punto de entrada para routers."""
    agent = CommercialAgent()
    return await agent.handle(message, context, db)
