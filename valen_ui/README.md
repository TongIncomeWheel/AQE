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

**Rebuild:** double-click `valen_ui/build_valen_ui.bat` (or `python valen_ui/build.py`).
It writes `valen_ui/dist/data.json` and the same data as `valen_ui/dist/data.js`;
`valen_ui/dist/index.html` reads only those.

**Open it locally:** double-click `valen_ui/dist/index.html`. It works straight from the folder
(no server, no internet, no Valen subscription): `data.js` loads as a script, because browsers block
`fetch()` on `file://` pages. Served over http (or as the Claude artifact) it can also read
`data.json`. Without internet the page falls back from the Google web fonts to system fonts.

**Independence from valensontrades.com:** nothing here calls Valen's site. Market data comes from
AQE's nightly run (FMP upstream, key in `.env`, never in the page). The captured screens in
`valen_ui/reference/` are a design reference only.

**Rules kept:** a missing source makes its tab say *Not read this run* with the reason, never an
empty table. Readings and levels only, no decisions and no sizing; the calculator is arithmetic on
the numbers typed. The layout and interaction model follow the VIV dashboard; all words, data and
charts are AQE's own.
