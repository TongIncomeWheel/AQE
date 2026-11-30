# Where the money is — agent memory (`aqev2-money`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Summary, Sectors, Industry rank, Theme leaders, EV Finder**
(left-rail group "Where the money is").

## What is built (as of 30 Nov 2026, checked against code)
| Tab | Builder | Notes |
|---|---|---|
| Summary (`#money`) | page `money()` (index.html) + `house_view.json` `money[session]` | Claude's write-up (market-brief skill), else a stale note with a warning, else auto lines. Ranked lists: sectors 5 strongest / 5 weakest by share of members above the 50-day; industry groups and themes 10 / 10 by score = `rs_1m + thrust`. |
| Sectors (`#sectors`) | `brief.py::_sectors` + `_sector_breadth` → `data.json` `brief.sectors`; page `sectors()` | 11 SPDR sector funds: 1D/1W/1M/3M/YTD, vs SPY 1M, breadth (% above 5/20/50/100/150/200-day) from `aqev2/data/universe.json` → `gics_etf`; assessment STRONG / SHORT-TERM BOUNCE / WEAK / MIXED. Stage column (`stage`, `stage_weeks`) read from v1's frozen `aegis/output/aqe_stage_weather.json` (28 Nov). `_sectors` returns `stage_source {as_of, frozen, reason}`; the page shows a "Frozen at 28 Nov (v1 retired)" box and dates the column header. |
| Industry rank (`#industry`) | `build.py::build_industry` → `engine/themes.py::compute_group_block`; page `industry()` | 155 group ETFs in the file, 154 computed (one has no usable data). Each ETF's own price: bullish (close > EMA9, EMA21, SMA50), sessions_on, RS 1M + thrust (5-session) percentiles in steps of 5, days_rs_80, returns, ATR %, plus `off_high` and a dot from `_member_stats`. Lists: leading (32), fresh surge (24), cooling (24) on 27 Nov. |
| Theme leaders (`#themes`) | `build.py::build_themes` → `engine/themes.py::compute_theme_block`, `engine/baskets.py`, `data/theme_baskets.json` (as_of 2026-11-13); page `themes()` | 96 equal-weight baskets. Leader rows: dot strong = above 50- and 150-day, weak = below both, mediocre = between; **focus = strong AND on v1's longlist AND Elder list**, read from v1's frozen `aegis/output/aqe_daily_export.json` (28 Nov). The page shows a "Frozen at 28 Nov (v1 retired)" box, and the legend and Lists header carry the date (page helpers `v1Date()` / `v1Frozen()`, date from `D.meta.export_date`). `rs_rank` is carried but not displayed. Missing basket file = UNAVAILABLE (no fallback). |
| EV Finder (`#ev-finder`) | `aqev2/ev_view.py` → `dist/ev_finder.js`; page `evFinder()`, `evBlock()`, `evTable()`; engine `aqev2/ev_finder.py` + `ev_calibrate.py` (owned by the EV Finder session, NOT ours to edit) | **Done, merged to main via PR #151.** Live run on the 27 Nov close: 468 names ranked, 52 clear the 12.5% hurdle. Calibration vs the peer's 21 Nov list: rank agreement 0.85, median miss 1.3 pts, labels agree 89%, top-10 overlap 4 of 10. Weekly refresh: `aqev2/run_ev_finder.bat`. Peer's list (`aqev2/archive/ev_finder/2026-11-21_published.json`) shown beside ours. Top picks (Playbook) show our EV label as context. |

## PM decisions that bind this section
- **Writing rule (PM 30 Nov, binding; full text in `.claude/skills/market-brief/SKILL.md`)** for the Money Summary write-up (`house_view.json` `money[session]`): bottom line first with the call in bold; plain headers; tables for comparisons; say what every number means; no trading shorthand (no fund ticker without its name); end with what would change the read.
- v1-fed columns must say "frozen at 28 Nov (v1 retired)" until v2 sources replace them (PM 30 Nov).
- Stages are an **overlay** here (PM 30 Nov): stage column per sector ETF and group ETF; per theme: basket stage + share of members in Stage 2 and Stage 4; per leader row: the stock's stage, weeks in stage, Trend Template pass. Not a separate tab.
- One group engine (the themes engine); "near highs / off the floor" becomes a state column. The Valen groups code and top-5 lists are decommissioned.
- EV Finder: calculated by AQEv2 and displayed in the peer's format; his published list shown beside ours.

## Open items (in the order I would do them)
1. **Full cut of the v1 dependencies**: sector stage → Market read's v2 stage engine (when ported); theme Focus dot / L / E / held → the Playbook agent's Daily Scan (`aqev2/daily_scan/`, on main). Remove the frozen boxes when each lands.
2. Stage overlay on the rest of the section (group ETFs; per theme basket stage + share in Stage 2 / Stage 4; per leader row stage, weeks in stage, Trend Template pass). Waits on the same engine.
3. The Summary write-up follows the PM writing rule. It is written by the market-brief skill. Check the next one meets the rule.

## Log
- 2026-11-30 — Section carried over from the VALEN desk (renamed AQEv2); theme engine vendored into `aqev2/engine`; EV Finder tab built; EV engine handed to its own session.
- 2026-11-30 — Memory audited against code: recorded that Sectors already has a stage column (from v1 frozen file), that theme focus dots depend on v1's export, the 155/154 group count, Summary ranking rules, EV "ours" still unavailable, and two stale docstrings. Open items reordered. No code changed.
- 2026-11-30 — PM go (via conductor): v1-frozen columns made LOUD. Sectors: warning box + "Stage (frozen 28 Nov)" header + weeks shown, `brief.py::_sectors` now returns `stage_source`. Theme leaders: warning box, legend and Lists header dated. Fixed the stale docstrings in `engine/baskets.py` and `engine/themes.py` (also the `basket` definition text). EV Finder merged to main (PR #151) — logged. Not rebuilt here (no panel in this session); the page falls back to `meta.export_date` until the next build carries `stage_source`.
