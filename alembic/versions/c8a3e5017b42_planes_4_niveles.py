"""phase12_planes_4_niveles: migra tenants.plan a los cuatro planes que se venden

El gating vivía en tres niveles (basico | pro | empresarial) que no correspondían a los
cuatro planes reales: no había lugar para Comercial y 'pro' no distinguía Professional.
Esta migración solo reescribe datos; el tipo de la columna no cambia.

Mapeo: basico -> starter, pro -> professional.
'pro' sube a professional y no a comercial para no degradar límites a nadie: los límites
viejos de 'pro' (3 sedes, 10 usuarios) quedan por encima de Comercial (2 y 5).

Revision ID: c8a3e5017b42
Revises: b7f2c9d41a30
Create Date: 2026-08-01
"""
from alembic import op

revision = "c8a3e5017b42"
down_revision = "b7f2c9d41a30"
branch_labels = None
depends_on = None

# (valor viejo, valor nuevo) — el down invierte la dirección.
_MAPEO = [("basico", "starter"), ("pro", "professional")]


def upgrade():
    for viejo, nuevo in _MAPEO:
        op.execute(f"UPDATE tenants SET plan = '{nuevo}' WHERE plan = '{viejo}'")


def downgrade():
    for viejo, nuevo in _MAPEO:
        op.execute(f"UPDATE tenants SET plan = '{viejo}' WHERE plan = '{nuevo}'")
    # 'comercial' no existía antes: cae al nivel de entrada, que es el equivalente más cercano.
    op.execute("UPDATE tenants SET plan = 'basico' WHERE plan = 'comercial'")
