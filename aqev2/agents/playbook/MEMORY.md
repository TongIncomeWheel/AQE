# Playbook & model book — agent memory (`aqev2-playbook`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Playbook, Model book, Daily Scan (+ Top picks)**
(left-rail group "Playbook & model book"). The Journal tab sits next door but is hidden by the PM.

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Playbook (`#playbook`) | `build.py` `build_playbook` + page `playbook()` | v1 carried over: six layers with today's answer (weather, themes, leaders, catalyst, setup, risk), position-from-stop calculator (account default $62,000 hard-coded in the page, 1R from `aegis_fund.md` = $620; inputs kept in the browser under `aqe.calc`), funnel, entries with a valid bracket (click fills the calculator), searchable no-buy list. 28 Nov data: 3 of 8 weather checks, 18 themes leading, 227 strong names, 1 ready / 2 watch, 41 valid brackets of 136, 192 on the no-buy list. Due a rebuild. |
| Model book (`#model-book`) | `build.py` `build_model_book` + page `modelBook()` | v1: every live house setup (VCP, high tight flag, undercut and rally, episodic pivot) plus risk warnings, FAILED shapes dropped; card per name with a 120-session candle chart (bars from the v2 panel), pivot/stop lines, checklist, filters by setup and status; notes kept in the browser (`aqe.notes`). 28 Nov: 21 entries from 145 names graded. Due a rebuild (spec `aqev2/design/model_book/spec.md`: a "Your Book" personal setup library). |
| Daily Scan | `aqev2/scan.py`, `aqev2/scan_spec.py`, `aqev2/engine/aqe_fields.py` | **In progress (conductor, 30 Nov).** The AQEv2 scan from the "AQE Backtest and Scoring Review" session (approved by the PM 30 Nov): eligible → movers (ATR ≥ 4%) → set-ups Retrace / Momentum high / Flush / Coil with grades → weak-name removals → 12-rank ladder with FROZEN odds (chance of +15% / −10% within 20 sessions, typical best rise / worst dip). Indicator and set-up code = the review's reference scan, line for line; the three AQE fields (`rs_spy_score_v2`, `accum_score_v2`, `fip_quality_v2`), the bullish divergence count and the 30-week slope are ported VERBATIM from v1. Output `dist/scan.json` + `archive/scan/<date>.json`. **Not on the page yet**: no Daily Scan tab in `index.html` (`VIEWS` has none) and no `dist/scan.js` exists, although SHARED.md lists `scan.js` in the publish set. Latest `scan.json`: session 27 Nov, 58 rows, 12-rank ladder, `fields_missing: 40` (check what that means at hand-over). 27 Nov: 1,874 eligible, 744 movers, 58 on the scan (11 Main, 47 Watch), 3 removed. 18 Nov: 83 names vs the review's 78 sample (different universe: ours 1,957 stocks over $2B vs the research 1,618). |

## Where the data comes from (corrected 30 Nov after reading the code)
- Playbook and Model book do **not** read the v2 feed for their logic. They read v1's FROZEN files:
  `aegis/output/aqe_valen_dashboard.json` (weather, selection/no-buy/funnel, execution/brackets, house setups
  and grades) and `aegis/output/aqe_daily_export.json` (sector, stage, days to earnings). Only the chart bars
  come from `aqev2/data/panel_daily.parquet`. v1 is retired and its pipeline is off, so these files stop at
  **28 Nov 2026** and both tabs go stale from here with no warning on the page (the page shows no as-of date
  for either tab, and the footer still says "AQE's own nightly outputs"). Breaks the "missing source is LOUD" rule.
- Design specs (`aqev2/design/playbook/spec.md`, `model_book/spec.md`) describe a reference product's layout:
  structure only, never its text or branding.

## PM decisions that bind this section
- AQEv2 scan **replaces** the old lists (PM 30 Nov). Odds are frozen; re-measure yearly; never tune in between.
- The PM wants **recommended Top picks for the day**: apply the Market read (Weather), Where the money is (themes, industry, EV Finder) and the Playbook (no-buy list) to the scan. First cut is ours; the PM steers after.
- Setups belong in the Model book, not the briefs.
- Entry (review session): buy the next open; a 2%+ gap up worsens the odds, opening lower improves them; no close above the signal-day high within 5 days = set-up probably failed (untested as an exit rule).

## Open items
1. Acceptance test vs the review's `AQEv2_sample_scan_2026-11-18.csv` (pack requested from the review session on branch `claude/aqev2-pack`; the review session waits for the PM's word in that session).
2. Top-picks intelligence layer + Daily Scan tab.
3. Playbook rebuild (six layers as a checklist; layer 1 = the one Weather reading; Setups today move here), then Model book rebuild.
4. Testing-scenarios module (scope to be set with the PM).
5. Staleness: until the rebuilds land, Playbook and Model book must say loudly that they run on v1's last file (28 Nov). Fix belongs in the rebuild or a small `build.py` change via the conductor.
6. Held book module (positions, stop distance, R multiple, stage, exit line) — when the PM asks.

## Log
- 2026-11-30 — Playbook/Model book carried over (v1); Daily Scan engine built (WIP); Journal hidden by the PM.
- 2026-11-30 — Memory checked against the code: added the true data sources (v1 frozen files, stale from 28 Nov), page function names, browser-stored state, today's counts, and that the Daily Scan has no tab or `scan.js` yet. No code changed.
