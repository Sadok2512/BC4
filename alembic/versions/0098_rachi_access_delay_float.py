"""Store fractional NR RACHI access delay emitted by Vega Mobile.

Revision ID: 0098_rachi_access_delay_float
Revises: 0097_vega_mobile_259_columns
"""
from alembic import op


revision = "0098_rachi_access_delay_float"
down_revision = "0097_vega_mobile_259_columns"
branch_labels = None
depends_on = None

TABLES = (
    "nmf_event_light",
    "nmf_event_deep",
    "nmf_event_light_group",
    "nmf_event_group",
)


def upgrade() -> None:
    for table in TABLES:
        op.execute(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS "
            "rachi_access_delay_nr DOUBLE PRECISION"
        )


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS rachi_access_delay_nr")
