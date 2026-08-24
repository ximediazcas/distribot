"""
tests/conftest.py
Fixtures compartidas para todos los tests.
"""

import pytest
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, ForeignKey, Numeric, Text
from sqlalchemy.orm import sessionmaker, Session, declarative_base
from sqlalchemy.pool import StaticPool
from sqlalchemy.sql import func

# Base para modelos de test (sin JSONB)
TestBase = declarative_base()


class MockTenant(TestBase):
    __tablename__ = "tenants"
    id = Column(String, primary_key=True)
    nombre = Column(String, nullable=False)
    activo = Column(Boolean, nullable=False, default=True)
    plan = Column(String, nullable=False, default="starter")
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockCliente(TestBase):
    __tablename__ = "clientes"
    id                = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id         = Column(String, ForeignKey("tenants.id"), nullable=False)
    nombre            = Column(String(200), nullable=False)
    tipo_documento_id = Column(Integer, nullable=True)
    numero_documento  = Column(String, nullable=False, default="")
    telefono          = Column(String(20), nullable=False, default="")
    email             = Column(String(200), nullable=False, default="")
    direccion         = Column(String(500), nullable=False, default="")
    activo            = Column(Boolean, nullable=False, default=True)
    created_at        = Column(DateTime, nullable=False, default=func.now())
    updated_at        = Column(DateTime, nullable=True)


class MockSede(TestBase):
    __tablename__ = "sedes"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    nombre = Column(String(200), nullable=False)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockCategoria(TestBase):
    __tablename__ = "categorias"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    nombre = Column(String(200), nullable=False)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockProducto(TestBase):
    __tablename__ = "productos"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    codigo = Column(String(50), nullable=False)
    nombre = Column(String(200), nullable=False)
    categoria_id = Column(Integer, ForeignKey("categorias.id"), nullable=True)
    precio_compra = Column(Numeric(12, 2), nullable=False, default=0)
    precio_venta = Column(Numeric(12, 2), nullable=False, default=0)
    stock_min = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockStock(TestBase):
    __tablename__ = "stock"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    sede_id = Column(Integer, ForeignKey("sedes.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockProveedor(TestBase):
    __tablename__ = "proveedores"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    nombre = Column(String(200), nullable=False)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockUser(TestBase):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    username = Column(String(100), nullable=False)
    password_hash = Column(String(255), nullable=False)
    rol = Column(String(50), nullable=False, default="operador")
    activo = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockFactura(TestBase):
    __tablename__ = "facturas"
    id               = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id        = Column(String, ForeignKey("tenants.id"), nullable=False)
    numero           = Column(String(50), nullable=False)
    cliente_id       = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    subtotal         = Column(Numeric(12, 2), nullable=False, default=0)
    igv              = Column(Numeric(12, 2), nullable=False, default=0)
    total            = Column(Numeric(12, 2), nullable=False, default=0)
    estado           = Column(String(50), nullable=False, default="pendiente")
    es_credito       = Column(Boolean, nullable=True, default=False)
    cuenta_cobrar_id = Column(Integer, nullable=True)
    created_at       = Column(DateTime, nullable=False, default=func.now())


class MockFacturaItem(TestBase):
    __tablename__ = "factura_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    factura_id = Column(Integer, ForeignKey("facturas.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=True)
    producto = Column(String(200), nullable=False, default="")
    cantidad = Column(Integer, nullable=False, default=1)
    precio_unit = Column(Numeric(12, 2), nullable=False, default=0)
    subtotal = Column(Numeric(12, 2), nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockOrdenCompra(TestBase):
    __tablename__ = "ordenes_compra"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    proveedor_id = Column(Integer, ForeignKey("proveedores.id"), nullable=False)
    total = Column(Numeric(12, 2), nullable=False, default=0)
    estado = Column(String(50), nullable=False, default="pendiente")
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockOrdenCompraItem(TestBase):
    __tablename__ = "orden_compra_items"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    orden_compra_id = Column(Integer, ForeignKey("ordenes_compra.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    nombre = Column(String(200), nullable=False)
    cantidad = Column(Integer, nullable=False, default=1)
    precio_unit = Column(Numeric(12, 2), nullable=False, default=0)
    subtotal = Column(Numeric(12, 2), nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=func.now())


class MockCreditoCliente(TestBase):
    __tablename__ = "credito_clientes"
    id             = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id      = Column(String, ForeignKey("tenants.id"), nullable=False)
    cliente_id     = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    limite_credito = Column(Numeric(12, 2), nullable=False, default=0)
    dias_credito   = Column(Integer, nullable=False, default=30)
    saldo_actual   = Column(Numeric(12, 2), nullable=False, default=0)
    estado         = Column(String(20), nullable=False, default="activo")
    created_at     = Column(DateTime, nullable=False, default=func.now())
    updated_at     = Column(DateTime, nullable=True)


class MockCuentaCobrar(TestBase):
    __tablename__ = "cuentas_cobrar"
    id                = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id         = Column(String, ForeignKey("tenants.id"), nullable=False)
    cliente_id        = Column(Integer, ForeignKey("clientes.id"), nullable=False)
    factura_id        = Column(Integer, ForeignKey("facturas.id"), nullable=False)
    monto_original    = Column(Numeric(12, 2), nullable=False)
    monto_cobrado     = Column(Numeric(12, 2), nullable=False, default=0)
    saldo_pendiente   = Column(Numeric(12, 2), nullable=False)
    fecha_emision     = Column(DateTime, nullable=False, default=func.now())
    fecha_vencimiento = Column(DateTime, nullable=False)
    estado            = Column(String(20), nullable=False, default="pendiente")
    created_at        = Column(DateTime, nullable=False, default=func.now())
    updated_at        = Column(DateTime, nullable=True)


class MockGestionCobranza(TestBase):
    __tablename__ = "gestion_cobranza"
    id               = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id        = Column(String, ForeignKey("tenants.id"), nullable=False)
    cuenta_cobrar_id = Column(Integer, ForeignKey("cuentas_cobrar.id"), nullable=False)
    usuario_id       = Column(Integer, ForeignKey("users.id"), nullable=True)
    tipo_contacto    = Column(String(20), nullable=False)
    resultado        = Column(String(20), nullable=False)
    promesa_fecha    = Column(DateTime, nullable=True)
    promesa_monto    = Column(Numeric(12, 2), nullable=True)
    nota             = Column(Text, nullable=True)
    created_at       = Column(DateTime, nullable=False, default=func.now())
    updated_at       = Column(DateTime, nullable=True)


class MockAuditLog(TestBase):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True, autoincrement=True)
    tenant_id = Column(String, ForeignKey("tenants.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    accion = Column(String(100), nullable=False)
    tabla = Column(String(100), nullable=False)
    registro_id = Column(Integer, nullable=True)
    datos_anteriores = Column(Text, nullable=True)
    datos_nuevos     = Column(Text, nullable=True)
    fuente     = Column(String(50), nullable=False, default="crud")
    created_at = Column(DateTime, nullable=False, default=func.now())
    updated_at = Column(DateTime, nullable=True)


@pytest.fixture(scope="function")
def test_db() -> Session:
    """Crea una base de datos SQLite en memoria para tests."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestBase.metadata.create_all(engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    yield db
    db.close()


@pytest.fixture(scope="function")
def test_tenant(test_db: Session) -> str:
    """Crea un tenant de prueba."""
    tenant = MockTenant(id="test_tenant_1", nombre="Test Tenant", activo=True)
    test_db.add(tenant)
    test_db.commit()
    return tenant.id


@pytest.fixture(scope="function")
def test_tenant_data(test_db: Session):
    """Crea datos de prueba completos: 2 tenants con usuarios, sedes, productos y stock."""
    # Tenant 1
    t1 = MockTenant(id="tenant_a", nombre="Distribuidora A", activo=True)
    t2 = MockTenant(id="tenant_b", nombre="Distribuidora B", activo=True)
    test_db.add_all([t1, t2])
    test_db.flush()

    # Usuarios por tenant
    for tenant_id, rol in [("tenant_a", "admin"), ("tenant_a", "logistica"),
                            ("tenant_b", "admin"), ("tenant_b", "logistica")]:
        user = MockUser(
            tenant_id=tenant_id,
            username=f"{rol}_{tenant_id}",
            password_hash="hashed",
            rol=rol
        )
        test_db.add(user)
    test_db.flush()

    # Sedes
    s1 = MockSede(tenant_id="tenant_a", nombre="Sede Lima")
    s2 = MockSede(tenant_id="tenant_b", nombre="Sede Arequipa")
    test_db.add_all([s1, s2])
    test_db.flush()

    # Categoría
    cat = MockCategoria(tenant_id="tenant_a", nombre="Electrónica")
    test_db.add(cat)
    test_db.flush()

    # Productos
    for i in range(5):
        prod = MockProducto(
            tenant_id="tenant_a",
            codigo=f"PROD{i:03d}",
            nombre=f"Producto {i}",
            categoria_id=cat.id,
            precio_compra=100.00,
            precio_venta=150.00,
            stock_min=5
        )
        test_db.add(prod)
    test_db.flush()

    # Stock para tenant_a
    productos_a = test_db.query(MockProducto).filter_by(tenant_id="tenant_a").all()
    for prod in productos_a:
        stock = MockStock(
            tenant_id="tenant_a",
            sede_id=s1.id,
            producto_id=prod.id,
            cantidad=20
        )
        test_db.add(stock)

    test_db.commit()

    return {
        "tenants": {"a": t1, "b": t2},
        "sedes": {"a": s1, "b": s2},
        "productos": productos_a,
    }
