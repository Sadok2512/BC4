from app.kpi.metrics_latest import latest_metric_seconds
from app.kpi.metrics_v3 import definitions, parse_selection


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
