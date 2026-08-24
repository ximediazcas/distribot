"""landing_referencias_opt_in: consentimiento y ciudad en tenants

Revision ID: b7f2c9d41a30
Revises: e4c1a7b90d21
Create Date: 2026-07-31

La landing pública mostraba clientes y estadísticas inventadas. Para
alimentarla con datos reales se agrega a `tenants`:

* `permite_referencia` — opt-in expreso para publicar el nombre comercial en
  la web pública. Nullable por convención (columna nueva sobre tabla
  existente); las queries tratan NULL como falso, así que los tenants ya
  existentes quedan fuera hasta que autoricen explícitamente.
* `ciudad` — ubicación opcional que acompaña a la referencia.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = 'b7f2c9d41a30'
down_revision: Union[str, Sequence[str], None] = 'e4c1a7b90d21'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "tenants",
        sa.Column("permite_referencia", sa.Boolean(), nullable=True,
                  server_default=sa.false()),
    )
    op.add_column("tenants", sa.Column("ciudad", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("tenants", "ciudad")
    op.drop_column("tenants", "permite_referencia")
