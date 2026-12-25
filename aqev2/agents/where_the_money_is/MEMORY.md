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

### Where the money is, live (built 4 Dec, PM: watch it intraday on Triggers > Monitor)
- Module `aqev2/money_live.py` (section-owned; DATA only, the Triggers agent owns the card on the page).
  `build_ref()` runs in `build.py` (subprocess after the Entry Scanner, before the trigger book; no network, ~1 s) ->
  `dist/money_live_ref.json` + `.js` (`window.AQE_MONEY_REF`), COMMITTED (the GitHub job reads it from main).
  `run_live()` runs in `.github/workflows/triggers-monitor.yml` after "Check every trigger" (`continue-on-error`) ->
  `money_status.json` on branch `triggers-data`. Market-open only (monitor.market_phase + FMP holidays); writes nothing otherwise.
- Groups: market SPY/QQQ/IWM; 11 sector funds ranked by share above the 50-day (the Summary/Entry Scanner rule; 5 strong,
  1 middle, 5 weak); themes = top 8 + bottom 5 by the Summary score rs_1m + thrust (tie: 1-month return), each its
  5 largest members by market value from universe.json (off-list members by dollar volume), equal weight.
  NOTE: the Entry Scanner ranks themes by rs_1m then thrust (not the sum), so its top 5 differ (3 Dec: ES Lidar, Ad Tech,
  Payments, Autonomous Driving, Coal; Summary score Lidar, Quantum, Autonomous Driving, Fuel Cell, Cyber Security).
- Per symbol in the ref: prev_close, week_close (last close of the previous calendar week, for the next session), last 12 closes.
- Live: vs_open (quote open), vs_prev_close (quote previousClose, else ref close), vs_week; live_rank by day move within kind;
  rank_move = build rank among the watched (build_rank_watched) - live_rank; into/out_of = top/bottom 2 by vs_open within
  sectors and within themes if |move| >= 0.5%; changes on entering/leaving, today only, max 50. ~78 calls a run, ~27 s.
- Status: PARTIAL if any symbol unpriced or stale (quote dated another day), MISSING if over half, or no reference.
  A group needs half its members priced, else no reading + note. `ref_stale` when the desk was not rebuilt since yesterday's close.
- Tests: `aqev2/triggers/tests/test_money_live.py` (14).

### Short-term leadership and rotation (built 17 Dec, PM request; draft PR, PM merges)
- Module `aqev2/leadership.py` (section-owned) -> `dist/leadership.json` + `.js` (`window.AQE_LEAD`), COMMITTED. Run by
  `build.py` as a subprocess right after data.json is written (before the Daily Scan, so every later step can read it);
  `bundle.py` SCRIPTS carries `leadership.js`. No network, ~1 s.
- CONTRACT (Triggers and Dashboard agents build against it; keep the names): status/reason/as_of/built_at; sectors[]
  {etf,name,chg_1d,chg_3d,chg_5d,rank_3d,rank_5d,rank_long,rank_long_basis,rotation} (+ rank_1d, strong, above_50,
  assessment); themes[] {name,chg_1d,chg_3d,chg_5d,rank_3d,rank_5d} (+ rank_1d, n_names, leading), full 96;
  leaders_short (top 3 sectors on 5 sessions); leaders_short_themes (top 5); rotation {flag,text,rule,rising,fading}.
- rank_long = the strong-sector test order from data.json brief.sectors: passers of steps 1+2 first (test order),
  the rest by share above the 50-day. Refused (PARTIAL, loud) if data.json is from another close.
- Rule: rising = 5-day top 3 and outside long top 3; fading = long top 3 and outside 5-day top 5; FLAG = the long #1 is
  fading. "Any top-3 fading" fired ~94 of 120 sessions on a breadth-only rough check (noise); "#1 fading" ~33 of 120.
- Themes use `engine.themes._index` (the Theme leaders tab's equal-weight basket), so chg_5d = the tab's 1w return.
- Page: Summary (rotation line under the lede; 11-sector table after the strong-test panel) and Sectors (rotation line
  under the title; section 3 sectors; section 4 themes: top 10 + details with all 96). Columns put 5-day rank,
  longer rank and Move first so the comparison fits a phone.
- Tests: `aqev2/tests/test_money_leadership.py` (14).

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
0. Short-term leadership (17 Dec): the read is close-to-close; it cannot see an intraday rotation until the build after
   the close. If the PM wants it live, money_live.py could add a 3-day/5-day vs-live line (not built).
   Watch whether the flag rule (long #1 fading) fires at the right times over the next weeks; tune with the PM only.
1. Watch the first nightly build after merge (expect ~+7 s; see the 2 Dec log for the baseline counts).
2. Money Summary write-up under the PM writing rule after each daily note (market-brief skill); stages can now feed it.
3. Live money (4 Dec): first local market-hours runs OK; watch the first GitHub runs on `triggers-data` (money_status.json).
   Decide with the PM whether themes should follow the Entry Scanner's theme order instead of the Summary score (they differ).

## Log
- 2026-11-30 — Section carried over from the VALEN desk (renamed AQEv2); theme engine vendored into `aqev2/engine`; EV Finder tab built; EV engine handed to its own session.
- 2026-11-30 — Conductor: EV Finder split out as its own section; agent renamed `aqev2-where-the-money-is`. Everything v2 (PM): sector stage now from `market_v2.py` (weekly close vs 30-week average on the sector funds); theme focus dots, Longlist/Elder tags and rs_rank REMOVED (v1); `held` now from the Aegis journal.
- 2026-11-30 — Memory audit carried to the new path (facts above re-checked on main 6921a9e); stale docstrings fixed. PR #150 (frozen-at-28-Nov boxes) closed as superseded by everything-v2.

- 2026-12-01 — Conductor (PM: "a Query Module which helps me understand the top counters within a sector ... I was struggling to think of what fell under XLC, and where the movers are"): new tab **Sector drill-down** (`#sector-q`), builder `aqev2/sector_query.py` (runs in build.py after the scans) -> `dist/sector_query.js` (window.AQE_SECTORQ). Per sector fund: summary paragraph, the 10 largest by value (what drives the fund; weights are shares of the sector's value on our list, uncapped, so Alphabet shows ~49% of XLC), biggest risers/fallers this week, industries ranked by month, full member table (sortable; filters: industry, held / Daily Scan / chart scans / leading theme, above 50-day, trend template, search). Sectors tab links to it. Also carries each stock's 8 trend-template checks, used by the Daily Scan filter.
- 2026-12-02 — Stage overlay built (PM "Go"; conductor approved the build.py hook: never raise, None-with-reason, no data files committed). Verified on a fresh pull (prices to 1 Dec): full build 76 s, overlay ~7 s of it (groups 0.6 s, 1,407 stocks 5.3 s, themes 1.1 s). Group funds 154: 57 topping, 55 falling, 32 rising, 8 basing, 2 not read (under 35 weeks of history). Themes 96 all read: 50 falling, 23 topping, 18 rising, 5 basing. Leader rows 1,882: stage read on all but 12; template read on 1,331 (539 are below the $2B stock list, so no 12-month strength rank), 184 pass all eight. Industry rank, Theme leaders and Sector drill-down checked in Chromium, no console errors.
- 2026-12-04 — **Where the money is, live** (PM: monitor sectors and themes intraday vs the open, last close and last week, on
  Triggers > Monitor). Built the data side: `aqev2/money_live.py` (build_ref in build.py; run_live in the 5-minute GitHub job
  after the trigger check, continue-on-error, publishes money_status.json to `triggers-data`), ref files committed, 14 tests,
  README section. 3 Dec ref: 3 market funds, 11 sectors, 13 themes, 77 symbols = 78 FMP calls a run (with the holiday read).
  Branch `claude/money-live`, PR #177, merged by the PM (squash e0f5b246). The card on the page is the Triggers agent's.
  The Triggers agent then added a premarket phase to money_live.py (#178: 08:00-09:30 ET, mid of bid/ask vs the last close).
- 2026-12-04 — First real market-hours runs (22:36 and 22:42 SGT): 77 of 77 prices both times, 78 calls, ~27 s, status OK;
  the change log worked (Coal Coking left "out of", Argentina entered). Fixes on `claude/money-live-fix` (draft PR):
  "since the open" was written twice in each change line; with fewer than 13 baskets a theme could be picked as both strong
  and weak; a theme named like a sector gets " (theme)"; an FMP error reply reads as no price. 62 triggers tests pass.
- 2026-12-05 — PM: ONE definition of a strong sector (see SHARED.md). market_v2.sector_funnel builds it; data.json brief.sectors carries strong / strong_etfs / funnel / rows[].strength; assessment STRONG = passes the test, BROAD = half+ above the 50-day but not strong. Where the money is: Summary carries the strong line + rule above the breadth ranking (the ranking stays as participation). money_live: sector build_side strong = the test, weak = bottom 5.
- 2026-12-06 — PM "go on all 3": strong THEME = the Theme leaders tab's own leading flag (trending up, rs_1m >= 80) everywhere: Daily Scan chip (top-8 retired), Entry Scanner layer 2 (top-5 retired; weak = 5 lowest non-leading), Triggers gate and TrendScan evidence (funnel.top_themes), live money (every leading theme + 5 weakest; 115 calls a run on 4 Dec). 4 Dec close: 16 leading themes.
- 2026-12-06 — PM chose route b for industries with the rule: half the stocks above the 50-day AND average 6-month gain in the top 30% (3+ stocks). market_v2.industry_funnel -> data.json stock_industries. Daily Scan strong_group chip, Entry Scanner strong_group industries, Triggers gate fallback (funnel.strong_industries) all read it; top-8 chip and STRONG_IND_PCT retired. 4 Dec close: 127 industries, 85 pass breadth, 35 strong. Tests: test_strong_sector.py industry case; test_triggers gate test updated (an industry rank alone is not strong).
- 2026-12-10 — MONEY FLOW MAP PROTOTYPE (PM liked the "mission control" dashboards people build with Claude; agreed placement: money-flow map on Where the money is, module board on Triggers, AIC committee view, Dashboard top strip; "session replay maybe no point"; "ok to prototype"). Standalone private artifact, NOT the desk (the desk stays frozen during the 10-23 Dec pilot): slug `97ddf0c2-e520-4b15-a713-c512b2aacec1`, https://claude.ai/artifact/KkghGe4TzLYqMj6Q1MATmz. Radial map: S&P 500 hub, 11 sector funds + 4 special-watch baskets (Gambling, Gambling Online, Advertising Technology, Cyber Security) on one ring; line weight and dot traffic = points vs the S&P 500 over the window (dots out = beating, in = lagging); node size = share above the 50-day; gold ring = the desk's strong-sector test; windows last session / this week (sectors: since Friday's close, as data.json rows; baskets: 5 sessions, compared with SPY over 5) / 1 month / 3 months; tap a node for the three test steps, returns vs S&P, top industries this week, RS leaders (armed tag from shortlist + pilot list). Data embedded from the 9 Dec build. Desk version (after the 24 Dec pilot review, PM to approve): read money_status.json live every 5 minutes; same rule that every animation encodes a number; desk palette; reduce-motion.

## 10 Dec 2026: Mission control (full build, separate artifact)
- PM: "implement the full feature not simple shit" after the Money flow map prototype. Built **AQEv2 Mission control**:
  slug `d183b804-e29d-4ba6-aed3-01170188fe99`, https://claude.ai/artifact/SsZZHzH4ZKmcxmzavTf5aY. Separate from the desk
  (desk frozen through the 10-23 Dec pilot).
- Builder `aqev2/mission/build.py` -> `aqev2/dist/mission/data.json`; page `aqev2/dist/mission/index.html` (canvas FUI:
  rotating sphere hub, bezier links with glowing pulses). Views: Money flow (sectors + 4 watched groups vs the S&P,
  windows last session / this week / 1m / 3m, plus "Today, live" when money_status is read), Signal engines (module ->
  monitor, confirmed vs wrong-if per module, tiers, event feed), Committee (7 voices around a name, QA challenges and replies,
  picks grid). HUD strip: call, S&P, breadth, fear and greed, paper book, armed alerts, committee counts.
- Week convention: sector 1w is week-to-date, so SPY 1w uses the same sessions; theme baskets 1w = 5 sessions vs spy5.
- Live: GitHub connector reads triggers-data every 5 minutes (declared capability get_file_contents only). Refreshed by the
  11:07 follow-up (RUNBOOK section 10).
- 2026-12-17 — SHORT-TERM LEADERSHIP (PM 17 Dec 23:46 SGT, fix 1 of 3: the desk ranked Health Care #1 while money rotated
  into tech, chips and cyber; every trigger GO that night was Health Care and most faded). Built `aqev2/leadership.py`,
  build.py hook, bundle list, page (Summary + Sectors), README section, 14 tests. Branch `claude/money-short-term-leadership`,
  draft PR (PM merges). 16 Dec close read: 5-day leaders Real Estate (-1.0%), Communication (-2.3%), Technology (-2.7%);
  Health Care first on the longer rank but 7th on 5 days (-4.1%) -> rotation ON; every sector down over 5 days.
  Technology was the best on the last day (+3.0%). Top themes on 5 days: Argentina, China EV, Data Storage, Optical
  Network Infra, Semis AI. The PM's 3-day numbers (SMH +10.4%, XLK +6.2%) include 17 Dec's session, not in the panel yet.
  Pre-existing failure on main, not ours: triggers test_book_buy_levels_come_from_two_places...

## 25 Dec 2026: Mission control folded into the desk (PM: "Fold it into the desk as planned")
- Separate artifact `d183b804-...` retired (runbook section 10 no longer publishes it; `aqev2/dist/mission/` removed from git).
- Desk tabs: Money flow (`#money-flow`, this section), Signal engines (`#trig-engines`, Triggers), Committee board (`#aic-board`, AIC),
  status strip on the Dashboard (`mcHud`). One canvas engine in index.html (`MC`, `mc*` functions, block "MISSION CONTROL ON THE DESK").
- `aqev2/mission/build.py` now writes `dist/mission.js` (window.AQE_MISSION: breadth, armed counts at build, flow, engines levels/record);
  build.py runs it after the trigger book; bundle.py packs it; the SHARED publish list has it. Live reads reuse TRM (money) and TRS (monitor).
- Committee board reads AQE_AIC directly (every name keeps its cases). The strip uses dshBook (paper P&L = the risk card) and trArmCur
  (armed = the Shortlist card): fixes the 16 Dec preview mismatch (+2.07R vs +0.3R).
- Map labels fall back to their short forms when they would run off the canvas (measured). Stage grid 2fr:1fr; side panel grows, no clip.
- First mission.js committed from the 24 Dec Mission control data (the cloud has no price file); the next build replaces it.
- Open: the PM merges (new feature). Republish the pinned desk after the merge.
