# Delivery rules

- Every backend delivery must bump the SemVer in `pyproject.toml` and add a
  matching top-of-file entry in `CHANGELOG.md` before build and deployment.
- RRC signaling details must preserve decoded field paths. Subscriber,
  equipment, temporary and radio identity values are returned as
  `<redacted>`; identity-bearing payload hex remains unavailable.
- Metrics may publish a per-cell reference name only from an exact CHI ECI or
  a unique `(system, ARFCN, PCI)` match. Missing or ambiguous matches stay
  null; geographic and nearest-site fallbacks are forbidden.
