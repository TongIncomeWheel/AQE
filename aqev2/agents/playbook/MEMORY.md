# Playbook & model book — agent memory (`aqev2-playbook`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Playbook, Model book, Daily Scan (+ Top picks)**
(left-rail group "Playbook & model book"). The Journal tab sits next door but is hidden by the PM.

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Playbook (`#playbook`) | `build.py` `build_playbook` + page | v1 carried over: six layers with today's answer, size calculator (arithmetic on 1R from `aegis_fund.md`), valid-bracket entries, no-buy list. Due a rebuild. |
| Model book (`#model-book`) | `build.py` + page | v1: every live house setup with chart, pivot/stop and checklist; notes in the browser. Due a rebuild (spec `aqev2/design/model_book/spec.md`). |
| Daily Scan | `aqev2/daily_scan/` (module: scan.py, scan_spec.py, aqe_fields.py, picks.py, pack/, research/, archive/) | **Live (30 Nov), on main.** The AQEv2 scan from the "AQE Backtest and Scoring Review" session (approved by the PM 30 Nov): eligible → movers (ATR ≥ 4%) → set-ups Retrace / Momentum high / Flush / Coil with grades → weak-name removals → 12-rank ladder with FROZEN odds (chance of +15% / −10% within 20 sessions, typical best rise / worst dip). Indicator and set-up code = the review's reference scan, line for line; the three AQE fields (`rs_spy_score_v2`, `accum_score_v2`, `fip_quality_v2`), the bullish divergence count and the 30-week slope are ported VERBATIM from v1. Output `dist/scan.json` + `daily_scan/archive/<date>.json`. Runs inside build.py (after data.json and ev_finder.js) and via `run_daily_scan.bat`. 27 Nov: 1,874 eligible, 744 movers, 58 on the scan (11 Main, 47 Watch), 3 removed. 18 Nov: 83 names vs the review's 78 sample (different universe: ours 1,957 stocks over $2B vs the research 1,618). |

## PM decisions that bind this section
- AQEv2 scan **replaces** the old lists (PM 30 Nov). Odds are frozen; re-measure yearly; never tune in between.
- The PM wants **recommended Top picks for the day**: apply the Market read (Weather), Where the money is (themes, industry, EV Finder) and the Playbook (no-buy list) to the scan. First cut is ours; the PM steers after.
- Setups belong in the Model book, not the briefs.
- Entry (review session): buy the next open; a 2%+ gap up worsens the odds, opening lower improves them; no close above the signal-day high within 5 days = set-up probably failed (untested as an exit rule).

## Open items
1. Top picks first cut LIVE (30 Nov); awaiting PM steer. Candidates not yet used: 5-day "set-up failed" check on repeat names; intraday entry trigger test on hourly bars (review session has ~1,600 stocks of hourly history); "new today" needs one archived scan per session (archive backfilled 19-27 Nov).
3. Playbook rebuild (six layers as a checklist; layer 1 = the one Weather reading; Setups today move here), then Model book rebuild.
4. Testing-scenarios module (scope to be set with the PM).
5. Held book module (positions, stop distance, R multiple, stage, exit line) — when the PM asks.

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
