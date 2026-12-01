# Daily Scan — agent memory (`aqev2-daily-scan`)

Read `aqev2/agents/SHARED.md` first. Owns the **Daily Scan** section (left rail): the scan module `aqev2/daily_scan/`,
the plain reason line on every stock, and Top picks (the playbook overlay on the scan). Handed over by the
conductor 30 Nov. Renamed from "Playbook & model book" 30 Nov: the v1 Playbook and Model book tabs were REMOVED
(PM: "drop anything v1"); a v2 Model book comes back only if the PM asks.

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Daily Scan | `aqev2/daily_scan/` (module: scan.py, scan_spec.py, aqe_fields.py, picks.py, pack/, research/, archive/) | **Live (30 Nov), on main.** The AQEv2 scan from the "AQE Backtest and Scoring Review" session (approved by the PM 30 Nov): eligible → movers (ATR ≥ 4%) → set-ups Retrace / Momentum high / Flush / Coil with grades → weak-name removals → 12-rank ladder with FROZEN odds (chance of +15% / −10% within 20 sessions, typical best rise / worst dip). Indicator and set-up code = the review's reference scan, line for line; the three AQE fields (`rs_spy_score_v2`, `accum_score_v2`, `fip_quality_v2`), the bullish divergence count and the 30-week slope are ported VERBATIM from v1. Output `dist/scan.json` + `daily_scan/archive/<date>.json`. Runs inside build.py (after data.json and ev_finder.js) and via `run_daily_scan.bat`. 27 Nov: 1,874 eligible, 744 movers, 58 on the scan (11 Main, 47 Watch), 3 removed. 18 Nov: 83 names vs the review's 78 sample (different universe: ours 1,957 stocks over $2B vs the research 1,618). |
| Playbook (entry overlay) | `daily_scan/playbook.py`, called by scan.py → `scan.json.playbook`; page `playbookPanel()` | PM 30 Nov: "AQEv2 is the scan, playbook is the entry overlay". Six entry rules, all from the review (next open; skip a 2%+ gap up; 1%+ gap down is better; optional limit 1 ATR below; stop 1.2 ATR = 1R; 5-day set-up check). Per Main name: skip-above / better-below / limit / stop / 1R per share / shares at the PM's $620 1R (arithmetic only) / +15% and 2R lines / check level. Sector + theme strength view per name (sector: breadth STRONG + v2 stage rising = Strong; theme: leading basket = Strong); a VIEW, never moves a name. 'Signals from the last 5 scans' table: Waiting / Confirmed / Failed / Stopped. 27 Nov: strong sectors Health Care, Staples; 84 recent signals, 35 confirmed, 30 stopped (the 20 Nov sell-off). |
| Reason per stock | `daily_scan/scan.py::reason()` | One plain sentence per row (PM 30 Nov): why the stock is on the scan at its rank, from the same readings the rules use. Shown under the set-up on the scan and on Top picks. |
| Chart scans (weekly) | `aqev2/chart_scans/` (spec, engine, fundamentals, run, research/measure.py, odds.json, archive/); page `chartScans()` tab `#chart-scans` | **Built 1 Dec 2026** (PM: "build these ourselves... execute"; weekly run). 15 scans from the PM's chart-post ideas, all our own words and code: leader at 50-week, anchored-VWAP first test, Stage 2 re-entry, downtrend-line break, triangles/wedges daily + weekly, thin-volume zone, weekly squeeze at 50-week, weekly bullish divergence, trend template, quarter top 10%, RS 30-day high, floor broken (risk; held names first + held-near-floor panel), P/E at own 3-year low (FMP quarterly statements, P/E = close / TTM EPS by filing date), revenue acceleration. Point-in-time engine shared by the live run and measure.py. Past record per scan: +15% / -10% within 60 sessions from next open vs every stock same dates; verdict held/mixed/none/worse/few (a year counts with 13+ measured weeks). Runs in build.py when due (Friday close or >7 days); `run_weekly_scan.bat` forces. Filters (PM: lists long, so filter by theme/sector): sector, theme, industry, leading theme, 12-month strength, pattern, status, past record, kind, chart, held, also on Daily Scan, search. Charts drawn lazily. Daily Scan cards show "Also on this week's chart scans". |

## Checked facts (memory audit, 30 Nov; carried over from the old Playbook memory)
- `scan.json` `fields_missing` = movers with no `fip_quality_v2` reading (`scan.py` ~line 277). 27 Nov: 40 of 744 movers (5%).
  The scan marks itself PARTIAL only above 20%, so today's run reads OK; the page does not show the 40. A missing reading
  never counts as a pass (spec section 7). Worth one plain line on the scan tab if the PM wants it.
- Lesson from the removed v1 tabs: anything that reads a file which no longer refreshes must say so on the page
  (as-of date + warning). The v1 tabs ran silently on v1's last file (28 Nov) until the fix in PR #148 (closed unmerged,
  superseded when the tabs were removed).

## PM decisions that bind this section
- AQEv2 scan **replaces** the old lists (PM 30 Nov). Odds are frozen; re-measure yearly; never tune in between.
- The PM wants **recommended Top picks for the day**: apply the Market read, Where the money is (themes, industry, EV Finder as context) and the playbook rules to the scan. First cut is ours; the PM steers after.
- Setups belong on the Daily Scan, not the briefs. Playbook = an overlay on the AQEv2 list (PM 30 Nov), never a separate v1 tab.
- Everything is v2 (PM 30 Nov): no v1 inputs anywhere.
- Entry (review session): buy the next open; a 2%+ gap up worsens the odds, opening lower improves them; no close above the signal-day high within 5 days = set-up probably failed (untested as an exit rule).

## Open items
1. Top picks first cut LIVE (30 Nov); awaiting PM steer. Candidates not yet used: 5-day "set-up failed" check on repeat names; intraday entry trigger test on hourly bars (review session has ~1,600 stocks of hourly history); "new today" needs one archived scan per session (archive backfilled 19-27 Nov).
2. Playbook overlay BUILT (conductor, 30 Nov, `daily_scan/playbook.py`). Found on review: "Signals from the last 5 scans" scores
   names the rules say to SKIP (opened 2%+ higher) as if bought. 27 Nov: 62 of 84 signals were skips, incl. 29 of the 30 "hit the
   1R stop" (mostly the 20 Nov gap-up-and-reverse day). Taken entries only: 22 signals, 13 confirmed, 1 failed, 1 stopped, 7 waiting.
   FIXED by the conductor on main 93d2735 ("Skipped" state; summary counts taken entries only; verified). Next: a v2 Model book if he wants it.
3. Testing-scenarios module (scope to be set with the PM).
4. Held book module (positions, stop distance, R multiple, stage, exit line) — when the PM asks.

## Top picks (v1 of the layer, 30 Nov) — aqev2/daily_scan/picks.py, called by scan.py
- Backdrop from our own breadth: washout (<30% above 40-day, or <25% above 50-day in last 10 sessions) / constructive (SPY > 200-day AND >=50% above 50-day) / mixed. Research: aqev2/daily_scan/research/backdrop_odds.py -> daily_scan/pack/backdrop_odds.json (Feb 2024-Oct 2026, today's list).
- Findings: washout lifts Flush (67/45 vs 49/48, 3 of 3 yrs) and Retrace Ready (52/52, 3/3); hurts Coil (21/67) and Momentum high Ready (38/57, 2/2). Mixed hurts Flush (38/53, 3/3), Retrace Building, MH Watch/Building. Constructive: MH best by vs-SPY; no dependable odds shift.
- Rule: shift a rank's frozen ladder odds by its group's backdrop move ONLY if the move went the same way every year; pick = adjusted rise15 > drop10; order by gap, rank, divergences.
- Where the money is = context only (theme basket dot, EV Finder label): industry rank thirds did not lift these set-ups over 3 years (review: sector no edge; bottom-third leaders slightly better).
- 27 Nov (mixed, SPY 0.7% below 200-day, 55% above 50-day): 1 pick ABCL (Retrace Ready + div/accum, 56/49). Flush Building names fall to 39/57.
- Desk Weather word shown beside the backdrop; the backdrop is a breadth reading for the scan, not a second Weather.

## Chart scans: first measurement (1 Dec 2026, window Dec 2024 to Oct 2026, 98 weeks, ~178k stock-weeks)
- Base (any stock, 60 sessions): +15% 43%, -10% 49%. Verdicts (full fundamentals): HELD weekly triangles (+3.3) and floor broken (+10.6); MIXED leader 50w (-3.7), stage 2 (+2.3), quarter top 10% (+3.7), value at own low (+2.6); NONE (|gap|<2, checked first) AVWAP, daily triangles, squeeze, weekly divergence, trend template, revenue accel; WORSE trendline break (-4.0), RS 30-day high (-3.5), thin-volume zone (-3.2).
- Held every year: weekly triangles (~+3 pts, incl. broke-down: mean reversion) and FLOOR BROKEN (+12 pts 2025, +7 pts 2026): breaks bounced more than they fell. Shown with a reading note (spec.READ_NOTE) so the risk list is not read as a sell signal.
- Rules were NOT retuned after seeing these numbers (frozen; re-measure yearly). Only verdict definitions were fixed: a year counts with 13+ measured weeks (Dec 2024 had 3); |overall gap| < 2 pts = no edge, checked first.

## Log
- 2026-11-30 — Playbook/Model book carried over (v1); Daily Scan engine built (WIP); Journal hidden by the PM.
- 2026-11-30 — Top picks layer built and published (backdrop research + picks.py + panel); review transcript fully read (notes in session scratch).
- 2026-11-30 — PM: scan segregated as its own module `aqev2/daily_scan/` and pushed to main with EV Finder; build.py now runs it.
- 2026-11-30 — Conductor: v1 Playbook and Model book tabs removed (PM: everything v2); section renamed Daily Scan (`aqev2-daily-scan`); reason line added for every stock.
- 2026-11-30 — Conductor: Playbook entry overlay built on the scan (playbook.py + panel + strength chip on every scan row).
- 2026-11-30 — PR #148 (memory audit + frozen-source warning on the v1 tabs) closed as superseded: the tabs are gone. Carried over the still-true findings (fields_missing meaning, the stale-file lesson); open items renumbered. Branch `claude/aqev2-playbook` brought level with main first.
- 2026-11-30 — Flagged that the last-5-scans table scored skipped gap-ups as entries; conductor fixed it (93d2735), output verified: 84 signals, 62 skipped, 22 taken (13 confirmed, 7 waiting, 1 failed, 1 stopped).
- 2026-11-30 — Conductor (PM: 'clean it up; the lookback matters, esp for watch tickers'): playbook signals table shows only LIVE signals (Waiting) by default, settled ones (confirmed/failed/stopped/skipped) collapsed; new `_history()` gives every scan row its list+rank over the last 5 scans plus today and what changed (new / moved up / promoted to Main / same rank N scans / down), shown next to the ticker on Main and Watch.
- 2026-11-30 — Reviewed `_history()` (cdada7d): "Same rank, N scans running" counts days ON THE SCAN, not days at the same rank. GDS (2,2,6,2,6,6) and IOVA (Watch 10, Main 2, Main 6, Watch 10 x3) both read "Same rank, 6 scans running", hiding the ladder moves the PM asked to see. Flagged to the conductor with a fix (same-rank streak counted separately; say when a name was on Main within the window). Also noted: several Main names flip rank 2 <-> 6 day to day (CAI, SNEX, CLMT, GDS); worth a look at what drives it.
- 2026-11-30 — Lookback fix landed (conductor, ca0b763): `same_rank_streak` beside `scans_running`, "Same rank N scans (on the scan M)", Watch names say when they were on Main; legend for the rank 2<->6 Flush Ready/Building flip. Verified (GDS 2/6, IOVA 3/6 + Main on 23 Nov). `playbook.py` is now ours outright: the conductor will tell us before editing it.
- 2026-12-01 — Conductor (PM: charts instead of a simple list): scan.json gains `charts` (last 100 sessions per name: OHLC, volume, 20/50/200-day averages, via scan.charts()); the page shows a chart card per name (Main: big, with the playbook levels drawn: check, stop 1R, +15%, 2R, limit; Watch: smaller), reason, look-back and odds on each card. Charts/Table toggle (stored in the browser); Table keeps the full columns. Formula unchanged: the review's frozen rules and odds.
- 2026-12-01 — Checked the charts (c3cd0cb) on the 30 Nov session (56 names: 10 Main, 46 Watch): every row has a chart, the drawn levels match playbook.plans, page renders with no console errors, scan.js 493 KB. Nit: on tight-range names the right-edge labels crowd (IOVA: 2R/+15%/check/close/limit/stop within ~1.7 points) and the unlabeled close price reads like a level. Resolved: 73d270f labels the close; labels stack at 11px minimum (IOVA checked, legible).
- 2026-12-01 — Conductor (PM: 'charts top, list 2nd, make filters available'): Daily Scan tab order is now headline + Top-pick sentence → filter bar → charts (Main, Watch) → the list (same names, every column) → Top picks panel → Playbook → ladder. Filters (list, set-up family, sector-and-theme strength, sector, look-back change, search, Top picks only) drive both charts and list; kept in the browser (`scan-f`). Charts/Table toggle removed.
- 2026-12-01 — Chart scans (weekly) module built and measured (see section above); PM asked for theme/sector filters mid-build: done.
- 2026-12-01 — PM asked how trendlines are found and how far back trendline / VWAP / volume gap look. Added: `touches` + `anchor_kind` on hits, a touches filter on the page, sub-group records (trendline by touches, VWAP by anchor, triangles by status) and look-back variants measured but never used live (spec.VARIANTS: trendline 100/250 vs 150 used; volume gap 126/504 vs 252 used), plus spec.LOOKBACK_WHY shown under each scan. Results: more touches does not rescue trendline breaks (2: -5.0, 3: -2.8, 4+: -3.5 pts); trendline look-back 100/150/250 all worse (-2.9/-4.0/-3.3); VWAP anchors all ~0 (gap -1.7, 52w -0.3, 3y -0.5); volume gap 126: +1.5 (none), 252: -3.2, 504: -12.1. No live rule changed; any change needs PM approval at the yearly re-measure.
