"""Persist the source's real per-cell name.

Revision ID: 0095_cell_ref_source_cellule
Revises: 0094_metrics_latest_lookup
"""
from alembic import op
import sqlalchemy as sa


revision = "0095_cell_ref_source_cellule"
down_revision = "0094_metrics_latest_lookup"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("cell_ref", sa.Column("source_cellule", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("cell_ref", "source_cellule")
