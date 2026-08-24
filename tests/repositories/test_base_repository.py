"""Tests para BaseRepository: aislamiento de tenant, paginación, filtros, save."""

import pytest
from sqlalchemy.orm import Session

from backend.repositories.base_repository import BaseRepository
from tests.conftest import MockProducto


class ProductoRepo(BaseRepository[MockProducto]):
    model = MockProducto


def _make_producto(tenant_id: str, codigo: str = "P001") -> MockProducto:
    return MockProducto(
        tenant_id=tenant_id,
        codigo=codigo,
        nombre=f"Producto {codigo}",
        precio_compra=10,
        precio_venta=20,
        stock_min=0,
    )


def test_get_by_id_filtra_tenant(test_db: Session, test_tenant: str) -> None:
    """get_by_id no devuelve registros de otro tenant."""
    other_tenant_id = "otro_tenant"
    from tests.conftest import MockTenant

    test_db.add(MockTenant(id=other_tenant_id, nombre="Otro", activo=True))
    test_db.flush()

    prod = _make_producto(other_tenant_id, "X001")
    test_db.add(prod)
    test_db.flush()

    repo = ProductoRepo(db=test_db, tenant_id=test_tenant)
    result = repo.get_by_id(prod.id)

    assert result is None


def test_list_paginacion(test_db: Session, test_tenant: str) -> None:
    """list() respeta page y per_page correctamente."""
    for i in range(5):
        test_db.add(_make_producto(test_tenant, f"P{i:03d}"))
    test_db.flush()

    repo = ProductoRepo(db=test_db, tenant_id=test_tenant)

    items_p1, total = repo.list(page=1, per_page=3)
    items_p2, _ = repo.list(page=2, per_page=3)

    assert total == 5
    assert len(items_p1) == 3
    assert len(items_p2) == 2


def test_list_filtros(test_db: Session, test_tenant: str) -> None:
    """list() filtra por kwargs del modelo."""
    test_db.add(_make_producto(test_tenant, "FILTRO01"))
    test_db.add(_make_producto(test_tenant, "OTRO01"))
    test_db.flush()

    repo = ProductoRepo(db=test_db, tenant_id=test_tenant)
    items, total = repo.list(codigo="FILTRO01")

    assert total == 1
    assert items[0].codigo == "FILTRO01"


def test_save_persiste(test_db: Session, test_tenant: str) -> None:
    """save() persiste el registro y retorna la entidad con id asignado."""
    repo = ProductoRepo(db=test_db, tenant_id=test_tenant)
    prod = _make_producto(test_tenant, "SAVE001")

    saved = repo.save(prod)

    assert saved.id is not None
    assert test_db.query(MockProducto).filter_by(id=saved.id).first() is not None


def test_aislamiento_tenant(test_db: Session, test_tenant_data: dict) -> None:
    """El repo del tenant_a no ve datos del tenant_b."""
    tenant_a = test_tenant_data["tenants"]["a"].id

    prod_b = _make_producto(tenant_id="tenant_b", codigo="B_PROD")
    test_db.add(prod_b)
    test_db.flush()

    repo_a = ProductoRepo(db=test_db, tenant_id=tenant_a)
    result = repo_a.get_by_id(prod_b.id)

    assert result is None
