"""
B05/B06 — filtros de /api/lotes y /api/transferencias.
Cubre solo lo que estaba roto: `search` (lotes y transferencias) y el rango
de fechas de transferencias. Falla si alguien vuelve a ignorar los parámetros.
"""

from datetime import datetime

import pytest

from backend.api.routes_auth import require_jwt
from backend.database.models import (
    Categoria, Lote, Producto, Sede, Transferencia,
)
from backend.main import app


@pytest.fixture
def datos_inventario(db_session, tenant_demo):
    cat = Categoria(tenant_id=tenant_demo.id, nombre="Abarrotes")
    db_session.add(cat)
    db_session.flush()

    arroz  = Producto(tenant_id=tenant_demo.id, codigo="PRD001", nombre="Arroz Costeno 5kg",
                      categoria_id=cat.id, unidad="SACO", stock_min=10, activo=True)
    aceite = Producto(tenant_id=tenant_demo.id, codigo="PRD002", nombre="Aceite Primor 1L",
                      categoria_id=cat.id, unidad="UND", stock_min=5, activo=True)
    norte = Sede(tenant_id=tenant_demo.id, nombre="Almacen Norte", activo=True)
    sur   = Sede(tenant_id=tenant_demo.id, nombre="Almacen Sur",   activo=True)
    db_session.add_all([arroz, aceite, norte, sur])
    db_session.flush()

    db_session.add_all([
        Lote(tenant_id=tenant_demo.id, producto_id=arroz.id,  sede_id=norte.id,
             lote_codigo="L010726-PRD001", cantidad=50, activo=True),
        Lote(tenant_id=tenant_demo.id, producto_id=aceite.id, sede_id=norte.id,
             lote_codigo="L020726-PRD002", cantidad=30, activo=True),
    ])
    db_session.add_all([
        Transferencia(tenant_id=tenant_demo.id, producto_id=arroz.id,
                      sede_origen_id=norte.id, sede_destino_id=sur.id,
                      cantidad=5, estado="completada", fecha=datetime(2026, 5, 10)),
        Transferencia(tenant_id=tenant_demo.id, producto_id=aceite.id,
                      sede_origen_id=sur.id, sede_destino_id=norte.id,
                      cantidad=8, estado="completada", fecha=datetime(2026, 7, 20)),
    ])
    db_session.commit()
    return tenant_demo


@pytest.fixture
def client_admin(client, tenant_demo):
    """TestClient con require_jwt resuelto al tenant de prueba."""
    app.dependency_overrides[require_jwt] = lambda: {
        "tenant_id": tenant_demo.id, "username": "admin_test", "rol": "admin", "user_id": 1,
    }
    yield client
    app.dependency_overrides.pop(require_jwt, None)


def _total(resp):
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["total"]


class TestFiltroLotes:
    def test_sin_search_devuelve_todos(self, client_admin, datos_inventario):
        assert _total(client_admin.get("/api/lotes")) == 2

    def test_search_por_nombre_de_producto(self, client_admin, datos_inventario):
        assert _total(client_admin.get("/api/lotes?search=arroz")) == 1

    def test_search_por_codigo_de_lote(self, client_admin, datos_inventario):
        assert _total(client_admin.get("/api/lotes?search=L020726")) == 1

    def test_search_sin_coincidencias(self, client_admin, datos_inventario):
        assert _total(client_admin.get("/api/lotes?search=zzzz")) == 0


class TestFiltroTransferencias:
    def test_sin_filtros_devuelve_todas(self, client_admin, datos_inventario):
        assert _total(client_admin.get("/api/transferencias")) == 2

    def test_search_por_producto(self, client_admin, datos_inventario):
        assert _total(client_admin.get("/api/transferencias?search=aceite")) == 1

    def test_fecha_desde(self, client_admin, datos_inventario):
        assert _total(client_admin.get("/api/transferencias?fecha_desde=2026-07-01")) == 1

    def test_fecha_hasta_incluye_el_dia_completo(self, client_admin, datos_inventario):
        assert _total(client_admin.get("/api/transferencias?fecha_hasta=2026-05-10")) == 1

    def test_filtros_combinados(self, client_admin, datos_inventario):
        r = client_admin.get("/api/transferencias?search=arroz&fecha_hasta=2026-05-31")
        assert _total(r) == 1
        r = client_admin.get("/api/transferencias?search=arroz&fecha_desde=2026-07-01")
        assert _total(r) == 0


class TestFiltroPorSede:
    """El fixture tiene una transferencia norte->sur y otra sur->norte, asi que
    origen y destino distinguen lo que `sede_id` (origen OR destino) no puede."""

    def _sedes(self, db_session, tenant_demo):
        norte = db_session.query(Sede).filter_by(tenant_id=tenant_demo.id, nombre="Almacen Norte").one()
        sur   = db_session.query(Sede).filter_by(tenant_id=tenant_demo.id, nombre="Almacen Sur").one()
        return norte.id, sur.id

    def test_sede_id_no_distingue_sentido(self, client_admin, datos_inventario, db_session, tenant_demo):
        """Con OR, cualquiera de las dos sedes devuelve las 2 transferencias:
        es exactamente por lo que el filtro parecia no hacer nada."""
        norte, sur = self._sedes(db_session, tenant_demo)
        assert _total(client_admin.get(f"/api/transferencias?sede_id={norte}")) == 2
        assert _total(client_admin.get(f"/api/transferencias?sede_id={sur}"))   == 2

    def test_origen_filtra_lo_que_sale(self, client_admin, datos_inventario, db_session, tenant_demo):
        norte, sur = self._sedes(db_session, tenant_demo)
        assert _total(client_admin.get(f"/api/transferencias?sede_origen_id={norte}")) == 1
        assert _total(client_admin.get(f"/api/transferencias?sede_origen_id={sur}"))   == 1

    def test_destino_filtra_lo_que_entra(self, client_admin, datos_inventario, db_session, tenant_demo):
        norte, sur = self._sedes(db_session, tenant_demo)
        assert _total(client_admin.get(f"/api/transferencias?sede_destino_id={norte}")) == 1
        assert _total(client_admin.get(f"/api/transferencias?sede_destino_id={sur}"))   == 1

    def test_origen_y_destino_combinados(self, client_admin, datos_inventario, db_session, tenant_demo):
        norte, sur = self._sedes(db_session, tenant_demo)
        r = client_admin.get(f"/api/transferencias?sede_origen_id={norte}&sede_destino_id={sur}")
        assert _total(r) == 1
        # el sentido inverso no existe entre esos dos extremos... salvo la otra fila
        r = client_admin.get(f"/api/transferencias?sede_origen_id={norte}&sede_destino_id={norte}")
        assert _total(r) == 0
