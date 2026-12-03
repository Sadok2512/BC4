# BC1 acceptance — front 1.164.1 / back 0.138.3

Production acceptance run on 2026-12-03 in Google Chrome at 1920×1080.

- Front image: `bc4-front-v2:1.164.1-8cad34f`, image digest
  `sha256:32e6e96dd22f3cd8b242668142ee88f7b0faa9fd1c8daa4c460cf02f2e4732cf`.
- Back image: `bc4-api:0.138.3-80dcca6`, image digest
  `sha256:e630ea875073ecdf9f610a7698fbfc1b787cc5c654817b5fbbae273bf2c8a170`.
- Graph and map measurements are in `graph-result.json` and `map-result.json`.
- Live API evidence is in `cell-name-live.json`, `serving-system-live.json`,
  `ho-live-api.json`, and `ho-classification.sql.txt`.

The map acceptance has two OPEN deviations recorded verbatim in the issue
report: LTE link tooltip channel/band are `N/D`, and a second real click on an
overlapping selected point did not clear the two link features.
