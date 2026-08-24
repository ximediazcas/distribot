"""drop_duplicate_sp_crear_actualizar_producto

Revision ID: a12b5afabab4
Revises: 06916c2f8698
Create Date: 2026-06-06 17:30:37.029717

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a12b5afabab4'
down_revision: Union[str, Sequence[str], None] = '06916c2f8698'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Elimina la versión antigua de sp_crear_producto (8 args, p_codigo NOT NULL, sin categoria_id).
    # La versión nueva (9 args, p_codigo opcional, con categoria_id) se mantiene.
    op.execute("""
        DROP FUNCTION IF EXISTS public.sp_crear_producto(
            text, text, text, text, text, numeric, numeric, integer
        );
    """)

    # Elimina la versión antigua de sp_actualizar_producto (8 args, sin categoria_id).
    # La versión nueva (9 args, con categoria_id) se mantiene.
    op.execute("""
        DROP FUNCTION IF EXISTS public.sp_actualizar_producto(
            text, integer, text, text, text, numeric, numeric, integer
        );
    """)


def downgrade() -> None:
    op.execute("""
        CREATE OR REPLACE FUNCTION public.sp_crear_producto(
            p_tenant_id text,
            p_codigo text,
            p_nombre text,
            p_categoria text DEFAULT ''::text,
            p_unidad text DEFAULT 'UND'::text,
            p_precio_compra numeric DEFAULT 0,
            p_precio_venta numeric DEFAULT 0,
            p_stock_min integer DEFAULT 0
        )
        RETURNS json
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path TO 'public'
        AS $function$
        DECLARE
          v_producto_id INT;
        BEGIN
          IF p_codigo IS NULL OR TRIM(p_codigo) = '' THEN
            RETURN json_build_object('ok', false, 'error', 'El codigo del producto es requerido');
          END IF;
          IF p_nombre IS NULL OR TRIM(p_nombre) = '' THEN
            RETURN json_build_object('ok', false, 'error', 'El nombre del producto es requerido');
          END IF;
          IF p_precio_compra < 0 OR p_precio_venta < 0 THEN
            RETURN json_build_object('ok', false, 'error', 'Los precios no pueden ser negativos');
          END IF;
          IF p_stock_min < 0 THEN
            RETURN json_build_object('ok', false, 'error', 'El stock minimo no puede ser negativo');
          END IF;
          IF EXISTS (
            SELECT 1 FROM productos
            WHERE tenant_id = p_tenant_id AND LOWER(codigo) = LOWER(TRIM(p_codigo))
          ) THEN
            RETURN json_build_object('ok', false, 'error',
              format('El codigo "%s" ya esta en uso por otro producto', TRIM(p_codigo)));
          END IF;
          INSERT INTO productos
            (tenant_id, codigo, nombre, categoria, unidad, precio_compra, precio_venta, stock_min, activo)
          VALUES
            (p_tenant_id, TRIM(p_codigo), TRIM(p_nombre),
             COALESCE(TRIM(p_categoria), ''),
             COALESCE(NULLIF(TRIM(p_unidad), ''), 'UND'),
             p_precio_compra, p_precio_venta, p_stock_min, true)
          RETURNING id INTO v_producto_id;
          RETURN json_build_object('ok', true, 'producto_id', v_producto_id);
        END;
        $function$;
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.sp_actualizar_producto(
            p_tenant_id text,
            p_producto_id integer,
            p_nombre text DEFAULT NULL::text,
            p_categoria text DEFAULT NULL::text,
            p_unidad text DEFAULT NULL::text,
            p_precio_compra numeric DEFAULT NULL::numeric,
            p_precio_venta numeric DEFAULT NULL::numeric,
            p_stock_min integer DEFAULT NULL::integer
        )
        RETURNS json
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path TO 'public'
        AS $function$
        BEGIN
          IF NOT EXISTS (
            SELECT 1 FROM productos WHERE id = p_producto_id AND tenant_id = p_tenant_id
          ) THEN
            RETURN json_build_object('ok', false, 'error', 'Producto no encontrado');
          END IF;
          IF p_precio_compra IS NOT NULL AND p_precio_compra < 0 THEN
            RETURN json_build_object('ok', false, 'error', 'El precio de compra no puede ser negativo');
          END IF;
          IF p_precio_venta IS NOT NULL AND p_precio_venta < 0 THEN
            RETURN json_build_object('ok', false, 'error', 'El precio de venta no puede ser negativo');
          END IF;
          IF p_stock_min IS NOT NULL AND p_stock_min < 0 THEN
            RETURN json_build_object('ok', false, 'error', 'El stock minimo no puede ser negativo');
          END IF;
          UPDATE productos SET
            nombre        = COALESCE(NULLIF(TRIM(p_nombre), ''),    nombre),
            categoria     = COALESCE(p_categoria,                   categoria),
            unidad        = COALESCE(NULLIF(TRIM(p_unidad), ''),    unidad),
            precio_compra = COALESCE(p_precio_compra,               precio_compra),
            precio_venta  = COALESCE(p_precio_venta,                precio_venta),
            stock_min     = COALESCE(p_stock_min,                   stock_min)
          WHERE id = p_producto_id AND tenant_id = p_tenant_id;
          RETURN json_build_object('ok', true);
        END;
        $function$;
    """)
