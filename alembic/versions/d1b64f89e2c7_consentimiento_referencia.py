"""phase12_consentimiento_referencia: traza del opt-in de referencias públicas

`permite_referencia` era un booleano suelto: no registraba cuándo se autorizó ni quién
lo autorizó del lado del cliente. La Ley 29733 exige consentimiento demostrable, y un
booleano no demuestra nada.

Dos columnas nullable, no destructiva. Los tenants existentes quedan con NULL, que es
coherente: nadie ha consentido todavía de forma acreditable.

Revision ID: d1b64f89e2c7
Revises: c8a3e5017b42
Create Date: 2026-08-01
"""
import sqlalchemy as sa
from alembic import op

revision = "d1b64f89e2c7"
down_revision = "c8a3e5017b42"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("tenants", sa.Column("referencia_consentida_at", sa.DateTime(), nullable=True))
    op.add_column("tenants", sa.Column("referencia_consentida_por", sa.String(), nullable=True))


def downgrade():
    op.drop_column("tenants", "referencia_consentida_por")
    op.drop_column("tenants", "referencia_consentida_at")
