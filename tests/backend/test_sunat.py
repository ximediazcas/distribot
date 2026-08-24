"""
Tests de Feature 1 — Integración SUNAT.
Cubre: validación RUC, cache, cuota addon, aislamiento tenant, nota crédito, correlativo.
"""
import os
import pytest

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("JWT_SECRET",   "test-secret")
os.environ.setdefault("API_KEY_SALT", "test-salt")
os.environ.setdefault("ADMIN_SECRET", "test-admin-secret")
os.environ.setdefault("SUNAT_ENCRYPT_KEY", "Dsg3x8xFK7xRBAbQRWfPHN1HY-HaCrv3VlGFcyLyNW8=")

from decimal import Decimal
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
import pytest

# Importar modelos SUNAT ANTES de que el engine cree las tablas (fixture scope=session)
from backend.features.sunat.models import (  # noqa: F401
    SunatDocumento,
    SunatRucCache,
    SunatConfiguracion,
    RetencionPercepcion,
)
from backend.features.sunat.services import SunatService, SunatConfigService
from backend.features.sunat.dtos import (
    EmitirFacturaDTO,
    NotaCreditoDTO,
    NotaDebitoDTO,
    ItemNotaCreditoDTO,
    SunatConfigUpdateDTO,
)
from backend.features.sunat.validation import validate_ruc_format
from backend.features.sunat.providers.factory import SunatProviderFactory
from backend.features.sunat.providers.mock import MockProvider


# ─── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def cliente_demo(db_session, tenant_demo):
    from backend.database.models import Cliente
    cliente = Cliente(
        tenant_id=tenant_demo.id,
        nombre="Cliente Test",
        numero_documento="20000000001",
        activo=True,
    )
    db_session.add(cliente)
    db_session.flush()
    return cliente


@pytest.fixture
def factura_demo(db_session, tenant_demo, cliente_demo):
    from backend.database.models import Factura
    factura = Factura(
        tenant_id=tenant_demo.id,
        cliente_id=cliente_demo.id,
        numero="F001-0001",
        subtotal=Decimal("100.00"),
        igv=Decimal("18.00"),
        total=Decimal("118.00"),
        estado="pendiente",
    )
    db_session.add(factura)
    db_session.flush()
    return factura


@pytest.fixture
def factura_anulada(db_session, tenant_demo, cliente_demo):
    from backend.database.models import Factura
    factura = Factura(
        tenant_id=tenant_demo.id,
        cliente_id=cliente_demo.id,
        numero="F001-0002",
        subtotal=Decimal("50.00"),
        igv=Decimal("9.00"),
        total=Decimal("59.00"),
        estado="anulada",
    )
    db_session.add(factura)
    db_session.flush()
    return factura


@pytest.fixture
def sunat_config_demo(db_session, tenant_demo):
    cfg = SunatConfiguracion(
        tenant_id=tenant_demo.id,
        provider_code="mock",
        ruc="20100070970",
        razon_social="EMPRESA DEMO SA",
        serie_factura="F001",
        serie_boleta="B001",
        siguiente_correlativo_factura=1,
        siguiente_correlativo_boleta=1,
    )
    db_session.add(cfg)
    db_session.flush()
    return cfg


@pytest.fixture
def addon_sunat_activo(db_session, tenant_demo):
    from backend.database.models import AddonSubscription
    addon = AddonSubscription(
        tenant_id=tenant_demo.id,
        addon_code="sunat",
        activo=True,
        precio_mes=Decimal("99.00"),
        limite_mes=100,
    )
    db_session.add(addon)
    db_session.flush()
    return addon


@pytest.fixture
def addon_sunat_sin_limite(db_session, tenant_demo):
    from backend.database.models import AddonSubscription
    addon = AddonSubscription(
        tenant_id=tenant_demo.id,
        addon_code="sunat",
        activo=True,
        precio_mes=Decimal("299.00"),
        limite_mes=None,
    )
    db_session.add(addon)
    db_session.flush()
    return addon


# ─── Tests de validación de RUC ──────────────────────────────────────────────

class TestValidacionRuc:
    def test_ruc_valido_20_digito(self):
        # RUC de persona jurídica comienza con 20
        assert validate_ruc_format("20100070970") is True

    def test_ruc_valido_10_digito(self):
        # RUC de persona natural comienza con 10
        assert validate_ruc_format("10467793549") is True

    def test_ruc_longitud_incorrecta(self):
        assert validate_ruc_format("2010007097") is False   # 10 dígitos
        assert validate_ruc_format("201000709700") is False  # 12 dígitos

    def test_ruc_no_numerico(self):
        assert validate_ruc_format("2010007097X") is False

    def test_ruc_digito_verificador_incorrecto(self):
        assert validate_ruc_format("20100070971") is False


# ─── Tests de cache de RUC ────────────────────────────────────────────────────

class TestRucCache:
    def test_cache_miss_llama_provider(self, db_session, tenant_demo, sunat_config_demo):
        svc = SunatService()
        ruc = "20100070970"
        result = svc.validate_ruc(db_session, tenant_demo.id, ruc)
        assert result.ruc == ruc
        assert result.razon_social != ""
        # El registro debe haber quedado en cache
        from backend.features.sunat.repositories import SunatRucCacheRepository
        cache = SunatRucCacheRepository(db_session).get_ruc(ruc)
        assert cache is not None
        assert cache.ruc == ruc

    def test_cache_hit_no_llama_provider(self, db_session, tenant_demo, sunat_config_demo):
        ruc = "20100070970"
        cached = SunatRucCache(
            ruc=ruc,
            razon_social="EMPRESA CACHEADA SA",
            direccion="Av. Cached 123",
            activo=True,
            fetched_at=datetime.now(timezone.utc),
        )
        db_session.add(cached)
        db_session.flush()

        svc = SunatService()
        with patch.object(MockProvider, "validate_ruc") as mock_provider:
            result = svc.validate_ruc(db_session, tenant_demo.id, ruc)
            mock_provider.assert_not_called()

        assert result.razon_social == "EMPRESA CACHEADA SA"

    def test_cache_expirado_llama_provider(self, db_session, tenant_demo, sunat_config_demo):
        ruc = "20100070970"
        viejo = SunatRucCache(
            ruc=ruc,
            razon_social="EMPRESA VIEJA SA",
            direccion="Av. Vieja 1",
            activo=True,
            fetched_at=datetime.now(timezone.utc) - timedelta(hours=25),
        )
        db_session.add(viejo)
        db_session.flush()

        svc = SunatService()
        result = svc.validate_ruc(db_session, tenant_demo.id, ruc)
        # MockProvider devuelve otro nombre → el cache fue refrescado
        assert "EMPRESA VIEJA SA" not in result.razon_social

    def test_ruc_invalido_levanta_400(self, db_session, tenant_demo):
        svc = SunatService()
        with pytest.raises(HTTPException) as exc_info:
            svc.validate_ruc(db_session, tenant_demo.id, "12345678901")  # dígito verificador malo
        assert exc_info.value.status_code == 400


# ─── Tests de cuota addon ─────────────────────────────────────────────────────

class TestAddonCuota:
    def test_sin_addon_levanta_402(self, db_session, tenant_demo, factura_demo, sunat_config_demo):
        svc = SunatService()
        with pytest.raises(HTTPException) as exc_info:
            svc.emit_factura(
                db_session, tenant_demo.id, factura_demo.id,
                tipo_doc="01", modo="testing", user_id=None,
            )
        assert exc_info.value.status_code == 402

    def test_addon_inactivo_levanta_402(self, db_session, tenant_demo, factura_demo, sunat_config_demo):
        from backend.database.models import AddonSubscription
        addon = AddonSubscription(
            tenant_id=tenant_demo.id,
            addon_code="sunat",
            activo=False,
            precio_mes=Decimal("99.00"),
        )
        db_session.add(addon)
        db_session.flush()

        svc = SunatService()
        with pytest.raises(HTTPException) as exc_info:
            svc.emit_factura(
                db_session, tenant_demo.id, factura_demo.id,
                tipo_doc="01", modo="testing", user_id=None,
            )
        assert exc_info.value.status_code == 402

    def test_cuota_agotada_levanta_402(self, db_session, tenant_demo, sunat_config_demo, cliente_demo):
        from backend.database.models import AddonSubscription, Factura
        addon = AddonSubscription(
            tenant_id=tenant_demo.id,
            addon_code="sunat",
            activo=True,
            precio_mes=Decimal("49.00"),
            limite_mes=2,
        )
        db_session.add(addon)

        # Simular 2 documentos ya emitidos este mes
        for i in range(2):
            doc = SunatDocumento(
                tenant_id=tenant_demo.id,
                tipo_doc="01",
                serie="F001",
                correlativo=i + 1,
                numero_completo=f"F001-{i+1:08d}",
                estado_sunat="aceptado",
                provider_code="mock",
                monto_base=Decimal("100"),
                igv=Decimal("18"),
                total=Decimal("118"),
                fecha_emision=datetime.now(timezone.utc),
            )
            db_session.add(doc)

        factura_nueva = Factura(
            tenant_id=tenant_demo.id,
            cliente_id=cliente_demo.id,
            numero="F001-0003",
            subtotal=Decimal("100"),
            igv=Decimal("18"),
            total=Decimal("118"),
            estado="pendiente",
        )
        db_session.add(factura_nueva)
        db_session.flush()

        svc = SunatService()
        with pytest.raises(HTTPException) as exc_info:
            svc.emit_factura(
                db_session, tenant_demo.id, factura_nueva.id,
                tipo_doc="01", modo="testing", user_id=None,
            )
        assert exc_info.value.status_code == 402

    def test_addon_sin_limite_permite_emitir(
        self, db_session, tenant_demo, factura_demo, sunat_config_demo, addon_sunat_sin_limite
    ):
        svc = SunatService()
        result = svc.emit_factura(
            db_session, tenant_demo.id, factura_demo.id,
            tipo_doc="01", modo="testing", user_id=None,
        )
        assert result.estado_sunat == "aceptado"
        assert result.numero_completo.startswith("F001-")


# ─── Tests de emisión de facturas ─────────────────────────────────────────────

class TestEmisionFactura:
    def test_emitir_factura_ok(
        self, db_session, tenant_demo, factura_demo, sunat_config_demo, addon_sunat_activo
    ):
        svc = SunatService()
        result = svc.emit_factura(
            db_session, tenant_demo.id, factura_demo.id,
            tipo_doc="01", modo="testing", user_id=None,
        )
        assert result.sunat_doc_id is not None
        assert result.numero_completo == "F001-00000001"
        assert result.estado_sunat == "aceptado"

    def test_emitir_factura_anulada_levanta_400(
        self, db_session, tenant_demo, factura_anulada, sunat_config_demo, addon_sunat_activo
    ):
        svc = SunatService()
        with pytest.raises(HTTPException) as exc_info:
            svc.emit_factura(
                db_session, tenant_demo.id, factura_anulada.id,
                tipo_doc="01", modo="testing", user_id=None,
            )
        assert exc_info.value.status_code == 400
        assert "anulada" in exc_info.value.detail

    def test_emitir_factura_ya_emitida_levanta_409(
        self, db_session, tenant_demo, factura_demo, sunat_config_demo, addon_sunat_activo
    ):
        svc = SunatService()
        # Primera emisión
        svc.emit_factura(
            db_session, tenant_demo.id, factura_demo.id,
            tipo_doc="01", modo="testing", user_id=None,
        )
        # Segunda emisión de la misma factura
        with pytest.raises(HTTPException) as exc_info:
            svc.emit_factura(
                db_session, tenant_demo.id, factura_demo.id,
                tipo_doc="01", modo="testing", user_id=None,
            )
        assert exc_info.value.status_code == 409

    def test_correlativo_incrementa_atomicamente(
        self, db_session, tenant_demo, sunat_config_demo, addon_sunat_sin_limite, cliente_demo
    ):
        from backend.database.models import Factura
        svc = SunatService()
        correlativos = []

        for i in range(3):
            f = Factura(
                tenant_id=tenant_demo.id,
                cliente_id=cliente_demo.id,
                numero=f"F001-{100 + i}",
                subtotal=Decimal("100"),
                igv=Decimal("18"),
                total=Decimal("118"),
                estado="pendiente",
            )
            db_session.add(f)
            db_session.flush()
            result = svc.emit_factura(
                db_session, tenant_demo.id, f.id,
                tipo_doc="01", modo="testing", user_id=None,
            )
            correlativos.append(result.numero_completo)

        assert correlativos[0] == "F001-00000001"
        assert correlativos[1] == "F001-00000002"
        assert correlativos[2] == "F001-00000003"
        assert len(set(correlativos)) == 3  # sin duplicados


# ─── Tests de nota de crédito ─────────────────────────────────────────────────

class TestNotaCredito:
    def test_nota_credito_ok(
        self, db_session, tenant_demo, factura_demo, sunat_config_demo, addon_sunat_activo
    ):
        svc = SunatService()
        # Primero emitir el documento origen
        emitido = svc.emit_factura(
            db_session, tenant_demo.id, factura_demo.id,
            tipo_doc="01", modo="testing", user_id=None,
        )

        data = NotaCreditoDTO(
            sunat_doc_id_ref=emitido.sunat_doc_id,
            motivo="Devolución de mercadería",
            items=[ItemNotaCreditoDTO(descripcion="Prod A", cantidad=Decimal("1"), precio_unit=Decimal("50"))],
            monto_total=Decimal("50.00"),
        )
        nc = svc.emit_nota_credito(db_session, tenant_demo.id, data, user_id=None)
        assert nc.sunat_doc_id is not None
        assert nc.estado_sunat == "aceptado"

    def test_nota_credito_excede_total_levanta_400(
        self, db_session, tenant_demo, factura_demo, sunat_config_demo, addon_sunat_activo
    ):
        svc = SunatService()
        emitido = svc.emit_factura(
            db_session, tenant_demo.id, factura_demo.id,
            tipo_doc="01", modo="testing", user_id=None,
        )
        # Monto mayor al total de la factura (S/118)
        data = NotaCreditoDTO(
            sunat_doc_id_ref=emitido.sunat_doc_id,
            motivo="Error",
            items=[],
            monto_total=Decimal("200.00"),
        )
        with pytest.raises(HTTPException) as exc_info:
            svc.emit_nota_credito(db_session, tenant_demo.id, data, user_id=None)
        assert exc_info.value.status_code == 400
        assert "supera" in exc_info.value.detail

    def test_nota_credito_doc_ref_inexistente_levanta_404(
        self, db_session, tenant_demo, sunat_config_demo, addon_sunat_activo
    ):
        svc = SunatService()
        data = NotaCreditoDTO(
            sunat_doc_id_ref=99999,
            motivo="No existe",
            items=[],
            monto_total=Decimal("10.00"),
        )
        with pytest.raises(HTTPException) as exc_info:
            svc.emit_nota_credito(db_session, tenant_demo.id, data, user_id=None)
        assert exc_info.value.status_code == 404


# ─── Tests de aislamiento tenant ─────────────────────────────────────────────

class TestTenantIsolation:
    def test_no_ve_documentos_de_otro_tenant(
        self, db_session, tenant_demo, sunat_config_demo, addon_sunat_activo, factura_demo
    ):
        from backend.database.models import Tenant

        # Crear segundo tenant con su propia factura
        otro_tenant = Tenant(id="otro_tenant", nombre="Otro SA", activo=True)
        db_session.add(otro_tenant)
        db_session.flush()

        doc_otro = SunatDocumento(
            tenant_id="otro_tenant",
            tipo_doc="01",
            serie="F001",
            correlativo=999,
            numero_completo="F001-00000999",
            estado_sunat="aceptado",
            provider_code="mock",
            monto_base=Decimal("100"),
            igv=Decimal("18"),
            total=Decimal("118"),
        )
        db_session.add(doc_otro)
        db_session.flush()

        from backend.features.sunat.repositories import SunatDocRepository
        repo = SunatDocRepository(db_session, tenant_demo.id)
        todos = repo.list()[0]
        numeros = [d.numero_completo for d in todos]

        assert "F001-00000999" not in numeros

    def test_config_aislada_por_tenant(self, db_session, tenant_demo, sunat_config_demo):
        from backend.features.sunat.repositories import SunatConfigRepository
        repo_otro = SunatConfigRepository(db_session, "tenant_inexistente")
        assert repo_otro.get_active_config() is None


# ─── Tests de Strategy provider ──────────────────────────────────────────────

class TestStrategyProvider:
    def test_mock_provider_resuelto_correctamente(self):
        provider = SunatProviderFactory.get_provider("mock")
        assert isinstance(provider, MockProvider)

    def test_provider_desconocido_levanta_valueerror(self):
        with pytest.raises(ValueError, match="no soportado"):
            SunatProviderFactory.get_provider("proveedor_falso")

    def test_registrar_nuevo_provider_sin_reinicio(self):
        from backend.features.sunat.providers.base import SunatProvider, CDRResponse, RucLookupResponse

        class DummyProvider(SunatProvider):
            def send_document(self, xml, serie, correlativo): return CDRResponse("aceptado", "cdr", "ok")
            def get_pdf(self, ticket): return b""
            def validate_ruc(self, ruc): return RucLookupResponse(ruc, "DUMMY", "", True)

        SunatProviderFactory.register("dummy", DummyProvider)
        provider = SunatProviderFactory.get_provider("dummy")
        assert isinstance(provider, DummyProvider)


# ─── Tests de configuración ───────────────────────────────────────────────────

class TestSunatConfig:
    def test_get_config_sin_configurar_levanta_404(self, db_session, tenant_demo):
        svc = SunatConfigService()
        with pytest.raises(HTTPException) as exc_info:
            svc.get_config(db_session, tenant_demo.id)
        assert exc_info.value.status_code == 404

    def test_create_config_via_update(self, db_session, tenant_demo):
        svc = SunatConfigService()
        data = SunatConfigUpdateDTO(
            provider_code="mock",
            ruc="20100070970",
            razon_social="EMPRESA TEST SA",
        )
        result = svc.update_config(db_session, tenant_demo.id, data, user_id=None)
        assert result.ruc == "20100070970"
        assert result.provider_code == "mock"

    def test_update_config_modifica_campos(self, db_session, tenant_demo, sunat_config_demo):
        svc = SunatConfigService()
        data = SunatConfigUpdateDTO(razon_social="NUEVA RAZON SOCIAL SA")
        result = svc.update_config(db_session, tenant_demo.id, data, user_id=None)
        assert result.razon_social == "NUEVA RAZON SOCIAL SA"
        assert result.ruc == sunat_config_demo.ruc  # no cambió
