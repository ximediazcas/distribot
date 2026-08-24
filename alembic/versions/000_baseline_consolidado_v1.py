"""Baseline consolidado v1 — schema completo desde cero

Reemplaza todas las migraciones previas (phases 1-V7, feats 1-9, sec, qual, arch).
Crea todas las tablas, índices y constraints del ORM actual en una sola operación.

Revision ID: 06916c2f8698
Revises:
Create Date: 2026-06-06
"""
from typing import Sequence, Union
from alembic import op
from sqlalchemy import text

revision: str = "06916c2f8698"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from backend.database.models import Base  # registra todos los feature models via _register_feature_models
    bind = op.get_bind()
    Base.metadata.create_all(bind)

    # CHECK constraints definidos en migraciones pero no en los modelos ORM
    op.create_check_constraint("ck_entradas_cantidad_pos", "entradas", "cantidad > 0")
    op.create_check_constraint("ck_salidas_cantidad_pos",  "salidas",  "cantidad > 0")
    op.create_check_constraint("ck_stock_cantidad_nn",     "stock",    "cantidad >= 0")

    # Stored Procedures heredados del sistema de sincronización
    _create_stored_procedures(bind)


def downgrade() -> None:
    from backend.database.models import Base
    bind = op.get_bind()
    Base.metadata.drop_all(bind)


def _create_stored_procedures(bind) -> None:
    bind.execute(text("""
    CREATE OR REPLACE FUNCTION sp_registrar_entrada(
        p_tenant_id TEXT, p_producto_id INTEGER, p_cantidad INTEGER,
        p_sede_id INTEGER, p_lote_id INTEGER, p_proveedor TEXT,
        p_precio NUMERIC, p_fecha TIMESTAMP, p_numero_doc TEXT,
        p_tipo_doc TEXT, p_usuario TEXT,
        p_created_at TIMESTAMP
    ) RETURNS VOID LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
    BEGIN
        INSERT INTO entradas (tenant_id, producto_id, cantidad, sede_id, lote_id,
            proveedor, precio_unitario, fecha, numero_doc, tipo_doc, usuario, created_at)
        VALUES (p_tenant_id, p_producto_id, p_cantidad, p_sede_id, p_lote_id,
            p_proveedor, p_precio, p_fecha, p_numero_doc, p_tipo_doc, p_usuario, p_created_at);
        INSERT INTO stock (tenant_id, producto_id, sede_id, cantidad)
        VALUES (p_tenant_id, p_producto_id, p_sede_id, p_cantidad)
        ON CONFLICT (tenant_id, producto_id, sede_id)
        DO UPDATE SET cantidad = stock.cantidad + p_cantidad;
    END;
    $$;
    """))

    bind.execute(text("""
    CREATE OR REPLACE FUNCTION sp_registrar_salida(
        p_tenant_id TEXT, p_producto_id INTEGER, p_cantidad INTEGER,
        p_sede_id INTEGER, p_cliente TEXT, p_precio NUMERIC,
        p_fecha TIMESTAMP, p_numero_doc TEXT, p_usuario TEXT
    ) RETURNS VOID LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
    BEGIN
        IF (SELECT cantidad FROM stock WHERE tenant_id = p_tenant_id
            AND producto_id = p_producto_id AND sede_id = p_sede_id) < p_cantidad THEN
            RAISE EXCEPTION 'Stock insuficiente';
        END IF;
        INSERT INTO salidas (tenant_id, producto_id, cantidad, sede_id, cliente,
            precio_unitario, fecha, numero_doc, usuario, created_at)
        VALUES (p_tenant_id, p_producto_id, p_cantidad, p_sede_id, p_cliente,
            p_precio, p_fecha, p_numero_doc, p_usuario, NOW());
        UPDATE stock SET cantidad = cantidad - p_cantidad
        WHERE tenant_id = p_tenant_id AND producto_id = p_producto_id AND sede_id = p_sede_id;
    END;
    $$;
    """))

    bind.execute(text("""
    CREATE OR REPLACE FUNCTION sp_registrar_salida(
        p_tenant_id TEXT, p_producto_id INTEGER, p_cantidad INTEGER,
        p_sede_id INTEGER, p_cliente TEXT, p_cliente_id INTEGER, p_precio NUMERIC,
        p_fecha TIMESTAMP, p_numero_doc TEXT, p_usuario TEXT
    ) RETURNS VOID LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
    BEGIN
        IF (SELECT cantidad FROM stock WHERE tenant_id = p_tenant_id
            AND producto_id = p_producto_id AND sede_id = p_sede_id) < p_cantidad THEN
            RAISE EXCEPTION 'Stock insuficiente';
        END IF;
        INSERT INTO salidas (tenant_id, producto_id, cantidad, sede_id, cliente, cliente_id,
            precio_unitario, fecha, numero_doc, usuario, created_at)
        VALUES (p_tenant_id, p_producto_id, p_cantidad, p_sede_id, p_cliente, p_cliente_id,
            p_precio, p_fecha, p_numero_doc, p_usuario, NOW());
        UPDATE stock SET cantidad = cantidad - p_cantidad
        WHERE tenant_id = p_tenant_id AND producto_id = p_producto_id AND sede_id = p_sede_id;
    END;
    $$;
    """))

    bind.execute(text("""
    CREATE OR REPLACE FUNCTION sp_transferir_entre_sedes(
        p_tenant_id TEXT, p_producto_id INTEGER,
        p_sede_origen INTEGER, p_sede_destino INTEGER,
        p_cantidad INTEGER, p_usuario TEXT
    ) RETURNS VOID LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
    BEGIN
        IF (SELECT cantidad FROM stock WHERE tenant_id = p_tenant_id
            AND producto_id = p_producto_id AND sede_id = p_sede_origen) < p_cantidad THEN
            RAISE EXCEPTION 'Stock insuficiente en sede origen';
        END IF;
        UPDATE stock SET cantidad = cantidad - p_cantidad
        WHERE tenant_id = p_tenant_id AND producto_id = p_producto_id AND sede_id = p_sede_origen;
        INSERT INTO stock (tenant_id, producto_id, sede_id, cantidad)
        VALUES (p_tenant_id, p_producto_id, p_sede_destino, p_cantidad)
        ON CONFLICT (tenant_id, producto_id, sede_id)
        DO UPDATE SET cantidad = stock.cantidad + p_cantidad;
        INSERT INTO transferencias (tenant_id, producto_id, sede_origen_id, sede_destino_id,
            cantidad, usuario, created_at)
        VALUES (p_tenant_id, p_producto_id, p_sede_origen, p_sede_destino,
            p_cantidad, p_usuario, NOW());
    END;
    $$;
    """))
