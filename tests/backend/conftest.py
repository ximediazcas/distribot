"""
Fixtures compartidos para todos los tests de backend.
Provee: db_session (SQLite en memoria), tenant_demo, usuario_demo, mock_llm.
"""

import os
# Establecer variables de entorno ANTES de importar módulos de backend,
# para que connection.py cree un engine SQLite compatible en vez de fallar.
os.environ.setdefault("DATABASE_URL",  "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET",    "test-secret-for-ci")
os.environ.setdefault("API_KEY_SALT",  "test-salt-for-ci")
os.environ.setdefault("ADMIN_SECRET",  "test-admin-secret-for-ci")

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from unittest.mock import MagicMock, AsyncMock, patch

from backend.database.models import Base
from backend.database.connection import get_db_dep
from backend.main import app


# ── Motor SQLite en memoria ───────────────────────────────────────────────────

@pytest.fixture(scope="session")
def engine():
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)


@pytest.fixture
def db_session(engine):
    """Sesión de BD aislada por test; hace rollback al finalizar."""
    connection = engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(bind=connection)
    session = Session()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


# ── Fixtures de datos de prueba ───────────────────────────────────────────────

@pytest.fixture
def tenant_demo(db_session):
    from backend.database.models import Tenant
    tenant = Tenant(id="demo_tenant", nombre="Demo SA", activo=True)
    db_session.add(tenant)
    db_session.commit()
    return tenant


@pytest.fixture
def usuario_demo(db_session, tenant_demo):
    from backend.database.models import User
    user = User(
        tenant_id=tenant_demo.id,
        username="admin_test",
        password_hash="$2b$12$fakehashfakehashfakeh",
        rol="admin",
        activo=True,
    )
    db_session.add(user)
    db_session.commit()
    return user


# ── Mock LLM ─────────────────────────────────────────────────────────────────

@pytest.fixture
def mock_llm():
    """Reemplaza call_llm para devolver respuesta fija; evita llamadas reales a la API."""
    with patch("backend.services.llm_service.LLMService.chat") as m:
        m.return_value = ("Respuesta de prueba.", 10, 20)
        yield m


# ── Override FastAPI dependency ───────────────────────────────────────────────

@pytest.fixture
def client(db_session):
    """TestClient con DB inyectada."""
    from fastapi.testclient import TestClient

    def override_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db_dep] = override_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
