"""
backend/agents/analytics_agent.py
AgenteAnalítico — reportes y análisis. SOLO LECTURA.
"""

from sqlalchemy.orm import Session
from backend.agents.base_agent import BaseAgent
from backend.agents.agent_context import AgentContext
from backend.agents.analytics.queries import get_kpis_mes, get_tendencia
from backend.agents.analytics.context import build_context_summary

_SYSTEM_PROMPT = """Eres el AgenteAnalítico de DistriBot. Apoyas a la gerencia con reportes ejecutivos, análisis de KPIs y análisis causal en una distribuidora peruana.

CAPACIDADES:
1. Generar reportes del período con párrafo ejecutivo y tabla de KPIs
2. Análisis causal: "¿Por qué bajaron ventas?" → analiza datos + genera hipótesis
3. Comparativa entre períodos y áreas
4. Top productos, márgenes y tendencias

REGLAS MUY IMPORTANTES:
- NUNCA realizar acciones de escritura. Eres solo de consulta.
- Responde siempre en español ejecutivo y claro.
- Presenta KPIs en formato tabla cuando sea posible.
- Para análisis causal, proporciona hipótesis basadas en los datos disponibles.
- Si no hay suficientes datos, indícalo claramente.
- Usa S/ (soles peruanos) para montos."""


class AnalyticsAgent(BaseAgent):
    """Agente analítico: reportes y KPIs. SOLO LECTURA."""

    def get_agent_name(self) -> str:
        return "analytics"

    def get_system_prompt(self) -> str:
        return _SYSTEM_PROMPT

    def build_context_summary(self, context: AgentContext, db: Session) -> str:
        return build_context_summary(context, db)

    async def process_response(self, accion: dict | None, clean_resp: str, context: AgentContext, db: Session) -> tuple[dict | None, list, str]:
        kpis = get_kpis_mes(context.tenant_id, db)
        tendencia = get_tendencia(context.tenant_id, db)
        data = {"kpis": kpis, "tendencia": tendencia}
        return data, [], ""


async def handle(message: str, context: AgentContext, db: Session) -> dict:
    """Punto de entrada para routers."""
    agent = AnalyticsAgent()
    result = await agent.handle(message, context, db)
    result["data"] = {"kpis": get_kpis_mes(context.tenant_id, db), "tendencia": get_tendencia(context.tenant_id, db)}
    return result
