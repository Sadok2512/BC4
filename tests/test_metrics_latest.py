from app.kpi.metrics_latest import latest_metric_seconds
from app.kpi.metrics_v3 import definitions, parse_selection
from app.routes import metrics_v3 as route
from fastapi import Response


class _LatestFixtureDataset:
    """SQL seam backed by the same rows as the fixture's full table read."""

    allowed = None

    def __init__(self, observations):
        self.observations = observations
        self.sql = ""

    def query(self, sql, params):
        self.sql = sql
        rows = []
        index = 0
        while f"m{index}_code" in params:
            code = params[f"m{index}_code"]
            candidates = [
                row for row in self.observations[code]
                if row["seq_first"] <= params["at_seq"]
            ]
            if candidates:
                latest = max(candidates, key=lambda row: row["seq_first"])
                rows.append({"code": code, "seq": latest["seq_first"],
                             "second": latest["second"]})
            index += 1
        return rows


def test_latest_matches_full_table_last_row_at_five_sequences():
    """The bounded locator returns the same bucket as legacy 0..seq reads."""
    codes = ["cell_rsrp@lte-type-0", "cell_rsrq@lte-type-0"]
    observations = {
        codes[0]: [
            {"seq_first": 2, "second": 0, "value": -111.0},
            {"seq_first": 8, "second": 1, "value": -105.0},
            {"seq_first": 19, "second": 3, "value": -99.0},
        ],
        codes[1]: [
            {"seq_first": 4, "second": 0, "value": -16.0},
            {"seq_first": 12, "second": 2, "value": -13.0},
        ],
    }
    selected = [parse_selection(code, definitions()) for code in codes]
    dataset = _LatestFixtureDataset(observations)

    for at_seq in (0, 4, 8, 12, 20):
        actual = latest_metric_seconds(dataset, selected, at_seq)
        expected = {}
        for code in codes:
            # This is the current /metrics/table 0..seq oracle on the fixture:
            # take the final populated row, never manufacture zero.
            full_read = [row for row in observations[code]
                         if row["seq_first"] <= at_seq]
            if full_read:
                expected[code] = full_read[-1]["second"]
        assert actual == expected

    assert dataset.sql.count("FROM LATERAL") == len(codes)
    assert dataset.sql.count("ORDER BY s.seq_first DESC LIMIT 1") == len(codes)


def test_latest_items_are_exact_single_code_rows_at_five_sequences(monkeypatch):
    """Codes sharing a second never share their physical-cell metadata."""
    codes = ["cell_rsrp@lte-type-0", "cell_rsrp@nr-type-199"]
    observations = {
        codes[0]: [
            {"seq_first": 2, "second": 0, "value": -111.0,
             "cell_system": "LTE", "cell_pci": 349, "cell_arfcn": 1675,
             "cell_site_name": "LTE site", "cell_sector": "L1",
             "cell_ref_confidence": "radio_arfcn_pci_unique"},
            {"seq_first": 8, "second": 1, "value": -105.0,
             "cell_system": "LTE", "cell_pci": 195, "cell_arfcn": 1675,
             "cell_site_name": "LTE site 2", "cell_sector": "L2",
             "cell_ref_confidence": "chi_eci_exact"},
        ],
        codes[1]: [
            {"seq_first": 4, "second": 0, "value": -116.0,
             "cell_system": "NR", "cell_pci": 941, "cell_arfcn": 643392,
             "cell_site_name": "NR site", "cell_sector": "N1",
             "cell_ref_confidence": "radio_arfcn_pci_unique"},
            {"seq_first": 12, "second": 2, "value": -109.0,
             "cell_system": "NR", "cell_pci": 85, "cell_arfcn": 643392,
             "cell_site_name": "NR site 2", "cell_sector": "N2",
             "cell_ref_confidence": "radio_arfcn_pci_unique"},
        ],
    }

    class FakeDataset:
        instances = []

        def __init__(self, *_args, **_kwargs):
            self.allowed = None
            self.calls = []
            self.__class__.instances.append(self)

        def response(self, selections, **options):
            assert len(selections) == 1
            code = selections[0]["selection"]
            self.calls.append(code)
            wanted = options["wanted_seconds_by_selection"].get(code)
            rows = [self.full_row(code, row) for row in observations[code]
                    if row["second"] == wanted]
            return {
                "columns": [{"code": code, "label": code, "unit": "dBm",
                             "kind": "numeric", "cell": selections[0]["cell"]}],
                "rows": rows,
            }

        @staticmethod
        def full_row(code, observation):
            return {
                "second": observation["second"], "t_rel_s": float(observation["second"]),
                "seq_first": observation["seq_first"], "seq_last": observation["seq_first"],
                "time_label": f"t{observation['second']}", "time_local": None,
                "time_utc": None, "lat": None, "lon": None, "gps_source": None,
                "gps_age_s": None, "cell_label": None,
                "cell_system": observation["cell_system"],
                "cell_pci": observation["cell_pci"],
                "cell_arfcn": observation["cell_arfcn"], "cell_internal_index": None,
                "cell_site_name": observation["cell_site_name"],
                "cell_sector": observation["cell_sector"],
                "cell_ref_confidence": observation["cell_ref_confidence"],
                "reason": None, "values": {code: observation["value"]},
                "counts": {code: 1}, "task_name": None, "task_index": None,
            }

    def fake_latest(_dataset, selections, at_seq):
        return {
            metric["selection"]: max(
                (row for row in observations[metric["selection"]]
                 if row["seq_first"] <= at_seq),
                key=lambda row: row["seq_first"],
            )["second"]
            for metric in selections
            if any(row["seq_first"] <= at_seq
                   for row in observations[metric["selection"]])
        }

    monkeypatch.setattr(route, "Dataset", FakeDataset)
    monkeypatch.setattr(route, "project", lambda *_args: None)
    monkeypatch.setattr("app.kpi.metrics_latest.latest_metric_seconds", fake_latest)

    for at_seq in (0, 4, 8, 12, 20):
        answer = route.latest_metrics(
            "fixture", Response(), "capture", ",".join(codes), at_seq=at_seq,
            cell="all", attr=None, cell_pci=None, cell_arfcn=None, f={}, db=object(),
        )
        for item in answer["items"]:
            candidates = [row for row in observations[item["code"]]
                          if row["seq_first"] <= at_seq]
            expected = (FakeDataset.full_row(item["code"], candidates[-1])
                        if candidates else None)
            assert item["row"] == expected

    shared = route.latest_metrics(
        "fixture", Response(), "capture", ",".join(codes), at_seq=4,
        cell="all", attr=None, cell_pci=None, cell_arfcn=None, f={}, db=object(),
    )
    assert [(item["row"]["cell_system"], item["row"]["cell_pci"],
             item["row"]["cell_arfcn"], item["row"]["cell_site_name"])
            for item in shared["items"]] == [
        ("LTE", 349, 1675, "LTE site"),
        ("NR", 941, 643392, "NR site"),
    ]
