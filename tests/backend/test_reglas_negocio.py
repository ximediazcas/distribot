"""
Lote 3 — reglas de negocio que antes no existían o no se validaban en backend.
B10: transiciones y edición de órdenes de compra.
B11: transiciones y edición de pedidos de venta.
B12: validación de documento por tipo (RUC / DNI / CE).
"""

import pytest
from fastapi import HTTPException

from backend.core.documentos import validar_documento
from backend.features.finanzas.services import (
    _ESTADOS_ORDEN_EDITABLE,
    _TRANSICIONES_ORDEN,
    _TRANSICIONES_ROL,
)
from backend.features.pedidos.services import (
    _ESTADOS_PEDIDO_EDITABLE,
    _TRANSICIONES_PEDIDO,
)


class TestValidarDocumento:
    @pytest.mark.parametrize("tipo,numero", [
        ("RUC", "20123456789"), ("RUC", "10123456789"),
        ("RUC", "15123456789"), ("RUC", "17123456789"),
        ("DNI", "12345678"),
        ("CE",  "001234567"),
        ("PASAPORTE", "AB123456"),   # tipo sin regla: no bloquea
        ("RUC", ""),                 # documento opcional
        (None,  "12345678"),         # sin tipo declarado
    ])
    def test_validos_no_lanzan(self, tipo, numero):
        validar_documento(tipo, numero)

    @pytest.mark.parametrize("tipo,numero", [
        ("RUC", "2012345678"),       # 10 dígitos
        ("RUC", "201234567890"),     # 12 dígitos
        ("RUC", "2012345678A"),      # con letra
        ("RUC", "99123456789"),      # prefijo inválido
        ("DNI", "1234567"),          # 7 dígitos
        ("DNI", "123456789"),        # 9 dígitos
        ("DNI", "1234567A"),         # con letra
        ("CE",  "123"),              # muy corto
    ])
    def test_invalidos_lanzan_400(self, tipo, numero):
        with pytest.raises(HTTPException) as exc:
            validar_documento(tipo, numero)
        assert exc.value.status_code == 400
        assert exc.value.detail  # mensaje explicativo, no genérico

    def test_tipo_case_insensitive(self):
        with pytest.raises(HTTPException):
            validar_documento("dni", "123")


class TestTransicionesOrden:
    def test_en_proceso_puede_recibirse(self):
        """B10: antes en_proceso solo permitía cancelar."""
        assert "recibida" in _TRANSICIONES_ORDEN["en_proceso"]
        assert "cancelada" in _TRANSICIONES_ORDEN["en_proceso"]

    def test_estados_cerrados_son_terminales(self):
        assert _TRANSICIONES_ORDEN.get("recibida", set()) == set()
        assert _TRANSICIONES_ORDEN.get("cancelada", set()) == set()

    def test_logistica_recibe_en_proceso(self):
        assert "recibida" in _TRANSICIONES_ROL["logistica"]["en_proceso"]

    def test_finanzas_no_recibe_mercaderia(self):
        assert "recibida" not in _TRANSICIONES_ROL["finanzas"]["en_proceso"]

    def test_editable_solo_mientras_abierta(self):
        assert _ESTADOS_ORDEN_EDITABLE == {"pendiente", "aprobada", "en_proceso"}
        assert "recibida"  not in _ESTADOS_ORDEN_EDITABLE
        assert "cancelada" not in _ESTADOS_ORDEN_EDITABLE

    def test_restriccion_por_rol_es_subconjunto_del_global(self):
        """Un rol nunca puede habilitar una transición que el flujo global no permite."""
        for rol, estados in _TRANSICIONES_ROL.items():
            for estado, permitidos in estados.items():
                assert permitidos <= _TRANSICIONES_ORDEN.get(estado, set()), (rol, estado)


class TestTransicionesPedido:
    def test_cancelado_se_puede_reabrir(self):
        """B11: un pedido cancelado no tenía ninguna salida."""
        assert _TRANSICIONES_PEDIDO["cancelado"] == {"pendiente"}

    def test_entregado_es_terminal(self):
        assert _TRANSICIONES_PEDIDO["entregado"] == set()

    def test_confirmado_puede_volver_a_pendiente(self):
        assert "pendiente" in _TRANSICIONES_PEDIDO["confirmado"]

    def test_editable_salvo_entregado(self):
        assert "entregado" not in _ESTADOS_PEDIDO_EDITABLE
        assert _ESTADOS_PEDIDO_EDITABLE == {"pendiente", "confirmado", "cancelado"}

    def test_todos_los_destinos_son_estados_conocidos(self):
        estados = set(_TRANSICIONES_PEDIDO)
        for origen, destinos in _TRANSICIONES_PEDIDO.items():
            assert destinos <= estados, origen
