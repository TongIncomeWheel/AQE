# EV Finder — agent memory (`aqev2-ev-finder`)

Read `aqev2/agents/SHARED.md` first. Owns the **EV Finder** section (its own entry in the left rail since 30 Nov 2026;
it is independent of "Where the money is").

## What it is
A peer's weekly growth list (Shian Pin), recalculated by AQEv2 on FMP + SEC data and shown in his format:
bear / base / bull valuation → probability-weighted 3-year return → labels against a 12.5% hurdle → rank score
(50/35/15) → Top 10, at most 2 per sector. His own published list (21 Nov 2026, 447 names,
`aqev2/archive/ev_finder/2026-11-21_published.json`) and our calibration against it sit beside our run.

## What is built (30 Nov 2026, on main via PR #151)
| File | What |
|---|---|
| `aqev2/ev_finder.py` | The engine: universe → SEC going-concern / 8-K Item 4.02 / leverage filters → sector routing → growth tests → valuation → data checks → labels → rank → Top 10 → reference rates. Writes `dist/ev_finder.json` + `archive/ev_finder/<date>_aqev2.json`. `STATED` = the peer's numbers (never tuned); `ASSUMPTIONS` = our gap-fills, with reasons. |
| `aqev2/ev_calibrate.py` | Reruns the model as of 20 Nov and scores it against the peer's 447 names; tunes only `ASSUMPTIONS`. |
| `aqev2/ev_view.py` | Packs ours + his + calibration into `dist/ev_finder.js`. |
| `aqev2/run_ev_finder.bat` | Weekly refresh (Saturdays), 35 min to 2 h on the shared FMP allowance. |

Live run on the 27 Nov close: 468 ranked; 52 clear, 7 marginal, 409 below the hurdle. Calibration vs the peer's 21 Nov list:
rank agreement 0.85, median miss 1.3 pts on the 3-year return, labels agree 89%, top-10 overlap 4 of 10.
One check partial: 28 names have going-concern wording SEC's site would not let us read ("passed with partial data").

## PM decisions that bind this section
- Calculated by AQEv2 and displayed in the peer's format; his published list shown beside ours.
- EV Finder is independent (PM 30 Nov): its own section, its own agent, its own session.
- Top picks on the Daily Scan show our EV run's label as context only.

## Open items
1. The 28 partial going-concern checks: find a way to read those SEC filings.
2. Weekly refresh each Saturday.

## Log
- 2026-11-30 — Engine built in its own session (branch `claude/ev-finder`), calibrated, live run; merged to main (PR #151). Made its own section and agent by the conductor.
