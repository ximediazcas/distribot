"""
tests/backend/test_subscription_service.py
Tests de SubscriptionService — race conditions, ACID, SELECT FOR UPDATE.
"""

import pytest
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from backend.services.subscription_service import SubscriptionService
from backend.database.models import Tenant, SubscriptionPlan, TenantSubscription, AuditLog


# ════════════════════════════════════════════════════════════════════════════
# FIXTURES
# ════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def mock_db():
    return MagicMock(spec=Session)


@pytest.fixture
def subscription_service(mock_db):
    return SubscriptionService(mock_db)


@pytest.fixture
def mock_tenant():
    tenant = MagicMock(spec=Tenant)
    tenant.id = "tenant_test_123"
    tenant.nombre = "Test Tenant"
    tenant.plan = None
    tenant.activo = True
    return tenant


@pytest.fixture
def mock_plan():
    plan = MagicMock(spec=SubscriptionPlan)
    plan.id = "starter"
    plan.nombre = "Plan Starter"
    plan.precio_mes = 99.99
    plan.activo = True
    return plan


@pytest.fixture
def mock_subscription(mock_tenant):
    sub = MagicMock(spec=TenantSubscription)
    sub.id = 1
    sub.tenant_id = mock_tenant.id
    sub.plan_id = "starter"
    sub.estado = "activo"
    sub.fecha_inicio = datetime.now(timezone.utc)
    sub.fecha_renovacion = datetime.now(timezone.utc) + timedelta(days=30)
    sub.ciclo = "mensual"
    sub.precio_pactado = 99.99
    sub.notas = "Test subscription"
    sub.updated_at = None
    return sub


# ════════════════════════════════════════════════════════════════════════════
# TESTS — create_subscription
# ════════════════════════════════════════════════════════════════════════════

class TestCreateSubscription:
    def test_create_subscription_usa_with_for_update(
        self, subscription_service, mock_db, mock_tenant, mock_plan
    ):
        query_mock = MagicMock()
        filter_mock = MagicMock()
        for_update_mock = MagicMock()
        mock_db.query.return_value = query_mock
        query_mock.filter.return_value = filter_mock
        filter_mock.with_for_update.return_value = for_update_mock
        for_update_mock.first.return_value = None
        mock_db.query.return_value.filter.return_value.first.return_value = mock_plan
        mock_db.flush = MagicMock()
        mock_db.commit = MagicMock()
        subscription_service.create_subscription(
            tenant_id="tenant_test_123",
            plan_id="starter",
            ciclo="mensual",
            precio_pactado=99.99,
            notas="Test",
            usuario_id=1,
        )
        filter_mock.with_for_update.assert_called_once()

    def test_create_subscription_falla_si_existe_activa(
        self, subscription_service, mock_db, mock_subscription, mock_plan
    ):
        query_mock = MagicMock()
        filter_mock = MagicMock()
        for_update_mock = MagicMock()
        mock_db.query.return_value = query_mock
        query_mock.filter.return_value = filter_mock
        filter_mock.with_for_update.return_value = for_update_mock
        for_update_mock.first.return_value = mock_subscription
        with pytest.raises(ValueError, match="ya tiene suscripción activa"):
            subscription_service.create_subscription(
                tenant_id="tenant_test_123",
                plan_id="starter",
            )


# ════════════════════════════════════════════════════════════════════════════
# TESTS — update_plan
# ════════════════════════════════════════════════════════════════════════════

class TestUpdatePlan:
    def test_update_plan_falla_si_no_existe(self, subscription_service, mock_db):
        query_mock = MagicMock()
        filter_mock = MagicMock()
        for_update_mock = MagicMock()
        mock_db.query.return_value = query_mock
        query_mock.filter.return_value = filter_mock
        filter_mock.with_for_update.return_value = for_update_mock
        for_update_mock.first.return_value = None
        mock_db.begin_nested.return_value.__enter__ = MagicMock()
        mock_db.begin_nested.return_value.__exit__ = MagicMock(return_value=False)
        with pytest.raises(ValueError, match="No subscription found"):
            subscription_service.update_plan(
                tenant_id="tenant_test_123",
                plan_id="comercial",
            )


# ════════════════════════════════════════════════════════════════════════════
# TESTS — suspend_tenant / activate_tenant
# ════════════════════════════════════════════════════════════════════════════

class TestSuspendActivate:
    def test_suspend_tenant_desactiva_tenant(
        self, subscription_service, mock_db, mock_subscription, mock_tenant
    ):
        query_mock = MagicMock()
        filter_mock = MagicMock()
        for_update_mock = MagicMock()
        mock_db.query.return_value = query_mock
        query_mock.filter.return_value = filter_mock
        filter_mock.with_for_update.return_value = for_update_mock
        for_update_mock.first.return_value = mock_subscription
        tenant_query = MagicMock()
        mock_db.query.side_effect = [query_mock, tenant_query]
        tenant_query.filter.return_value.first.return_value = mock_tenant
        mock_db.commit = MagicMock()
        subscription_service.suspend_tenant(tenant_id="tenant_test_123", reason="Test")
        assert mock_tenant.activo is False

    def test_activate_tenant_reactiva_tenant(
        self, subscription_service, mock_db, mock_subscription, mock_tenant
    ):
        mock_subscription.estado = "suspendido"
        mock_tenant.activo = False
        query_mock = MagicMock()
        filter_mock = MagicMock()
        for_update_mock = MagicMock()
        mock_db.query.return_value = query_mock
        query_mock.filter.return_value = filter_mock
        filter_mock.with_for_update.return_value = for_update_mock
        for_update_mock.first.return_value = mock_subscription
        tenant_query = MagicMock()
        mock_db.query.side_effect = [query_mock, tenant_query]
        tenant_query.filter.return_value.first.return_value = mock_tenant
        mock_db.commit = MagicMock()
        subscription_service.activate_tenant(tenant_id="tenant_test_123")
        assert mock_tenant.activo is True


# ════════════════════════════════════════════════════════════════════════════
# TESTS — ACID Integrity
# ════════════════════════════════════════════════════════════════════════════

class TestAcidIntegrity:
    def test_create_subscription_rollback_en_error(
        self, subscription_service, mock_db, mock_tenant, mock_plan
    ):
        query_mock = MagicMock()
        filter_mock = MagicMock()
        for_update_mock = MagicMock()
        mock_db.query.return_value = query_mock
        query_mock.filter.return_value = filter_mock
        filter_mock.with_for_update.return_value = for_update_mock
        for_update_mock.first.return_value = None
        mock_db.add.side_effect = IntegrityError("Duplicate key", None, None)
        mock_db.flush = MagicMock()
        mock_db.rollback = MagicMock()
        with pytest.raises(ValueError, match="Error creating subscription"):
            subscription_service.create_subscription(
                tenant_id="tenant_test_123",
                plan_id="starter",
            )
        mock_db.rollback.assert_called()
