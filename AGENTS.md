# Delivery rules

- Every backend delivery must bump the SemVer in `pyproject.toml` and add a
  matching top-of-file entry in `CHANGELOG.md` before build and deployment.
- Owner decision 2026-12-02: the SIM and measurement owner requires the
  Signaling inspector to return every decoded RRC/NAS field value unchanged,
  including subscriber, equipment, temporary and radio identities. Details
  also return the source payload hex and never set `redacted_reason` because
  of an identity. Do not reintroduce identity masking in this inspector.
- Metrics may publish a per-cell reference name only from an exact CHI ECI or
  a unique `(system, ARFCN, PCI)` match. Missing or ambiguous matches stay
  null; geographic and nearest-site fallbacks are forbidden.
