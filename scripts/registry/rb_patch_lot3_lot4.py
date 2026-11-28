"""Registry RB → RB.1 : lot 3 (selector.role_values established by content) and
lot 4 (families of drive-20261127-1947_0.16.29.nmf absent from the registry:
GPS, HOS, SCELLMOD).

Idempotent: reads the pristine RB file shipped in BC4_tree.zip and writes
app/kpi/registry/vega_registry_RB.json.  Evidence numbers are copied from
audit/vega-rb-tree/LOT3_SELECTEURS_FICHIER.md (file-order join, scripts
selector_join_file_v2.py) — each number is reproducible with that script.

Usage: python3 -I scripts/registry/rb_patch_lot3_lot4.py <pristine_RB.json> <out.json>
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys

SOURCE_FILE = "drive-20261127-1947_0.16.29.nmf"
PROOF = "audit/vega-rb-tree/LOT3_SELECTEURS_FICHIER.md"
NULL_POLICY = 'null — never 0; display "-- (reason)"'


def pid(name: str) -> str:
    # Same rule as scripts/build_registry.py of the RB package.
    return "VS-" + hashlib.sha1(name.encode()).hexdigest()[:8].upper()


LTE_ROLE_VALUES = {
    "0": "PCell",
    "10": "SCell1",
    "11": "SCell2",
    "12": "SCell3",
}
LTE_ROLE_EVIDENCE = {
    "method": "CELLMEAS (EARFCN, PCI) joined with the preceding/following CHI in file order",
    "source_file": SOURCE_FILE,
    "proof": PROOF,
    "values": {
        "0": {"occurrences": 1466, "confirmed": 1433, "open": 33, "meaning": "PCell"},
        "2": {"occurrences": 12447, "meaning": "neighbour (not a carrier role, not assigned)"},
        "10": {"occurrences": 76, "confirmed": 71, "open": 5, "meaning": "SCell1 (CHI sCellIndex 1)"},
        "11": {"occurrences": 78, "confirmed": 72, "open": 6, "meaning": "SCell2 (CHI sCellIndex 2)"},
        "12": {"occurrences": 68, "confirmed": 67, "open": 1, "meaning": "SCell3 (CHI sCellIndex 3)"},
    },
    "not_established": {"SCell4": "Cell type 13 not observed in the source file"},
    "key": "CHI sCellIndex (first field of each SCell block), not the #SCells[i] position",
}
NR_ROLE_VALUES = {"199": "PCell"}
NR_ROLE_EVIDENCE = {
    "method": "CELLMEAS (NR-ARFCN, PCI) compared with the PSCell announced by the latest SCELLMOD in file order",
    "source_file": SOURCE_FILE,
    "proof": PROOF,
    "values": {
        "199": {"occurrences": 1427, "confirmed": 1427, "open": 0, "meaning": "PCell (= PSCell in EN-DC)"},
        "": {"occurrences": 1855, "confirmed_not_pscell": 1855, "meaning": "non-serving (not assigned)"},
    },
    "not_established": {"SCell1": "no NR SCell value observed in the source file"},
}
PORT_EVIDENCE = {
    "values_observed": {"LTE": ["0", "1", "2", "3"], "NR": ["0", "1"]},
    "status": "open — Rx index = Port is not verifiable from file content; per-port split not projected",
    "proof": PROOF,
}


def patch_selectors(params: list[dict]) -> int:
    n = 0
    for p in params:
        sel = p.get("selector") or {}
        if sel.get("role_field") != "Cell type":
            continue
        if p.get("technology") == "LTE":
            sel["role_values"] = dict(LTE_ROLE_VALUES)
            sel["role_evidence"] = copy.deepcopy(LTE_ROLE_EVIDENCE)
        elif p.get("technology") == "NR":
            sel["role_values"] = dict(NR_ROLE_VALUES)
            sel["role_evidence"] = copy.deepcopy(NR_ROLE_EVIDENCE)
        else:
            continue
        if "antenna_key" in sel:
            sel["antenna_evidence"] = copy.deepcopy(PORT_EVIDENCE)
        n += 1
    return n


def base_entry(**kw) -> dict:
    e = {
        "folder": "", "label": "", "level": "Basic", "kind": "Metric", "unit": "",
        "src": [], "fam": "", "event": None, "written": 0, "total": 0, "motifs": [],
        "scope": "", "note": "", "technology": None, "direction": None,
        "data_type": "Float", "display_unit": None, "source_unit": None,
        "conversion_factor": None, "aggregation": "Last value", "dimensions": [],
        "valid_range": None, "missing_value_policy": NULL_POLICY,
        "validation_status": "written_unvalidated", "selector": None,
        "shared_sources_with": [], "source_columns_unique": 0,
    }
    e.update(kw)
    e["parameter_id"] = pid(e["name"])
    e["source_columns_unique"] = len(set(e["src"]))
    e["total"] = e["written"] = len(e["src"])
    e["added_in"] = "RB.1"
    return e


# GPS → Location (entries already exist with status header_not_in_nmf_perimeter:
# they are re-pointed to the GPS family instead of being duplicated).
GPS_EXISTING = {
    "LOC_Latitude": ("Lat.", "°", "Float", "Last value"),
    "LOC_Longitude": ("Lon.", "°", "Float", "Last value"),
    "LOC_Altitude": ("Height", "m", "Float", "Average"),
    "LOC_Speed": ("Velocity", "km/h", "Float", "Average"),
    "LOC_GPS_Fix": ("Quality", "", "Enum", "Last value / Mode"),
}
GPS_NEW = [
    ("LOC_Distance", "Distance", "Distance", "Advanced", "m"),
    ("LOC_Satellites", "Satellites", "Satellites", "Advanced", ""),
    ("LOC_HDOP", "HDOP", "HDOP", "Advanced", ""),
]


def patch_gps(params: list[dict]) -> list[str]:
    done = []
    by_name = {p["name"]: p for p in params}
    for name, (field, unit, dtype, agg) in GPS_EXISTING.items():
        p = by_name[name]
        p.update(
            src=[f"GPS · {field}"], fam="GPS", kind="Metric", written=1, total=1,
            source_columns_unique=1, validation_status="written_unvalidated",
            data_type=dtype, aggregation=agg, technology="LOC",
            selector={"source_families": ["GPS"]},
            note=(p.get("note") or "") + " RB.1: GPS family of the log (lot 4).",
        )
        if unit:
            p["display_unit"] = p.get("display_unit") or unit
        done.append(name)
    for name, field, label, level, unit in GPS_NEW:
        if name in by_name:
            continue
        params.append(base_entry(
            root="Location", folder="GPS", name=name, label=label, level=level,
            src=[f"GPS · {field}"], fam="GPS", technology="LOC", display_unit=unit or None,
            selector={"source_families": ["GPS"]},
        ))
        done.append(name)
    return done


def patch_hos(params: list[dict]) -> list[str]:
    by_name = {p["name"]: p for p in params}
    out = []
    if "EVT_LTE_Handover_Success" not in by_name:
        params.append(base_entry(
            root="LTE", folder="Events › Mobility", name="EVT_LTE_Handover_Success",
            label="Handover success", kind="Event", level="Basic", fam="HOS",
            event="Handover success", technology="LTE", data_type="Event",
            aggregation="Count", validation_status="written_unvalidated",
            selector={"source_families": ["HOS"], "link": "HOA ↔ HOS by handover context id"},
            note="HOS carries no system field; attributed to LTE because every HOA of the log is system 7.",
        ))
        out.append("EVT_LTE_Handover_Success")
    kpi = by_name["LTE_HO_Success_Rate"]
    kpi.update(
        formula="HOS / HOA (count of handover successes / count of handover attempts)",
        prerequisites=["EVT_LTE_Handover_Attempt", "EVT_LTE_Handover_Success"],
        validation_status="computable — engine not implemented",
    )
    out.append("LTE_HO_Success_Rate")
    return out


def patch_scellmod(params: list[dict]) -> list[str]:
    by_name = {p["name"]: p for p in params}
    out = []
    rows = [
        dict(name="EVT_NR_SCell_Modification", label="SCell addition / removal", kind="Event",
             level="Basic", src=[], data_type="Event", aggregation="Count",
             selector={"source_families": ["SCELLMOD"]}),
        dict(name="NR_MOB_SCell_Added", label="SCells added", kind="EventAttribute",
             level="Advanced", src=["SCELLMOD · #SCells added"], data_type="Integer",
             aggregation="Sum", selector={"source_families": ["SCELLMOD"]}),
        dict(name="NR_MOB_SCell_Removed", label="SCells removed", kind="EventAttribute",
             level="Advanced", src=["SCELLMOD · #SCells removed"], data_type="Integer",
             aggregation="Sum", selector={"source_families": ["SCELLMOD"]}),
    ]
    for r in rows:
        if r["name"] in by_name:
            continue
        params.append(base_entry(root="NR", folder="Events › Mobility", fam="SCELLMOD",
                                 event="SCell modification", technology="NR", **r))
        out.append(r["name"])
    return out


def main(src: str, dst: str) -> None:
    reg = json.load(open(src, encoding="utf-8"))
    params = reg["parameters"]
    n_sel = patch_selectors(params)
    gps = patch_gps(params)
    hos = patch_hos(params)
    scm = patch_scellmod(params)
    ids = [p["parameter_id"] for p in params]
    assert len(ids) == len(set(ids)), "parameter_id collision"
    reg["meta"]["version"] = "RB.1"
    reg["meta"]["rb1_changes"] = {
        "lot3_selectors_patched": n_sel,
        "lot4_gps": gps, "lot4_hos": hos, "lot4_scellmod": scm,
        "families_absent_from_RB_in_source_file": ["GPS", "HOS", "SCELLMOD"],
        "source_file": SOURCE_FILE,
    }
    json.dump(reg, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"selectors_patched={n_sel} gps={gps} hos={hos} scellmod={scm} entries={len(params)}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
