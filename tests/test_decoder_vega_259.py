from app.nmf_decoder.decoder import decode


def parsed(line: str):
    return decode(line, format_version="2.59", capture_id="vega", seq=1)


def test_vega_259_nr_scalar_families_are_semantic_not_unknown():
    bsr = parsed("BSR,13:34:55.500,,9,5,1,,13,0,102")
    assert bsr.decode_status == "ok"
    assert bsr.values == {
        "bsr_hdr_n": 5,
        "bsr_scope": 1,
        "bsr_cell_type": None,
        "bsr_bsr": 13,
        "bsr_bsr_min": 0,
        "bsr_bsr_max": 102,
    }

    phrateu = parsed("PHRATEU,13:34:55.475,,9,5,1,,,1906000,")
    assert phrateu.decode_status == "ok"
    assert phrateu.values["phrateu_pusch_throughput"] is None
    assert phrateu.values["phrateu_pusch_sch_bitrate"] == 1_906_000


def test_vega_259_pmi_chained_distributions_accept_empty_predecessors():
    row = parsed("PMI,13:34:55.481,,9,2,1,199,,,,,,,1,2,3,0")
    assert row.decode_status == "ok"
    assert row.values["pmi_i11_n"] == 0
    assert row.values["pmi_i12_n"] == 0
    assert row.values["pmi_i13_n"] == 0
    assert row.values["pmi_i2_n"] == 1
    assert row.groups == [
        {
            "group_name": "i2",
            "set_index": 0,
            "values": {"pmi_i2_count": 3, "pmi_i2": 0},
        }
    ]


def test_vega_259_nlist_sized_records_do_not_shift():
    row = parsed("NLIST,13:37:11.657,,0,1,5,5,3000,,50008,")
    assert row.decode_status == "ok"
    assert row.values["nlist_n_neighbours"] == 1
    assert row.groups[0]["values"] == {
        "nlist_system": 5,
        "nlist_channel": 3000,
        "nlist_channel_qualifier": None,
        "nlist_band": 50008,
        "nlist_reserved": None,
    }


def test_vega_259_state_and_rab_events_use_their_real_context_layout():
    assert parsed("PSM,13:34:57.300,,30").values["psm_psm"] == 30
    rach = parsed("RACHSM,13:37:11.635,,91,8,1,9227,,13.0,123.0,7,,-2")
    assert rach.decode_status == "ok"
    assert rach.values["rachsm_rach_message_type"] == 91
    assert rach.values["rachsm_tx_power"] == 13.0
    assert rach.values["rachsm_pl"] == 123.0

    raba = parsed("RABA,13:37:11.595,1,1,7,2,,5,1,1,3")
    assert raba.decode_status == "ok"
    assert raba.context_id == 1
    assert raba.system == 7
    assert raba.values["raba_rab_id"] == 5
    assert raba.values["raba_drb_id"] == 3


def test_exact_vega_profile_does_not_claim_future_formats():
    exact = parsed("TAD,13:34:57.135,,7,31,")
    future = decode("TAD,13:34:57.135,,7,31,", format_version="2.60")
    assert "format_extensions_unproven" not in exact.reasons
    assert "format_extensions_unproven" in future.reasons


def test_vega_259_nr_l2_rates_keep_header_and_per_bearer_values():
    down = parsed("PDCPRATED,13:34:55.797,,9,2,3072,4,1,5,3,1,,3072,4")
    assert down.decode_status == "ok"
    assert down.values["pdcp_dl_bitrate"] == 3072
    assert down.groups[0]["values"] == {
        "pdcp_dl_rb_id": 3,
        "pdcp_dl_rb_mode": 1,
        "pdcp_dl_rb_type": None,
        "pdcp_dl_bitrate_rb": 3072,
        "pdcp_dl_blocks_rb": 4,
    }

    rlc = parsed("RLCRATE,13:34:56.297,,9,3,3168,4,,1,6,3,1,,3168,4,")
    assert rlc.decode_status == "ok"
    assert rlc.values["rlc_dl_bitrate"] == 3168
    assert rlc.groups[0]["values"]["rlc_dl_rb_id"] == 3


def test_vega_259_rachi_nr_uses_all_24_documented_slots():
    row = parsed(
        "RACHI,13:37:11.635,,9,199,,,1,9,0,27,10,1,0,1,0,0,"
        "123.0,13.0,4,,7,0,8.5,99,20,,"
    )
    assert row.decode_status == "ok"
    assert row.values["rachi_cell_type"] == 199
    assert row.values["rachi_rach_config"] == 9
    assert row.values["rachi_pathloss"] == 123.0
    assert row.values["rachi_access_delay_nr"] == 8.5
    assert row.values["rachi_ra_rnti"] == 99
