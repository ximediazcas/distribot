"""stored_procedures_catalogo

Revision ID: d9b3379eeb37
Revises: a12b5afabab4
Create Date: 2026-06-06 17:51:29.293925

INSTRUCCIONES PARA AGREGAR UN SP NUEVO:
----------------------------------------
1. En upgrade():
   - Copia el bloque op.execute() de ejemplo y reemplaza el SQL con tu SP.
   - Usa siempre CREATE OR REPLACE FUNCTION para que sea idempotente.

2. En downgrade():
   - Agrega el DROP FUNCTION correspondiente con los tipos exactos de los parámetros.
   - Esto permite revertir la migración si algo sale mal.

3. Para aplicar: .venv/Scripts/python.exe -m alembic upgrade head
4. Para revertir: .venv/Scripts/python.exe -m alembic downgrade -1

CONVENCIONES:
-------------
- Nombre de función : sp_<verbo>_<entidad>  (ej: sp_buscar_cliente, sp_calcular_saldo)
- Parámetros        : prefijo p_             (ej: p_tenant_id, p_cliente_id)
- Variables locales : prefijo v_             (ej: v_total, v_existe)
- Siempre incluir   : p_tenant_id TEXT       (multi-tenant obligatorio)
- Retorno estándar  : json_build_object('ok', true/false, ...)
- SECURITY DEFINER  : siempre, para respetar RLS
- search_path       : siempre SET a 'public'
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'd9b3379eeb37'
down_revision: Union[str, Sequence[str], None] = 'a12b5afabab4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# =============================================================================
# UPGRADE — crea o reemplaza todos los SPs
# Para agregar uno nuevo: copia un bloque op.execute() y pega debajo del último
# =============================================================================
def upgrade() -> None:

    # -------------------------------------------------------------------------
    # SP EJEMPLO: sp_buscar_cliente
    # Busca un cliente por nombre o RUC dentro del tenant.
    # Retorna: JSON con lista de clientes encontrados o error.
    # -------------------------------------------------------------------------
    op.execute("""
        CREATE OR REPLACE FUNCTION public.sp_buscar_cliente(
            p_tenant_id  TEXT,
            p_busqueda   TEXT              -- nombre parcial o RUC exacto
        )
        RETURNS JSON
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path TO 'public'
        AS $$
        DECLARE
            v_resultados JSON;  -- variable donde guardamos el resultado
        BEGIN
            -- Validacion: el tenant es obligatorio
            IF p_tenant_id IS NULL OR TRIM(p_tenant_id) = '' THEN
                RETURN json_build_object('ok', false, 'error', 'tenant_id es requerido');
            END IF;

            -- Validacion: el texto de busqueda no puede estar vacio
            IF p_busqueda IS NULL OR TRIM(p_busqueda) = '' THEN
                RETURN json_build_object('ok', false, 'error', 'El texto de busqueda es requerido');
            END IF;

            -- Consulta principal: busca por nombre (ILIKE = case-insensitive) o RUC exacto
            SELECT json_agg(
                json_build_object(
                    'id',       c.id,
                    'nombre',   c.nombre,
                    'ruc',      c.ruc,
                    'email',    c.email,
                    'telefono', c.telefono
                )
            )
            INTO v_resultados
            FROM clientes c
            WHERE c.tenant_id = p_tenant_id
              AND c.activo    = true
              AND (
                  c.nombre ILIKE '%' || TRIM(p_busqueda) || '%'   -- busqueda parcial por nombre
                  OR c.ruc = TRIM(p_busqueda)                     -- o RUC exacto
              );

            -- Si no encontro nada, json_agg devuelve NULL → retornamos lista vacia
            RETURN json_build_object(
                'ok',       true,
                'total',    COALESCE(json_array_length(v_resultados), 0),
                'clientes', COALESCE(v_resultados, '[]'::json)
            );

        END;
        $$;
    """)

    # -------------------------------------------------------------------------
    # SP SIGUIENTE: pega aquí tu próximo SP siguiendo el mismo patrón
    # -------------------------------------------------------------------------


# =============================================================================
# DOWNGRADE — elimina los SPs si se revierte la migración
# IMPORTANTE: los tipos de los parámetros deben coincidir exactamente con upgrade()
# =============================================================================
def downgrade() -> None:

    op.execute("DROP FUNCTION IF EXISTS public.sp_buscar_cliente(TEXT, TEXT);")

    # Agrega aquí el DROP de cada SP que agregues en upgrade()
