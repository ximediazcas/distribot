"""
tests/test_pos.py
Tests para la Feature 2 — POS (Punto de Venta).
Cubre: validaciones DTO, lógica de negocio, aislamiento multi-tenant.
"""
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.features.pos.dtos import (
    AbrirSesionDTO,
    CerrarSesionDTO,
    PagoItemDTO,
    VentaPOSDTO,
    VentaPOSItemDTO,
)
from backend.features.pos.services import CajaService, VentaPOSService


# ─── FIXTURES ─────────────────────────────────────────────────────────────────

@pytest.fixture
def caja_svc() -> CajaService:
    return CajaService()


@pytest.fixture
def venta_svc() -> VentaPOSService:
    return VentaPOSService()


def _make_sesion(estado="abierta", usuario_id=1, sede_id=1, tenant_id="t1", sesion_id=10):
    from datetime import datetime
    s = MagicMock()
    s.id            = sesion_id
    s.tenant_id     = tenant_id
    s.sede_id       = sede_id
    s.usuario_id    = usuario_id
    s.estado        = estado
    s.monto_apertura = Decimal("100")
    s.monto_cierre_esperado = None
    s.monto_cierre_real     = None
    s.diferencia            = None
    s.requiere_supervision  = False
    s.fecha_apertura        = datetime(2026, 5, 9, 8, 0, 0)
    s.fecha_cierre          = None
    s.observacion_cierre    = None
    return s


def _make_stock(cantidad=20, producto_id=1, sede_id=1):
    s = MagicMock()
    s.cantidad   = cantidad
    s.producto_id = producto_id
    s.sede_id     = sede_id
    return s


def _item(producto_id=1, nombre="Prod A", cantidad=2, precio_unit="50"):
    return VentaPOSItemDTO(
        producto_id=producto_id,
        nombre=nombre,
        cantidad=cantidad,
        precio_unit=Decimal(precio_unit),
    )


def _pago(metodo="efectivo", monto="100"):
    return PagoItemDTO(metodo=metodo, monto=Decimal(monto))


# ─── DTO VALIDATION ───────────────────────────────────────────────────────────

class TestDTOValidation:

    def test_item_cantidad_cero_falla(self):
        with pytest.raises(ValidationError, match="mayor a 0"):
            VentaPOSItemDTO(producto_id=1, nombre="X", cantidad=0, precio_unit=Decimal("10"))

    def test_item_precio_negativo_falla(self):
        with pytest.raises(ValidationError, match="negativo"):
            VentaPOSItemDTO(producto_id=1, nombre="X", cantidad=1, precio_unit=Decimal("-5"))

    def test_pago_metodo_invalido_falla(self):
        with pytest.raises(ValidationError, match="inválido"):
            PagoItemDTO(metodo="bitcoin", monto=Decimal("100"))

    def test_pago_monto_cero_falla(self):
        with pytest.raises(ValidationError, match="mayor a 0"):
            PagoItemDTO(metodo="efectivo", monto=Decimal("0"))

    def test_venta_sin_items_falla(self):
        with pytest.raises(ValidationError, match="al menos un ítem"):
            VentaPOSDTO(
                sesion_caja_id=1,
                cliente_id=1,
                items=[],
                pagos=[_pago()],
            )

    def test_venta_sin_pagos_falla(self):
        with pytest.raises(ValidationError, match="al menos un método"):
            VentaPOSDTO(
                sesion_caja_id=1,
                cliente_id=1,
                items=[_item()],
                pagos=[],
            )

    def test_venta_dto_valido(self):
        dto = VentaPOSDTO(
            sesion_caja_id=1,
            cliente_id=5,
            items=[_item(), _item(producto_id=2, nombre="Prod B", cantidad=1, precio_unit="30")],
            pagos=[_pago(monto="130")],
        )
        assert len(dto.items) == 2
        assert dto.emitir_comprobante is True

    def test_metodos_pago_validos(self):
        for metodo in ("efectivo", "yape", "plin", "tarjeta", "transferencia"):
            dto = PagoItemDTO(metodo=metodo, monto=Decimal("50"))
            assert dto.metodo == metodo


# ─── CAJA SERVICE ─────────────────────────────────────────────────────────────

class TestCajaService:

    def test_abrir_sesion_cuando_ya_tiene_una_abierta(self, caja_svc):
        db = MagicMock()
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            repo_inst = MockRepo.return_value
            repo_inst.hay_sesion_abierta.return_value = True

            with pytest.raises(HTTPException) as exc:
                caja_svc.abrir_sesion(
                    db, "t1",
                    AbrirSesionDTO(sede_id=1, monto_apertura=Decimal("50")),
                    usuario_id=1,
                )
            assert exc.value.status_code == 400
            assert "ya tiene" in exc.value.detail

    def test_abrir_sesion_exitosa(self, caja_svc):
        db = MagicMock()
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            repo_inst = MockRepo.return_value
            repo_inst.hay_sesion_abierta.return_value = False
            nueva = _make_sesion()
            repo_inst.save.return_value = nueva
            db.flush.return_value = None
            db.commit.return_value = None
            db.refresh.return_value = None

            with patch("backend.features.pos.services.SesionCaja") as MockSesion:
                MockSesion.return_value = nueva
                result = caja_svc.abrir_sesion(
                    db, "t1",
                    AbrirSesionDTO(sede_id=1, monto_apertura=Decimal("200")),
                    usuario_id=1,
                )
            assert result.estado == "abierta"
            assert result.sede_id == 1

    def test_cerrar_sesion_no_encontrada(self, caja_svc):
        db = MagicMock()
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            repo_inst = MockRepo.return_value
            repo_inst.get_by_id.return_value = None

            with pytest.raises(HTTPException) as exc:
                caja_svc.cerrar_sesion(
                    db, "t1", 99,
                    CerrarSesionDTO(monto_cierre_real=Decimal("100")),
                    usuario_id=1,
                )
            assert exc.value.status_code == 404

    def test_cerrar_sesion_ya_cerrada(self, caja_svc):
        db = MagicMock()
        sesion_cerrada = _make_sesion(estado="cerrada")
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            repo_inst = MockRepo.return_value
            repo_inst.get_by_id.return_value = sesion_cerrada

            with pytest.raises(HTTPException) as exc:
                caja_svc.cerrar_sesion(
                    db, "t1", 10,
                    CerrarSesionDTO(monto_cierre_real=Decimal("100")),
                    usuario_id=1,
                )
            assert exc.value.status_code == 400
            assert "cerrada" in exc.value.detail

    def test_cierre_diferencia_grande_flag_supervision(self, caja_svc):
        """Diferencia > S/50 activa requiere_supervision, pero NO bloquea."""
        db = MagicMock()
        sesion = _make_sesion()
        sesion.monto_apertura = Decimal("100")

        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo, \
             patch("backend.features.pos.services.PosVentaRepository") as MockVentaRepo:

            repo_inst  = MockRepo.return_value
            vrepo_inst = MockVentaRepo.return_value
            repo_inst.get_by_id.return_value = sesion
            vrepo_inst.total_por_sesion.return_value = Decimal("200")  # esperado = 300
            repo_inst.save.return_value = sesion

            caja_svc.cerrar_sesion(
                db, "t1", 10,
                CerrarSesionDTO(monto_cierre_real=Decimal("150")),   # 150 vs 300 → diff = -150
                usuario_id=1,
            )

        assert sesion.requiere_supervision is True
        assert sesion.estado == "cerrada"


# ─── VENTA POS SERVICE ────────────────────────────────────────────────────────

class TestVentaPOSService:

    def _make_dto(self, sesion_id=10, items=None, pagos=None, cliente_id=1):
        items = items or [_item(cantidad=2, precio_unit="50")]  # total=100
        pagos = pagos or [_pago(monto="100")]
        return VentaPOSDTO(
            sesion_caja_id=sesion_id,
            cliente_id=cliente_id,
            items=items,
            pagos=pagos,
        )

    def test_venta_sesion_no_encontrada(self, venta_svc):
        db = MagicMock()
        dto = self._make_dto()
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            MockRepo.return_value.get_by_id.return_value = None
            with pytest.raises(HTTPException) as exc:
                venta_svc.procesar_venta(db, "t1", dto, usuario_id=1)
            assert exc.value.status_code == 404

    def test_venta_sesion_cerrada(self, venta_svc):
        db = MagicMock()
        dto = self._make_dto()
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            sesion_cerrada = _make_sesion(estado="cerrada")
            MockRepo.return_value.get_by_id.return_value = sesion_cerrada
            with pytest.raises(HTTPException) as exc:
                venta_svc.procesar_venta(db, "t1", dto, usuario_id=1)
            assert exc.value.status_code == 400

    def test_venta_sesion_de_otro_usuario(self, venta_svc):
        db = MagicMock()
        dto = self._make_dto()
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            sesion = _make_sesion(usuario_id=999)  # distinto al usuario 1
            MockRepo.return_value.get_by_id.return_value = sesion
            with pytest.raises(HTTPException) as exc:
                venta_svc.procesar_venta(db, "t1", dto, usuario_id=1)
            assert exc.value.status_code == 403

    def test_venta_pago_insuficiente(self, venta_svc):
        """Suma de pagos < total → 400."""
        db = MagicMock()
        # total = 2 * 50 = 100, pero pago = 80 → falta 20
        dto = self._make_dto(
            items=[_item(cantidad=2, precio_unit="50")],
            pagos=[_pago(monto="80")],
        )
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            sesion = _make_sesion(usuario_id=1)
            MockRepo.return_value.get_by_id.return_value = sesion
            with pytest.raises(HTTPException) as exc:
                venta_svc.procesar_venta(db, "t1", dto, usuario_id=1)
            assert exc.value.status_code == 400
            assert "Falta" in exc.value.detail

    def test_venta_stock_insuficiente(self, venta_svc):
        """Stock disponible < cantidad solicitada → 409."""
        db = MagicMock()
        dto = self._make_dto(
            items=[_item(cantidad=10, precio_unit="50")],
            pagos=[_pago(monto="500")],
        )
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo, \
             patch("backend.features.pos.services.StockPOSRepository") as MockStock:

            sesion = _make_sesion(usuario_id=1)
            MockRepo.return_value.get_by_id.return_value = sesion
            # Solo hay 3 unidades en stock
            stock_escaso = _make_stock(cantidad=3)
            MockStock.return_value.get_for_update.return_value = stock_escaso

            with pytest.raises(HTTPException) as exc:
                venta_svc.procesar_venta(db, "t1", dto, usuario_id=1)
            assert exc.value.status_code == 409
            assert "insuficiente" in exc.value.detail

    def test_venta_split_pagos_cubierto(self, venta_svc):
        """Pago con múltiples métodos que suman el total exacto es aceptado."""
        # total = 1 * 100 = 100
        # pagos: yape=60 + efectivo=40 = 100 ✓
        dto = self._make_dto(
            items=[_item(cantidad=1, precio_unit="100")],
            pagos=[
                _pago(metodo="yape",     monto="60"),
                _pago(metodo="efectivo", monto="40"),
            ],
        )
        db = MagicMock()
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo, \
             patch("backend.features.pos.services.StockPOSRepository") as MockStock, \
             patch("backend.features.pos.services.PedidoVenta"),               \
             patch("backend.features.pos.services.Factura"),                   \
             patch("backend.features.pos.services.FacturaItem"),               \
             patch("backend.features.pos.services.Pago"),                      \
             patch("backend.features.pos.services.PosVenta") as MockPosVenta,  \
             patch("backend.features.pos.services._audit"),                    \
             patch("backend.features.pos.services._calcular_numero_factura", return_value="B001-000001"), \
             patch("backend.features.pos.services.bus"):

            sesion = _make_sesion(usuario_id=1)
            MockRepo.return_value.get_by_id.return_value = sesion
            MockStock.return_value.get_for_update.return_value = _make_stock(cantidad=10)

            pos_v = MagicMock()
            pos_v.id = 42
            pos_v.created_at = __import__("datetime").datetime(2026, 5, 9)
            MockPosVenta.return_value = pos_v
            db.flush.return_value = None
            db.commit.return_value = None

            result = venta_svc.procesar_venta(db, "t1", dto, usuario_id=1)

        assert result.total == Decimal("100")
        assert result.cambio == Decimal("0")

    def test_venta_cambio_calculado(self, venta_svc):
        """Si el cliente paga de más, cambio = excedente."""
        dto = self._make_dto(
            items=[_item(cantidad=1, precio_unit="80")],
            pagos=[_pago(monto="100")],  # paga 100, total 80 → cambio 20
        )
        db = MagicMock()
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo, \
             patch("backend.features.pos.services.StockPOSRepository") as MockStock, \
             patch("backend.features.pos.services.PedidoVenta"),               \
             patch("backend.features.pos.services.Factura"),                   \
             patch("backend.features.pos.services.FacturaItem"),               \
             patch("backend.features.pos.services.Pago"),                      \
             patch("backend.features.pos.services.PosVenta") as MockPosVenta,  \
             patch("backend.features.pos.services._audit"),                    \
             patch("backend.features.pos.services._calcular_numero_factura", return_value="B001-000002"), \
             patch("backend.features.pos.services.bus"):

            sesion = _make_sesion(usuario_id=1)
            MockRepo.return_value.get_by_id.return_value = sesion
            MockStock.return_value.get_for_update.return_value = _make_stock(cantidad=10)

            pos_v = MagicMock()
            pos_v.id = 99
            pos_v.created_at = __import__("datetime").datetime(2026, 5, 9)
            MockPosVenta.return_value = pos_v
            db.flush.return_value = None
            db.commit.return_value = None

            result = venta_svc.procesar_venta(db, "t1", dto, usuario_id=1)

        assert result.cambio == Decimal("20")
        assert result.total == Decimal("80")


# ─── TENANT ISOLATION ─────────────────────────────────────────────────────────

class TestTenantIsolation:

    def test_sesion_de_otro_tenant_no_encontrada(self, venta_svc):
        """Sesión de tenant_b no es accesible desde tenant_a."""
        db = MagicMock()
        dto = VentaPOSDTO(
            sesion_caja_id=10,
            cliente_id=1,
            items=[_item()],
            pagos=[_pago(monto="100")],
        )
        with patch("backend.features.pos.services.SesionCajaRepository") as MockRepo:
            # La sesión existe pero pertenece a tenant_b
            sesion_b = _make_sesion(tenant_id="tenant_b")
            MockRepo.return_value.get_by_id.return_value = sesion_b

            with pytest.raises(HTTPException) as exc:
                venta_svc.procesar_venta(db, "tenant_a", dto, usuario_id=1)
            # tenant_id != tenant_a → 404 (no encontrada en este tenant)
            assert exc.value.status_code == 404
