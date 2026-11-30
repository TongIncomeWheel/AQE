# Where the money is — agent memory (`aqev2-money`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Summary, Sectors, Industry rank, Theme leaders, EV Finder**
(left-rail group "Where the money is").

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Summary (`#money`) | page `money()` + `house_view.json` `money[session]` | Claude's write-up (market-brief skill) else auto lines; top/bottom 5 sectors, 10 industry groups, 10 themes. |
| Sectors (`#sectors`) | `brief.py` `_sectors` | 11 SPDR sector funds; breadth per sector from the feed's stock list (`universe.json` → `gics_etf`). |
| Industry rank (`#industry`) | `aqev2/engine/themes.py::compute_group_block` | 154 group ETFs: bullish flag (close > EMA9, EMA21, SMA50), RS 1M percentile, thrust (5-session), leading / fresh surge / cooling. |
| Theme leaders (`#themes`) | `aqev2/engine/themes.py::compute_theme_block`, `engine/baskets.py`, `data/theme_baskets.json` | 96 equal-weight theme baskets; leader rows per basket with strong / mediocre / weak / focus dots. A missing basket file = UNAVAILABLE (no fallback set in v2). |
| EV Finder (`#ev-finder`) | `aqev2/ev_view.py` → `dist/ev_finder.js`; engine `aqev2/ev_finder.py` + `ev_calibrate.py` | The peer's ("mathematical money guru", Shian Pin) growth method: bear/base/bull valuation → probability-weighted 3-year return → labels vs 12.5% hurdle → rank (50/35/15) → Top 10 max 2 per sector. Page shows AQEv2 run / Peer's published list toggle in his format + calibration line. His 21 Nov list + full method: `aqev2/archive/ev_finder/2026-11-21_published.json` (source: Gmail from spqueksuccesscentury@gmail.com, 26 Nov). **Engine is built in its own session "AQEv2 — EV Finder module", branch `claude/ev-finder`**; merge after its calibration report. |

## PM decisions that bind this section
- Stages are an **overlay** here (PM 30 Nov): stage column per sector ETF and group ETF; per theme: basket stage + share of members in Stage 2 and Stage 4; per leader row: the stock's stage, weeks in stage, Trend Template pass. Not a separate tab.
- One group engine (the themes engine); "near highs / off the floor" becomes a state column. The Valen groups code and top-5 lists are decommissioned.
- EV Finder: calculated by AQEv2 and displayed in the peer's format; his published list shown beside ours.

## Open items
1. Stage overlay columns (needs the stage engine port — coordinate with Market read, which owns the engine).
2. Merge `claude/ev-finder` once calibration is reported (spearman of raw rank, median abs error, label agreement, top-10 overlap).
3. Weekly EV Finder refresh (the peer runs Saturdays).

## Log
- 2026-11-30 — Section carried over from the VALEN desk (renamed AQEv2); theme engine vendored into `aqev2/engine`; EV Finder tab built; EV engine handed to its own session.
