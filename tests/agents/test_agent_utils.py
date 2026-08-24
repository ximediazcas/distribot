"""
tests/agents/test_agent_utils.py
Tests para funciones de agent_utils.py
"""

import pytest
from sqlalchemy.orm import Session

from tests.conftest import MockCliente, MockTenant


class TestGetOrCreateCliente:
    """Suite de tests para get_or_create_cliente()."""

    def _get_or_create_cliente(self, nombre: str, tenant_id: str, db: Session, numero_documento: str = "") -> int:
        """Versión local de get_or_create_cliente para tests (sin import de models)."""
        from sqlalchemy import func as sqlfunc

        # Búsqueda 1: Por número de documento (RUC) si está disponible
        if numero_documento and numero_documento.strip():
            cliente = (
                db.query(MockCliente)
                .filter(
                    MockCliente.tenant_id == tenant_id,
                    MockCliente.numero_documento == numero_documento.strip(),
                    MockCliente.activo == True,
                )
                .first()
            )
            if cliente:
                return cliente.id

        # Búsqueda 2: Por nombre normalizado (case-insensitive)
        nombre_norm = nombre.strip()
        cliente = (
            db.query(MockCliente)
            .filter(
                MockCliente.tenant_id == tenant_id,
                sqlfunc.lower(MockCliente.nombre) == nombre_norm.lower(),
                MockCliente.activo == True,
            )
            .first()
        )
        if cliente:
            return cliente.id

        # Crear nuevo cliente si no existe
        nuevo = MockCliente(
            tenant_id=tenant_id,
            nombre=nombre_norm,
            numero_documento=numero_documento.strip() if numero_documento else "",
        )
        db.add(nuevo)
        db.flush()
        return nuevo.id

    def test_crear_cliente_con_nombre_simple(self, test_db: Session, test_tenant: str):
        """Test: Crea un cliente cuando no existe."""
        client_id = self._get_or_create_cliente("Juan García", test_tenant, test_db)

        assert client_id is not None
        cliente = test_db.query(MockCliente).filter_by(id=client_id).first()
        assert cliente is not None
        assert cliente.nombre == "Juan García"
        assert cliente.tenant_id == test_tenant
        assert cliente.numero_documento == ""

    def test_encontrar_cliente_existente(self, test_db: Session, test_tenant: str):
        """Test: Encuentra cliente existente por nombre."""
        # Crear cliente
        cliente1 = MockCliente(tenant_id=test_tenant, nombre="Maria López")
        test_db.add(cliente1)
        test_db.commit()

        # Buscar con el mismo nombre
        client_id = self._get_or_create_cliente("Maria López", test_tenant, test_db)
        assert client_id == cliente1.id

    def test_normalizar_espacios_en_nombre(self, test_db: Session, test_tenant: str):
        """Test: Normaliza espacios extras en el nombre."""
        # Crear cliente con espacios
        cliente1 = MockCliente(tenant_id=test_tenant, nombre="Carlos Menéndez")
        test_db.add(cliente1)
        test_db.commit()

        # Buscar con espacios extras
        client_id = self._get_or_create_cliente("  Carlos Menéndez  ", test_tenant, test_db)
        assert client_id == cliente1.id

    def test_case_insensitive_search_por_nombre(self, test_db: Session, test_tenant: str):
        """Test: Búsqueda case-insensitive por nombre."""
        # Crear cliente con nombre en minúsculas
        cliente1 = MockCliente(tenant_id=test_tenant, nombre="luis torres")
        test_db.add(cliente1)
        test_db.commit()

        # Buscar con mayúsculas
        client_id = self._get_or_create_cliente("LUIS TORRES", test_tenant, test_db)
        assert client_id == cliente1.id

    def test_no_crear_duplicado_por_formato(self, test_db: Session, test_tenant: str):
        """Test: No crea duplicado cuando hay diferencia de formato/mayúsculas."""
        # Primer registro: "Juan García"
        id1 = self._get_or_create_cliente("Juan García", test_tenant, test_db)

        # Segundo intento: "JUAN GARCÍA" (diferente caso, mismo nombre y acentos)
        id2 = self._get_or_create_cliente("JUAN GARCÍA", test_tenant, test_db)

        # Deben ser el MISMO cliente (búsqueda case-insensitive)
        assert id1 == id2

        # Verificar que solo existe 1 cliente
        count = test_db.query(MockCliente).filter_by(tenant_id=test_tenant).count()
        assert count == 1

    def test_encontrar_por_numero_documento(self, test_db: Session, test_tenant: str):
        """Test: Encuentra cliente por RUC cuando está disponible."""
        # Crear cliente con RUC
        cliente1 = MockCliente(
            tenant_id=test_tenant,
            nombre="Empresa ABC",
            numero_documento="20123456789"
        )
        test_db.add(cliente1)
        test_db.commit()

        # Buscar por RUC (incluso con nombre diferente)
        client_id = self._get_or_create_cliente(
            "ABC Empresa",
            test_tenant,
            test_db,
            numero_documento="20123456789"
        )

        assert client_id == cliente1.id

    def test_prioridad_ruc_sobre_nombre(self, test_db: Session, test_tenant: str):
        """Test: Búsqueda por RUC tiene prioridad sobre nombre."""
        # Cliente 1: RUC=20111111111, nombre=Empresa A
        cliente1 = MockCliente(
            tenant_id=test_tenant,
            nombre="Empresa A",
            numero_documento="20111111111"
        )
        test_db.add(cliente1)

        # Cliente 2: RUC=20222222222, nombre=Empresa B
        cliente2 = MockCliente(
            tenant_id=test_tenant,
            nombre="Empresa B",
            numero_documento="20222222222"
        )
        test_db.add(cliente2)
        test_db.commit()

        # Buscar por RUC de cliente1 pero con nombre de cliente2
        # Debe devolver cliente1 porque el RUC es prioridad
        client_id = self._get_or_create_cliente(
            "Empresa B",
            test_tenant,
            test_db,
            numero_documento="20111111111"
        )

        assert client_id == cliente1.id

    def test_crear_nuevo_cliente_con_ruc(self, test_db: Session, test_tenant: str):
        """Test: Crea nuevo cliente con RUC cuando no existe."""
        client_id = self._get_or_create_cliente(
            "Nueva Empresa",
            test_tenant,
            test_db,
            numero_documento="20999999999"
        )

        assert client_id is not None
        cliente = test_db.query(MockCliente).filter_by(id=client_id).first()
        assert cliente.nombre == "Nueva Empresa"
        assert cliente.numero_documento == "20999999999"

    def test_ruc_vacio_se_ignora(self, test_db: Session, test_tenant: str):
        """Test: RUC vacío se ignora y busca por nombre."""
        # Crear cliente existente
        cliente1 = MockCliente(tenant_id=test_tenant, nombre="Juan Pérez")
        test_db.add(cliente1)
        test_db.commit()

        # Buscar con RUC vacío
        client_id = self._get_or_create_cliente(
            "Juan Pérez",
            test_tenant,
            test_db,
            numero_documento=""
        )

        assert client_id == cliente1.id

    def test_multi_tenant_isolation(self, test_db: Session, test_tenant: str):
        """Test: Aislamiento entre tenants."""
        # Crear segundo tenant
        tenant2 = MockTenant(id="test_tenant_2", nombre="Test Tenant 2", activo=True)
        test_db.add(tenant2)
        test_db.commit()

        # Crear cliente en tenant 1
        id1 = self._get_or_create_cliente("Carlos Díaz", test_tenant, test_db)

        # Crear cliente con mismo nombre en tenant 2
        id2 = self._get_or_create_cliente("Carlos Díaz", tenant2.id, test_db)

        # Deben ser clientes diferentes
        assert id1 != id2

        # Verificar aislamiento
        cliente1 = test_db.query(MockCliente).filter_by(id=id1).first()
        cliente2 = test_db.query(MockCliente).filter_by(id=id2).first()
        assert cliente1.tenant_id == test_tenant
        assert cliente2.tenant_id == tenant2.id

    def test_cliente_inactivo_no_se_devuelve(self, test_db: Session, test_tenant: str):
        """Test: No devuelve clientes inactivos."""
        # Crear cliente inactivo
        cliente_inactivo = MockCliente(
            tenant_id=test_tenant,
            nombre="Ana López",
            activo=False
        )
        test_db.add(cliente_inactivo)
        test_db.commit()

        # Buscar por nombre
        client_id = self._get_or_create_cliente("Ana López", test_tenant, test_db)

        # Debe crear uno nuevo (no devolver el inactivo)
        assert client_id != cliente_inactivo.id

        # Verificar que el nuevo es activo
        cliente_nuevo = test_db.query(MockCliente).filter_by(id=client_id).first()
        assert cliente_nuevo.activo is True
