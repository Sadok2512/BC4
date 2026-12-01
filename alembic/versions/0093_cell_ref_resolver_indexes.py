"""Non-geographic indexes for the cell-reference resolver.

Revision ID: 0093_cell_ref_resolver_indexes
Revises: 0092_tti_nsplus

The map indexes intentionally exclude rows without geometry.  Metrics table
cell identity does not: it resolves an unambiguous radio tuple even when the
reference row has no coordinates.  Separate non-partial indexes preserve that
contract while avoiding a full scan on a cold process cache.
"""
from alembic import op


revision = "0093_cell_ref_resolver_indexes"
down_revision = "0092_tti_nsplus"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("""CREATE INDEX CONCURRENTLY IF NOT EXISTS
          ix_cell_ref_lte_radio_resolver
          ON cell_ref (earfcn,pci) INCLUDE (id,site_name,sector)""")
        op.execute("""CREATE INDEX CONCURRENTLY IF NOT EXISTS
          ix_cell_ref_nr_radio_resolver
          ON cell_ref (nr_arfcn,pci) INCLUDE (id,site_name,sector)""")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_cell_ref_nr_radio_resolver")
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_cell_ref_lte_radio_resolver")
