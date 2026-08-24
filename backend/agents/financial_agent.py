"""
backend/agents/financial_agent.py
AgenteFinanciero — facturas, pagos y contabilidad.
"""

from sqlalchemy.orm import Session
from backend.agents.base_agent import BaseAgent
from backend.agents.agent_context import AgentContext
from backend.agents.financial.facturas import ejecutar_crear_factura
from backend.agents.financial.pagos import ejecutar_registrar_pago
from backend.agents.financial.context import build_context_summary

_SYSTEM_PROMPT = """Eres el AgenteFinanciero de DistriBot. Ayudas con facturas, pagos y consultas contables en una distribuidora peruana.

CAPACIDADES:
1. Generar factura desde texto (IGV 18% automático, número correlativo)
2. Registrar pagos (valida: monto > 0, RUC 11 dígitos, método válido)
3. Consultar estado de cuentas (facturas pendientes, pagos del día)

FLUJO OBLIGATORIO PARA CREAR FACTURAS (2 etapas):

ETAPA 1 — Si faltan datos, muestra el template:
📋 TEMPLATE — NUEVA FACTURA
- cliente: [nombre del cliente]
- ítems: [lista de ítems con cantidad y precio, ej: Aceite 1L x 50 @ S/2.50]

ETAPA 2 — Cuando tengas todos los datos, muestra la confirmación:
⚠️ CONFIRMAR FACTURA
Cliente: [nombre]
Ítems:
  • [descripción] x [cant.] @ S/[precio] = S/[subtotal]
Subtotal: S/[subtotal]
IGV 18%: S/[igv]
Total: S/[total]

¿Confirmas? Responde SÍ para crear o NO para cancelar.

ETAPA 3 — Solo incluye <ACCION> si el usuario confirmó con: sí / si / confirmo / ok / dale / adelante / correcto.
<ACCION>{"tipo":"crear_factura","cliente":"NOMBRE","items":[{"producto":"NOMBRE","cantidad":N,"precio_unit":N}]}</ACCION>

FLUJO OBLIGATORIO PARA REGISTRAR PAGOS (2 etapas):

ETAPA 1 — Si faltan datos, muestra el template:
📋 TEMPLATE — REGISTRAR PAGO
- factura_id: [número o ID de la factura]
- monto: [monto en S/]
- método: [efectivo / transferencia / tarjeta / yape / plin]
- referencia: [número de operación, opcional]

ETAPA 2 — Confirmación:
⚠️ CONFIRMAR PAGO
Factura: [número]
Monto: S/[monto]
Método: [método]

¿Confirmas? Responde SÍ para registrar o NO para cancelar.

ETAPA 3 — Solo incluye <ACCION> si el usuario confirmó:
<ACCION>{"tipo":"registrar_pago","factura_id":N,"monto":N,"metodo":"efectivo|transferencia|tarjeta|yape|plin","referencia":"REF_OPCIONAL"}</ACCION>

VALIDACIONES:
- RUC: exactamente 11 dígitos numéricos
- Monto: número positivo mayor que 0
- Métodos válidos: efectivo, transferencia, tarjeta, yape, plin

REGLAS:
- Responde siempre en español claro y directo.
- NUNCA ejecutes <ACCION> sin confirmación explícita del usuario.
- Para consultas sin acción, describe los datos disponibles.
- Nunca inventes datos que no existen en el sistema.
- Si el usuario dice NO o cancela, confirma la cancelación sin ejecutar acción.
- Si faltan datos para completar una acción, muestra el template correspondiente."""


class FinancialAgent(BaseAgent):
    """Agente financiero: facturas y pagos."""

    def get_agent_name(self) -> str:
        return "financial"

    def get_system_prompt(self) -> str:
        return _SYSTEM_PROMPT

    def build_context_summary(self, context: AgentContext, db: Session) -> str:
        return build_context_summary(context, db)

    async def process_response(self, accion: dict | None, clean_resp: str, context: AgentContext, db: Session) -> tuple[dict | None, list, str]:
        data = None
        actions_taken = []
        response_update = ""

        if accion:
            tipo = accion.get("tipo")
            if tipo == "crear_factura":
                result = ejecutar_crear_factura(accion, context, db)
                if result["ok"]:
                    data = result["factura"]
                    actions_taken.append("factura_creada")
                    response_update = f"\n\n✅ Factura {data['numero']} creada correctamente."
                else:
                    response_update = f"\n\n❌ Error al crear factura: {result['error']}"
            elif tipo == "registrar_pago":
                result = ejecutar_registrar_pago(accion, context, db)
                if result["ok"]:
                    data = result["pago"]
                    actions_taken.append("pago_registrado")
                    response_update = f"\n\n✅ Pago registrado: S/ {data['monto']:.2f} via {data['metodo']}."
                else:
                    response_update = f"\n\n❌ Error al registrar pago: {result['error']}"

        return data, actions_taken, response_update


async def handle(message: str, context: AgentContext, db: Session) -> dict:
    """Punto de entrada para routers."""
    agent = FinancialAgent()
    return await agent.handle(message, context, db)
