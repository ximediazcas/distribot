"""
Fase 2 — facturar contra un cliente existente en vez de crear uno por nombre.

Antes `crear()` llamaba a get_or_create_cliente(dto.cliente), asi que cada
variante de tipeo del nombre ("Bodega El Tigre" / "bodega el tigre") daba de
alta un cliente nuevo. Ahora el DTO recibe cliente_id y el servicio lo valida.
"""

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.features.finanzas.dtos import FacturaCreateDTO
from backend.features.finanzas.services import FacturasService

_ITEMS = [{"producto": "Arroz", "cantidad": 2, "precio_unit": 10.0}]


class _RepoStub:
    """Evita tocar la DB: solo interesa la guarda de cliente inexistente."""
    _tenant_id = "t1"

    def __init__(self, cliente):
        self._cliente = cliente

    def get_cliente(self, cliente_id):
        return self._cliente


def _service(cliente):
    svc = object.__new__(FacturasService)
    svc._repo = _RepoStub(cliente)
    svc._db   = None
    return svc


class TestDTO:
    def test_acepta_cliente_id(self):
        dto = FacturaCreateDTO(cliente_id=7, items=_ITEMS)
        assert dto.cliente_id == 7

    @pytest.mark.parametrize("valor", [0, -1])
    def test_rechaza_id_no_positivo(self, valor):
        with pytest.raises(ValidationError):
            FacturaCreateDTO(cliente_id=valor, items=_ITEMS)

    def test_cliente_id_es_obligatorio(self):
        with pytest.raises(ValidationError):
            FacturaCreateDTO(items=_ITEMS)

    def test_ya_no_acepta_nombre_suelto(self):
        """El contrato viejo (cliente: str) creaba duplicados por typo."""
        with pytest.raises(ValidationError):
            FacturaCreateDTO(cliente="Bodega El Tigre", items=_ITEMS)


class TestGuardaDeCliente:
    def test_cliente_inexistente_lanza_404(self):
        dto = FacturaCreateDTO(cliente_id=999, items=_ITEMS)
        with pytest.raises(HTTPException) as exc:
            _service(cliente=None).crear(dto, usuario_id=1)
        assert exc.value.status_code == 404

    def test_cliente_de_otro_tenant_no_resuelve(self):
        """get_cliente filtra por tenant_id, asi que devuelve None -> 404."""
        dto = FacturaCreateDTO(cliente_id=1, items=_ITEMS)
        with pytest.raises(HTTPException) as exc:
            _service(cliente=None).crear(dto, usuario_id=1)
        assert exc.value.status_code == 404
