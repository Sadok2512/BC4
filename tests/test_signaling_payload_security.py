from app.signaling import service
from app.signaling.service import contains_identity, contains_opaque


def test_structural_non_critical_extensions_are_not_identities():
    value = {
        "message": {
            "criticalExtensions": {
                "nonCriticalExtension": {
                    "nonCriticalExtension": {"logicalChannelGroup": 0},
                },
            },
        },
    }

    assert contains_identity(value) is False


def test_real_identity_inside_non_critical_extension_stays_masked():
    value = {
        "nonCriticalExtension": {
            "dedicatedInfoNAS": b"private",
        },
    }

    assert contains_identity(value) is True


def test_late_opaque_extension_stays_masked():
    assert contains_identity({"lateNonCriticalExtension": b"opaque"}) is True


def test_opaque_binary_content_is_detected_separately_from_identity():
    value = {
        "nonCriticalExtension": {
            "nr-SecondaryCellGroupConfig-r15": b"opaque",
        },
    }

    assert contains_identity(value) is False
    assert contains_opaque(value) is True


def test_paging_keeps_every_path_value_and_hex_in_clear(monkeypatch):
    event = {
        "id": 7, "event_code": "RRCSM", "system": "LTE", "channel": "PCCH",
        "direction": "2", "message": "Paging", "payload_hex": "00",
    }

    def fake_query(_db, sql, _params):
        if "FROM stg_event " in sql:
            return [event]
        if "FROM param_occurrence " in sql:
            return []
        raise AssertionError(sql)

    class Pdu:
        def from_uper(self, payload):
            assert payload == b"\x00"

        def get_val(self):
            return {
                "message": ("c1", ("paging", {
                    "pagingRecordList": [{
                        "ue-Identity": ("s-TMSI", {"mmec": 9, "m-TMSI": (1234, 32)}),
                        "cn-Domain": "ps",
                    }],
                    "systemInfoModification": "true",
                })),
            }

    monkeypatch.setattr(service, "query", fake_query)
    monkeypatch.setattr(service, "resolve_pdu", lambda *_args: Pdu())
    result = service.details(object(), "project", "capture", 204)
    values = {row["path"]: row["value"] for row in result["parameters"]}

    assert values["paging/pagingRecordList/[0]/ue-Identity/s-TMSI/mmec"] == "9"
    assert values["paging/pagingRecordList/[0]/ue-Identity/s-TMSI/m-TMSI"] == "1234"
    assert values["paging/pagingRecordList/[0]/cn-Domain"] == "ps"
    assert values["paging/systemInfoModification"] == "true"
    assert result["hex"] == "00"
    assert result["hex_reason"] is None
    assert all(row["redacted_reason"] is None for row in result["parameters"])
    assert "<redacted>" not in str(result)


def test_lte_pcch_is_a_supported_pdu():
    from app.dict.decode import resolve_pdu

    assert resolve_pdu("LTE", "PCCH", "2", "Paging") is not None
