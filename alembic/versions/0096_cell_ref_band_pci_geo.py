"""Index the strict band/PCI geographic cell-reference proof.

Revision ID: 0096_cell_ref_band_pci_geo
Revises: 0095_cell_ref_source_cellule
"""
from alembic import op


revision = "0096_cell_ref_band_pci_geo"
down_revision = "0095_cell_ref_source_cellule"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("""CREATE INDEX CONCURRENTLY IF NOT EXISTS
          ix_cell_ref_band_pci_geo
          ON cell_ref (band_mhz,pci)
          INCLUDE (id,source_cellule,site_name,sector)
          WHERE geom IS NOT NULL AND band_mhz IS NOT NULL AND pci IS NOT NULL""")


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute("DROP INDEX CONCURRENTLY IF EXISTS ix_cell_ref_band_pci_geo")
