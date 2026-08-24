"""GET /api/publico/landing — el unico endpoint sin autenticacion que consulta
a traves de TODOS los tenants.

Estos tests son la red de seguridad de una fuga de datos, no cobertura de rutina:
si alguien afloja el filtro de opt-in o agrega un campo del modelo Tenant al DTO,
se publican en internet nombres de clientes que no dieron permiso. Cada test de
este archivo debe fallar ruidosamente ante ese cambio.
"""

import pytest

from backend.database.models import Producto, Tenant
from backend.features.publico import services as publico_services


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def _cache_limpia():
    """La cache de services.py es de modulo y vive 300 s: sin esto, el segundo
    test leeria el resultado del primero y pasaria por casualidad."""
    publico_services.invalidar_cache()
    yield
    publico_services.invalidar_cache()


def _tenant(db, tenant_id, nombre, *, permite_referencia, activo=True, ciudad="Lima"):
    """Crea y persiste un tenant con el opt-in en el estado pedido."""
    t = Tenant(
        id=tenant_id,
        nombre=nombre,
        activo=activo,
        ciudad=ciudad,
        permite_referencia=permite_referencia,
    )
    db.add(t)
    db.commit()
    return t


def _producto(db, tenant_id, codigo):
    p = Producto(tenant_id=tenant_id, codigo=codigo, nombre=f"Producto {codigo}", activo=True)
    db.add(p)
    db.commit()
    return p


@pytest.fixture
def escenario_opt_in(db_session):
    """Un tenant por cada combinacion de opt-in; solo uno debe salir publicado."""
    _tenant(db_session, "cliente_null",     "Silencio SAC",     permite_referencia=None)
    _tenant(db_session, "cliente_false",    "Negativa SAC",     permite_referencia=False)
    _tenant(db_session, "cliente_inactivo", "Baja SAC",         permite_referencia=True, activo=False)
    _tenant(db_session, "cliente_ok",       "Autorizada SAC",   permite_referencia=True, ciudad="Trujillo")
    return db_session


def _referencias(client):
    resp = client.get("/api/publico/landing")
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["referencias"]


# ── 1. Opt-in expreso ─────────────────────────────────────────────────────────

class TestOptIn:
    """El silencio nunca autoriza: solo `permite_referencia is True` + `activo` publica."""

    def test_solo_aparece_el_tenant_que_autorizo_y_esta_activo(self, client, escenario_opt_in):
        # Arrange — 4 tenants, uno solo califica (fixture escenario_opt_in)

        # Act
        referencias = _referencias(client)

        # Assert
        assert [r["nombre"] for r in referencias] == ["Autorizada SAC"]

    def test_permite_referencia_null_no_aparece(self, client, escenario_opt_in):
        # Arrange / Act
        nombres = [r["nombre"] for r in _referencias(client)]

        # Assert — NULL se trata como falso, no como "no respondio todavia"
        assert "Silencio SAC" not in nombres

    def test_permite_referencia_false_no_aparece(self, client, escenario_opt_in):
        # Arrange / Act
        nombres = [r["nombre"] for r in _referencias(client)]

        # Assert
        assert "Negativa SAC" not in nombres

    def test_tenant_inactivo_no_aparece_aunque_haya_autorizado(self, client, escenario_opt_in):
        # Arrange / Act
        nombres = [r["nombre"] for r in _referencias(client)]

        # Assert — dar de baja al cliente lo saca de la web publica de inmediato
        assert "Baja SAC" not in nombres

    def test_revocar_el_consentimiento_saca_al_tenant_de_la_landing(self, client, db_session, escenario_opt_in):
        # Arrange
        assert [r["nombre"] for r in _referencias(client)] == ["Autorizada SAC"]

        # Act — el cliente retira el permiso
        db_session.query(Tenant).filter_by(id="cliente_ok").update({"permite_referencia": False})
        db_session.commit()
        publico_services.invalidar_cache()

        # Assert
        assert _referencias(client) == []


# ── 2. Forma exacta del contrato ──────────────────────────────────────────────

class TestContratoPublico:
    """El DTO es la lista blanca: si sale una clave de mas, es una fuga."""

    def test_referencia_expone_exactamente_nombre_y_ciudad(self, client, escenario_opt_in):
        # Arrange / Act
        referencias = _referencias(client)

        # Assert — conjunto exacto: falla si alguien agrega id, plan, alert_email…
        assert len(referencias) == 1
        assert set(referencias[0].keys()) == {"nombre", "ciudad"}
        assert referencias[0] == {"nombre": "Autorizada SAC", "ciudad": "Trujillo"}

    def test_la_respuesta_solo_trae_referencias_y_stats(self, client, escenario_opt_in):
        # Arrange / Act
        data = client.get("/api/publico/landing").json()["data"]

        # Assert
        assert set(data.keys()) == {"referencias", "stats"}
        assert set(data["stats"].keys()) == {"distribuidoras", "productos"}

    def test_ningun_campo_sensible_del_tenant_viaja_en_el_cuerpo(self, client, db_session):
        # Arrange — un tenant autorizado con datos que jamas deben publicarse
        t = _tenant(db_session, "cliente_sensible", "Sensible SAC", permite_referencia=True)
        db_session.query(Tenant).filter_by(id=t.id).update({
            "webhook_url": "https://hooks.interno/secreto",
            "alert_email": "gerencia@sensible.pe",
            "plan": "enterprise",
        })
        db_session.commit()

        # Act
        cuerpo = client.get("/api/publico/landing").text

        # Assert — busqueda en el JSON crudo: cubre cualquier anidamiento futuro
        assert "hooks.interno" not in cuerpo
        assert "gerencia@sensible.pe" not in cuerpo
        assert "cliente_sensible" not in cuerpo
        assert "enterprise" not in cuerpo

    def test_ciudad_nula_se_publica_como_null_sin_romper(self, client, db_session):
        # Arrange — la columna ciudad es nullable
        _tenant(db_session, "cliente_sin_ciudad", "Sin Ciudad SAC",
                permite_referencia=True, ciudad=None)

        # Act
        referencias = _referencias(client)

        # Assert
        assert referencias == [{"nombre": "Sin Ciudad SAC", "ciudad": None}]


# ── 3. Exclusion de tenants internos ──────────────────────────────────────────

class TestTenantsInternos:
    """Los tenants demo/test/seed no son clientes: no publican ni inflan cifras."""

    @pytest.fixture
    def escenario_mixto(self, db_session):
        _tenant(db_session, "cliente_real", "Real SAC", permite_referencia=True)
        _producto(db_session, "cliente_real", "REAL-1")

        # Internos: autorizados y activos a proposito, deben quedar fuera igual
        for interno in ("demo_cliente", "test_tenant_1", "seed_datos"):
            _tenant(db_session, interno, f"Interno {interno}", permite_referencia=True)
            _producto(db_session, interno, f"{interno}-1")
            _producto(db_session, interno, f"{interno}-2")
        return db_session

    def test_tenant_demo_no_aparece_en_referencias(self, client, escenario_mixto):
        # Arrange / Act
        nombres = [r["nombre"] for r in _referencias(client)]

        # Assert
        assert nombres == ["Real SAC"]

    def test_tenants_internos_no_suman_en_distribuidoras(self, client, escenario_mixto):
        # Arrange / Act
        stats = client.get("/api/publico/landing").json()["data"]["stats"]

        # Assert — 4 tenants activos en DB, 1 solo es cliente real
        assert stats["distribuidoras"] == 1

    def test_productos_de_tenants_internos_no_suman(self, client, escenario_mixto):
        # Arrange / Act — 7 productos en DB, 6 pertenecen a tenants internos
        stats = client.get("/api/publico/landing").json()["data"]["stats"]

        # Assert
        assert stats["productos"] == 1

    def test_tenant_inactivo_no_suma_en_las_estadisticas(self, client, db_session):
        # Arrange
        _tenant(db_session, "cliente_activo",   "Activa SAC", permite_referencia=False)
        _tenant(db_session, "cliente_apagado",  "Apagada SAC", permite_referencia=False, activo=False)
        _producto(db_session, "cliente_apagado", "OFF-1")

        # Act
        stats = client.get("/api/publico/landing").json()["data"]["stats"]

        # Assert — las stats cuentan tenants activos, no solo los que dieron opt-in
        assert stats == {"distribuidoras": 1, "productos": 0}


# ── 4. Endpoint anonimo ───────────────────────────────────────────────────────

class TestSinAutenticacion:
    def test_responde_200_sin_jwt_ni_api_key_ni_tenant(self, client, escenario_opt_in):
        # Arrange — sin Authorization, sin x-api-key, sin x-tenant-id

        # Act
        resp = client.get("/api/publico/landing")

        # Assert
        assert resp.status_code == 200
        assert resp.json()["success"] is True

    def test_una_api_key_invalida_no_bloquea_la_landing(self, client, escenario_opt_in):
        # Arrange
        headers = {"x-api-key": "clave-basura", "x-tenant-id": "no_existe",
                   "Authorization": "Bearer token-invalido"}

        # Act
        resp = client.get("/api/publico/landing", headers=headers)

        # Assert — es publico: las credenciales rotas se ignoran, no rechazan
        assert resp.status_code == 200

    def test_declara_cache_control_publico(self, client, escenario_opt_in):
        # Arrange / Act
        resp = client.get("/api/publico/landing")

        # Assert — el CDN debe absorber el trafico anonimo
        assert resp.headers["Cache-Control"] == "public, max-age=300"


# ── 5. Caso vacio ─────────────────────────────────────────────────────────────

class TestSinReferencias:
    """Estado real de produccion hoy: nadie autorizo todavia."""

    def test_sin_tenants_devuelve_lista_vacia_y_200(self, client):
        # Arrange — base sin ningun tenant

        # Act
        resp = client.get("/api/publico/landing")

        # Assert — vacio no es error: el frontend oculta la seccion
        assert resp.status_code == 200
        assert resp.json()["data"]["referencias"] == []

    def test_sin_autorizados_no_se_inventan_placeholders(self, client, db_session):
        # Arrange — hay clientes, ninguno dio permiso
        _tenant(db_session, "cliente_1", "Uno SAC", permite_referencia=None)
        _tenant(db_session, "cliente_2", "Dos SAC", permite_referencia=False)

        # Act
        data = client.get("/api/publico/landing").json()["data"]

        # Assert — las stats siguen contando, las referencias no se rellenan
        assert data["referencias"] == []
        assert data["stats"]["distribuidoras"] == 2


# ── 6. Cache TTL ──────────────────────────────────────────────────────────────

class TestCache:
    """El endpoint es anonimo y comparte pool con los tenants que pagan: la cache
    es lo que impide que un refresco a repeticion agote las conexiones."""

    def test_la_segunda_llamada_no_vuelve_a_consultar_la_base(self, client, db_session):
        # Arrange
        _tenant(db_session, "cliente_uno", "Uno SAC", permite_referencia=True)
        assert len(_referencias(client)) == 1

        # Act — aparece un segundo autorizado despues de cachear
        _tenant(db_session, "cliente_dos", "Dos SAC", permite_referencia=True)
        referencias = _referencias(client)

        # Assert — sirve lo cacheado, no relee la base
        assert [r["nombre"] for r in referencias] == ["Uno SAC"]

    def test_invalidar_cache_refleja_los_cambios(self, client, db_session):
        # Arrange
        _tenant(db_session, "cliente_uno", "Uno SAC", permite_referencia=True)
        _referencias(client)
        _tenant(db_session, "cliente_dos", "Dos SAC", permite_referencia=True)

        # Act
        publico_services.invalidar_cache()

        # Assert
        assert [r["nombre"] for r in _referencias(client)] == ["Dos SAC", "Uno SAC"]
