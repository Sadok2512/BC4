from copy import deepcopy

from app.kpi.cell_ref_cache import invalidate_cell_reference_cache
from app.kpi.metrics_v3 import (
    _enrich_table_cell_references,
    _normalize_lte_eci,
)


class _Result:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def __iter__(self):
        return iter(self.rows)

    def first(self):
        return self.rows[0] if self.rows else None


class _Db:
    def __init__(self, chi, exact, unique, generation="ref-fixture", geo=None):
        self.chi = chi
        self.exact = exact
        self.unique = unique
        self.geo = geo or []
        self.generation = generation
        self.calls = []

    def execute(self, statement, params=None):
        params = params or {}
        sql = str(statement)
        self.calls.append((sql, params))
        if "FROM reference_import" in sql:
            return _Result([{
                "id": self.generation, "rows_loaded": 1,
                "rows_rejected": 0, "snapshot_date": "2026-12-01",
            }])
        if "SELECT operators_plmn FROM projects" in sql:
            return _Result([{"operators_plmn": {"20801": 1}}])
        if "positioned AS" in sql:
            return _Result(self.geo)
        if "FROM stg_event_raw" in sql:
            return _Result(self.chi)
        if "WHERE eci=ANY" in sql:
            return _Result(self.exact)
        if "WITH wanted AS" in sql:
            return _Result(self.unique)
        raise AssertionError(sql)


def test_table_cell_reference_prefers_exact_chi_then_unique_radio_identity():
    invalidate_cell_reference_cache()
    rows = [
        {"seq_first": 20, "cell_system": "LTE", "cell_arfcn": 1675,
         "cell_pci": 349, "_cell_ref_exact_eligible": True},
        {"seq_first": 21, "cell_system": "NR", "cell_arfcn": 643392,
         "cell_pci": 85, "_cell_ref_exact_eligible": False},
    ]
    db = _Db(
        [{"seq": 10, "eci": "4312895"}],
        [{"eci": "4312895", "id": "lte", "source_cellule": "Vega LTE cell",
          "site_name": "Vega LTE",
          "sector": "2", "pci": 349, "earfcn": 1675}],
        [{"system": 9, "arfcn": 643392, "pci": 85,
          "source_cellule": "Vega NR cell", "site_name": "Vega NR",
          "sector": "1", "candidate_count": 1}],
    )

    _enrich_table_cell_references(db, "vega", "capture", rows)

    assert rows[0]["cell_name"] == "Vega LTE cell"
    assert rows[0]["cell_site_name"] == "Vega LTE"
    assert rows[0]["cell_sector"] == "2"
    assert rows[0]["cell_ref_confidence"] == "chi_eci_exact"
    assert rows[1]["cell_name"] == "Vega NR cell"
    assert rows[1]["cell_site_name"] == "Vega NR"
    assert rows[1]["cell_ref_confidence"] == "radio_arfcn_pci_unique"
    assert all("_cell_ref_exact_eligible" not in row for row in rows)


def test_table_cell_reference_never_guesses_an_ambiguous_or_missing_cell():
    invalidate_cell_reference_cache()
    rows = [{"seq_first": 30, "cell_system": "LTE", "cell_arfcn": 375,
             "cell_pci": 349, "_cell_ref_exact_eligible": False}]
    db = _Db([], [], [])

    _enrich_table_cell_references(db, "vega", "capture", rows)

    assert rows[0]["cell_site_name"] is None
    assert rows[0]["cell_name"] is None
    assert rows[0]["cell_sector"] is None
    assert rows[0]["cell_ref_confidence"] is None
    sql = next(sql for sql, _ in db.calls if "WITH wanted AS" in sql)
    assert "HAVING COUNT(*)=1" in sql
    geo_sql = next(sql for sql, _ in db.calls if "positioned AS" in sql)
    assert "s.seq<=w.seq" in geo_sql
    assert "ST_DWithin" in geo_sql
    assert "10000" in geo_sql
    assert "ORDER BY s.seq DESC,s.id DESC LIMIT 1" in geo_sql
    # cell_ref has no RAT/system column. LTE eligibility is already proved by
    # the caller before rows enter geo_unresolved; do not query a phantom
    # column here (that used to turn every metrics/series request into 500).
    assert "r.system" not in geo_sql
    assert "ORDER BY pci_rank,distance_m,id" in geo_sql
    assert "timestamp" not in geo_sql.lower()


def test_table_cell_reference_normalizes_plmn_and_enodeb_eci_forms():
    assert _normalize_lte_eci("20801-26085633") == "26085633"
    assert _normalize_lte_eci("101897-1") == "26085633"
    assert _normalize_lte_eci("101897_1") == "26085633"
    rows = [{"seq_first": 20, "cell_system": "LTE", "cell_arfcn": 3000,
             "cell_pci": 243, "_cell_ref_exact_eligible": True}]
    db = _Db(
        [{"seq": 10, "eci": "26085633"}],
        [{"eci": "20801-26085633", "id": "orange", "source_cellule": "CELL-1",
          "site_name": "Orange site", "sector": "1", "pci": 243,
          "earfcn": 3000}],
        [],
    )

    _enrich_table_cell_references(db, "vega", "capture", rows)

    assert rows[0]["cell_name"] == "CELL-1"
    assert rows[0]["cell_ref_confidence"] == "chi_eci_exact"
    exact_params = next(params for sql, params in db.calls if "WHERE eci=ANY" in sql)
    assert "26085633" in exact_params["ecis"]
    assert "20801-26085633" in exact_params["ecis"]
    assert "101897-1" in exact_params["ecis"]


def test_table_cell_reference_uses_the_maps_probable_band_pci_geo_lookup():
    rows = [{"seq_first": 36, "cell_system": "LTE", "cell_arfcn": 3000,
             "cell_pci": 81, "_cell_ref_exact_eligible": False}]
    db = _Db([], [], [], geo=[{
        "row_key": 0, "source_cellule": "ORANGE-LOCAL-1",
        "site_name": "Orange local", "sector": "1", "candidate_count": 1,
    }])

    _enrich_table_cell_references(db, "vega", "capture", rows)

    assert rows[0]["cell_name"] == "ORANGE-LOCAL-1"
    assert rows[0]["cell_ref_confidence"] == "radio_band_pci_geo_probable"
    geo_sql, params = next(call for call in db.calls if "positioned AS" in call[0])
    assert params["bands"] == [2600]
    assert params["pcis"] == [81]
    assert params["seqs"] == [36]


def test_bounded_chi_page_matches_legacy_full_history_fixture():
    """Last-before-page + in-page CHI yields the legacy full-scan result."""
    rows = [
        {"seq_first": 20, "cell_system": "LTE", "cell_arfcn": 100,
         "cell_pci": 1, "_cell_ref_exact_eligible": True},
        {"seq_first": 30, "cell_system": "LTE", "cell_arfcn": 100,
         "cell_pci": 2, "_cell_ref_exact_eligible": True},
    ]
    exact = [
        {"eci": "200", "id": "b", "site_name": "Serving B", "sector": "2"},
        {"eci": "300", "id": "c", "site_name": "Serving C", "sector": "3"},
    ]
    legacy_db = _Db(
        [{"seq": 1, "eci": "100"}, {"seq": 15, "eci": "200"},
         {"seq": 25, "eci": "300"}],
        exact,
        [],
    )
    bounded_db = _Db(
        [{"seq": 15, "eci": "200"}, {"seq": 25, "eci": "300"}],
        exact,
        [],
    )
    legacy_rows, bounded_rows = deepcopy(rows), deepcopy(rows)

    invalidate_cell_reference_cache()
    _enrich_table_cell_references(legacy_db, "vega", "capture", legacy_rows)
    invalidate_cell_reference_cache()
    _enrich_table_cell_references(bounded_db, "vega", "capture", bounded_rows)

    assert bounded_rows == legacy_rows
    chi_sql, chi_params = next(
        call for call in bounded_db.calls if "FROM stg_event_raw" in call[0]
    )
    assert "ORDER BY seq DESC LIMIT 1" in chi_sql
    assert "seq BETWEEN :min_seq AND :max_seq" in chi_sql
    assert chi_params["min_seq"] == 20
    assert chi_params["max_seq"] == 30


def test_unique_candidate_cache_keeps_null_and_clears_on_new_import():
    rows = [{"seq_first": 30, "cell_system": "LTE", "cell_arfcn": 375,
             "cell_pci": 349, "_cell_ref_exact_eligible": False}]
    first = _Db([], [], [], generation="ref-1")
    second = _Db([], [], [{"system": 7, "arfcn": 375, "pci": 349,
                           "site_name": "must stay hidden", "sector": "1"}],
                 generation="ref-1")
    changed = _Db([], [], [{"system": 7, "arfcn": 375, "pci": 349,
                            "site_name": "new reference", "sector": "2"}],
                  generation="ref-2")

    invalidate_cell_reference_cache()
    _enrich_table_cell_references(first, "vega", "capture", deepcopy(rows))
    cached_rows = deepcopy(rows)
    _enrich_table_cell_references(second, "vega", "capture", cached_rows)
    assert cached_rows[0]["cell_site_name"] is None
    assert not any("CAST(:systems AS smallint[])" in sql for sql, _ in second.calls)

    changed_rows = deepcopy(rows)
    _enrich_table_cell_references(changed, "vega", "capture", changed_rows)
    assert changed_rows[0]["cell_site_name"] == "new reference"
    assert any("CAST(:systems AS smallint[])" in sql for sql, _ in changed.calls)
