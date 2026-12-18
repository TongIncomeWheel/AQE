# Replay: 17 Dec close -> 18 Dec premarket -> 18 Dec session (combined branch `claude/e2e-integration`, after the 19 Dec fixes)

**Answer first: the PM would have been sent 11 pushes, 7 of them GO, all on Momentum Breakout lines (AVPT, PLTR, DUOL, PAY, APPN, GEN, SAIL).** Without Momentum Breakout in the book the same session gives 1 GO (CDW). The arm now counts 17 names able to GO (was 74), and every GO came from that list. Replayed through the last 5-minute bar: **Sat 19 Dec 01:20 SGT (12:20 ET)** (53 checks; the US session was still running).

## What changed since the first replay (each fix, with what the replay shows)

1. **One stopping stage.** `tier.close_read` adds the holds a cross would meet at the close (the RS gate on candidate levels, the scanner's no-buy, the stop-range limit, the rebound lane, a pullback while bearish, an Undercut and rally set-up outside a strong sector, a wrong-if level the close is already under). The book, `watch.py arm` and the monitor name the same stage (`tests/test_one_stop.py` checks every name). Able to GO at the 17 Dec close: 74 before, **17 now** (APPN, AVPT, DUOL, FTNT, GEN, IOT, MGRT, MPWR, NTSK, PANW, PAY, PLTR, S, SAIL, SHOP, U, ZS); 5 with Momentum Breakout left out (CDW, GTLB, IOT, MGRT, MPWR).
2. **The macro hold reads the right way.** The S&P 500 closing above the 7,183 "back to neutral" line no longer holds a long; only a met line that moves the read bearish does (FUNNEL.md row 23, desk default, no PM ruling). No cross in this replay was held by it.
3. **The 10 crosses the first replay held** (CBRE, CIGI, EEFT, ESE, MAA, NTCT, ATEX, KMX, SMMT, SNY): the ones still armed are stopped at **Money** by the RS gate, now said at the close ("a cross would be held: the gate holds GO ...") instead of only at the cross. None is GO. KMX and SMMT are no longer on the watch list. The macro words are gone from their lines.
4. **The HAS stop is one alert** `stop-HAS-20261209-0324-110.74` in `held_book.alerts[]` (kind `stop`, `at` = the check it first fired).
5. **The Execution List is in the status file** (`execution_list`), with a premarket read from FMP's extended-hours 5-minute bars.

## Every push the PM would have been sent (Singapore time, one push per id)

| When | Id | From field | Text |
|---|---|---|---|
| Fri 18 Dec 05:05 SGT (16:05 ET) | `ma21-DIS-20261208-2249-2026-12-16` | `held_book.alerts[]` | DIS closed under its 21-day average: 126.37 against 127.85 on 17 Dec (closing under it since 16 Dec). |
| Fri 18 Dec 05:05 SGT (16:05 ET) | `giveback-HAS-20261209-0324` | `held_book.alerts[]` | HAS gave back its gain: its best close 120.20 was +0.89R on its own risk (+0.44R book), and it is back at or under its 115.74 entry (115.15 at the close). |
| Fri 18 Dec 21:00 SGT (08:00 ET) | `premarket-2026-12-18` | `premarket_confirm.push_id` | 7 stops to confirm: DIS under its 21-day; HAS gave back its gain; no change proposed. |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `stop-HAS-20261209-0324-110.74` | `held_book.alerts[]` | HAS stop 110.74 hit: it traded 109.50, 1.1% under it; 109.78 now. The monitor flags it and never closes a trade. |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `go-AVPT-2026-12-18` | `names[AVPT].changes[] -> go; names[AVPT].funnel_read.line` | GO AVPT: Entry Scanner momentum breakout, buy 18.78, stop 18.08; THROUGH 18.78 now: 18.81 (first seen Fri 18 Dec 22:35 SGT); volume 0.4× its 30-day pace for this time of day; stop 18.08, 3.9% away |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `go-PLTR-2026-12-18` | `names[PLTR].changes[] -> go; names[PLTR].funnel_read.line` | GO PLTR: Entry Scanner momentum breakout, buy 195.59, stop 186.80; THROUGH 195.59 now: 197.00 (first seen Fri 18 Dec 22:35 SGT); volume 4.3× its 30-day pace for this time of day; stop 186.80, 5.2% away |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `go-DUOL-2026-12-18` | `names[DUOL].changes[] -> go; names[DUOL].funnel_read.line` | GO DUOL: Entry Scanner momentum breakout, buy 173.36, stop 163.73; THROUGH 173.36 now: 174.33 (first seen Fri 18 Dec 22:40 SGT); volume 0.7× its 30-day pace for this time of day; stop 163.73, 6.1% away |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `go-PAY-2026-12-18` | `names[PAY].changes[] -> go; names[PAY].funnel_read.line` | GO PAY: Entry Scanner momentum breakout, buy 35.65, stop 34.17; THROUGH 35.65 now: 35.67 (first seen Fri 18 Dec 22:40 SGT); volume 0.4× its 30-day pace for this time of day; stop 34.17, 4.2% away |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `go-APPN-2026-12-18` | `names[APPN].changes[] -> go; names[APPN].funnel_read.line` | GO APPN: Entry Scanner momentum breakout, buy 57.40, stop 54.52; THROUGH 57.40 now: 57.51 (first seen Fri 18 Dec 22:45 SGT); volume 1.0× its 30-day pace for this time of day; stop 54.52, 5.2% away |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `go-GEN-2026-12-18` | `names[GEN].changes[] -> go; names[GEN].funnel_read.line` | GO GEN: Entry Scanner momentum breakout, buy 31.75, stop 30.66; THROUGH 31.75 now: 31.84 (first seen Fri 18 Dec 22:45 SGT); volume 0.8× its 30-day pace for this time of day; stop 30.66, 3.7% away |
| Sat 19 Dec 00:55 SGT (11:55 ET) | `go-SAIL-2026-12-18` | `names[SAIL].changes[] -> go; names[SAIL].funnel_read.line` | GO SAIL: Entry Scanner momentum breakout, buy 25.69, stop 23.92; opened above 25.69 at 25.74 (gap +0.2%); now 26.45; volume 0.9× its 30-day pace for this time of day; stop 23.92, 9.6% away |

The premarket push carries `premarket_confirm.push_text` (one line under 200 characters); the cards hold the rest. Full texts: `timeline.json`.

## Momentum Breakout in the book: the GO count before and after

- Out of the book (`MB_IN_BEST = False`): 1 GO push: CDW at Sat 19 Dec 01:00 SGT (12:00 ET).
- In the book (`MB_IN_BEST = True`): 7 GO pushes: AVPT at Fri 18 Dec 22:35 SGT (09:35 ET); PLTR at Fri 18 Dec 22:35 SGT (09:35 ET); DUOL at Fri 18 Dec 22:40 SGT (09:40 ET); PAY at Fri 18 Dec 22:40 SGT (09:40 ET); APPN at Fri 18 Dec 22:45 SGT (09:45 ET); GEN at Fri 18 Dec 22:45 SGT (09:45 ET); SAIL at Sat 19 Dec 00:55 SGT (11:55 ET).
- Names that change: every GO with Momentum Breakout in is a Momentum Breakout line. CDW drops out: with an MB row it carries the Entry Scanner's warning "its themes are all trending down" as a block. PEB drops out of the able list: its MB stop is 1.01 daily ranges from the line, over the 1.0 limit (row 22).
- Budget: 769 names read MB WATCH as their best set-up on 17 Dec. An MB WATCH enters the book's own lane only when it also clears the strong-group and leader layers (the rule the moving-average set-ups follow), so the book has 159 names, not 854; ticked and armed names get it either way.

## PANW, NTSK and BB

| Name | 17 Dec night | 18 Dec session | Pushed? |
|---|---|---|---|
| PANW | MB READY, line 464.84, stop 440.54 (skip floor; swing 420.48 is 1.83 ranges away), base #3: able to GO | Testing, stopped at trigger: Trigger: opened above 464.84 at 479.69 (gap +2.9%); now 492.37; volume 1.2× its 30-day pace for this time of day; stop 440.54, 10.5% away; held: met, but past the scan's do-not-chase line 475.31; already 5.9% above 464.84: extended | no |
| NTSK | MB WATCH, line 36.41, stop 33.84, base #3: able to GO | Testing, stopped at trigger: Trigger: opened above 36.41 at 37.44 (gap +3.9%); now 39.47; volume 1.8× its 30-day pace for this time of day; stop 33.84, 14.3% away; held: met, but past the scan's do-not-chase line 36.76; already 8.4% above 36.41: extended | no |
| BB | MB WATCH, line 11.79, stop 11.18: stopped at Set-up (no-buy: 4.1 daily ranges stretched above its 50-day, limit 4, PB 979) | Testing, stopped at setup: Stopped at Set-up. Weather: risk-off, 7 of 16 signals good (live, Sat 19 Dec 01:20 SGT) · Money: Technology 1st of 11 on the day, 1st over 5 days: one of the 3 sectors leading over the last 5 days, moving up; live: Technology 8th of 11 sector funds today (+1.46%) · Set-up: Entry Scanner momentum breakout, buy 11.79, stop 11.18; blocked: 4.1 daily ranges stretched above its 50-day (limit 4) · Committee: HOLD (hold 7) | no |

## The 17 Dec Execution List (status file `execution_list`, premarket read 18 Dec)

11 names read READY on his Momentum Breakout checklist at the 2026-12-17 close; 3 of them are in a strong group, a leader, clear of the no-buy list, and within 2 daily ranges of the line; 1 closed more than 2 ranges under the line (OC). Status PARTIAL (no premarket price for CHEF).

| Name | Line | Top | Stop (swing) | Skip floor | Ranges under line | Clean | Why not clean | Premarket |
|---|---|---|---|---|---|---|---|---|
| PANW | 464.84 | 481.24 | 420.48 | 440.54 | -0.05 | yes | - | confirmed: 480.11 premarket, at or through the line 464.84 |
| S | 32.28 | 34.19 | 29.69 | 30.56 | 0.13 | yes | - | confirmed: 32.75 premarket, at or through the line 32.28 |
| MANE | 151.78 | 156.63 | 124.4 | 143.75 | 0.37 | yes | - | not yet: 150.00 premarket, 1.2% under the line 151.78 |
| DUOL | 173.36 | 175.56 | 154.61 | 163.73 | 0.12 | no | not in a strong group | not yet: 171.00 premarket, 1.4% under the line 173.36 |
| CVLT | 181.03 | 184.0 | 160.64 | 172.92 | 1.03 | no | not in a strong group | not yet: 174.00 premarket, 4.0% under the line 181.03 |
| CHEF | 115.47 | 118.51 | 103.65 | 111.7 | 0.29 | no | not a leader | not read: no premarket price read: check by hand |
| ATRC | 64.11 | 67.23 | 58.89 | 61.0 | 0.72 | no | not a leader | not yet: 62.30 premarket, 2.9% under the line 64.11 |
| AKAM | 113.74 | 114.84 | 105.43 | 108.46 | 0.25 | no | its themes are all trending down; not a leader | not yet: 112.36 premarket, 1.2% under the line 113.74 |
| CPNG | 18.76 | 19.61 | 17.1 | 18.12 | 1.94 | no | its sector (Consumer Discretionary) is weak; its themes are all trending down; not in a strong group; not a leader | under the skip floor: 17.53 premarket, under the skip floor 18.12 (one daily range under the line 18.76, PB 985) |
| NEO | 18.48 | 20.15 | 16.73 | 17.62 | 0.31 | no | its themes are all trending down; not a leader | confirmed: 18.57 premarket, at or through the line 18.48 |
| OC | 159.79 | 159.91 | 124.89 | 154.12 | 5.38 | no | its sector (Materials) is weak; its themes are all trending down; not in a strong group; not a leader; closed 5.38 daily ranges under the line (more than 2: ours) | under the skip floor: 128.49 premarket, under the skip floor 154.12 (one daily range under the line 159.79, PB 985) |

## Where every watched name stops at the last check

GO 4; stopped at Data 1; stopped at Money 228; stopped at Set-up 80; stopped at Committee 1; stopped at Trigger 27; held (7 open trades) 7.

## Method
- `run_replay.py` calls `monitor.run` itself at each 5-minute step; only FMP calls are answered from files (5-minute bars with extended hours, the AQEv2 price file to 17 Dec, FMP daily bars for funds and indexes). New: `historical-chart/5min` is answered for the Execution List's premarket read.
- The 17 Dec book, pilot list and arm were rebuilt on this branch's code (entry scanner, book with the paper book as at the 17 Dec close, `watch.py list`, `watch.py arm`).
- Not replayable (LOUD in the file): the premarket bid and ask; the live breadth screener.
- Files: `triggers_status.json` (the last check), `timeline.json` (pushes and traces), `../run_replay.py`, `../timeline.py`.
