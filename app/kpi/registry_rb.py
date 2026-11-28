"""Vega parameter registry RB — tree for the Metrics tab.

The registry (`app/kpi/registry/vega_registry_RB.json`) is the only source of
the tree: root → folder (split on « › ») → parameter → children.  Nothing is
coded parameter by parameter: each value row is resolved onto the existing
catalog leaves (`catalog_<v>.json`, nodes with `n` per project) through the
generic rules below, and anything that cannot be resolved stays null with an
explicit reason — never 0.

Resolution of a source column ``FAMILY · TECH · [#Group[i]:]Field``:
  catalog leaf with ``event == FAMILY`` whose short label (catalog ``label``
  without its ``(…)`` qualifier and ``@ cell`` suffix) or ``description``
  equals ``Field`` (case/space-insensitive), compatible with TECH.
Carrier rows (``_PCell`` / ``_SCellN``) keep only leaves whose catalog
``cell_label`` documents that carrier; the role table is the registry's
``selector.role_values`` (established by content, lot 3).
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

REGISTRY_PATH = Path(__file__).parent / "registry" / "vega_registry_RB.json"
ROOT_ORDER = ["Overview", "LTE", "NR", "UMTS", "GSM", "Signaling", "Application", "Location", "Device"]
LEVELS = ("Basic", "Advanced", "Routing")
REQUIRED_FIELDS = ("parameter_id", "name", "root", "folder", "level", "kind", "missing_value_policy", "validation_status")
FOLDER_SEP = "›"

_CHILD_RE = re.compile(r"_(?P<role>PCell|SCell(?P<k>\d)|Total|N(?P<rank>\d))(?:_Rx(?P<rx>\d))?$")
_STRUCT_RE = re.compile(r"^(#|cell type$|scope$|measured system$)", re.I)
_TECH_SYSTEM = {"LTE": 7, "NR": 9}


def _norm(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _short_label(label: str | None) -> str:
    base = (label or "").split(" @ ")[0]
    return re.sub(r"\s*\([^()]*\)\s*$", "", base)


@lru_cache(maxsize=1)
def load_registry() -> dict[str, Any]:
    return json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- guard ---
def validate_registry(reg: dict[str, Any]) -> list[str]:
    """Return the list of violations (empty = PASS). Never skips a check."""
    errs: list[str] = []
    params = reg.get("parameters")
    if not isinstance(params, list) or not params:
        return ["parameters missing or empty"]
    ids = [p.get("parameter_id") for p in params]
    names = [p.get("name") for p in params]
    for field in REQUIRED_FIELDS:
        missing = [p.get("name") for p in params if p.get(field) in (None, "") and not (field == "folder" and p.get("root"))]
        if missing:
            errs.append(f"field {field} missing on {len(missing)} entries: {missing[:5]}")
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errs.append(f"duplicate parameter_id: {sorted(dup)[:5]}")
    dupn = {n for n in names if names.count(n) > 1}
    if dupn:
        errs.append(f"duplicate name: {sorted(dupn)[:5]}")
    known = set(names)
    for p in params:
        for pre in p.get("prerequisites") or []:
            if pre not in known:
                errs.append(f"{p['name']}: prerequisite {pre} is not a registry entry")
        if p.get("level") not in LEVELS:
            errs.append(f"{p['name']}: level {p.get('level')!r} not in {LEVELS}")
        if p.get("root") not in ROOT_ORDER:
            errs.append(f"{p['name']}: root {p.get('root')!r} not in {ROOT_ORDER}")
        for c in p.get("children") or []:
            if not _CHILD_RE.search(c):
                errs.append(f"{p['name']}: child {c} has no carrier/rank/total suffix")
    folders = defaultdict(int)
    for p in params:
        folders[(p["root"], p.get("folder") or "")] += 1
    empty = [k for k, v in folders.items() if v == 0]
    if empty:
        errs.append(f"empty folders: {empty}")
    return errs


# ------------------------------------------------------------- catalog ---
def _tech_ok(node: dict, tech: str | None) -> bool:
    if tech not in _TECH_SYSTEM:
        return True
    # Live catalog nodes carry cell_system / technology; the static release
    # file carries field_system / label_system. Both are the catalog's own
    # documented RAT, used as-is.
    for key in ("cell_system", "technology"):
        if node.get(key) in _TECH_SYSTEM:
            return node[key] == tech
    sysno = node.get("field_system") or node.get("label_system")
    if sysno is not None:
        return sysno == _TECH_SYSTEM[tech]
    label = node.get("label") or ""
    other = "NR" if tech == "LTE" else "LTE"
    return not re.search(rf"\(bloc {other}\b(?! and)", label)


def _carrier_of(node: dict, role_values: dict | None = None) -> str | None:
    """Carrier of a catalog leaf.

    When the leaf exposes the raw Cell type and the registry entry has
    content-established `role_values` (lot 3), the role comes from that table
    only; an unlisted raw value is NOT a carrier (neighbour or unidentified).
    Otherwise the catalog cell_label (PCell, SCell N) documents it."""
    raw = node.get("raw_cell_type")
    if raw is None:
        raw = _raw_cell(node)
    if isinstance(role_values, dict) and raw is not None:
        return role_values.get(str(raw))
    lab = node.get("cell_label") or ""
    if re.match(r"^(Serving cell|PCell|SCG PSCell|PSCell)\b", lab):
        return "PCell"
    m = re.match(r"^SCell (\d)\b", lab)
    if m:
        return f"SCell{m.group(1)}"
    return None


def _raw_cell(node: dict) -> str | None:
    m = re.search(r"\((?:raw )?(\d+)\)\s*$", node.get("cell_label") or "")
    return m.group(1) if m else None


def index_catalog(nodes: Iterable[dict]) -> dict[tuple[str, str], list[dict]]:
    idx: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for n in nodes:
        if not n.get("metric_id") or not n.get("event"):
            continue
        for key in {_norm(_short_label(n.get("label"))), _norm(n.get("description"))}:
            if key:
                idx[(n["event"], key)].append(n)
    return idx


def parse_src(src: str) -> tuple[str, str | None, str]:
    parts = [s.strip() for s in src.split("·")]
    fam = parts[0]
    tech = parts[1] if len(parts) == 3 else None
    field = parts[-1].split(":")[-1] if ":" in parts[-1] else parts[-1]
    return fam, tech, field


# ---------------------------------------------------------------- rows ---
def _role_allowed(entry: dict, role: str) -> tuple[bool, str | None]:
    sel = entry.get("selector") or {}
    rv = sel.get("role_values")
    if not sel.get("role_field") or not isinstance(rv, dict):
        return True, None
    if role in rv.values():
        return True, None
    return False, "carrier role not established on content (lot 3)"


def _row_reason_static(entry: dict) -> str | None:
    vs = str(entry.get("validation_status") or "")
    kind = entry.get("kind")
    if vs == "planned" or kind == "Planned":
        return "planned — not produced yet"
    if vs == "header_not_in_nmf_perimeter":
        return "outside the NMF perimeter"
    if vs.startswith("blocked"):
        return vs
    if kind in ("DerivedKPI", "Derived") or vs.startswith("derived_engine") or vs.startswith("computable"):
        return "derived KPI — engine not implemented" if not vs.startswith("blocked") else vs
    return None


def build_rows(reg: dict, nodes: list[dict], event_counts: dict[tuple[str, int | None], int]) -> dict[str, Any]:
    """Expand the registry into flat tree rows resolved against catalog nodes."""
    params = reg["parameters"]
    idx = index_catalog(nodes)
    by_event_label: dict[tuple[str, str | None], set[str]] = defaultdict(set)
    for p in params:
        if p.get("kind") == "EventAttribute" and p.get("event") and p.get("fam"):
            by_event_label[(p["event"], p.get("technology"))].add(p["fam"])

    rows: list[dict] = []
    unresolved_src: dict[str, int] = defaultdict(int)

    def resolve(entry: dict, role: str | None) -> tuple[list[dict], str | None]:
        found: dict[str, dict] = {}
        any_leaf = False
        for s in entry.get("src") or []:
            fam, tech, field = parse_src(s)
            tech = tech or (entry.get("technology") if entry.get("technology") in _TECH_SYSTEM else None)
            if _STRUCT_RE.search(field):
                continue
            cands = [n for n in idx.get((fam, _norm(field)), []) if _tech_ok(n, tech)]
            if not cands:
                unresolved_src[s] += 1
                continue
            any_leaf = True
            rv = (entry.get("selector") or {}).get("role_values")
            if role in (None, "Total"):
                # Non-carrier entry: only leaves without carrier, else PCell.
                plain = [n for n in cands if _carrier_of(n) is None and n.get("raw_cell_type") is None]
                cands = plain or [n for n in cands if _carrier_of(n, rv) == "PCell"]
            else:
                cands = [n for n in cands if _carrier_of(n, rv) == role]
            for n in cands:
                found[n["node_id"]] = n
        if found:
            return list(found.values()), None
        if any_leaf:
            return [], "no catalog leaf for this carrier"
        if entry.get("src") and all(_STRUCT_RE.search(parse_src(s)[2]) for s in entry["src"]):
            return [], "structure field (routing), not a measurement"
        return [], "no catalog leaf for this source column"

    def value_row(entry: dict, name: str, parent: str | None, role: str | None, rank: str | None, rx: str | None) -> dict:
        reason = _row_reason_static(entry)
        node_list: list[dict] = []
        if reason is None and entry.get("kind") == "Event":
            fams = set((entry.get("selector") or {}).get("source_families") or []) or by_event_label.get(
                (entry.get("event"), entry.get("technology")), set())
            if not fams:
                reason = "no NMF family linked to this event"
            else:
                sysno = _TECH_SYSTEM.get(entry.get("technology"))
                cnt = sum(v for (f, s), v in event_counts.items() if f in fams and (sysno is None or s in (sysno, None)))
                row = _row(entry, name, parent, role)
                row.update(families=sorted(fams), n=cnt or None,
                           reason=None if cnt else "no record of this event in the log")
                return row
        if reason is None and rank is not None:
            reason = "neighbour ranking by RSRP not projected"
        if reason is None and rx is not None:
            reason = "per-antenna (Port → Rx) split not projected — mapping open (lot 3)"
        if reason is None and role == "Total":
            reason = "carrier total not projected — engine not implemented"
        if reason is None and role is not None:
            ok, why = _role_allowed(entry, role)
            if not ok:
                reason = why
        if reason is None:
            node_list, reason = resolve(entry, role)
        n = sum(int(x.get("n") or 0) for x in node_list) if node_list else 0
        if node_list and n == 0:
            fams = {x.get("event") for x in node_list}
            recs = sum(v for (f, _s), v in event_counts.items() if f in fams)
            reason = (f"{'/'.join(sorted(f for f in fams if f))} present in the log ({recs} records) "
                      "but this field is not projected by the metrics catalog") if recs else "no observation in this log"
        if not n and entry.get("validation_status") == "not_written":
            reason = "not written by Vega Mobile"
        row = _row(entry, name, parent, role)
        row.update(
            node_ids=[x["node_id"] for x in node_list],
            metric_ids=[x["metric_id"] for x in node_list],
            n=n or None,
            reason=None if n else reason,
        )
        return row

    for p in params:
        children = p.get("children") or []
        if children:
            head = _row(p, p["name"], None, None)
            head.update(group=True, n=None, reason=None)
            rows.append(head)
            for c in children:
                m = _CHILD_RE.search(c)
                role = m.group("role") if m else None
                rank = m.group("rank") if m else None
                if rank is not None:
                    role = None
                rows.append(value_row(p, c, p["name"], role, rank, m.group("rx") if m else None))
        else:
            rows.append(value_row(p, p["name"], None, None, None, None))
    return {"rows": rows, "unresolved_src": dict(sorted(unresolved_src.items()))}


def _suffix(name: str) -> str:
    m = _CHILD_RE.search(name)
    return m.group(0)[1:] if m else name


def _row(entry: dict, name: str, parent: str | None, role: str | None) -> dict:
    folder = [f.strip() for f in (entry.get("folder") or "").split(FOLDER_SEP) if f.strip()]
    return {
        "parameter_id": entry["parameter_id"] if parent is None else f"{entry['parameter_id']}:{_suffix(name)}",
        "name": name,
        "parent": parent,
        "label": entry.get("label") or name,
        "root": entry["root"],
        "folder": folder,
        "level": entry["level"],
        "kind": entry.get("kind"),
        "unit": entry.get("display_unit") or entry.get("unit") or None,
        "validation_status": entry.get("validation_status"),
        "carrier": role,
    }
