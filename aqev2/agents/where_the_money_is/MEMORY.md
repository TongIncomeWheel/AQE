# Where the money is — agent memory (`aqev2-where-the-money-is`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Summary, Sectors, Industry rank, Theme leaders** (EV Finder became its own section 30 Nov: `aqev2-ev-finder`)
(left-rail group "Where the money is").

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Summary (`#money`) | page `money()` + `house_view.json` `money[session]` | Claude's write-up (market-brief skill) else auto lines; top/bottom 5 sectors, 10 industry groups, 10 themes. |
| Sectors (`#sectors`) | `brief.py` `_sectors` | 11 SPDR sector funds; breadth per sector from the feed's stock list (`universe.json` → `gics_etf`). |
| Industry rank (`#industry`) | `aqev2/engine/themes.py::compute_group_block` | 154 group ETFs: bullish flag (close > EMA9, EMA21, SMA50), RS 1M percentile, thrust (5-session), leading / fresh surge / cooling. |
| Theme leaders (`#themes`) | `aqev2/engine/themes.py::compute_theme_block`, `engine/baskets.py`, `data/theme_baskets.json` | 96 equal-weight theme baskets; leader rows per basket with strong / mediocre / weak / focus dots. A missing basket file = UNAVAILABLE (no fallback set in v2). |

### Checked against code (30 Nov, after main 6921a9e)
- **Summary ranking** (page `money()`): sectors 5 strongest / 5 weakest by share of members above the 50-day; industry groups and themes 10 / 10 by score = `rs_1m + thrust` (each 0-100). Claude's note for the session, else the latest older note with a "written for" warning, else auto lines.
- **Industry rank**: 155 group ETFs in `data/theme_baskets.json`, 154 computed (one has no usable price data). On 27 Nov: 32 leading, 24 fresh surge, 24 cooling. Rows also carry `off_high` and a dot from `build.py::_member_stats`.
- **Leader dots** (`_member_stats`): strong = close above the 50- and 150-day, weak = below both, mediocre = between. `held` = ticker in the Aegis journal's open positions (`build.py::build_themes(panel, held)`).
- **Stage functions** in `aqev2/market_v2.py`: `stage(df)` for one ticker's daily frame, `stages(panel, symbols)` for a list → `{sym: {stage, stage_name, weeks_in_stage, ...}}`. Sectors use `stages()` via `brief.py` (`stage = {"sectors": stg}` → `_sectors`). The overlay on groups, themes and leaders should call `stages()` the same way.
- Docstrings in `engine/baskets.py` / `engine/themes.py` corrected (155 group ETFs; no fallback basket set in v2).

## PM decisions that bind this section
- **Writing rule (PM 30 Nov, binding; full text `.claude/skills/market-brief/SKILL.md`)** for the Money Summary write-up (`house_view.json` `money[session]`), written after each daily note: bottom line first with the call in bold; plain headers; tables for comparisons; say what every number means; no trading shorthand (no fund ticker without its name); end with what would change the read.
- Stages are an **overlay** here (PM 30 Nov): stage column per sector ETF and group ETF; per theme: basket stage + share of members in Stage 2 and Stage 4; per leader row: the stock's stage, weeks in stage, Trend Template pass. Not a separate tab.
- One group engine (the themes engine); "near highs / off the floor" becomes a state column. The Valen groups code and top-5 lists are decommissioned.

### Stage overlay (built 2 Dec, PM "Go")
- Module `aqev2/engine/stage_overlay.py` (section-owned): `groups(panel, tickers)`, `stocks(panel, tickers)`, `themes(panel, baskets, member_rows)`. Stage = `market_v2.stage()` (the one rule). Trend template = `sector_query.trend_checks()` loaded by file path (importlib) so its `import engine` (chart_scans) cannot clash with `aqev2/engine`; 12-month strength is ranked across `universe.json` with the same formula as `chart_scans/engine.py::strength_panels`.
- Hook: 6 lines in `build.py::build_themes` / `build_industry` (conductor shown the diff first).
- Fields: groups and themes get `stage, stage_name, weeks_in_stage, stage_changing` (or `stage_reason`); themes also get `stage2_pct, stage4_pct, stage_n`; leader rows also get `tt_n, tt_pass, tt_miss` (None + reason when the stock is not on the stock list).
- Page: helper `stgCell()` + `STG_NOTE` (rising green, falling orange-red, topping amber, basing grey, `*` = this week reads differently). Columns: Industry rank "Stage"; Theme leaders "Stage", "% rising", "% falling"; leader rows "Stage", "Template" (x/8, hover lists the misses).

## Open items
1. Watch the first nightly build after merge (expect ~+7 s; see the 2 Dec log for the baseline counts).
2. Money Summary write-up under the PM writing rule after each daily note (market-brief skill); stages can now feed it.

## Log
- 2026-11-30 — Section carried over from the VALEN desk (renamed AQEv2); theme engine vendored into `aqev2/engine`; EV Finder tab built; EV engine handed to its own session.
- 2026-11-30 — Conductor: EV Finder split out as its own section; agent renamed `aqev2-where-the-money-is`. Everything v2 (PM): sector stage now from `market_v2.py` (weekly close vs 30-week average on the sector funds); theme focus dots, Longlist/Elder tags and rs_rank REMOVED (v1); `held` now from the Aegis journal.
- 2026-11-30 — Memory audit carried to the new path (facts above re-checked on main 6921a9e); stale docstrings fixed. PR #150 (frozen-at-28-Nov boxes) closed as superseded by everything-v2.

- 2026-12-01 — Conductor (PM: "a Query Module which helps me understand the top counters within a sector ... I was struggling to think of what fell under XLC, and where the movers are"): new tab **Sector drill-down** (`#sector-q`), builder `aqev2/sector_query.py` (runs in build.py after the scans) -> `dist/sector_query.js` (window.AQE_SECTORQ). Per sector fund: summary paragraph, the 10 largest by value (what drives the fund; weights are shares of the sector's value on our list, uncapped, so Alphabet shows ~49% of XLC), biggest risers/fallers this week, industries ranked by month, full member table (sortable; filters: industry, held / Daily Scan / chart scans / leading theme, above 50-day, trend template, search). Sectors tab links to it. Also carries each stock's 8 trend-template checks, used by the Daily Scan filter.
- 2026-12-02 — Stage overlay built (PM "Go"; conductor approved the build.py hook: never raise, None-with-reason, no data files committed). Verified on a fresh pull (prices to 1 Dec): full build 76 s, overlay ~7 s of it (groups 0.6 s, 1,407 stocks 5.3 s, themes 1.1 s). Group funds 154: 57 topping, 55 falling, 32 rising, 8 basing, 2 not read (under 35 weeks of history). Themes 96 all read: 50 falling, 23 topping, 18 rising, 5 basing. Leader rows 1,882: stage read on all but 12; template read on 1,331 (539 are below the $2B stock list, so no 12-month strength rank), 184 pass all eight. Industry rank, Theme leaders and Sector drill-down checked in Chromium, no console errors.
