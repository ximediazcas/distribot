"""
tests/backend/test_features.py
Tests de servicios de features: clientes, pedidos, categorias, productos.

Estrategia por feature:
- Clientes/Pedidos: ORM puro → integración real en SQLite.
- Categorias/Productos: DTOs sin DB + listar/get_by_id ORM + CRUD mockeando SPs
  (sp_crear_*, sp_actualizar_*, sp_desactivar_* son funciones PostgreSQL-only).
"""
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from backend.features.clientes.services import ClienteService
from backend.features.clientes.dtos import ClienteCreateDTO, ClienteUpdateDTO
from backend.features.pedidos.services import PedidoService
from backend.features.pedidos.dtos import PedidoCreateDTO, ItemPedidoDTO, CambiarEstadoDTO
from backend.features.categorias.services import CategoriaService
from backend.features.categorias.dtos import CategoriaCreateDTO, CategoriaUpdateDTO
from backend.features.productos.services import ProductoService
from backend.features.productos.dtos import ProductoCreateDTO

T = "demo_tenant"

# ─────────────────────────────────────────────────────────────────────────────
# CLIENTES — ORM puro, integración completa
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def cli_svc(db_session, tenant_demo):
    return ClienteService(db=db_session, tenant_id=T)


class TestClientes:
    def test_crear_retorna_dto(self, cli_svc):
        c = cli_svc.crear(ClienteCreateDTO(nombre="Bodega Norte"), usuario_id=1)
        assert c.id is not None
        assert c.nombre == "Bodega Norte"

    def test_nombre_vacio_rechazado(self):
        with pytest.raises(ValidationError):
            ClienteCreateDTO(nombre="")

    def test_nombre_solo_espacios_rechazado(self):
        with pytest.raises(ValidationError):
            ClienteCreateDTO(nombre="   ")

    def test_documento_duplicado_lanza_400(self, cli_svc):
        cli_svc.crear(ClienteCreateDTO(nombre="A", numero_documento="20100012345"), usuario_id=1)
        with pytest.raises(HTTPException) as exc:
            cli_svc.crear(ClienteCreateDTO(nombre="B", numero_documento="20100012345"), usuario_id=1)
        assert exc.value.status_code == 400

    def test_listar_paginado(self, cli_svc):
        for i in range(3):
            cli_svc.crear(ClienteCreateDTO(nombre=f"CLI-{i}", numero_documento=f"DOC{i:04d}"), usuario_id=1)
        r = cli_svc.listar(nombre=None, numero_documento=None, activo=None, page=1)
        assert r["total"] >= 3
        assert r["page"] == 1
        assert len(r["items"]) >= 3

    def test_listar_filtra_activos(self, cli_svc):
        c = cli_svc.crear(ClienteCreateDTO(nombre="Activo", numero_documento="DOC9001"), usuario_id=1)
        cli_svc.desactivar(c.id, usuario_id=1)
        r = cli_svc.listar(nombre=None, numero_documento=None, activo=True, page=1)
        ids = [x["id"] for x in r["items"]]
        assert c.id not in ids

    def test_listar_filtra_por_nombre(self, cli_svc):
        cli_svc.crear(ClienteCreateDTO(nombre="Distribuidora XYZ", numero_documento="DOC9002"), usuario_id=1)
        cli_svc.crear(ClienteCreateDTO(nombre="Otro", numero_documento="DOC9003"), usuario_id=1)
        r = cli_svc.listar(nombre="XYZ", numero_documento=None, activo=None, page=1)
        assert r["total"] == 1
        assert "XYZ" in r["items"][0]["nombre"]

    def test_actualizar_telefono(self, cli_svc):
        c = cli_svc.crear(ClienteCreateDTO(nombre="Test", numero_documento="DOC9004"), usuario_id=1)
        upd = cli_svc.actualizar(c.id, ClienteUpdateDTO(telefono="999777888"), usuario_id=1)
        assert upd.telefono == "999777888"

    def test_actualizar_inexistente_lanza_404(self, cli_svc):
        with pytest.raises(HTTPException) as exc:
            cli_svc.actualizar(9999, ClienteUpdateDTO(nombre="X"), usuario_id=1)
        assert exc.value.status_code == 404

    def test_desactivar_inexistente_lanza_404(self, cli_svc):
        with pytest.raises(HTTPException) as exc:
            cli_svc.desactivar(9999, usuario_id=1)
        assert exc.value.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# PEDIDOS — ORM puro + JSON column (JSON funciona en SQLite)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def pedido_setup(db_session, tenant_demo, usuario_demo):
    """Inserta cliente y producto directamente para evitar SPs."""
    from backend.database.models import Cliente, Producto
    cliente = Cliente(
        tenant_id=T, nombre="Cliente Pedido",
        numero_documento="", telefono="", email="", direccion="",
    )
    db_session.add(cliente)
    prod = Producto(
        tenant_id=T, codigo="TEST001", nombre="Prod Test",
        precio_venta=10.0, activo=True,
    )
    db_session.add(prod)
    db_session.commit()
    return {"cliente": cliente, "producto": prod, "vendedor_id": usuario_demo.id}


@pytest.fixture
def ped_svc(db_session, tenant_demo):
    return PedidoService(db=db_session, tenant_id=T)


class TestPedidos:
    def test_items_vacio_rechazado(self):
        with pytest.raises(ValidationError):
            PedidoCreateDTO(cliente_id=1, items=[])

    def test_cantidad_cero_rechazada(self):
        with pytest.raises(ValidationError):
            ItemPedidoDTO(producto_id=1, cantidad=0)

    def test_cantidad_negativa_rechazada(self):
        with pytest.raises(ValidationError):
            ItemPedidoDTO(producto_id=1, cantidad=-1)

    def test_estado_invalido_rechazado(self):
        with pytest.raises(ValidationError):
            CambiarEstadoDTO(estado="inventado")

    def test_crear_pedido(self, ped_svc, pedido_setup):
        p = ped_svc.crear(
            PedidoCreateDTO(
                cliente_id=pedido_setup["cliente"].id,
                items=[ItemPedidoDTO(producto_id=pedido_setup["producto"].id, cantidad=2)],
            ),
            usuario_id=pedido_setup["vendedor_id"],
        )
        assert p.id is not None
        assert p.estado == "pendiente"
        assert p.total == 20.0
        assert len(p.items) == 1

    def test_crear_con_precio_personalizado(self, ped_svc, pedido_setup):
        p = ped_svc.crear(
            PedidoCreateDTO(
                cliente_id=pedido_setup["cliente"].id,
                items=[ItemPedidoDTO(producto_id=pedido_setup["producto"].id, cantidad=1, precio_unit=99.0)],
            ),
            usuario_id=pedido_setup["vendedor_id"],
        )
        assert p.total == 99.0

    def test_crear_cliente_inexistente_lanza_404(self, ped_svc, pedido_setup):
        with pytest.raises(HTTPException) as exc:
            ped_svc.crear(
                PedidoCreateDTO(
                    cliente_id=9999,
                    items=[ItemPedidoDTO(producto_id=pedido_setup["producto"].id, cantidad=1)],
                ),
                usuario_id=1,
            )
        assert exc.value.status_code == 404

    def test_crear_producto_inexistente_lanza_404(self, ped_svc, pedido_setup):
        with pytest.raises(HTTPException) as exc:
            ped_svc.crear(
                PedidoCreateDTO(
                    cliente_id=pedido_setup["cliente"].id,
                    items=[ItemPedidoDTO(producto_id=9999, cantidad=1)],
                ),
                usuario_id=1,
            )
        assert exc.value.status_code == 404

    def test_cambiar_estado(self, ped_svc, pedido_setup):
        p = ped_svc.crear(
            PedidoCreateDTO(
                cliente_id=pedido_setup["cliente"].id,
                items=[ItemPedidoDTO(producto_id=pedido_setup["producto"].id, cantidad=1)],
            ),
            usuario_id=pedido_setup["vendedor_id"],
        )
        upd = ped_svc.cambiar_estado(p.id, CambiarEstadoDTO(estado="confirmado"), usuario_id=1)
        assert upd.estado == "confirmado"

    def test_obtener_inexistente_lanza_404(self, ped_svc):
        with pytest.raises(HTTPException) as exc:
            ped_svc.obtener(9999)
        assert exc.value.status_code == 404

    def test_listar_filtra_por_estado(self, ped_svc, pedido_setup):
        for _ in range(2):
            ped_svc.crear(
                PedidoCreateDTO(
                    cliente_id=pedido_setup["cliente"].id,
                    items=[ItemPedidoDTO(producto_id=pedido_setup["producto"].id, cantidad=1)],
                ),
                usuario_id=pedido_setup["vendedor_id"],
            )
        r = ped_svc.listar(estado="pendiente", cliente_id=None, page=1)
        assert r["total"] >= 2
        assert all(x["estado"] == "pendiente" for x in r["items"])


# ─────────────────────────────────────────────────────────────────────────────
# CATEGORIAS — integración ORM completa (sin mocks de SPs)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def cat_svc(db_session, tenant_demo):
    return CategoriaService(db=db_session, tenant_id=T)


class TestCategorias:
    def test_nombre_vacio_rechazado(self):
        with pytest.raises(ValidationError):
            CategoriaCreateDTO(nombre="")

    def test_nombre_solo_espacios_rechazado(self):
        with pytest.raises(ValidationError):
            CategoriaCreateDTO(nombre="   ")

    def test_listar_vacio(self, cat_svc):
        result = cat_svc.listar(solo_activas=True)
        assert result == []

    def test_listar_con_filas(self, cat_svc, db_session):
        from backend.database.models import Categoria
        db_session.add(Categoria(tenant_id=T, nombre="Lácteos", activo=True))
        db_session.add(Categoria(tenant_id=T, nombre="Granos", activo=True))
        db_session.commit()
        lista = cat_svc.listar(solo_activas=True)
        assert len(lista) == 2

    def test_listar_excluye_inactivas(self, cat_svc, db_session):
        from backend.database.models import Categoria
        db_session.add(Categoria(tenant_id=T, nombre="Activa", activo=True))
        db_session.add(Categoria(tenant_id=T, nombre="Inactiva", activo=False))
        db_session.commit()
        lista = cat_svc.listar(solo_activas=True)
        nombres = [c.nombre for c in lista]
        assert "Activa" in nombres
        assert "Inactiva" not in nombres

    def test_crear_exitoso(self, cat_svc):
        r = cat_svc.crear(CategoriaCreateDTO(nombre="Bebidas"), usuario_id=1)
        assert isinstance(r["categoria_id"], int)

    def test_crear_duplicado_lanza_400(self, cat_svc):
        cat_svc.crear(CategoriaCreateDTO(nombre="Bebidas"), usuario_id=1)
        with pytest.raises(HTTPException) as exc:
            cat_svc.crear(CategoriaCreateDTO(nombre="Bebidas"), usuario_id=1)
        assert exc.value.status_code == 400

    def test_actualizar_exitoso(self, cat_svc):
        r = cat_svc.crear(CategoriaCreateDTO(nombre="Originales"), usuario_id=1)
        cat_svc.actualizar(r["categoria_id"], CategoriaUpdateDTO(nombre="Renombradas"), usuario_id=1)

    def test_actualizar_no_existe_lanza_404(self, cat_svc):
        with pytest.raises(HTTPException) as exc:
            cat_svc.actualizar(9999, CategoriaUpdateDTO(nombre="X"), usuario_id=1)
        assert exc.value.status_code == 404

    def test_desactivar_exitoso(self, cat_svc):
        r = cat_svc.crear(CategoriaCreateDTO(nombre="Temporal"), usuario_id=1)
        cat_svc.desactivar(r["categoria_id"], usuario_id=1)
        lista = cat_svc.listar(solo_activas=True)
        assert not any(c.nombre == "Temporal" for c in lista)

    def test_desactivar_no_existe_lanza_404(self, cat_svc):
        with pytest.raises(HTTPException) as exc:
            cat_svc.desactivar(9999, usuario_id=1)
        assert exc.value.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# PRODUCTOS — integración ORM completa (sin mocks de SPs)
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def prod_svc(db_session, tenant_demo):
    return ProductoService(db=db_session, tenant_id=T)


class TestProductos:
    def test_nombre_vacio_rechazado(self):
        with pytest.raises(ValidationError):
            ProductoCreateDTO(nombre="")

    def test_get_by_id_existente(self, prod_svc, db_session):
        from backend.database.models import Producto
        p = Producto(tenant_id=T, codigo="PRD001", nombre="Arroz", precio_venta=5.0, activo=True)
        db_session.add(p)
        db_session.commit()
        dto = prod_svc.get_by_id(p.id)
        assert dto.nombre == "Arroz"
        assert dto.codigo == "PRD001"

    def test_get_by_id_inexistente_lanza_404(self, prod_svc):
        with pytest.raises(HTTPException) as exc:
            prod_svc.get_by_id(9999)
        assert exc.value.status_code == 404

    def test_next_codigo_primer_producto(self, prod_svc):
        assert prod_svc.next_codigo() == "PRD001"

    def test_next_codigo_incrementa(self, prod_svc, db_session):
        from backend.database.models import Producto
        db_session.add(Producto(tenant_id=T, codigo="PRD003", nombre="A", activo=True))
        db_session.add(Producto(tenant_id=T, codigo="PRD001", nombre="B", activo=True))
        db_session.commit()
        assert prod_svc.next_codigo() == "PRD004"

    def test_crear_exitoso(self, prod_svc):
        r = prod_svc.crear(ProductoCreateDTO(nombre="Azúcar"), usuario_id=1)
        assert isinstance(r["producto_id"], int)

    def test_crear_codigo_duplicado_lanza_400(self, prod_svc):
        prod_svc.crear(ProductoCreateDTO(nombre="Sal", codigo="PRD099"), usuario_id=1)
        with pytest.raises(HTTPException) as exc:
            prod_svc.crear(ProductoCreateDTO(nombre="Sal2", codigo="PRD099"), usuario_id=1)
        assert exc.value.status_code == 400

    def test_actualizar_exitoso(self, prod_svc):
        from backend.features.productos.dtos import ProductoUpdateDTO
        r = prod_svc.crear(ProductoCreateDTO(nombre="Leche"), usuario_id=1)
        prod_svc.actualizar(r["producto_id"], ProductoUpdateDTO(nombre="Leche Entera"), usuario_id=1)
        dto = prod_svc.get_by_id(r["producto_id"])
        assert dto.nombre == "Leche Entera"

    def test_actualizar_no_existe_lanza_404(self, prod_svc):
        from backend.features.productos.dtos import ProductoUpdateDTO
        with pytest.raises(HTTPException) as exc:
            prod_svc.actualizar(9999, ProductoUpdateDTO(nombre="X"), usuario_id=1)
        assert exc.value.status_code == 404

    def test_desactivar_exitoso(self, prod_svc):
        r = prod_svc.crear(ProductoCreateDTO(nombre="Yogur"), usuario_id=1)
        prod_svc.desactivar(r["producto_id"], usuario_id=1)
        dto = prod_svc.get_by_id(r["producto_id"])
        assert dto.activo is False

    def test_desactivar_no_existe_lanza_404(self, prod_svc):
        with pytest.raises(HTTPException) as exc:
            prod_svc.desactivar(9999, usuario_id=1)
        assert exc.value.status_code == 404
