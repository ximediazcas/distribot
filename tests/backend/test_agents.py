"""
tests/backend/test_agents.py
Tests de los agentes IA y el orquestador.

Ejecutar:
    pytest tests/backend/test_agents.py -v
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import datetime

from backend.agents.agent_context import AgentContext, add_message, get_history, clear_history
from backend.agents.orchestrator import classify_intent


# ════════════════════════════════════════════════════════════════════════════
# FIXTURES
# ════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def ctx():
    return AgentContext(
        tenant_id="tenant_test",
        user_id=1,
        username="testuser",
        rol="admin",
    )


@pytest.fixture
def mock_db():
    db = MagicMock()
    db.query.return_value.filter.return_value.count.return_value = 0
    db.query.return_value.filter.return_value.order_by.return_value.limit.return_value.all.return_value = []
    db.query.return_value.filter.return_value.first.return_value = None
    db.query.return_value.outerjoin.return_value.filter.return_value.group_by.return_value.all.return_value = []
    db.query.return_value.outerjoin.return_value.filter.return_value.group_by.return_value.having.return_value.all.return_value = []
    db.query.return_value.outerjoin.return_value.filter.return_value.group_by.return_value.having.return_value.count.return_value = 0
    db.query.return_value.filter.return_value.scalar.return_value = 0
    return db


# ════════════════════════════════════════════════════════════════════════════
# TESTS — AgentContext + Historial
# ════════════════════════════════════════════════════════════════════════════

class TestAgentContext:
    def test_add_and_get_history(self):
        clear_history("t1", 99)
        add_message("t1", 99, "user", "Hola")
        add_message("t1", 99, "assistant", "¿En qué puedo ayudarte?")
        history = get_history("t1", 99)
        assert len(history) == 2
        assert history[0]["role"] == "user"
        assert history[0]["content"] == "Hola"
        assert history[1]["role"] == "assistant"

    def test_historial_aislado_por_tenant(self):
        clear_history("tA", 1)
        clear_history("tB", 1)
        add_message("tA", 1, "user", "Mensaje A")
        assert get_history("tB", 1) == []

    def test_historial_trunca_a_20_mensajes(self):
        clear_history("ttrunc", 1)
        for i in range(25):
            add_message("ttrunc", 1, "user", f"msg {i}")
        history = get_history("ttrunc", 1)
        assert len(history) == 20

    def test_clear_history(self):
        add_message("tclr", 1, "user", "test")
        clear_history("tclr", 1)
        assert get_history("tclr", 1) == []


# ════════════════════════════════════════════════════════════════════════════
# TESTS — Orquestador
# ════════════════════════════════════════════════════════════════════════════

class TestOrchestrator:
    @patch("backend.agents.orchestrator.call_llm")
    def test_clasifica_financial(self, mock_llm, ctx):
        mock_llm.return_value = '{"agent":"financial","intent":"generar factura","entities":["factura","IGV"]}'
        result = classify_intent("Necesito generar una factura para el cliente ABC", ctx)
        assert result["agent"] == "financial"

    @patch("backend.agents.orchestrator.call_llm")
    def test_clasifica_logistics(self, mock_llm, ctx):
        mock_llm.return_value = '{"agent":"logistics","intent":"alerta stock bajo","entities":["stock","arroz"]}'
        result = classify_intent("¿Cuál es el stock actual de arroz?", ctx)
        assert result["agent"] == "logistics"

    @patch("backend.agents.orchestrator.call_llm")
    def test_clasifica_commercial(self, mock_llm, ctx):
        mock_llm.return_value = '{"agent":"commercial","intent":"registrar pedido","entities":["leche","Pedro"]}'
        result = classify_intent("Pedro quiere 3 cajas de leche", ctx)
        assert result["agent"] == "commercial"

    @patch("backend.agents.orchestrator.call_llm")
    def test_clasifica_analytics(self, mock_llm, ctx):
        mock_llm.return_value = '{"agent":"analytics","intent":"reporte mensual","entities":["ventas","mes"]}'
        result = classify_intent("¿Por qué bajaron las ventas este mes?", ctx)
        assert result["agent"] == "analytics"

    @patch("backend.agents.orchestrator.call_llm")
    def test_fallback_al_orquestador_en_json_invalido(self, mock_llm, ctx):
        """B13: ante un fallo de clasificación responde el orquestador, no un
        agente de dominio elegido al azar."""
        mock_llm.return_value = "respuesta inválida que no es JSON"
        result = classify_intent("algo ambiguo", ctx)
        assert result["agent"] == "orchestrator"

    @patch("backend.agents.orchestrator.call_llm")
    def test_agente_desconocido_usa_orquestador(self, mock_llm, ctx):
        mock_llm.return_value = '{"agent":"desconocido","intent":"x","entities":[]}'
        result = classify_intent("texto", ctx)
        assert result["agent"] == "orchestrator"


# ════════════════════════════════════════════════════════════════════════════
# TESTS — AgenteFinanciero
# ════════════════════════════════════════════════════════════════════════════

class TestAgenteFinanciero:
    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_respuesta_simple(self, mock_llm, ctx, mock_db):
        from backend.agents.financial_agent import handle
        mock_llm.return_value = "Actualmente tienes 0 facturas pendientes."
        result = await handle("¿Cuántas facturas tengo pendientes?", ctx, mock_db)
        assert result["agent_used"] == "financial"
        assert "response" in result
        assert isinstance(result["actions_taken"], list)

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_crea_factura(self, mock_llm, ctx, mock_db):
        from backend.agents.financial_agent import handle
        mock_llm.return_value = (
            'Te genero la factura ahora mismo.\n'
            '<ACCION>{"tipo":"crear_factura","cliente":"Empresa ABC",'
            '"items":[{"producto":"Arroz","cantidad":10,"precio_unit":50}]}</ACCION>'
        )
        factura_mock = MagicMock()
        factura_mock.id = 1
        factura_mock.numero = "F001-0001"
        factura_mock.cliente = "Empresa ABC"
        factura_mock.subtotal = 500.0
        factura_mock.igv = 90.0
        factura_mock.total = 590.0
        factura_mock.estado = "pendiente"
        factura_mock.pagos = []
        mock_db.query.return_value.filter.return_value.count.return_value = 0

        def mock_refresh(obj):
            obj.id = factura_mock.id
            obj.numero = factura_mock.numero
            obj.cliente = factura_mock.cliente
            obj.subtotal = factura_mock.subtotal
            obj.igv = factura_mock.igv
            obj.total = factura_mock.total
            obj.estado = factura_mock.estado

        mock_db.refresh = mock_refresh
        result = await handle("Genera una factura para Empresa ABC: 10 kg de arroz a S/50", ctx, mock_db)
        assert result["agent_used"] == "financial"
        assert "factura_creada" in result["actions_taken"]
        assert result["data"] is not None

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_pago_con_monto_invalido(self, mock_llm, ctx, mock_db):
        from backend.agents.financial_agent import handle
        mock_llm.return_value = (
            'Registraré el pago.\n'
            '<ACCION>{"tipo":"registrar_pago","factura_id":1,"monto":-100,"metodo":"efectivo"}</ACCION>'
        )
        result = await handle("Registra un pago de -100 a la factura 1", ctx, mock_db)
        assert result["agent_used"] == "financial"
        assert "❌" in result["response"] or "error" in result["response"].lower() or len(result["actions_taken"]) == 0

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_metodo_pago_invalido(self, mock_llm, ctx, mock_db):
        from backend.agents.financial_agent import handle
        mock_llm.return_value = (
            'Proceso el pago.\n'
            '<ACCION>{"tipo":"registrar_pago","factura_id":1,"monto":200,"metodo":"cripto"}</ACCION>'
        )
        result = await handle("Pagar factura 1 con cripto", ctx, mock_db)
        assert "pago_registrado" not in result["actions_taken"]


# ════════════════════════════════════════════════════════════════════════════
# TESTS — AgenteLogístico
# ════════════════════════════════════════════════════════════════════════════

class TestAgenteLogistico:
    @pytest.mark.asyncio
    @patch("backend.agents.logistics_agent.call_llm")
    async def test_respuesta_alertas_stock(self, mock_llm, ctx, mock_db):
        from backend.agents.logistics_agent import handle
        mock_llm.return_value = "No hay productos con stock bajo actualmente."
        result = await handle("¿Hay productos con stock bajo?", ctx, mock_db)
        assert result["agent_used"] == "logistics"
        assert "response" in result
        assert result["data"] is None

    @pytest.mark.asyncio
    @patch("backend.agents.logistics_agent.call_llm")
    async def test_crea_orden_compra(self, mock_llm, ctx, mock_db):
        from backend.agents.logistics_agent import handle
        mock_llm.return_value = (
            'Creo la orden de compra.\n'
            '<ACCION>{"tipo":"crear_orden_compra","proveedor_id":1,'
            '"items":[{"producto_id":1,"nombre":"Arroz","cantidad":50,"precio_unit":45}],'
            '"fecha_entrega_dias":5}</ACCION>'
        )
        proveedor_mock = MagicMock()
        proveedor_mock.id = 1
        proveedor_mock.nombre = "Proveedor Norte"
        mock_db.query.return_value.filter.return_value.first.return_value = proveedor_mock
        orden_mock = MagicMock()
        orden_mock.id = 1
        orden_mock.proveedor_id = 1
        orden_mock.total = 2250.0
        orden_mock.estado = "pendiente"
        orden_mock.fecha_entrega = datetime(2026, 4, 1)

        def mock_refresh(obj):
            obj.id = orden_mock.id
            obj.total = orden_mock.total
            obj.estado = orden_mock.estado
            obj.fecha_entrega = orden_mock.fecha_entrega

        mock_db.refresh = mock_refresh
        result = await handle("Necesito reponer 50 kg de arroz con el proveedor 1", ctx, mock_db)
        assert result["agent_used"] == "logistics"
        assert "orden_compra_creada" in result["actions_taken"]

    @pytest.mark.asyncio
    @patch("backend.agents.logistics_agent.call_llm")
    async def test_orden_con_proveedor_inexistente(self, mock_llm, ctx, mock_db):
        from backend.agents.logistics_agent import handle
        mock_llm.return_value = (
            '<ACCION>{"tipo":"crear_orden_compra","proveedor_id":999,'
            '"items":[{"producto_id":1,"nombre":"Arroz","cantidad":10,"precio_unit":45}],'
            '"fecha_entrega_dias":3}</ACCION>'
        )
        mock_db.query.return_value.filter.return_value.first.return_value = None
        result = await handle("Orden de compra con proveedor 999", ctx, mock_db)
        assert "orden_compra_creada" not in result["actions_taken"]
        assert "❌" in result["response"]


# ════════════════════════════════════════════════════════════════════════════
# TESTS — AgenteComercial
# ════════════════════════════════════════════════════════════════════════════

class TestAgenteComercial:
    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_respuesta_consulta(self, mock_llm, ctx, mock_db):
        from backend.agents.commercial_agent import handle
        mock_llm.return_value = "El producto Arroz tiene 100 unidades disponibles a S/50 c/u."
        result = await handle("¿Cuánto arroz hay disponible?", ctx, mock_db)
        assert result["agent_used"] == "commercial"
        assert "response" in result

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_crea_pedido_con_stock_suficiente(self, mock_llm, ctx, mock_db):
        from backend.agents.commercial_agent import handle
        mock_llm.return_value = (
            'Perfecto, registro el pedido.\n'
            '<ACCION>{"tipo":"crear_pedido","cliente":"Pedro López",'
            '"items":[{"producto_id":1,"nombre":"Leche","cantidad":3,"precio_unit":5}]}</ACCION>'
        )
        mock_db.query.return_value.filter.return_value.scalar.return_value = 100
        pedido_mock = MagicMock()
        pedido_mock.id = 1
        pedido_mock.cliente = "Pedro López"
        pedido_mock.total = 15.0
        pedido_mock.estado = "confirmado"

        def mock_refresh(obj):
            obj.id = pedido_mock.id
            obj.cliente = pedido_mock.cliente
            obj.total = pedido_mock.total
            obj.estado = pedido_mock.estado

        mock_db.refresh = mock_refresh
        result = await handle("Pedro quiere 3 cajas de leche", ctx, mock_db)
        assert result["agent_used"] == "commercial"
        assert "pedido_creado" in result["actions_taken"]

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_rechaza_pedido_sin_stock(self, mock_llm, ctx, mock_db):
        from backend.agents.commercial_agent import handle
        mock_llm.return_value = (
            'Verifico el stock.\n'
            '<ACCION>{"tipo":"crear_pedido","cliente":"Ana","items":['
            '{"producto_id":5,"nombre":"Azúcar","cantidad":500,"precio_unit":3}]}</ACCION>'
        )
        mock_db.query.return_value.filter.return_value.scalar.return_value = 10
        result = await handle("Ana quiere 500 kg de azúcar", ctx, mock_db)
        assert "pedido_creado" not in result["actions_taken"]


# ════════════════════════════════════════════════════════════════════════════
# TESTS — AgenteAnalítico
# ════════════════════════════════════════════════════════════════════════════

class TestAgenteAnalitico:
    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_responde_reporte(self, mock_llm, ctx, mock_db):
        from backend.agents.analytics_agent import handle
        mock_llm.return_value = "En el mes actual las ventas totales fueron S/ 0.00."
        result = await handle("Dame el reporte del mes", ctx, mock_db)
        assert result["agent_used"] == "analytics"
        assert "response" in result
        assert result["data"] is not None
        assert "kpis" in result["data"]
        assert "tendencia" in result["data"]

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_no_escribe_en_db(self, mock_llm, ctx, mock_db):
        from backend.agents.analytics_agent import handle
        mock_llm.return_value = "Aquí el análisis solicitado."
        await handle("Análisis de KPIs", ctx, mock_db)
        mock_db.add.assert_not_called()
        mock_db.commit.assert_not_called()

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    async def test_kpis_tienen_estructura_correcta(self, mock_llm, ctx, mock_db):
        from backend.agents.analytics_agent import handle
        mock_llm.return_value = "KPIs generados."
        result = await handle("Dame los KPIs", ctx, mock_db)
        kpis = result["data"]["kpis"]
        required = {"periodo", "ventas_total", "n_pedidos", "facturado_total", "top_5_productos"}
        assert required.issubset(set(kpis.keys()))


# ════════════════════════════════════════════════════════════════════════════
# TESTS — Orquestador completo (delegación)
# ════════════════════════════════════════════════════════════════════════════

class TestOrquestadorDelegacion:
    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    @patch("backend.agents.orchestrator.call_llm")
    async def test_admin_delega_a_financial(self, mock_orch_llm, mock_fin_llm, ctx, mock_db):
        from backend.agents.orchestrator import handle as orch_handle
        mock_orch_llm.return_value = '{"agent":"financial","intent":"consulta de facturas","entities":["facturas"]}'
        mock_fin_llm.return_value = "No hay facturas pendientes."
        result = await orch_handle("¿Cuántas facturas pendientes tengo?", ctx, mock_db)
        assert result.get("classified_as") == "financial" or result.get("agent_used") == "financial"

    @pytest.mark.asyncio
    @patch("backend.agents.logistics_agent.call_llm")
    @patch("backend.agents.orchestrator.call_llm")
    async def test_admin_delega_a_logistics(self, mock_orch_llm, mock_log_llm, ctx, mock_db):
        from backend.agents.orchestrator import handle as orch_handle
        mock_orch_llm.return_value = '{"agent":"logistics","intent":"stock bajo","entities":["arroz"]}'
        mock_log_llm.return_value = "El arroz tiene stock suficiente."
        result = await orch_handle("¿Cuál es el stock de arroz?", ctx, mock_db)
        assert result.get("classified_as") == "logistics" or result.get("agent_used") == "logistics"

    @pytest.mark.asyncio
    @patch("backend.agents.base_agent.call_llm")
    @patch("backend.agents.orchestrator.call_llm")
    async def test_admin_delega_a_analytics(self, mock_orch_llm, mock_ana_llm, ctx, mock_db):
        from backend.agents.orchestrator import handle as orch_handle
        mock_orch_llm.return_value = '{"agent":"analytics","intent":"reporte KPIs","entities":["ventas"]}'
        mock_ana_llm.return_value = "Reporte del período: ventas estables."
        result = await orch_handle("Dame el reporte de ventas del mes", ctx, mock_db)
        assert result.get("classified_as") == "analytics" or result.get("agent_used") == "analytics"
