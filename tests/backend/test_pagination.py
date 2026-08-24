"""
tests/backend/test_pagination.py
Tests de paginación de los 4 endpoints principales.
Usa un fixture que inyecta la misma DB session que el API y mockea el JWT.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.main import app
from backend.database.connection import get_db_dep
from backend.api.routes_auth import require_jwt
from backend.database.models import (
    Tenant, User, Producto, Proveedor, Lote, Transferencia,
    Sede, Categoria, Stock,
)


# ── Fixture: TestClient con DB inyectada + JWT mockeado ──────────────────────

@pytest.fixture
def auth_client(db_session: Session):
    """TestClient con la misma DB session que el API y require_jwt mockeado."""
    fake_payload = {
        "tenant_id": "test_tenant",
        "user_id":   1,
        "username":  "testuser",
        "rol":       "admin",
        "plan":      "professional",
    }

    def _override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db_dep]  = _override_db
    app.dependency_overrides[require_jwt] = lambda: fake_payload

    with TestClient(app) as c:
        yield c, "test_tenant", db_session

    app.dependency_overrides.clear()


@pytest.fixture
def seed_tenant(db_session: Session):
    """Crea el tenant y usuario mínimos requeridos por las FK."""
    tenant = Tenant(id="test_tenant", nombre="Test Tenant", activo=True)
    user   = User(
        tenant_id="test_tenant",
        username="testuser",
        password_hash="$2b$12$fakehashfakehashfakeh",
        rol="admin",
        activo=True,
    )
    db_session.add(tenant)
    db_session.add(user)
    db_session.commit()
    return tenant


# ════════════════════════════════════════════════════════════════════════════
# Productos
# ════════════════════════════════════════════════════════════════════════════

class TestProductosPaginacion:
    def test_productos_default_page(self, auth_client, seed_tenant):
        client, tenant_id, db = auth_client
        for i in range(100):
            db.add(Producto(tenant_id=tenant_id, codigo=f"P{i:03d}",
                            nombre=f"Producto {i}", activo=True))
        db.commit()

        resp = client.get("/api/productos")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["page"]     == 1
        assert data["data"]["per_page"] == 50
        assert data["data"]["total"]    == 100
        assert data["data"]["pages"]    == 2
        assert len(data["data"]["items"]) == 50

    def test_productos_page_2(self, auth_client, seed_tenant):
        client, tenant_id, db = auth_client
        for i in range(100):
            db.add(Producto(tenant_id=tenant_id, codigo=f"Q{i:03d}",
                            nombre=f"Producto {i}", activo=True))
        db.commit()

        resp = client.get("/api/productos?page=2")
        assert resp.status_code == 200
        data = resp.json()
        assert data["data"]["page"]  == 2
        assert data["data"]["total"] == 100
        assert len(data["data"]["items"]) == 50

    def test_productos_per_page_custom(self, auth_client, seed_tenant):
        client, tenant_id, db = auth_client
        for i in range(60):
            db.add(Producto(tenant_id=tenant_id, codigo=f"R{i:03d}",
                            nombre=f"Producto {i}", activo=True))
        db.commit()

        resp = client.get("/api/productos?per_page=25")
        assert resp.status_code == 200
        data = resp.json()
        assert data["data"]["per_page"] == 25
        assert len(data["data"]["items"]) == 25
        assert data["data"]["pages"]    == 3


# ════════════════════════════════════════════════════════════════════════════
# Proveedores
# ════════════════════════════════════════════════════════════════════════════

class TestProveedoresPaginacion:
    def test_proveedores_paginado(self, auth_client, seed_tenant):
        client, tenant_id, db = auth_client
        for i in range(30):
            db.add(Proveedor(tenant_id=tenant_id, nombre=f"Proveedor {i}", activo=True))
        db.commit()

        resp = client.get("/api/proveedores")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["total"] == 30
        assert data["data"]["page"]  == 1
        assert len(data["data"]["items"]) == 30


# ════════════════════════════════════════════════════════════════════════════
# Lotes
# ════════════════════════════════════════════════════════════════════════════

class TestLotesPaginacion:
    def test_lotes_paginado(self, auth_client, seed_tenant):
        client, tenant_id, db = auth_client
        sede = Sede(tenant_id=tenant_id, nombre="Sede 1", activo=True)
        cat  = Categoria(tenant_id=tenant_id, nombre="Cat 1")
        db.add(sede); db.add(cat); db.commit()

        prod = Producto(tenant_id=tenant_id, codigo="PROD1",
                        nombre="Producto Base", categoria_id=cat.id, activo=True)
        db.add(prod); db.commit()

        for i in range(75):
            db.add(Lote(tenant_id=tenant_id, producto_id=prod.id,
                        lote_codigo=f"LOT{i:03d}", cantidad=10 + i,
                        sede_id=sede.id, activo=True))
        db.commit()

        resp = client.get("/api/lotes")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert data["data"]["total"] == 75
        assert data["data"]["page"]  == 1
        assert len(data["data"]["items"]) == 50
