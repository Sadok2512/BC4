# Delivery rules

- Every backend delivery must bump the SemVer in `pyproject.toml` and add a
  matching top-of-file entry in `CHANGELOG.md` before build and deployment.
- Owner decision 2026-12-02: the SIM and measurement owner requires the
  Signaling inspector to return every decoded RRC/NAS field value unchanged,
  including subscriber, equipment, temporary and radio identities. Details
  also return the source payload hex and never set `redacted_reason` because
  of an identity. Do not reintroduce identity masking in this inspector.
- Metrics may publish a per-cell reference name from a normalized exact CHI
  ECI, a unique `(system, ARFCN, PCI)` match, or (owner decision 2026-12-02)
  an LTE 3GPP band+PCI match having exactly one candidate within 5 km of the
  previous-or-same capture position. Missing or ambiguous matches stay null;
  nearest-site ranking and timestamp-based position joins are forbidden.
- Signaling `reconf_tags` come only from decoded ASN.1 `param_occurrence`
  paths for that `RRCConnectionReconfiguration`. Enrich a response page with
  one indexed batch query, never one query per row, and leave all other
  messages at `null`.
