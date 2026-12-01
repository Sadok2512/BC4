from app.kpi.metrics_v3 import _enrich_table_cell_references


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self.rows


class _Db:
    def __init__(self, chi, exact, unique):
        self.chi = chi
        self.exact = exact
        self.unique = unique
        self.calls = []

    def execute(self, statement, params):
        sql = str(statement)
        self.calls.append((sql, params))
        if "FROM stg_event_raw" in sql:
            return _Result(self.chi)
        if "WHERE eci=ANY" in sql:
            return _Result(self.exact)
        if "WITH wanted AS" in sql:
            return _Result(self.unique)
        raise AssertionError(sql)


def test_table_cell_reference_prefers_exact_chi_then_unique_radio_identity():
    rows = [
        {"seq_first": 20, "cell_system": "LTE", "cell_arfcn": 1675,
         "cell_pci": 349, "_cell_ref_exact_eligible": True},
        {"seq_first": 21, "cell_system": "NR", "cell_arfcn": 643392,
         "cell_pci": 85, "_cell_ref_exact_eligible": False},
    ]
    db = _Db(
        [{"seq": 10, "eci": "4312895"}],
        [{"eci": "4312895", "id": "lte", "site_name": "Vega LTE",
          "sector": "2", "pci": 349, "earfcn": 1675}],
        [{"system": 9, "arfcn": 643392, "pci": 85,
          "site_name": "Vega NR", "sector": "1", "candidate_count": 1}],
    )

    _enrich_table_cell_references(db, "vega", "capture", rows)

    assert rows[0]["cell_site_name"] == "Vega LTE"
    assert rows[0]["cell_sector"] == "2"
    assert rows[0]["cell_ref_confidence"] == "chi_eci_exact"
    assert rows[1]["cell_site_name"] == "Vega NR"
    assert rows[1]["cell_ref_confidence"] == "radio_arfcn_pci_unique"
    assert all("_cell_ref_exact_eligible" not in row for row in rows)


def test_table_cell_reference_never_guesses_an_ambiguous_or_missing_cell():
    rows = [{"seq_first": 30, "cell_system": "LTE", "cell_arfcn": 375,
             "cell_pci": 349, "_cell_ref_exact_eligible": False}]
    db = _Db([], [], [])

    _enrich_table_cell_references(db, "vega", "capture", rows)

    assert rows[0]["cell_site_name"] is None
    assert rows[0]["cell_sector"] is None
    assert rows[0]["cell_ref_confidence"] is None
    sql = next(sql for sql, _ in db.calls if "WITH wanted AS" in sql)
    assert "HAVING COUNT(*)=1" in sql
    assert "distance" not in sql.lower()
    assert "nearest" not in sql.lower()
