"""Store Vega integer samples whose light aggregation is a mean.

Revision ID: 0099_vega_mean_metric_floats
Revises: 0098_rachi_access_delay_float
"""
from alembic import op


revision = "0099_vega_mean_metric_floats"
down_revision = "0098_rachi_access_delay_float"
branch_labels = None
depends_on = None

TABLES = (
    "nmf_event_light",
    "nmf_event_deep",
    "nmf_event_light_group",
    "nmf_event_group",
)
MEAN_COLUMNS = (
    "bsr_bsr",
    "phrateu_pusch_sch_bitrate",
    "phrateu_pusch_throughput",
)


def upgrade() -> None:
    for table in TABLES:
        for column in MEAN_COLUMNS:
            op.execute(
                f"ALTER TABLE {table} ALTER COLUMN {column} "
                f"TYPE DOUBLE PRECISION USING {column}::DOUBLE PRECISION"
            )


def downgrade() -> None:
    for table in TABLES:
        for column in MEAN_COLUMNS:
            op.execute(
                f"ALTER TABLE {table} ALTER COLUMN {column} "
                f"TYPE BIGINT USING {column}::BIGINT"
            )
