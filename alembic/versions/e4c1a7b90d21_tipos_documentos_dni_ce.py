"""tipos_documentos: agregar DNI, CE y Pasaporte

Revision ID: e4c1a7b90d21
Revises: d9b3379eeb37
Create Date: 2026-07-30

La tabla solo tenía RUC, así que no se podía registrar un proveedor o cliente
con DNI. Se insertan los tipos que usa SUNAT para comprobantes.
"""
from typing import Sequence, Union

from alembic import op

revision: str = 'e4c1a7b90d21'
down_revision: Union[str, Sequence[str], None] = 'd9b3379eeb37'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NUEVOS = ("DNI", "CE", "PASAPORTE")


def upgrade() -> None:
    for nombre in _NUEVOS:
        op.execute(
            f"INSERT INTO tipos_documentos (nombre, activo, created_at) "
            f"SELECT '{nombre}', true, now() "
            f"WHERE NOT EXISTS (SELECT 1 FROM tipos_documentos WHERE nombre = '{nombre}')"
        )


def downgrade() -> None:
    nombres = ", ".join(f"'{n}'" for n in _NUEVOS)
    op.execute(f"DELETE FROM tipos_documentos WHERE nombre IN ({nombres})")
