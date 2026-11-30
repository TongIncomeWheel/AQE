# Playbook & model book — agent memory (`aqev2-playbook`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Playbook, Model book, Daily Scan (+ Top picks)**
(left-rail group "Playbook & model book"). The Journal tab sits next door but is hidden by the PM.

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Playbook (`#playbook`) | `build.py` `build_playbook` + page `playbook()` | v1 carried over: six layers with today's answer (weather, themes, leaders, catalyst, setup, risk), position-from-stop calculator (account default $62,000 hard-coded in the page, 1R from `aegis_fund.md` = $620; inputs kept in the browser under `aqe.calc`), funnel, entries with a valid bracket (click fills the calculator), searchable no-buy list. 28 Nov data: 3 of 8 weather checks, 18 themes leading, 227 strong names, 1 ready / 2 watch, 41 valid brackets of 136, 192 on the no-buy list. Due a rebuild. |
| Model book (`#model-book`) | `build.py` `build_model_book` + page `modelBook()` | v1: every live house setup (VCP, high tight flag, undercut and rally, episodic pivot) plus risk warnings, FAILED shapes dropped; card per name with a 120-session candle chart (bars from the v2 panel), pivot/stop lines, checklist, filters by setup and status; notes kept in the browser (`aqe.notes`). 28 Nov: 21 entries from 145 names graded. Due a rebuild (spec `aqev2/design/model_book/spec.md`: a "Your Book" personal setup library). |
| Daily Scan | `aqev2/daily_scan/` (module: scan.py, scan_spec.py, aqe_fields.py, picks.py, pack/, research/, archive/) | **Live (30 Nov), on main. HANDED OVER to this agent 30 Nov (conductor, PM decision): the whole module `aqev2/daily_scan/` is ours; read `daily_scan/README.md` first; the odds ladder stays frozen.** The AQEv2 scan from the "AQE Backtest and Scoring Review" session (approved by the PM 30 Nov): eligible → movers (ATR ≥ 4%) → set-ups Retrace / Momentum high / Flush / Coil with grades → weak-name removals → 12-rank ladder with FROZEN odds (chance of +15% / −10% within 20 sessions, typical best rise / worst dip). Indicator and set-up code = the review's reference scan, line for line; the three AQE fields (`rs_spy_score_v2`, `accum_score_v2`, `fip_quality_v2`), the bullish divergence count and the 30-week slope are ported VERBATIM from v1. Output `dist/scan.json` + `daily_scan/archive/<date>.json`. Runs inside build.py (after data.json and ev_finder.js) and via `run_daily_scan.bat`. 27 Nov: 1,874 eligible, 744 movers, 58 on the scan (11 Main, 47 Watch), 3 removed. 18 Nov: 83 names vs the review's 78 sample (different universe: ours 1,957 stocks over $2B vs the research 1,618). |

## Where the data comes from (corrected 30 Nov after reading the code)
- Playbook and Model book do **not** read the v2 feed for their logic. They read v1's FROZEN files:
  `aegis/output/aqe_valen_dashboard.json` (weather, selection/no-buy/funnel, execution/brackets, house setups
  and grades) and `aegis/output/aqe_daily_export.json` (sector, stage, days to earnings). Only the chart bars
  come from `aqev2/data/panel_daily.parquet`. (The Daily Scan, by contrast, runs on the v2 feed.) v1 is retired and its pipeline is off, so these files stop at
  **28 Nov 2026** and both tabs go stale from here with no warning on the page (the page shows no as-of date
  for either tab, and the footer still said "AQE's own nightly outputs"). FIXED 30 Nov: each record now carries a `source` block
  (`build.py` `_v1_source`: run date, US close, prices-to, trading days behind) and the page shows an as-of line + a
  red warning box on both tabs (`v1box()` in index.html); footer, rail note and Playbook intro corrected.
- Design specs (`aqev2/design/playbook/spec.md`, `model_book/spec.md`) describe a reference product's layout:
  structure only, never its text or branding.

## PM decisions that bind this section
- AQEv2 scan **replaces** the old lists (PM 30 Nov). Odds are frozen; re-measure yearly; never tune in between.
- The PM wants **recommended Top picks for the day**: apply the Market read (Weather), Where the money is (themes, industry, EV Finder) and the Playbook (no-buy list) to the scan. First cut is ours; the PM steers after.
- Setups belong in the Model book, not the briefs.
- Entry (review session): buy the next open; a 2%+ gap up worsens the odds, opening lower improves them; no close above the signal-day high within 5 days = set-up probably failed (untested as an exit rule).

## Open items
1. Top picks first cut LIVE (30 Nov); awaiting PM steer. Candidates not yet used: 5-day "set-up failed" check on repeat names; intraday entry trigger test on hourly bars (review session has ~1,600 stocks of hourly history); "new today" needs one archived scan per session (archive backfilled 19-27 Nov).
2. Playbook rebuild (six layers as a checklist; layer 1 = the one Weather reading; Setups today move here), then Model book rebuild.
3. Testing-scenarios module (scope to be set with the PM).
4. Held book module (positions, stop distance, R multiple, stage, exit line) — when the PM asks.

## Top picks (v1 of the layer, 30 Nov) — aqev2/daily_scan/picks.py, called by scan.py
- Backdrop from our own breadth: washout (<30% above 40-day, or <25% above 50-day in last 10 sessions) / constructive (SPY > 200-day AND >=50% above 50-day) / mixed. Research: aqev2/daily_scan/research/backdrop_odds.py -> daily_scan/pack/backdrop_odds.json (Feb 2024-Oct 2026, today's list).
- Findings: washout lifts Flush (67/45 vs 49/48, 3 of 3 yrs) and Retrace Ready (52/52, 3/3); hurts Coil (21/67) and Momentum high Ready (38/57, 2/2). Mixed hurts Flush (38/53, 3/3), Retrace Building, MH Watch/Building. Constructive: MH best by vs-SPY; no dependable odds shift.
- Rule: shift a rank's frozen ladder odds by its group's backdrop move ONLY if the move went the same way every year; pick = adjusted rise15 > drop10; order by gap, rank, divergences.
- Where the money is = context only (theme basket dot, EV Finder label): industry rank thirds did not lift these set-ups over 3 years (review: sector no edge; bottom-third leaders slightly better).
- 27 Nov (mixed, SPY 0.7% below 200-day, 55% above 50-day): 1 pick ABCL (Retrace Ready + div/accum, 56/49). Flush Building names fall to 39/57.
- Desk Weather word shown beside the backdrop; the backdrop is a breadth reading for the scan, not a second Weather.

## Log
- 2026-11-30 — Playbook/Model book carried over (v1); Daily Scan engine built (WIP); Journal hidden by the PM.
- 2026-11-30 — Top picks layer built and published (backdrop research + picks.py + panel); review transcript fully read (notes in session scratch).
- 2026-11-30 — PM: scan segregated as its own module `aqev2/daily_scan/` and pushed to main with EV Finder; build.py now runs it.
- 2026-11-30 — Memory checked against the code: added the true data sources (v1 frozen files, stale from 28 Nov), page function names, browser-stored state, today's counts, and that the Daily Scan has no tab or `scan.js` yet. No code changed.
- 2026-11-30 — Merged main into `claude/aqev2-playbook` (PR #148 conflict): kept main's Daily Scan row (module `aqev2/daily_scan/`, tab + `scan.js` now live) and this branch's corrected Playbook/Model book rows and data-source section; dropped the now-stale "scan not on the page" note.
- 2026-11-30 — Conductor relayed PM decisions: Daily Scan handed over; GO on the staleness fix; writing rule binds our tabs (SHARED.md). Built the fix: `build.py` `_v1_source` + `source` on playbook/model_book; `index.html` `v1box()` (as-of line + warning naming the frozen file, trading days behind, what changes it), footer/rail note/Playbook intro corrected. data.json/data.js patched in place with the same function (no price file in this container; data otherwise identical). node --check OK, both tabs viewed in a browser, no console errors. Not republished (conductor publishes).
