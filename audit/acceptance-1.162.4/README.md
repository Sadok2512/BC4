# Front 1.162.4 acceptance evidence

- Front commit: `1fea49c3c7c544eace9f0382a55af2b8d21c036e`
- Image: `bc4-front-v2:1.162.4-1fea49c`
- Chrome: real headed Chrome, viewport 1920 × 1080, real mouse events.
- Marker capture: project `d0c3deab8928`, capture `535554f4ad2b`, metric `pdsch_bler@lte-type-0`.

Build commands and measured results:

- `bun run typecheck`: exit 0, 66.31 s (`typecheck.log`).
- `bun run build`: exit 0, 25.85 s (`build.log`).
- `env -u BC2_METRICS_AUDIT bun run test`: 169 files / 783 tests passed; the sole failed suite is `src/test/metrics-v3-contract.test.ts` at line 9 because `BC2_METRICS_AUDIT` is absent; 67.74 s (`vitest.log`).

Marker acceptance (`marker-results.json`):

- Header marker trigger before opening the ellipsis menu: 0.
- Main menu: Histogram, Graph, Table, Show metrics table, Style, Manage Series, Analysis, Markers, Reset zoom, Copy link, Close panel. Separators: 3; consecutive separator pairs: 0.
- Style: Line, Bars, Points and 8 colour choices. Analysis: Histogram, CDF, Percentile, Histogram Settings.
- Two real double-clicks: 2 lines, M1 at 134.091 s and M2 at 341.204 s. Deleting M1 leaves 1 line; Clear all leaves 0 lines.
- Blue next colour: `#2563EB`; storage key `bc4.markers.v1.d0c3deab8928.535554f4ad2b.accept1624`. The one marker and the exact stored JSON are unchanged after reload.

Pending 1.162.0–1.162.3 acceptance:

- Legacy `span: 2` rendered as `data-span=8`; all snap stops 3/4/6/8/9/12 rendered exactly; no Layout selector.
- At viewport 1000 px / workspace 720 px, requested span 3 clamps to 6. At viewport 650 px / workspace 621 px, it clamps to 12.
- Initial rows fill 12 columns: L3=12; graph=8 plus map=4; table=12. Adjacent row gap is 8 px.
- Real drag moved graph after map; persisted order is map, graph, table. Two FLIP animations were measured at 200 ms.
- Graph and map contain 0 full-screen controls; 0 elements have `data-map-level=1/2`; `document.fullscreenElement` remained null after every found map-rail control click.
- L3 on Test_Vega2 / `cbfd9cde65b5`: seq 323 shows `Meas config`; visible reconf tags also include `HO inter-freq → PCI 243 / 3000`, `DRB setup ×2`; 20 visible DCCH rows show dashed Connected evidence.

OPEN deviation retained verbatim from `pending-results.json`:

`tableEnlarge.after.analysis.width=1428.40625; tableEnlarge.after.table.width=738.8125` — the enlarged KPI Data Table height fills the work area (894 px, table scroll 719 → 828 px), but its shell is 689.59375 px narrower than `.kpi-analysis-scroll`, not within ±1 px. Escape and “Restore panel size” restore the original 738.8125 × 785 px size; `document.fullscreenElement` remains null.

Screenshot hashes are in `SHA256SUMS`; raw browser measurements are in the four JSON files.
