# Playbook & model book — agent memory (`aqev2-playbook`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Playbook, Model book, Daily Scan (+ Top picks)**
(left-rail group "Playbook & model book"). The Journal tab sits next door but is hidden by the PM.

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Playbook (`#playbook`) | `build.py` `build_playbook` + page | v1 carried over: six layers with today's answer, size calculator (arithmetic on 1R from `aegis_fund.md`), valid-bracket entries, no-buy list. Due a rebuild. |
| Model book (`#model-book`) | `build.py` + page | v1: every live house setup with chart, pivot/stop and checklist; notes in the browser. Due a rebuild (spec `aqev2/design/model_book/spec.md`). |
| Daily Scan | `aqev2/scan.py`, `aqev2/scan_spec.py`, `aqev2/engine/aqe_fields.py` | **In progress (conductor, 30 Nov).** The AQEv2 scan from the "AQE Backtest and Scoring Review" session (approved by the PM 30 Nov): eligible → movers (ATR ≥ 4%) → set-ups Retrace / Momentum high / Flush / Coil with grades → weak-name removals → 12-rank ladder with FROZEN odds (chance of +15% / −10% within 20 sessions, typical best rise / worst dip). Indicator and set-up code = the review's reference scan, line for line; the three AQE fields (`rs_spy_score_v2`, `accum_score_v2`, `fip_quality_v2`), the bullish divergence count and the 30-week slope are ported VERBATIM from v1. Output `dist/scan.json` + `archive/scan/<date>.json`. 27 Nov: 1,874 eligible, 744 movers, 58 on the scan (11 Main, 47 Watch), 3 removed. 18 Nov: 83 names vs the review's 78 sample (different universe: ours 1,957 stocks over $2B vs the research 1,618). |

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
5. Held book module (positions, stop distance, R multiple, stage, exit line) — when the PM asks.

## Log
- 2026-11-30 — Playbook/Model book carried over (v1); Daily Scan engine built (WIP); Journal hidden by the PM.
