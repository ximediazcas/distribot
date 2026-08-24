"""
B16 — batería de los 5 agentes.

Una prueba por agente con preguntas representativas de su dominio, verificando:
  · que responde el agente correcto (routing por intención),
  · que no inventa datos cuando la DB está vacía,
  · que se respeta la restricción de escritura (el analítico NUNCA escribe),
  · que el retorno cumple el contrato de .claude/rules/agentes-ia.md
    (agent_used / response / data / actions_taken).

No llama a la API real: `call_llm` está mockeado en todos los casos.
"""

import pytest
from unittest.mock import MagicMock, patch

from backend.agents.agent_context import AgentContext, clear_history
from backend.agents.orchestrator import classify_intent

# Claves obligatorias del contrato de retorno
_CONTRATO = {"agent_used", "response", "data", "actions_taken"}


@pytest.fixture
def ctx():
    c = AgentContext(tenant_id="tenant_bateria", user_id=7, username="admin", rol="admin")
    clear_history(c.tenant_id, c.user_id)
    return c


@pytest.fixture
def db_vacia():
    """DB sin datos: sirve para comprobar que ningún agente inventa."""
    db = MagicMock()
    q = db.query.return_value
    for cadena in (q, q.filter.return_value, q.join.return_value, q.outerjoin.return_value):
        cadena.all.return_value    = []
        cadena.first.return_value  = None
        cadena.count.return_value  = 0
        cadena.scalar.return_value = 0
    q.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
    q.filter.return_value.scalar.return_value = 0
    q.filter.return_value.all.return_value = []
    return db


def _assert_contrato(result: dict, agente_esperado: str):
    assert _CONTRATO.issubset(result.keys()), f"faltan claves: {_CONTRATO - result.keys()}"
    assert result["agent_used"] == agente_esperado
    assert isinstance(result["response"], str) and result["response"].strip()
    assert isinstance(result["actions_taken"], list)


# ── 1. Orquestador ───────────────────────────────────────────────────────────

class TestOrquestador:
    """El orquestador atiende saludos y capacidades; delega solo el dominio."""

    @pytest.mark.parametrize("mensaje", [
        "hola", "Hola!", "buenas tardes", "gracias", "chau", "¿qué tal?",
    ])
    def test_saludos_los_responde_el_orquestador(self, mensaje, ctx):
        assert classify_intent(mensaje, ctx)["agent"] == "orchestrator"

    @pytest.mark.parametrize("mensaje", [
        "¿qué puedes hacer?", "en qué me puedes ayudar", "ayuda", "¿cómo funciona?",
    ])
    def test_capacidades_las_responde_el_orquestador(self, mensaje, ctx):
        assert classify_intent(mensaje, ctx)["agent"] == "orchestrator"

    def test_saludo_no_gasta_llamada_al_llm(self, ctx):
        with patch("backend.agents.orchestrator.call_llm") as llm:
            classify_intent("hola", ctx)
            llm.assert_not_called()

    @pytest.mark.asyncio
    async def test_contrato_de_retorno(self, ctx, db_vacia):
        from backend.agents.orchestrator import handle
        result = await handle("hola", ctx, db_vacia)
        _assert_contrato(result, "orchestrator")
        assert result["classified_as"] == "orchestrator"

    @pytest.mark.asyncio
    async def test_no_escribe_en_db(self, ctx, db_vacia):
        from backend.agents.orchestrator import handle
        await handle("¿qué puedes hacer?", ctx, db_vacia)
        db_vacia.add.assert_not_called()
        db_vacia.commit.assert_not_called()


# ── 2. Routing por dominio ───────────────────────────────────────────────────

class TestRoutingPorIntencion:
    """El clasificador manda cada dominio a su agente. El LLM está mockeado:
    lo que se verifica es que el orquestador respeta la clasificación y no
    la sobrescribe con un fallback."""

    @pytest.mark.parametrize("agente,mensaje", [
        ("logistics",  "productos bajo el mínimo"),
        ("financial",  "facturas pendientes de cobro"),
        ("analytics",  "KPIs del mes"),
        ("commercial", "¿hay stock de arroz para vender?"),
    ])
    def test_delega_al_agente_del_dominio(self, agente, mensaje, ctx):
        with patch("backend.agents.orchestrator.call_llm") as llm:
            llm.return_value = f'<json>{{"agent":"{agente}","intent":"x","entities":[]}}</json>'
            assert classify_intent(mensaje, ctx)["agent"] == agente

    def test_respeta_el_bloque_json_delimitado(self, ctx):
        """Regresión: con el delimitador <json> la función no retornaba y todo
        acababa en el fallback."""
        with patch("backend.agents.orchestrator.call_llm") as llm:
            llm.return_value = '<json>{"agent":"logistics","intent":"stock","entities":[]}</json>'
            assert classify_intent("qué debo reponer", ctx)["agent"] == "logistics"

    def test_acepta_json_sin_delimitador(self, ctx):
        with patch("backend.agents.orchestrator.call_llm") as llm:
            llm.return_value = 'Claro: {"agent":"financial","intent":"pagos","entities":[]}'
            assert classify_intent("registrar un pago", ctx)["agent"] == "financial"


# ── 3. Agente Analítico — solo lectura ───────────────────────────────────────

class TestAgenteAnalitico:
    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_contrato_y_no_escribe(self, mock_llm, ctx, db_vacia):
        from backend.agents.analytics_agent import handle
        mock_llm.return_value = "No hay ventas registradas en el período."
        result = await handle("¿cómo van las ventas?", ctx, db_vacia)
        _assert_contrato(result, "analytics")
        db_vacia.add.assert_not_called()
        db_vacia.commit.assert_not_called()
        db_vacia.delete.assert_not_called()

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_no_ejecuta_acciones(self, mock_llm, ctx, db_vacia):
        """Aunque el modelo devuelva una acción, el analítico no la ejecuta."""
        from backend.agents.analytics_agent import handle
        mock_llm.return_value = '<accion>{"tipo":"crear_factura","cliente":"X"}</accion>'
        result = await handle("crea una factura", ctx, db_vacia)
        assert result["actions_taken"] == []
        db_vacia.commit.assert_not_called()

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_contexto_incluye_ranking_inverso(self, mock_llm, ctx, db_vacia):
        """B15: sin bottom_5 / sin_ventas la pregunta por los productos menos
        vendidos es irrespondible."""
        from backend.agents.analytics_agent import handle
        mock_llm.return_value = "Sin datos suficientes."
        result = await handle("productos con menos ventas", ctx, db_vacia)
        kpis = result["data"]["kpis"]
        assert "bottom_5_productos" in kpis
        assert "productos_sin_ventas" in kpis

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_sin_datos_los_kpis_van_en_cero(self, mock_llm, ctx, db_vacia):
        """No inventar: con la DB vacía los KPIs son 0, no valores plausibles."""
        from backend.agents.analytics_agent import handle
        mock_llm.return_value = "No hay datos del período."
        kpis = (await handle("dame los KPIs", ctx, db_vacia))["data"]["kpis"]
        assert kpis["ventas_total"] == 0
        assert kpis["n_pedidos"] == 0
        assert kpis["top_5_productos"] == []
        assert kpis["bottom_5_productos"] == []


# ── 4. Agentes de dominio con escritura ──────────────────────────────────────

class TestAgentesDeEscritura:
    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_financiero_contrato(self, mock_llm, ctx, db_vacia):
        from backend.agents.financial_agent import handle
        mock_llm.return_value = "No tienes facturas pendientes de cobro."
        _assert_contrato(await handle("facturas pendientes", ctx, db_vacia), "financial")

    @pytest.mark.asyncio
    @patch("backend.agents.logistics_agent.call_llm")
    async def test_logistico_contrato(self, mock_llm, ctx, db_vacia):
        from backend.agents.logistics_agent import handle
        mock_llm.return_value = "Ningún producto está bajo el mínimo."
        _assert_contrato(await handle("stock bajo", ctx, db_vacia), "logistics")

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_comercial_contrato(self, mock_llm, ctx, db_vacia):
        from backend.agents.commercial_agent import handle
        mock_llm.return_value = "No hay stock disponible de ese producto."
        _assert_contrato(await handle("¿hay stock de arroz?", ctx, db_vacia), "commercial")

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_consulta_de_lectura_no_escribe(self, mock_llm, ctx, db_vacia):
        """Una consulta sin acción no debe tocar la DB en ningún agente."""
        from backend.agents.financial_agent import handle
        mock_llm.return_value = "Tienes 0 facturas pendientes."
        await handle("¿cuántas facturas pendientes hay?", ctx, db_vacia)
        db_vacia.commit.assert_not_called()
