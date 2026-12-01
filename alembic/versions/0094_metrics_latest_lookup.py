"""Descending sequence index for bounded latest-metric probes.

Revision ID: 0094_metrics_latest_lookup
Revises: 0093_cell_ref_resolver_indexes
"""
from alembic import op


revision = "0094_metrics_latest_lookup"
down_revision = "0093_cell_ref_resolver_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("""CREATE INDEX CONCURRENTLY IF NOT EXISTS
          ix_nmf_cell_second_latest_metric_seq
          ON nmf_cell_second
            (project_id,capture_id,event_code,metric_code,seq_first DESC)
          INCLUDE (second,seq_last,value,weight,cell_index)
          WHERE value IS NOT NULL""")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_nmf_cell_second_latest_metric_seq")
