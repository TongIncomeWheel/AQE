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

## PM decisions that bind this section
- Stages are an **overlay** here (PM 30 Nov): stage column per sector ETF and group ETF; per theme: basket stage + share of members in Stage 2 and Stage 4; per leader row: the stock's stage, weeks in stage, Trend Template pass. Not a separate tab.
- One group engine (the themes engine); "near highs / off the floor" becomes a state column. The Valen groups code and top-5 lists are decommissioned.

## Open items
1. Stage overlay: sectors done (v2 stage, 30 Nov). Next: group funds, themes (basket stage + share of members rising/falling) and leader rows, using `market_v2.stage()` on any ticker in the price file.

## Log
- 2026-11-30 — Section carried over from the VALEN desk (renamed AQEv2); theme engine vendored into `aqev2/engine`; EV Finder tab built; EV engine handed to its own session.
- 2026-11-30 — Conductor: EV Finder split out as its own section; agent renamed `aqev2-where-the-money-is`. Everything v2 (PM): sector stage now from `market_v2.py` (weekly close vs 30-week average on the sector funds); theme focus dots, Longlist/Elder tags and rs_rank REMOVED (v1); `held` now from the Aegis journal.

- 2026-12-01 — Conductor (PM: "a Query Module which helps me understand the top counters within a sector ... I was struggling to think of what fell under XLC, and where the movers are"): new tab **Sector drill-down** (`#sector-q`), builder `aqev2/sector_query.py` (runs in build.py after the scans) -> `dist/sector_query.js` (window.AQE_SECTORQ). Per sector fund: summary paragraph, the 10 largest by value (what drives the fund; weights are shares of the sector's value on our list, uncapped, so Alphabet shows ~49% of XLC), biggest risers/fallers this week, industries ranked by month, full member table (sortable; filters: industry, held / Daily Scan / chart scans / leading theme, above 50-day, trend template, search). Sectors tab links to it. Also carries each stock's 8 trend-template checks, used by the Daily Scan filter.
