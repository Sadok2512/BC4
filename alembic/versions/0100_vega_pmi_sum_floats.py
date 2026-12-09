"""Store Vega PMI distribution sums as floating-point aggregates.

Revision ID: 0100_vega_pmi_sum_floats
Revises: 0099_vega_mean_metric_floats
"""
from alembic import op


revision = "0100_vega_pmi_sum_floats"
down_revision = "0099_vega_mean_metric_floats"
branch_labels = None
depends_on = None

TABLES = (
    "nmf_event_light",
    "nmf_event_deep",
    "nmf_event_light_group",
    "nmf_event_group",
)
SUM_COLUMNS = (
    "pmi_i11_count",
    "pmi_i12_count",
    "pmi_i13_count",
    "pmi_i2_count",
)


def upgrade() -> None:
    for table in TABLES:
        for column in SUM_COLUMNS:
            op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}")
            op.execute(
                f"ALTER TABLE {table} ADD COLUMN {column} DOUBLE PRECISION"
            )


def downgrade() -> None:
    for table in TABLES:
        for column in SUM_COLUMNS:
            op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}")
            op.execute(f"ALTER TABLE {table} ADD COLUMN {column} BIGINT")
