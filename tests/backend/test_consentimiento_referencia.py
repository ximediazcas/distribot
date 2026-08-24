"""Opt-in de referencia publica: activarlo tiene que dejar prueba.

La Ley 29733 exige consentimiento demostrable. Antes `permite_referencia` era un
booleano suelto que se activaba con acceso directo a la base y no registraba
cuando, quien ni bajo que texto. Estos tests fijan la regla nueva: no se publica
el nombre de nadie sin dejar traza de quien lo autorizo.
"""

import os
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from backend.database.models import AuditLog, Tenant

JWT_SECRET = os.getenv("JWT_SECRET", "test-secret-key-for-ci-only")


@pytest.fixture
def admin_headers():
    token = jwt.encode(
        {"role": "admin", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        JWT_SECRET,
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def tenant(db_session):
    t = Tenant(id="cliente_ref", nombre="Referencia SAC", activo=True, permite_referencia=False)
    db_session.add(t)
    db_session.commit()
    return t


def _patch(client, headers, **body):
    return client.patch("/admin/tenants/cliente_ref", json=body, headers=headers)


class TestActivacion:
    def test_activar_sin_acreditar_quien_es_rechazado(self, client, admin_headers, tenant, db_session):
        resp = _patch(client, admin_headers, permite_referencia=True)

        assert resp.status_code == 422
        db_session.refresh(tenant)
        assert tenant.permite_referencia is False, "no debe activarse sin acreditacion"

    def test_activar_con_acreditacion_registra_cuando_y_quien(
        self, client, admin_headers, tenant, db_session
    ):
        resp = _patch(
            client, admin_headers,
            permite_referencia=True,
            referencia_consentida_por="Ana Quispe, gerente general, correo del 2026-08-01",
            ciudad="Trujillo",
        )

        assert resp.status_code == 200
        db_session.refresh(tenant)
        assert tenant.permite_referencia is True
        assert tenant.referencia_consentida_at is not None
        assert "Ana Quispe" in tenant.referencia_consentida_por
        assert tenant.ciudad == "Trujillo"

    def test_espacios_en_blanco_no_cuentan_como_acreditacion(
        self, client, admin_headers, tenant, db_session
    ):
        resp = _patch(client, admin_headers, permite_referencia=True, referencia_consentida_por="   ")

        assert resp.status_code == 422
        db_session.refresh(tenant)
        assert tenant.permite_referencia is False


class TestRevocacion:
    def test_revocar_limpia_la_acreditacion(self, client, admin_headers, tenant, db_session):
        _patch(client, admin_headers, permite_referencia=True, referencia_consentida_por="Ana Quispe")

        resp = _patch(client, admin_headers, permite_referencia=False)

        assert resp.status_code == 200
        db_session.refresh(tenant)
        assert tenant.permite_referencia is False
        assert tenant.referencia_consentida_at is None
        assert tenant.referencia_consentida_por is None


class TestAuditLog:
    def test_activar_deja_asiento_en_audit_log(self, client, admin_headers, tenant, db_session):
        _patch(client, admin_headers, permite_referencia=True, referencia_consentida_por="Ana Quispe")

        asiento = (
            db_session.query(AuditLog)
            .filter(AuditLog.tenant_id == "cliente_ref", AuditLog.tabla == "tenants")
            .one()
        )
        assert asiento.accion == "autorizar"
        assert asiento.datos_nuevos["referencia_consentida_por"] == "Ana Quispe"
        assert asiento.datos_anteriores["permite_referencia"] is False

    def test_revocar_deja_su_propio_asiento(self, client, admin_headers, tenant, db_session):
        _patch(client, admin_headers, permite_referencia=True, referencia_consentida_por="Ana Quispe")
        _patch(client, admin_headers, permite_referencia=False)

        asientos = (
            db_session.query(AuditLog)
            .filter(AuditLog.tenant_id == "cliente_ref", AuditLog.tabla == "tenants")
            .order_by(AuditLog.id)
            .all()
        )
        assert [a.accion for a in asientos] == ["autorizar", "revocar"]
        # La revocacion conserva en `datos_anteriores` la prueba de que hubo consentimiento.
        assert asientos[1].datos_anteriores["referencia_consentida_por"] == "Ana Quispe"

    def test_un_rechazo_no_deja_asiento(self, client, admin_headers, tenant, db_session):
        _patch(client, admin_headers, permite_referencia=True)

        assert db_session.query(AuditLog).filter(AuditLog.tabla == "tenants").count() == 0
