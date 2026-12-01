from app.dict.decode import decode_event, resolve_pdu


def test_vega_rrc_reconfiguration_without_channel_uses_direct_pdu():
    payload = "48091050A7700000098B80"  # parcours_26Jun10_155941.8.nmf seq 736

    pdu = resolve_pdu("NR", None, "2", "RRCReconfiguration message")
    assert pdu is not None
    assert pdu._name == "RRCReconfiguration"

    decoded = decode_event(
        "NR", None, "2", "RRCReconfiguration message", payload
    )
    assert decoded["ok"] is True
    assert any(path[-1] == "cellGroupId" and value == 1 for path, value in decoded["paths"])


def test_vega_direct_nr_types_decode_without_channel():
    examples = (
        ("RRCReconfigurationComplete message", "1", "00", "rrc-TransactionIdentifier"),
        ("RadioBearerConfig IE", "2", "140928D78BC00C20", "drb-Identity"),
    )

    for message, direction, payload, expected_leaf in examples:
        decoded = decode_event("NR", None, direction, message, payload)
        assert decoded["ok"] is True
        assert any(path[-1] == expected_leaf for path, _ in decoded["paths"])
