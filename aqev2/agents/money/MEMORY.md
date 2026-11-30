# Where the money is — agent memory (`aqev2-money`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Summary, Sectors, Industry rank, Theme leaders, EV Finder**
(left-rail group "Where the money is").

## What is built (as of 30 Nov 2026, checked against code)
| Tab | Builder | Notes |
|---|---|---|
| Summary (`#money`) | page `money()` (index.html) + `house_view.json` `money[session]` | Claude's write-up (market-brief skill), else a stale note with a warning, else auto lines. Ranked lists: sectors 5 strongest / 5 weakest by share of members above the 50-day; industry groups and themes 10 / 10 by score = `rs_1m + thrust`. |
| Sectors (`#sectors`) | `brief.py::_sectors` + `_sector_breadth` → `data.json` `brief.sectors`; page `sectors()` | 11 SPDR sector funds: 1D/1W/1M/3M/YTD, vs SPY 1M, breadth (% above 5/20/50/100/150/200-day) from `aqev2/data/universe.json` → `gics_etf`; assessment STRONG / SHORT-TERM BOUNCE / WEAK / MIXED. **Already carries a stage column** (`stage`, `stage_weeks`) — but read from v1's frozen `aegis/output/aqe_stage_weather.json` (last 28 Nov; will not refresh). |
| Industry rank (`#industry`) | `build.py::build_industry` → `engine/themes.py::compute_group_block`; page `industry()` | 155 group ETFs in the file, 154 computed (one has no usable data). Each ETF's own price: bullish (close > EMA9, EMA21, SMA50), sessions_on, RS 1M + thrust (5-session) percentiles in steps of 5, days_rs_80, returns, ATR %, plus `off_high` and a dot from `_member_stats`. Lists: leading (32), fresh surge (24), cooling (24) on 27 Nov. |
| Theme leaders (`#themes`) | `build.py::build_themes` → `engine/themes.py::compute_theme_block`, `engine/baskets.py`, `data/theme_baskets.json` (as_of 2026-11-13); page `themes()` | 96 equal-weight baskets. Leader rows: dot strong = above 50- and 150-day, weak = below both, mediocre = between; **focus = strong AND on v1's longlist AND Elder list**, read from v1's frozen `aegis/output/aqe_daily_export.json` (28 Nov) — so focus dots, `held` and `rs_rank` freeze with v1. Missing basket file = UNAVAILABLE (no fallback). |
| EV Finder (`#ev-finder`) | `aqev2/ev_view.py` → `dist/ev_finder.js`; page `evFinder()`, `evBlock()`, `evTable()`; engine `aqev2/ev_finder.py` + `ev_calibrate.py` (NOT ours to edit) | Peer's growth method (Shian Pin): bear/base/bull → probability-weighted 3-year return → labels vs 12.5% hurdle → rank (50/35/15) → Top 10 max 2 per sector. Today: **AQEv2 run = UNAVAILABLE ("not built yet")**; peer's published 21 Nov list shows (447 names). Source file `aqev2/archive/ev_finder/2026-11-21_published.json` (Gmail, 26 Nov). Engine WIP in session "AQEv2 — EV Finder module", branch `claude/ev-finder`. |

### Known stale text in code (fix when next touching these files)
- `engine/baskets.py` docstring says "116 group ETFs"; the file has 155.
- `engine/themes.py` docstring still mentions a fallback to "AQE's own 35" baskets; v2 has none (code is right, text is wrong).

## PM decisions that bind this section
- Stages are an **overlay** here (PM 30 Nov): stage column per sector ETF and group ETF; per theme: basket stage + share of members in Stage 2 and Stage 4; per leader row: the stock's stage, weeks in stage, Trend Template pass. Not a separate tab.
- One group engine (the themes engine); "near highs / off the floor" becomes a state column. The Valen groups code and top-5 lists are decommissioned.
- EV Finder: calculated by AQEv2 and displayed in the peer's format; his published list shown beside ours.

## Open items (in the order I would do them)
1. **Cut the v1 dependencies** (v1 retired 30 Nov, its files stop at 28 Nov): sector stage column and theme focus dots / held / rs_rank still read `aegis/output/`. Needs the v2 stage engine (Market read owns it) and a v2 longlist source (Playbook's Daily Scan). Until then the page must say these columns are frozen at 28 Nov — loud, not silent.
2. Stage overlay on the rest of the section: group ETFs, per-theme basket stage + share of members in Stage 2 / Stage 4, per leader row stage, weeks in stage, Trend Template pass. Same dependency as item 1.
3. EV Finder: merge `claude/ev-finder` once calibration is reported (spearman of raw rank, median abs error, label agreement, top-10 overlap), then a weekly refresh (the peer runs Saturdays).

## Log
- 2026-11-30 — Section carried over from the VALEN desk (renamed AQEv2); theme engine vendored into `aqev2/engine`; EV Finder tab built; EV engine handed to its own session.
- 2026-11-30 — Memory audited against code: recorded that Sectors already has a stage column (from v1 frozen file), that theme focus dots depend on v1's export, the 155/154 group count, Summary ranking rules, EV "ours" still unavailable, and two stale docstrings. Open items reordered. No code changed.
