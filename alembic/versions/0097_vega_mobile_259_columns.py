"""Decoder 1.13.0 — typed Vega Mobile NMF 2.59 fields.

Revision ID: 0097_vega_mobile_259_columns
Revises: 0096_cell_ref_band_pci_geo
"""
from alembic import op


revision = "0097_vega_mobile_259_columns"
down_revision = "0096_cell_ref_band_pci_geo"
branch_labels = None
depends_on = None

TABLES = (
    "nmf_event_light",
    "nmf_event_deep",
    "nmf_event_light_group",
    "nmf_event_group",
)

FLOAT_COLUMNS = (
    "rachi_powerrampingstep",
    "rachi_pusch_tx_power",
    "rachsm_msg3_tx_power",
    "rachsm_pl",
    "rachsm_tx_power",
)

INTEGER_COLUMNS = (
    "bsr_bsr", "bsr_bsr_max", "bsr_bsr_min", "bsr_cell_type", "bsr_hdr_n", "bsr_scope",
    "nlist_band", "nlist_channel", "nlist_channel_qualifier", "nlist_n_neighbours",
    "nlist_neighbour_width", "nlist_reserved", "nlist_state", "nlist_system",
    "pdcp_dl_rb_mode", "pdcp_dl_rb_type", "pdcp_ul_rb_mode", "pdcp_ul_rb_type",
    "phrateu_cell_type", "phrateu_hdr_n", "phrateu_pusch_sch_bitrate",
    "phrateu_pusch_throughput", "phrateu_reserved", "phrateu_scope",
    "pmi_cell_type", "pmi_hdr_n", "pmi_i11", "pmi_i11_count", "pmi_i11_n", "pmi_i11_width",
    "pmi_i12", "pmi_i12_count", "pmi_i12_n", "pmi_i12_width",
    "pmi_i13", "pmi_i13_count", "pmi_i13_n", "pmi_i13_width",
    "pmi_i2", "pmi_i2_count", "pmi_i2_n", "pmi_i2_width", "pmi_scope",
    "raba_drb_id", "raba_hdr_n", "raba_n_rbs", "raba_rab_id", "raba_rab_type",
    "raba_rb_width", "raba_system", "rabc_hdr_n", "rabc_rab_id", "rabc_rab_type",
    "rabc_system", "rabd_hdr_n", "rabd_rab_id", "rabd_rab_type", "rabd_release_type",
    "rabd_system", "rachi_n_ta", "rachi_preamble_backoffs", "rachi_preambletransmax",
    "rachi_ra_responsewindow", "rachi_rach_config", "rachi_rach_preamble_format", "rachi_rapid",
    "rachi_reserved_15", "rachi_reserved_20", "rachi_reserved_21", "rachi_reserved_22",
    "rachi_root_sequence", "rachi_ssb_id", "rachi_ul_type", "rachsm_contention_result",
    "rachsm_hdr_n", "rachsm_n_ta", "rachsm_numerology", "rachsm_ra_rnti",
    "rachsm_rach_grant_bytes", "rachsm_rach_msg1_scs", "rachsm_rach_type", "rachsm_rapid",
    "rachsm_slot", "rachsm_ssb_id", "rachsm_tc_rnti", "rlc_dl_rb_mode", "rlc_dl_rb_type",
)


def upgrade() -> None:
    for table in TABLES:
        for column in INTEGER_COLUMNS:
            op.execute(
                f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} BIGINT"
            )
        for column in FLOAT_COLUMNS:
            op.execute(
                f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} DOUBLE PRECISION"
            )


def downgrade() -> None:
    for table in TABLES:
        for column in reversed(FLOAT_COLUMNS):
            op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}")
        for column in reversed(INTEGER_COLUMNS):
            op.execute(f"ALTER TABLE {table} DROP COLUMN IF EXISTS {column}")
