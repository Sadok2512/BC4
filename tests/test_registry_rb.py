"""Registry RB tree — pure-function tests (no database)."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from app.kpi import registry_rb as R

CATALOG = Path(__file__).resolve().parents[1] / "app/kpi/catalog_release/catalog_2.68.6.json"


def _nodes(observed: dict[str, int] | None = None) -> list[dict]:
    nodes = json.loads(CATALOG.read_text())["nodes"]
    for n in nodes:
        n["n"] = (observed or {}).get(n.get("metric_id"), 0)
    return nodes


def _rows(observed=None, events=None) -> dict[str, dict]:
    out = R.build_rows(R.load_registry(), _nodes(observed), events or {})
    return {r["name"]: r for r in out["rows"]}


def test_shipped_registry_passes_guard():
    assert R.validate_registry(R.load_registry()) == []


def test_guard_fails_on_duplicate_id_and_unknown_prerequisite():
    reg = copy.deepcopy(R.load_registry())
    reg["parameters"][1]["parameter_id"] = reg["parameters"][0]["parameter_id"]
    reg["parameters"][2]["prerequisites"] = ["DOES_NOT_EXIST"]
    errs = R.validate_registry(reg)
    assert any("duplicate parameter_id" in e for e in errs)
    assert any("DOES_NOT_EXIST" in e for e in errs)


def test_guard_fails_on_empty_registry():
    assert R.validate_registry({"parameters": []}) == ["parameters missing or empty"]


def test_carrier_rows_resolve_on_documented_cells():
    rows = _rows({"cellmeas_rsrp@0": 10, "cellmeas_rsrp@1": 4, "cellmeas_rsrp_f12@199": 7})
    assert rows["LTE_RSRP_PCell"]["metric_ids"] == ["cellmeas_rsrp@0"]
    assert rows["LTE_RSRP_PCell"]["n"] == 10
    assert rows["LTE_RSRP_SCell1"]["metric_ids"] == ["cellmeas_rsrp@1"]
    assert rows["NR_RSRP_PCell"]["metric_ids"] == ["cellmeas_rsrp_f12@199"]


def test_roles_not_established_stay_null_with_reason():
    rows = _rows({"cellmeas_rsrp@4": 3})
    for name in ("LTE_RSRP_SCell4", "NR_RSRP_SCell1"):
        assert rows[name]["n"] is None
        assert "not established" in rows[name]["reason"]


def test_no_row_ever_reports_zero():
    rows = _rows()
    for r in rows.values():
        assert r["n"] != 0, r["name"]
        if r["n"] is None and not r.get("group"):
            assert r["reason"], r["name"]


def test_rank_rx_and_total_rows_are_null_with_reason():
    rows = _rows({"cellmeas_rsrp@0": 1, "phrate_pdsch_bitrate@0": 1})
    assert "ranking" in rows["LTE_NEIGH_RSRP_N1"]["reason"]
    assert "Port" in rows["LTE_RSRP_PCell_Rx0"]["reason"]
    assert "total" in rows["LTE_PHY_DL_Throughput_Total"]["reason"]


def test_events_count_their_family_and_hos_entry_exists():
    rows = _rows(events={("HOS", None): 31, ("HOA", None): 31, ("SCELLMOD", 9): 13})
    assert rows["EVT_LTE_Handover_Success"]["n"] == 31
    assert rows["EVT_LTE_Handover_Attempt"]["n"] == 31
    assert rows["EVT_NR_SCell_Modification"]["n"] == 13
    assert rows["EVT_LTE_TAU_Attempt"]["n"] is None


def test_lot4_entries_and_kpi_status():
    reg = {p["name"]: p for p in R.load_registry()["parameters"]}
    assert reg["LTE_HO_Success_Rate"]["validation_status"].startswith("computable")
    assert reg["LTE_HO_Success_Rate"]["prerequisites"] == ["EVT_LTE_Handover_Attempt", "EVT_LTE_Handover_Success"]
    assert reg["LOC_Latitude"]["src"] == ["GPS · Lat."]
    assert reg["EVT_NR_SCell_Modification"]["folder"] == "Events › Mobility"


def test_gps_rows_resolve():
    rows = _rows({"gps_lat": 1496, "gps_lon": 1496})
    assert rows["LOC_Latitude"]["metric_ids"] == ["gps_lat"]
    assert rows["LOC_Latitude"]["n"] == 1496


def _live(metric_id, event, label, system, raw, n, cell_label):
    return {"node_id": "lf_" + metric_id, "metric_id": metric_id, "event": event, "label": label,
            "cell_system": system, "technology": system, "raw_cell_type": raw, "cell_label": cell_label,
            "n": n, "selectable": True, "selection": metric_id}


def test_live_nodes_resolve_by_raw_cell_type_and_role_values():
    nodes = [
        _live("cellmeas_rsrp@0", "CELLMEAS", "RSRP (LTE) @ Serving", "LTE", 0, 5334, "PCell"),
        _live("cellmeas_rsrp@1", "CELLMEAS", "RSRP (LTE) @ Listed LTE neighbour", "LTE", 1, 105, "Listed LTE neighbour"),
        _live("cell_rsrp@lte-type-10", "CELLMEAS", "RSRP (LTE) @ SCell 1", "LTE", 10, 1564, "SCell 1"),
        _live("cell_rsrp@nr-type-0", "CELLMEAS", "RSRP (NR) @ PCell", "NR", 0, 3, "PCell"),
        _live("cellmeas_rsrp_f12@199", "CELLMEAS", "RSRP (NR) @ SCG PSCell", "NR", 199, 3063, "PSCell"),
    ]
    rows = {r["name"]: r for r in R.build_rows(R.load_registry(), nodes, {})["rows"]}
    assert rows["LTE_RSRP_PCell"]["metric_ids"] == ["cellmeas_rsrp@0"]
    assert rows["LTE_RSRP_SCell1"]["metric_ids"] == ["cell_rsrp@lte-type-10"]
    # NR PCell = raw 199 only (lot 3); raw 0 is not a listed NR role value.
    assert rows["NR_RSRP_PCell"]["metric_ids"] == ["cellmeas_rsrp_f12@199"]


def test_unprojected_field_says_so_when_family_has_records():
    nodes = [{"node_id": "lf_gps_lat", "metric_id": "gps_lat", "event": "GPS", "label": "Lat.",
              "technology": "IP / Services", "n": 0, "selectable": False}]
    rows = {r["name"]: r for r in R.build_rows(R.load_registry(), nodes, {("GPS", None): 1496})["rows"]}
    assert rows["LOC_Latitude"]["n"] is None
    assert "GPS present in the log (1496 records)" in rows["LOC_Latitude"]["reason"]
