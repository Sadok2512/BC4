## BC1 — front 1.163.2 + backend 0.138.1 deployed (2026-12-02 UTC)

### Deploy / gates

- Front source: `75c069f22db47630a26402fea80fbbe50f8b2284`, `package.json=1.163.2`.
- Immediately after the required fast-forward, `git ls-remote origin refs/heads/main` and `git ls-remote github refs/heads/main` both returned `75c069f22db47630a26402fea80fbbe50f8b2284`. They were subsequently advanced by another delivery to `2a09f9cac8d98fcd5233cebf42134bbbe0fef8e7` on both remotes; the deployed image remains the requested exact 1.163.2 image.
- `bun run typecheck`: PASS, exit 0, `/usr/bin/time` = `63.44 s`.
- `bun run build`: PASS, exit 0, `/usr/bin/time` = `27.05 s`.
- Full `bun run test`: functional result `174` test files / `797` tests PASS. Overall: `1` suite FAIL / `174` PASS, because `src/test/metrics-v3-contract.test.ts` aborts before defining tests with `BC2_METRICS_AUDIT is required`; `/usr/bin/time` = `73.37 s`. No other failure.
- `docker inspect bc4-front-1 --format '{{.Config.Image}} {{.Image}} {{.State.Status}}'`:

```text
bc4-front-v2:1.163.2-75c069f sha256:7bce00d29a604c63eb6707df0ce56d91a1399659b5c1bb269ab8bf27c9326219 running
```

- Compose pins and backend code are on both backend remotes; pin commit `58658e2`, audit head `f246edf`.

### Capture resolved by content

The requested capture id `e811c1c303df8563` does not exist. Query:

```sql
SELECT c.capture_id,f.filename,f.id
FROM nmf_capture c JOIN nmf_file f ON f.id=c.nmf_file_id
WHERE c.project_id='2cfcd76eafe7';
```

```text
cbfd9cde65b5|veg-drive-083308-e811c0c303df8563.veg|6723cbf842d74bac
```

All Chrome/SQL acceptance below therefore uses project `2cfcd76eafe7`, capture `cbfd9cde65b5`, selected by the requested file content.

### Chrome 1920×1080 — project-open preload and workspace cache

Measurement: Playwright headed Chrome request/requestfinished timestamps relative to `page.goto('/kpi')`; full raw log is [network-cache-result.json](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/network-cache-result.json).

- First paint: `228 ms` (`performance.getEntriesByType('paint')`).
- Full message population: `60` GET pages, `size=500`. Page 1 started `5,443 ms`, ended `6,485 ms`, HTTP 200. Page 60 started `28,881 ms`, ended `29,673 ms`, HTTP 200.
- Radio series (`codes=cell_rsrp/rsrq/sinr@lte-type-0` plus the same three `@nr-type-199`, `max_points=100000`) started `29,727 ms`, ended `31,643 ms`, HTTP 200.
- [Project-open screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/01-project-open-preload.png), SHA-256 `41166147657356cb92334428ca56c9a49ecd202f4c64db6273035296b4091d5e`.

Opening Function → L3 after preload:

- new radio-series requests: `0`, counted from the request log after the click;
- **OPEN:** new signaling-list requests: `1`, exact line `GET .../signaling?...&page=1&size=100&sort=seq&order=asc`, start `32,864 ms`, end `35,679 ms`, `FAILED: net::ERR_ABORTED`. Expected count was 0; no hypothesis assigned.
- [L3-open screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/02-l3-open-no-refetch.png), SHA-256 `fc7e6abc1890bada6e1744dcb3f9fc7708401e004f39c2e88002a1610f0f2311`.

Workspace 2 → Workspace 1 → Workspace 2, counts from the Network log after the final click:

| return | `/metrics/table` | `/metrics/map` | signaling list | radio series | `Loading measurements` observations |
|---|---:|---:|---:|---:|---:|
| immediate | 0 | 0 | 0 | 0 | 0 |
| after `360,000 ms` idle | 0 | 0 | 0 | 0 | 0 |

- [Immediate return](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/03-workspace-return-immediate.png), SHA-256 `58538597205ef68269093d72e9f57901a31f91d19bc46911bc3eb5ef1a43e52a`.
- [Return after six minutes](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/04-workspace-return-after-6min.png), SHA-256 `ab57b7d74f168e0cfff49253ee5747410e5d4032f5f97e645c74b509e0aec458`.

### Chrome — Projects routes and prior acceptance

- `/projects/2cfcd76eafe7` rendered the detail content (`Back to projects`, `Test_Vega2`, Add logs, Open KPI Analytics), not the list: [detail screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/05-project-detail.png), SHA-256 `a7e0cd5791d65b0b1ddb7d5469929be1a0d22136bd15b3011d2275e034f2f5c1`.
- `/projects` rendered `My projects` and the projects table: [list screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/06-project-list.png), SHA-256 `a851def8b66540022830656e42cfe453912402b8757de22b76a1550bcee58ba8`.

Cold L3 with saved Message=`Paging` in a new Chrome context:

- navigation → first row `38,719.8 ms` by MutationObserver; wall measurement `39,095 ms`;
- `0` observations of a mounted L3 table with zero rows and no `Loading…` text;
- range `1–100 of 23,972`; funnel class `sig-head-filter is-active`;
- [screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/01-cold-open-saved-filter.png), SHA-256 `78137b55051443c12a09653cee12b583cb7c0afe8540b296e8fdb73aea4adae5`.

Header filters, each measured from `.sig-page-range`, then All restored `1–100 of 29,820`; each active funnel had class `is-active`, computed color `oklch(0.55 0.19 258)`, and the Filters popover reflected the same value:

| funnel value | before | after |
|---|---:|---:|
| Message = Paging (saved) | `1–100 of 29,820` | `1–100 of 23,972` |
| Layer = RRC LTE | `1–100 of 29,820` | `1–100 of 27,758` |
| Dir = UL | `1–100 of 29,820` | `1–100 of 2,071` |
| Tech = LTE | `1–100 of 29,820` | `1–100 of 28,031` |

[Funnel screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/02-header-funnels.png), SHA-256 `ca03ce0882824d749f7b66859ba8d7de34de256934322ad78478cc519811bfd8`.

RRC LTE row seq 299, measured by `getComputedStyle(row).getPropertyValue('--sig-row-color')`:

- 25%: `rgba(219, 234, 254, 0.25)`;
- 100%: `#dbeafe`;
- 300%: `hsl(214 99% 55%)`.

[300% screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/03-color-300.png), SHA-256 `3e73bf17736b8aab7f3ca70dd536aa190c1a17913baee282bb07d06d6c958e92`.

Message filter:

- tree nodes present immediately on open: `16`, counted with `[data-testid^=message-family-]`;
- before PCCH/Paging unchecked: `1–100 of 29,820`;
- after Apply: `1–100 of 5,848`;
- visible rows containing Paging: `0`.

[PCCH screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/04-pcch-unchecked.png), SHA-256 `6c61a11e50a347a6fd526d2fee07ceae8f1461840cd196569ae3dedc18f49e85`.

Panel geometry from `getBoundingClientRect()`:

- Event Stream shell before Hide table: `1582×560 px`; after: `1582×344.75 px` ([screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/05-event-stream-hidden.png), SHA-256 `6c67a2e76eb85ec0fe5487a51305a5c2f26015565240ae16355d52574eb0655b`).
- Enlarged KPI table shell: x `308`, width `1596 px`; `.kpi-analysis-scroll`: x `308`, width/clientWidth `1596 px`; difference `0 px` ([screenshot](https://raw.githubusercontent.com/Sadok2512/BC4/main/audit/acceptance-1.163.2/06-table-enlarged.png), SHA-256 `1252e58a7864ac90885006bdf6ea515262886cb36b2512185bafede0ea7f8e81`).

### Backend 0.138.1 — Orange cell names

Implementation/deploy:

- CHI exact path now normalizes decimal ECI, `PLMN-ECI`, `enodebid-cell` and `enodebid_cell`; confidence remains `chi_eci_exact`.
- After the exact EARFCN+PCI path, LTE EARFCN is mapped through the explicit 3GPP band table, then `(band_mhz, PCI)` candidates are restricted to `ST_DWithin(..., 5000)` from the previous-or-same GPS row ordered by sequence; only `HAVING COUNT(*)=1` is published as `radio_band_pci_geo_unique`. No timestamp, nearest-site or geographic guess.
- API and import-worker inspect identically as `bc4-api:0.138.1-039bf08 sha256:2b6b328156e770a0582d0273fa7d8d783e54829e96e52ab1ffa30f0d100e821c running`.
- `GET /health`: HTTP 200, measured `0.026377 s`, body version `0.138.1`.
- Ephemeral DB command `pytest -q tests/test_metrics_v3_cell_reference.py tests/test_signaling_reconfiguration_tags.py`: `9 passed`, exit 0. The first attempt was invalid at collection because `BC4_JWT_SECRET` was missing; it ran no tests. The reported run used an ephemeral `bc4_test_bc1_01381` DB plus a test-only JWT secret, then dropped that DB.

Requested ECI query:

```sql
SELECT eci,enodebid,pci,band_mhz,earfcn,site_name,sector,source_cellule
FROM cell_ref
WHERE eci IN ('26085633','101897-1','101897_1','1018971') OR enodebid='101897'
LIMIT 20;
```

It returned 9 rows. Exact relevant rows include `20801-26085633|101897|566||650400||||` and decimal rows `26085636`…`26085647` with VERRIERES names. ECI length distribution, measured by `SELECT length(eci),count(*) ... GROUP BY 1`: 7→4, 8→324,732, 9→35,274, 12→5, 13→54, 14→132, 15→226. First five `ORDER BY id`: `15150598`, `10953219`, `10953220`, `10953217`, `10953218` (all length 8).

For target rows, the candidate query used `(seq,band_mhz,pci)=(36,2600,81)` and `(438,2600,243)`, previous-or-same GPS, and `ST_Distance/ST_DWithin(...,5000)`:

- PCI 81: 6 inventory candidates, nearest `337,475 m`, `within_5km=false` for all;
- PCI 243: 4 inventory candidates, nearest `327,412 m`, `within_5km=false` for all;
- chosen geo row: none in both cases.

The deployed table request was:

```text
GET /projects/2cfcd76eafe7/metrics/table?capture_id=cbfd9cde65b5&codes=cell_rsrp@lte-type-0&group_by=none&include_map=false&table_only=true&page={1,2}&page_size=5000
```

Page 1: HTTP 200, 4,977 rows, 4,193 non-null `cell_name`; page 2: HTTP 200, 2,167 rows, 2,167 non-null; total non-null `6,360`, identical to the before measurement with the same request.

- seq 36, PCI 81/EARFCN 3000: all name/reference fields null, confidence null;
- seq 438, PCI 243/EARFCN 3000: name/site/sector null, confidence `chi_eci_exact` (the exact `20801-26085633` reference row itself has no name fields);
- seq 2188, PCI 81/EARFCN 3000: `cell_name=CHATENAY_MALABRY_SA_01_ENB1_E1`, site `CHATENAY_MALABRY_SA`, sector `1`, confidence `chi_eci_exact`.

**OPEN:** the requested PCI 81/243 instants still cannot receive a proven name: the ECI-exact reference lacks a name at seq 438, and the band/PCI inventory has no candidate within 5 km at either instant. No name is inferred.

### Backend — HO_INTRA / HO_INTER

The deployed content-only classifier uses exact decoded paths:

- `.../mobilityControlInfo` present + `.../mobilityControlInfo/carrierFreq/dl-CarrierFreq` present → `HO_INTER_FREQ`, with decoded `targetPhysCellId` and `dl-CarrierFreq`;
- mobility present without that carrier path → `HO_INTRA_FREQ`, with no invented ARFCN.

Live endpoint request:

```text
GET /projects/2cfcd76eafe7/signaling?capture_id=cbfd9cde65b5&protocols=RRC%20LTE&q=RRCConnectionReconfiguration&page=1&size=100&sort=seq&order=asc
```

HTTP 200. Examples: seq 307 → `HO_INTER_FREQ,target_pci=243,target_arfcn=3000`; seq 366 → the same HO tag plus MEAS_CONFIG/DRB_SETUP; seq 1099 → `HO_INTER_FREQ,target_pci=117,target_arfcn=3000`; seq 3287 → `HO_INTER_FREQ,target_pci=369,target_arfcn=1300`.

Content count query grouped the target capture as `HO_INTER_FREQ|50|min_seq 307|max_seq 56763` and `NO_HO|550|min_seq 323|max_seq 117139`; it contains `0` decoded mobility nodes without a carrier path, so there is no live HO_INTRA row to claim on this capture. The unit fixture `test_intra_frequency_handover_has_no_invented_arfcn` covers the no-carrier path and passed in the 9-test ephemeral run.
