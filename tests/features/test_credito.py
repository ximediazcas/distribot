"""
tests/features/test_credito.py
Suite de tests para Feature 3 — Crédito a Clientes.

Usa SQLite in-memory vía el fixture test_db de conftest.
Los mock models en conftest crean las tablas necesarias (credito_clientes,
cuentas_cobrar, gestion_cobranza) con los mismos nombres que los modelos
de producción, por lo que los queries del servicio funcionan correctamente.
"""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from backend.features.credito.services import CreditoService

svc = CreditoService()

# ──────────────────────────────────────────────────────────────────────────────
# Fixtures de ayuda
# ──────────────────────────────────────────────────────────────────────────────


def _make_cliente(db: Session, tenant_id: str, nombre: str = "Cliente Test") -> int:
    from tests.conftest import MockCliente
    c = MockCliente(tenant_id=tenant_id, nombre=nombre, numero_documento="", telefono="", email="", direccion="")
    db.add(c)
    db.flush()
    return c.id


def _make_factura(db: Session, tenant_id: str, cliente_id: int, total: Decimal = Decimal("500")) -> int:
    from tests.conftest import MockFactura
    f = MockFactura(
        tenant_id=tenant_id, cliente_id=cliente_id,
        numero="F001-0001", subtotal=total, igv=Decimal("0"), total=total,
    )
    db.add(f)
    db.flush()
    return f.id


def _make_credito(
    db: Session,
    tenant_id: str,
    cliente_id: int,
    limite: Decimal = Decimal("1000"),
    saldo: Decimal = Decimal("0"),
    estado: str = "activo",
    dias: int = 30,
) -> None:
    from tests.conftest import MockCreditoCliente
    cc = MockCreditoCliente(
        tenant_id=tenant_id, cliente_id=cliente_id,
        limite_credito=limite, saldo_actual=saldo,
        estado=estado, dias_credito=dias,
    )
    db.add(cc)
    db.commit()


def _make_cuenta_cobrar(
    db: Session,
    tenant_id: str,
    cliente_id: int,
    factura_id: int,
    monto: Decimal = Decimal("500"),
    dias_hasta_venc: int = -5,  # negativo = ya vencida
) -> int:
    from tests.conftest import MockCuentaCobrar
    venc = date.today() + timedelta(days=dias_hasta_venc)
    c = MockCuentaCobrar(
        tenant_id=tenant_id, cliente_id=cliente_id, factura_id=factura_id,
        monto_original=monto, monto_cobrado=Decimal("0"), saldo_pendiente=monto,
        fecha_vencimiento=venc,
    )
    db.add(c)
    db.commit()
    return c.id


# ──────────────────────────────────────────────────────────────────────────────
# Tests
# ──────────────────────────────────────────────────────────────────────────────


def test_check_credito_disponible_true(test_db: Session, test_tenant: str) -> None:
    """Monto dentro del límite → disponible=True."""
    cliente_id = _make_cliente(test_db, test_tenant)
    _make_credito(test_db, test_tenant, cliente_id, limite=Decimal("1000"), saldo=Decimal("200"))

    resultado = svc.check_credito_disponible(test_db, test_tenant, cliente_id, Decimal("700"))

    assert resultado.disponible is True
    assert resultado.saldo_disponible == Decimal("800")


def test_check_credito_disponible_false(test_db: Session, test_tenant: str) -> None:
    """saldo_actual + monto supera el límite → disponible=False."""
    cliente_id = _make_cliente(test_db, test_tenant)
    _make_credito(test_db, test_tenant, cliente_id, limite=Decimal("1000"), saldo=Decimal("800"))

    resultado = svc.check_credito_disponible(test_db, test_tenant, cliente_id, Decimal("300"))

    assert resultado.disponible is False
    assert resultado.saldo_disponible == Decimal("200")


def test_check_credito_bloqueado(test_db: Session, test_tenant: str) -> None:
    """Cliente bloqueado → siempre False, requiere_override_admin=False."""
    cliente_id = _make_cliente(test_db, test_tenant)
    _make_credito(test_db, test_tenant, cliente_id, limite=Decimal("1000"), saldo=Decimal("0"), estado="bloqueado")

    resultado = svc.check_credito_disponible(test_db, test_tenant, cliente_id, Decimal("1"))

    assert resultado.disponible is False
    assert resultado.requiere_override_admin is False
    assert resultado.estado == "bloqueado"


def test_check_credito_suspendido_requiere_override(test_db: Session, test_tenant: str) -> None:
    """Cliente suspendido → False con requiere_override_admin=True."""
    cliente_id = _make_cliente(test_db, test_tenant)
    _make_credito(test_db, test_tenant, cliente_id, limite=Decimal("500"), saldo=Decimal("0"), estado="suspendido")

    resultado = svc.check_credito_disponible(test_db, test_tenant, cliente_id, Decimal("100"))

    assert resultado.disponible is False
    assert resultado.requiere_override_admin is True


def test_registrar_cobro_actualiza_saldo(test_db: Session, test_tenant: str) -> None:
    """registrar_cobro decrementa saldo_actual del credito_clientes en la misma transacción."""
    cliente_id = _make_cliente(test_db, test_tenant)
    _make_credito(test_db, test_tenant, cliente_id, limite=Decimal("1000"), saldo=Decimal("500"))
    factura_id = _make_factura(test_db, test_tenant, cliente_id)
    cuenta_id = _make_cuenta_cobrar(test_db, test_tenant, cliente_id, factura_id, monto=Decimal("500"))

    svc.registrar_cobro(test_db, test_tenant, cuenta_id, Decimal("200"))

    from backend.features.credito.models import CreditoCliente, CuentaCobrar
    cuenta = test_db.query(CuentaCobrar).filter(CuentaCobrar.id == cuenta_id).first()
    cc = test_db.query(CreditoCliente).filter(CreditoCliente.cliente_id == cliente_id).first()

    assert cuenta.monto_cobrado == Decimal("200")
    assert cuenta.saldo_pendiente == Decimal("300")
    assert cc.saldo_actual == Decimal("300")


def test_no_reducir_limite_bajo_saldo(test_db: Session, test_tenant: str) -> None:
    """PUT /clientes/{id} con limite_credito < saldo_actual → HTTP 400."""
    from fastapi import HTTPException

    cliente_id = _make_cliente(test_db, test_tenant)
    _make_credito(test_db, test_tenant, cliente_id, limite=Decimal("1000"), saldo=Decimal("600"))

    with pytest.raises(HTTPException) as exc:
        svc.update_credito_cliente(test_db, test_tenant, cliente_id, Decimal("400"), None, None)

    assert exc.value.status_code == 400


def test_cartera_aging_tramos(test_db: Session, test_tenant: str) -> None:
    """Cuenta con vencimiento hace 10 días debe aparecer en tramo '30'."""
    cliente_id = _make_cliente(test_db, test_tenant)
    _make_credito(test_db, test_tenant, cliente_id)
    factura_id = _make_factura(test_db, test_tenant, cliente_id)
    _make_cuenta_cobrar(test_db, test_tenant, cliente_id, factura_id, dias_hasta_venc=-10)

    resultado = svc.get_cartera_aging(test_db, test_tenant, tramo="30")

    assert resultado.total == 1
    assert resultado.items[0].dias_vencido >= 10


def test_alertas_credito_80pct(test_db: Session, test_tenant: str) -> None:
    """Cliente al 85% del límite aparece en alertas con tipo='limite_80pct'."""
    cliente_id = _make_cliente(test_db, test_tenant, nombre="Deudor Test")
    _make_credito(test_db, test_tenant, cliente_id, limite=Decimal("1000"), saldo=Decimal("850"))

    alertas = svc.get_alertas_credito(test_db, test_tenant)

    tipos = [a.tipo for a in alertas]
    assert "limite_80pct" in tipos
    alerta = next(a for a in alertas if a.tipo == "limite_80pct")
    assert alerta.porcentaje_uso == 85.0
    assert alerta.cliente_id == cliente_id


def test_cobranza_inmutable(test_db: Session, test_tenant: str) -> None:
    """
    GestionCobranza no tiene endpoint PATCH/DELETE.
    Verificamos a nivel de servicio que el registro persiste intacto
    después de crearlo (la inmutabilidad se garantiza por ausencia de endpoints).
    """
    from backend.features.credito.dtos import GestionCobranzaCreateDTO
    from backend.features.credito.models import GestionCobranza

    cliente_id = _make_cliente(test_db, test_tenant)
    _make_credito(test_db, test_tenant, cliente_id)
    factura_id = _make_factura(test_db, test_tenant, cliente_id)
    cuenta_id = _make_cuenta_cobrar(test_db, test_tenant, cliente_id, factura_id)

    body = GestionCobranzaCreateDTO(
        cuenta_cobrar_id=cuenta_id,
        tipo_contacto="llamada",
        resultado="contactado",
        nota="Primer contacto",
    )
    dto = svc.registrar_gestion(test_db, test_tenant, body, usuario_id=None)

    # El registro existe y su nota es inmutable
    g = test_db.query(GestionCobranza).filter(GestionCobranza.id == dto.id).first()
    assert g is not None
    assert g.nota == "Primer contacto"


def test_tenant_isolation_credito(test_db: Session, test_tenant_data: dict) -> None:
    """Repositorio de tenant_a no puede ver cuentas de tenant_b."""
    from tests.conftest import MockCliente, MockCreditoCliente, MockCuentaCobrar, MockFactura

    t_a = test_tenant_data["tenants"]["a"].id
    t_b = test_tenant_data["tenants"]["b"].id

    # Crear cliente y cuenta en tenant_b
    cli_b = MockCliente(tenant_id=t_b, nombre="B Corp", numero_documento="", telefono="", email="", direccion="")
    test_db.add(cli_b)
    test_db.flush()

    fact_b = MockFactura(tenant_id=t_b, cliente_id=cli_b.id, numero="F001-0001",
                         subtotal=Decimal("100"), igv=Decimal("0"), total=Decimal("100"))
    test_db.add(fact_b)
    test_db.flush()

    cc_b = MockCreditoCliente(tenant_id=t_b, cliente_id=cli_b.id,
                               limite_credito=Decimal("500"), saldo_actual=Decimal("100"),
                               estado="activo", dias_credito=30)
    test_db.add(cc_b)
    test_db.flush()

    venc = date.today() - timedelta(days=5)
    cuenta_b = MockCuentaCobrar(
        tenant_id=t_b, cliente_id=cli_b.id, factura_id=fact_b.id,
        monto_original=Decimal("100"), monto_cobrado=Decimal("0"),
        saldo_pendiente=Decimal("100"), fecha_vencimiento=venc,
    )
    test_db.add(cuenta_b)
    test_db.commit()

    # tenant_a no debe ver nada de tenant_b
    resultado = svc.get_cuentas_cobrar(test_db, t_a)
    ids_visibles = [item.id for item in resultado.items]
    assert cuenta_b.id not in ids_visibles
