# Delivery rules

- Every backend delivery must bump the SemVer in `pyproject.toml` and add a
  matching top-of-file entry in `CHANGELOG.md` before build and deployment.
- Vega Mobile `#FF 2.59` layouts must be mapped from its writer source and a
  real emitted line. Never promote a positional field by similarity alone;
  an unavailable writer value remains null and a future FF version remains
  `format_extensions_unproven` until separately proved.
- Owner decision 2026-12-02: the SIM and measurement owner requires the
  Signaling inspector to return every decoded RRC/NAS field value unchanged,
  including subscriber, equipment, temporary and radio identities. Details
  also return the source payload hex and never set `redacted_reason` because
  of an identity. Do not reintroduce identity masking in this inspector.
- Metrics may publish a per-cell reference name from a normalized exact CHI
  ECI, a unique `(system, ARFCN, PCI)` match, or (owner decision 2026-12-02)
  the map's explicitly probable lookup: LTE 3GPP band, PCI preferred, closest
  reference within 10 km of the previous-or-same capture position. This last
  path must stay labelled probable; timestamp-based position joins are
  forbidden.
- Metric map points publish `serving_cell_system` and `serving_cell_arfcn`
  only from stored serving evidence (for example CHI or the LTE PCell
  identity query), never from an ARFCN range or a client-side guess.
- Signaling `reconf_tags` come from decoded ASN.1 `param_occurrence` paths for
  that `RRCConnectionReconfiguration`. The sole extra evidence is the stored
  source serving PCI/EARFCN previous-or-same in `(capture_id, seq)` order:
  publish `HO_INTRA_CELL` only when both decoded target values equal both
  source values, and `HO_INTER_FREQ` only when the decoded target
  `dl-CarrierFreq` differs from the source EARFCN, never from a timestamp
  join. Enrich a response page with one indexed
  batch query, never one query per row, and leave all other messages at
  `null`.
