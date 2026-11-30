# VALEN UI: Market desk

A self-contained dashboard in the VIV layout, running on AQE's own data. It is
kept separate from the Streamlit app so it can be dropped into the rebuilt
AEGIS/AQE as-is.

| Tab | What it shows | Source |
|---|---|---|
| Weather | Stance + the 8-check market score card, whole-market breadth, index trend, then-and-now, SPY dealer gamma | `aegis/output/aqe_valen_dashboard.json` |
| Theme leaders | 96 themes ranked (1D/1W/1M/3M, RS 1M, thrust, flag); click a theme for its names with strong / mediocre / weak / focus dots, split at $500M a day | `src.valen.themes.compute_theme_block` + `data/panel_daily.parquet` |
| Industry rank | 154 group ETFs: thrust-vs-RS map, leading / fresh surge / cooling, ranked table by universe | `src.valen.themes.compute_group_block` |
| Playbook | Six layers with today's answer, position-size calculator (1R from `aegis_fund.md`), valid-bracket entries, no-buy list | VALEN artifact + journal |
| Model book | Every live house setup with its chart, pivot/stop and checklist; notes kept in the browser | VALEN artifact `house.setups` + panel |
| Journal | Closed-trade stats, cumulative and monthly P&L, closed trades, open options, a new-entry form (browser storage + Copy as JSON) | `aegis/data/persistent/...ARCHIVE_master.json` + `aegis/data/journal/*.json` |

**Open it (this PC):** double-click `valen_ui/run_valen_desk.bat` (on the PM's laptop also
`Documents/Valen Dashboard/Valen Desk.bat`). It starts a small server that only this PC can reach
and opens http://127.0.0.1:8765/ in the browser. Keep its window open while you use the page.

**Build data & refresh** (gold button, top right) does the whole job and shows each step:
1. **AQE outputs from GitHub**: downloads `aqe_valen_dashboard.json`, `aqe_daily_export.json`
   and the trade journals from `main` into `valen_ui/.inputs/` (the checkout is never modified).
2. **Prices from FMP**: checks the key with one call, then runs AQE's own
   `python -m src.data.panel_builder` (only bars newer than `data/panel_daily.parquet` are pulled).
   Needs `FMP_API_KEY=...` in the repo's `.env` (gitignored), or the key box on the page.
   First run on a stale price file takes several minutes (about 2,350 tickers on the Starter plan).
3. **Build dashboard data**: `valen_ui/build.py` writes `dist/data.json` + `dist/data.js`.
4. The page reloads with the new data.

**Never blank, never backwards:** a step that fails is shown with its reason and the build goes on
with what it has. If the price file on this PC is older than the data the page already shows (no
key yet), the build keeps the current data instead of rebuilding on older prices.

**Without the server:** double-click `dist/index.html`; it opens straight from the folder and shows
the last built data (`data.js`), but the button needs the server.

**Command line equivalent:** `python valen_ui/build.py` (after refreshing the panel yourself).

**Independence from valensontrades.com:** nothing here calls Valen's site. Market data comes from
AQE's outputs plus FMP (key in `.env`, never in the page). `valen_ui/reference/` holds the layout
specs; the raw capture of his screens is kept on the PM's laptop only.

**Cloud later:** the same three steps run in a cloud session inside the AQE repo; there the outputs
are already in the checkout, so step 1 is a no-op and the key comes from the `FMP_API_KEY` secret.

**Rules kept:** a missing source makes its tab say *Not read this run* with the reason, never an
empty table. Readings and levels only, no decisions and no sizing; the calculator is arithmetic on
the numbers typed. The layout and interaction model follow the VIV dashboard; all words, data and
charts are AQE's own.
