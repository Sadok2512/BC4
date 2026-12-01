"""Bounded latest-sample lookup for the Metrics v3 table contract."""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy import text

from app.nmf_decoder.cells import cell_index_bounds


def _latest_fragment(metric: dict, index: int, allowed: bool) -> tuple[str, dict]:
    """Return one ``LATERAL (... ORDER BY seq DESC LIMIT 1)`` fragment.

    Identifiers originate exclusively in the closed decoder definitions; all
    request values remain bound parameters.
    """
    prefix = f"m{index}"
    params = {
        f"{prefix}_code": metric["selection"],
        f"{prefix}_event": metric["event"],
        f"{prefix}_metric": metric["source_column"],
    }
    allowed_sql = " AND q.seq=ANY(:allowed_seqs)" if allowed else ""
    spec = metric.get("cell_type_filter")

    if (spec and metric["event"] == "CELLMEAS"
            and metric.get("marker_series")
            and metric["source_column"] in {"cell_ch", "cell_pci"}):
        column = metric["source_column"]
        params.update({
            f"{prefix}_system": spec["system"],
            f"{prefix}_raw": spec["raw_cell_type"],
        })
        physical = ""
        if metric.get("cell_pci") is not None:
            params[f"{prefix}_pci"] = metric["cell_pci"]
            physical += f" AND g.cell_pci=:{prefix}_pci"
        if metric.get("cell_arfcn") is not None:
            params[f"{prefix}_arfcn"] = metric["cell_arfcn"]
            physical += f" AND g.cell_ch=:{prefix}_arfcn"
        inner = f"""
          SELECT g.seq,FLOOR(MIN(l.t_rel_s))::int AS second
          FROM nmf_event_light_group g
          JOIN nmf_event_light l
            ON l.project_id=g.project_id AND l.capture_id=g.capture_id
           AND l.seq=g.seq AND l.event_code='CELLMEAS'
          WHERE g.project_id=:pid AND g.capture_id=:cap
            AND g.group_name='cells' AND g.cell_type=:{prefix}_raw
            AND l.system=:{prefix}_system AND g.{column} IS NOT NULL
            AND g.seq<=:at_seq{physical}
          GROUP BY g.seq ORDER BY g.seq DESC LIMIT 1
        """
    elif spec and metric["event"] == "CELLMEAS":
        bounds = cell_index_bounds(spec["system"], spec["raw_cell_type"])
        if bounds is None:
            raise HTTPException(422, {"reason": "cell_type_not_supported_in_enum"})
        params.update({
            f"{prefix}_system": spec["system"],
            f"{prefix}_raw": spec["raw_cell_type"],
            f"{prefix}_lo": bounds[0],
            f"{prefix}_hi": bounds[1],
        })
        physical = ""
        if metric.get("cell_pci") is not None:
            params[f"{prefix}_pci"] = metric["cell_pci"]
            physical += f" AND i.cell_pci=:{prefix}_pci"
        if metric.get("cell_arfcn") is not None:
            params[f"{prefix}_arfcn"] = metric["cell_arfcn"]
            physical += f" AND i.cell_arfcn=:{prefix}_arfcn"
        inner = f"""
          SELECT s.seq_first AS seq,s.second
          FROM nmf_cell_second s
          JOIN nmf_cell_identity i
            ON i.project_id=s.project_id AND i.capture_id=s.capture_id
           AND i.seq=s.seq_first AND i.event_code=s.event_code
           AND i.cell_index=s.cell_index AND i.decoder_version=s.decoder_version
          WHERE s.project_id=:pid AND s.capture_id=:cap
            AND s.event_code=:{prefix}_event
            AND s.metric_code=:{prefix}_metric AND s.value IS NOT NULL
            AND s.cell_index BETWEEN :{prefix}_lo AND :{prefix}_hi
            AND i.system=:{prefix}_system AND i.cell_type=:{prefix}_raw
            AND s.seq_first<=:at_seq{physical}
          ORDER BY s.seq_first DESC LIMIT 1
        """
    elif metric.get("cell_scoped"):
        cell_filter = ""
        if spec:
            bounds = cell_index_bounds(spec["system"], spec["raw_cell_type"])
            if bounds is None:
                raise HTTPException(422, {"reason": "cell_type_not_supported_in_enum"})
            params.update({f"{prefix}_lo": bounds[0], f"{prefix}_hi": bounds[1]})
            cell_filter = f" AND s.cell_index BETWEEN :{prefix}_lo AND :{prefix}_hi"
        else:
            internal = metric.get("legacy_internal_index", -1 if metric["cell"] == "all" else int(metric["cell"]))
            params[f"{prefix}_cell"] = internal
            cell_filter = f" AND s.cell_index=:{prefix}_cell"
        inner = f"""
          SELECT s.seq_first AS seq,s.second
          FROM nmf_cell_second s
          WHERE s.project_id=:pid AND s.capture_id=:cap
            AND s.metric_code=:{prefix}_metric AND s.value IS NOT NULL
            AND s.seq_first<=:at_seq{cell_filter}
          ORDER BY s.seq_first DESC LIMIT 1
        """
    elif metric.get("event_attribute") or metric["base_code"].startswith("evt_"):
        column = metric["source_column"]
        value_filter = "" if metric["base_code"].startswith("evt_") else f" AND e.{column} IS NOT NULL"
        inner = f"""
          SELECT e.seq,FLOOR(e.t_rel_s)::int AS second
          FROM nmf_event_light e
          WHERE e.project_id=:pid AND e.capture_id=:cap
            AND e.event_code=:{prefix}_event AND e.seq<=:at_seq{value_filter}
          ORDER BY e.seq DESC LIMIT 1
        """
    else:
        # Closed metric SQL always exposes capture_id, seq and value.
        inner = f"""
          SELECT q.seq,FLOOR(l.t_rel_s)::int AS second
          FROM ({metric['sql']}) q
          JOIN nmf_event_light l
            ON l.project_id=:pid AND l.capture_id=q.capture_id AND l.seq=q.seq
          WHERE q.capture_id=:cap AND q.value IS NOT NULL AND q.seq<=:at_seq
            {allowed_sql}
          ORDER BY q.seq DESC LIMIT 1
        """
    if allowed and "q.seq=ANY" not in inner:
        # Source aliases above differ, so apply the population predicate to
        # the lateral result without changing its radio/source joins.
        inner = f"SELECT q.* FROM ({inner.replace(' LIMIT 1', '')}) q WHERE q.seq=ANY(:allowed_seqs) ORDER BY q.seq DESC LIMIT 1"
    return (
        f"SELECT :{prefix}_code AS code,latest.seq,latest.second "
        f"FROM LATERAL ({inner}) latest",
        params,
    )


def latest_metric_seconds(dataset, selections: list[dict], at_seq: int) -> dict[str, int]:
    """Locate one last populated second per metric in one SQL statement."""
    if not selections or dataset.allowed == set():
        return {}
    allowed = dataset.allowed is not None
    fragments = []
    params = {"at_seq": at_seq}
    if allowed:
        params["allowed_seqs"] = sorted(dataset.allowed)
    for index, metric in enumerate(selections):
        fragment, extra = _latest_fragment(metric, index, allowed)
        fragments.append(fragment)
        params.update(extra)
    rows = dataset.query(" UNION ALL ".join(fragments), params)
    return {
        row["code"]: int(row["second"])
        for row in rows if row["second"] is not None
    }
