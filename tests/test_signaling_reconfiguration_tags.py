from app.signaling import service


PREFIX = "rrcConnectionReconfiguration/rrcConnectionReconfiguration-r8/"


def path(
    event_id, seq, name, value=None, value_converted=None,
    source_pci=None, source_earfcn=None,
):
    return {
        "event_id": event_id,
        "seq": seq,
        "path": name,
        "value": value,
        "value_converted": value_converted,
        "source_pci": source_pci,
        "source_earfcn": source_earfcn,
    }


def test_reconfiguration_tags_use_decoded_targets_and_stored_source_frequency():
    rows = [
        path(1, 10, PREFIX + "mobilityControlInfo/targetPhysCellId", "81", source_earfcn=1675),
        path(1, 10, PREFIX + "mobilityControlInfo/carrierFreq/dl-CarrierFreq", "3000"),
        path(1, 10, PREFIX + "measConfig/measIdToAddModList/[0]/measId", "1"),
        path(1, 10, PREFIX + "radioResourceConfigDedicated/drb-ToAddModList/[0]/drb-Identity", "3"),
        path(1, 10, PREFIX + "radioResourceConfigDedicated/drb-ToAddModList/[1]/drb-Identity", "4"),
        path(1, 10, PREFIX + "nonCriticalExtension/nr-Config-r15/setup/nr-SecondaryCellGroupConfig-r15", "00"),
        path(1, 10, PREFIX + "nonCriticalExtension/sCellToAddModList-r10/[0]/sCellIndex-r10", "1"),
        path(1, 10, PREFIX + "nonCriticalExtension/sCellToAddModList-r10/[1]/sCellIndex-r10", "2"),
        path(2, 20, PREFIX + "nonCriticalExtension/nr-Config-r15/setup/nr-SecondaryCellGroupConfig-r15", "01"),
        path(2, 20, PREFIX + "nonCriticalExtension/sCellToReleaseList-r10", "[1, 2]"),
        path(2, 20, PREFIX + "radioResourceConfigDedicated/drb-ToReleaseList", "5"),
        path(3, 30, PREFIX + "nonCriticalExtension/nr-Config-r15/release", "0"),
    ]

    tags = service._derive_reconfiguration_tags(rows, {1, 2, 3})

    assert tags[1] == [
        {"kind": "HO_INTER_FREQ", "target_pci": 81, "target_arfcn": 3000},
        {"kind": "SCG_ADD"},
        {"kind": "SCELL_ADD", "n": 2},
        {"kind": "MEAS_CONFIG"},
        {"kind": "DRB_SETUP", "n": 2},
    ]
    assert tags[2] == [
        {"kind": "SCG_MOD"},
        {"kind": "SCELL_RELEASE", "n": 2},
        {"kind": "DRB_RELEASE", "n": 1},
    ]
    assert tags[3] == [{"kind": "SCG_RELEASE"}]


def test_intra_frequency_handover_has_no_invented_arfcn():
    rows = [path(7, 70, PREFIX + "mobilityControlInfo/targetPhysCellId", "243")]
    assert service._derive_reconfiguration_tags(rows, {7})[7] == [
        {"kind": "HO_INTRA_FREQ", "target_pci": 243}
    ]


def test_target_frequency_must_differ_from_previous_or_same_serving_frequency():
    rows = [
        path(8, 80, PREFIX + "mobilityControlInfo/targetPhysCellId", "243", source_earfcn=3000),
        path(8, 80, PREFIX + "mobilityControlInfo/carrierFreq/dl-CarrierFreq", "3000", source_earfcn=3000),
        path(9, 90, PREFIX + "mobilityControlInfo/targetPhysCellId", "369", source_earfcn=3000),
        path(9, 90, PREFIX + "mobilityControlInfo/carrierFreq/dl-CarrierFreq", "1300", source_earfcn=3000),
    ]

    tags = service._derive_reconfiguration_tags(rows, {8, 9})

    assert tags[8][0] == {
        "kind": "HO_INTRA_FREQ",
        "target_pci": 243,
        "target_arfcn": 3000,
    }
    assert tags[9][0] == {
        "kind": "HO_INTER_FREQ",
        "target_pci": 369,
        "target_arfcn": 1300,
    }


def test_same_decoded_target_and_stored_source_is_intra_cell():
    rows = [
        path(
            10, 100, PREFIX + "mobilityControlInfo/targetPhysCellId", "243",
            source_pci=243, source_earfcn=3000,
        ),
        path(
            10, 100,
            PREFIX + "mobilityControlInfo/carrierFreq/dl-CarrierFreq", "3000",
            source_pci=243, source_earfcn=3000,
        ),
    ]

    assert service._derive_reconfiguration_tags(rows, {10})[10] == [{
        "kind": "HO_INTRA_CELL",
        "target_pci": 243,
        "target_arfcn": 3000,
    }]


class Result(list):
    def mappings(self):
        return self


class BatchDB:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def execute(self, statement, params):
        self.calls.append((str(statement), params))
        return Result(self.rows)


def test_one_indexed_batch_query_per_page_and_null_for_other_messages():
    occurrence = path(101, 323, PREFIX + "measConfig/s-Measure", "20")
    db = BatchDB([occurrence])
    page = [
        {
            "event_id": 101,
            "seq": 323,
            "technology": "LTE",
            "message_name": "RRCConnectionReconfiguration",
        },
        {
            "event_id": 102,
            "seq": 324,
            "technology": "LTE",
            "message_name": "RRCConnectionReconfigurationComplete",
        },
    ]

    enriched = service.reconfiguration_tags(db, "P", "C", page)

    assert len(db.calls) == 1
    assert "source.cell_pci AS source_pci" in db.calls[0][0]
    sql, params = db.calls[0]
    assert "e.id=ANY(:event_ids)" in sql
    assert "JOIN param_occurrence p ON p.stg_event_id=e.event_id" in sql
    assert "i.seq<=e.seq" in sql
    assert "ORDER BY i.project_id,i.capture_id,i.seq DESC" in sql
    assert "p.project_id=:pid AND p.system='LTE'" in sql
    assert params["event_ids"] == [101]
    assert enriched[0]["reconf_tags"] == [{"kind": "MEAS_CONFIG"}]
    assert enriched[1]["reconf_tags"] is None
