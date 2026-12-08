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

Live run on the 27 Nov close: 467 ranked; 52 clear, 7 marginal, 408 below the hurdle. Calibration vs the peer's 21 Nov list:
rank agreement 0.85, median miss 1.3 pts on the 3-year return, labels agree 89%, top-10 overlap 4 of 10.
Every SEC check runs in the cloud: going-concern wording is read in the filing itself (6 of our names state it and
fail; 22 only use risk-factor, policy, third-party or resolved wording and pass; 0 unread). Run status OK.

## PM decisions that bind this section
- Calculated by AQEv2 and displayed in the peer's format; his published list shown beside ours.
- EV Finder is independent (PM 30 Nov): its own section, its own agent, its own session.
- Top picks on the Daily Scan show our EV run's label as context only.

## Open items
1. Weekly refresh each Saturday, in the cloud (PM 30 Nov: nothing runs from the laptop). Scheduling it sits with the
   conductor (nightly build + republish). A fresh pull is about 9,800 FMP calls (35 min to 2 h on the shared allowance);
   a rerun within 7 days is about 740 calls (3-4 min).

## Log
- 2026-11-30 — Engine built in its own session (branch `claude/ev-finder`), calibrated, live run; merged to main (PR #151). Made its own section and agent by the conductor.
- 2026-11-30 — Going-concern checks solved in the cloud (PR after #151). SEC refused us because the User-Agent lacked a
  contact address, not because of the cloud IP: now "aqev2-desk research contact@example.com" (generic, never the PM's),
  <= 5 SEC requests a second, a 403/429 waits 10 minutes then retries once, XBRL going-concern tags as a positive-only
  fallback. Reader now also skips doubt about tenants or other third parties ("we ... its ability") and doubts that are
  not about going concern (Danaos: Marshall Islands courts). Before: 28 unread, status PARTIAL. After: 6 confirmed
  (ECHO, IIPR, KOD, OLMA, REPL, ZBIO), 22 cleared, 0 unread, status OK; ranked 468 -> 467 (ZBIO out).
  Also: latest_session() takes a bar dated today only after 16:15 New York, so a run during US hours never uses a partial
  day. Laptop wording and run_ev_finder.bat removed. Calibration unchanged (Spearman 0.85, labels 89%, top-10 4 of 10).
  FRED still refuses cloud machines: the T-bill uses FMP's 3-month yield, labelled.
- 2026-12-07 — Weekly refresh on the 4 Dec close (conductor, PM ask): 482 ranked, 51 clear. Full ranked list made sortable
  (page's shared `sortable`/`thead`, key `ev`; filter survives a re-sort), rank score column added, plain note above the
  top 10: ranked by score (return earns at most 50 points, full at 20%/yr), two per sector. Merged in #189.
  PM questions answered: CRWV appears only in the peer's list (ours fails it: net debt 10.5x EBITDA); CRDO has net cash;
  ORCL passes our leverage test (3.1-3.7x, cover 5x) although its debt rose $105bn -> $156bn in a year and free cash
  flow was negative 4 quarters running (-$29bn). OPEN (offered, awaiting PM): tighten the debt check with the latest
  quarter's balance sheet, a sustained cash-burn-funded-by-debt test, and lease commitments counted as debt.
- 2026-12-08 (conductor) — PM: "give me an option to select counters and save it as a filter called My Active EV Pot". Built in the page only (no data change): a Pot checkbox column (first column, sortable) on the Top 10 and the full list; ticking saves at once to localStorage `aqe.ev-pot` and the artifact db (collection `ev_pot`, doc `my-active-ev-pot`: {name, tickers: {T: {added, label, score, pw}}, updated_at}); the newer copy wins on load. Button "My Active EV Pot (n)" filters the full list to the pot (`aqe.ev-pot-on`), "Show all" clears; works with the text filter. Pot names missing from the current run are listed LOUDLY above the table (they stay in the pot). A filter, never a signal.
