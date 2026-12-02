# Front 1.162.6 deployment and Event Stream acceptance

- Requested/deployed front commit: `98e7f80222efd1de35b35a31d65e7fe7831a6df5`.
- Image: `bc4-front-v2:1.162.6-98e7f80`; Docker image ID `sha256:52443f0b2ea77cb8e98d8ba6721a3aca3bec663ee1f6048880dc03aa4d06433f`.
- `bun run typecheck`: exit 0, 64.71 s.
- `bun run build`: exit 0, 24.20 s.
- `env -u BC2_METRICS_AUDIT bun run test`: 170 test files and 785 tests pass; the sole failed suite is the live guard requiring `BC2_METRICS_AUDIT`. Vitest duration 57.34 s; command duration 58.11 s.
- Chrome headed at 1920 × 1080; project `2cfcd76eafe7`; capture `cbfd9cde65b5`; real button clicks.

`getBoundingClientRect()` of the `.kpi-panel-shell` containing `.kpi-es`:

- Table shown: 1582 × 560 px; `.kpi-es` 1580 × 520 px; one table element.
- Hide table: 1582 × 344.75 px; `.kpi-es` 1580 × 304.75 px; zero table elements.
- Show table: 1582 × 560 px; `.kpi-es` 1580 × 520 px; one table element.
- Persisted layout height is 560 px in all three measurements.

OPEN exact deviation from the supplied local proof: hidden shell height is `344.75 px`, not `366 px`. There is no empty trailing band in the screenshot, and Show table restores the stored 560 px height.

Raw measurements: `event-stream-height.json`. Screenshot hashes: `SHA256SUMS`.
