# Replay: 17 Dec close -> 18 Dec premarket -> 18 Dec session (combined branch `claude/e2e-integration`)

**Answer first: the PM would have been sent 4 pushes, and none of them was a GO.** Two held-book alerts came at the 17 Dec settle: DIS closed
under its 21-day average, and HAS gave back its gain. One premarket card push came at 08:00 ET with 7 held trades to confirm. The HAS stop
push came at 22:35 SGT, two minutes after the real hit at 22:33. The chain runs end to end on the combined code, from data to arm to monitor
to the status file. These parts are broken or inconsistent:
1. **No GO all session, and the arm count does not match the monitor.** `watch.py arm` counted 74 names "able to GO". Ten of them crossed
   their set-up's buy point (CBRE, CIGI, EEFT, ESE, MAA, NTCT, ATEX, KMX, SMMT, SNY). Each was held as TESTING and **stopped at Money**, by
   the monitor's RS gate on armed levels ("the gate holds GO: not an RS leader (RS 30-73; the gate needs 80)", FUNNEL.md row 5, a desk
   default). The arm step does not apply that gate. Every one of those crosses was also held by "the macro backdrop contradicts the view"
   (row 23). That hold fired because the S&P 500 closed above 7,183 on 17 Dec, the house view's "back to neutral" line, so a better market
   held long entries. FUNNEL.md says "Keep as reported", but the code holds. KMX was also held for being extended and for its stop range;
   ATEX was past its do-not-chase line.
2. **The Execution List is empty of clean names.** #234's fourth-base no-buy rule marks every READY Momentum Breakout name "late in the run".
   On its own, #233 gives 4 clean names (PANW, S, MANE, ATRC). Combined with #234 it gives 0 of 11.
3. **No held-book alert for a stop hit.** `held_book.alerts` has only `giveback` and `ma21`. The HAS stop hit shows up only in
   `paper.marks[...].stop_state` and in the held name's flags. A dispatcher that reads only `held_book.alerts` would miss it.
4. **The armed set and the book disagree on 23 names, all with standard levels only.** The book stops them at Money. `armed.json` and the
   monitor stop them at Set-up and leave the Money line out.

Replayed through the last 5-minute bar: **11:25 ET, Sat 19 Dec 00:25 SGT** (the US session was still running). There were 42 checks: the 17 Dec
settle, 18 premarket checks from 08:00 ET, then one every 5 minutes from 09:35 ET. Each check read 307 of 307 quotes.

## Every push the PM would have been sent (Singapore time, one push per id)

| When (SGT) | Id | From field | Text |
|---|---|---|---|
| Fri 18 Dec 05:05 (17 Dec settle, 16:05 ET) | `ma21-DIS-20261208-2249-2026-12-16` | `held_book.alerts[]` | DIS closed under its 21-day average: 126.37 against 127.85 on 17 Dec (closing under it since 16 Dec). |
| Fri 18 Dec 05:05 | `giveback-HAS-20261209-0324` | `held_book.alerts[]` | HAS gave back its gain: its best close 120.20 was +0.89R on its own risk (+0.44R book), and it is back at or under its 115.74 entry (115.15 at the close). |
| Fri 18 Dec 21:00 (08:00 ET) | `premarket-2026-12-18` | `premarket_confirm.push_id` | 7 held trades to confirm before the open. The trail rule proposes no stop change. Flagged: DIS (ma21, stalled), HAS (giveback), KNSA (stalled), RYTM (stalled). One card per trade, each ending "Confirm stop X for TICKER?" (DIS 115.11 on a close, MGNI 28.61, HAS 110.74, ALKS 53.55, KNSA 95.61, MDLN 37.50, RYTM 115.87). |
| Fri 18 Dec 22:35 (09:35 ET) | `stop-HAS-20261209-0324-110.74` | `paper.marks[HAS-20261209-0324].stop_state` = HIT | HAS stop 110.74 hit: it traded 109.50 in the first 5-minute bar (low 109.495); the price at the check was 109.78; -0.59R (-$364). The monitor flags it and never closes a trade. |

No GO push: `names[*].changes[]` has no change to `go` at any check. The full texts are in `timeline.json`.

## The five names

| Name | 17 Dec night (combined branch) | 18 Dec premarket | 18 Dec session (to 11:25 ET) | Pushed? |
|---|---|---|---|---|
| **HAS** (held, paper) | Held, "failing". Giveback alert. 21-day 114.56, 10-day 116.70 (daily bars). Stop 110.74 | Card: "Confirm stop 110.74 for HAS?" with the giveback flag | The 09:30 bar opened 112.30 and traded down to 109.495. The 09:35 check read STOP HIT (traded 109.50) and the held state became "stop hit". The real stop was hit at 22:33 SGT; the PM closed at 109.04 at 22:37. The 5-minute cadence put the push at 22:35. By 11:00 ET HAS was back at 114.41 | giveback 05:05, card 21:00, stop 22:35 |
| **ALKS** (held, paper) | Held, "working": +2.25R book, +4.51R on its own risk. Stop raised to 53.55 on 17 Dec | Card: "Confirm stop 53.55 for ALKS?" with no flag | "Working" at every check; **no STOP HIT** | card only |
| **PANW** | Execution List READY, line 464.84, skip floor 440.54, 5% stretch limit 488.08, but marked not clean: "late in the run: base #10" (#234). Trigger book: stopped at **Set-up**: the Daily Scan Watch plan 466.89 has odds against it (38% for +15% against 49% for -10%), and Momentum Breakout is not in the book (`MB_IN_BEST = False`) | 477.19 at 07:55 ET, over the line: Execution List read "confirmed". Not pushed (not scheduled, not armed) | Opened 479.69 (the day's low), high 503.26, 501.45 at 11:10 ET. It crossed 488.08 (more than 5% past the line) in the first hour | no |
| **NTSK** | Momentum Breakout WATCH, line 36.41. It fails only "Volume drying up in the base" (MB 61). The no-buy list adds "base #16". Trigger book: stopped at **Set-up** (Daily Scan Watch plan 36.54, odds against) | 37.25 at 07:55 ET | Opened 37.44, high 39.91, 39.85 at 11:10 ET | no |
| **BB** | Momentum Breakout WATCH, line 11.79. It fails only "Not stretched: under 4 daily ranges above the 50-day" (PB 979): 4.05. No-buy: stretched 4.1, base #15. The same grader read READY at 10.98 on 14 Dec. Not on the Execution List. The armed set has only AIC voice levels (close above 11.81), so it stopped at **Set-up** | 11.25 at 07:55 ET; 11.40 at 09:05 ET; premarket range 11.05-11.88 | The 09:30 bar: open 11.42, high 12.09. It went through 11.81 in that bar and reached a high of 13.62. "Watch (set-up)" at every check | no |

### Valen's 18 Dec fills next to the combined branch's 17 Dec night (no entry rule invented here)

| Name | His fill | Combined branch, 17 Dec night | 18 Dec premarket and open | What it fails, in his rule numbers |
|---|---|---|---|---|
| BB | starter 11.48 at about 09:10 ET premarket, stop 10.80; add 11.82 in the 09:30 bar (break of the 17 Dec high 11.81), stop 11.24 | WATCH, line **11.79**. Our stops: swing low 10.29; trigger-day low, with a skip floor of 11.18 | 11.40 at 09:05; the 09:30 bar went 11.42 -> 12.09 | **PB 979** "not stretched": 4.05 daily ranges above the 50-day against a limit of 4. The no-buy list repeats it and adds a fourth base (PB 980), which #234 counts on 10% swings (our measure). His stops 10.80 and 11.24 are not produced anywhere. |
| PANW | 459.57 | READY, line 464.84 | **18 Dec never traded at 459.57**: premarket low 469.49, regular low 479.69. 459.57 is inside 17 Dec's range (451.73-466.89) | It is listed. His fill is under our line and on an earlier session than our trigger. |
| NTSK | 34.68 | WATCH, line 36.41 | **18 Dec never traded at 34.68**: premarket low 36.14, regular low 37.39. 34.68 is inside the 16 Dec range (34.62-36.30) and the 17 Dec range (32.87-36.54) | MB 61, volume drying up in the base (our measure). PB 980, fourth base (#234). |

## The night-before routine on the combined branch (each output is the next input)

| Step | Output (file -> field) | Count, 17 Dec close |
|---|---|---|
| Data | `aqev2/data/panel_daily.parquet` (feed_status OK, 18 Dec 07:09 SGT) | last session 2026-12-17; 2,011,709 rows; 2,535 names on the last session; 1,936 kept. BB, PANW, HAS and ALKS have all 60 of the last 60 sessions with no NaN and no zero volume. NTSK has 60 of 60 (listed Sep 2025). 26 Nov is the only weekday missing (Thanksgiving) |
| Build / scan | `dist/scan.json` -> `rows` | 61 on the scan (4 Main, 57 Watch); session 2026-12-17 |
| Entry Scanner | `dist/entry_scanner.json` -> `rows[].setup/pivot/stop`, `rows[].momentum_breakout` | 1,373 rows; 219 show a set-up |
| Execution List | `dist/execution_list.json` -> `names` (from the Entry Scanner rows' `momentum_breakout`) | 11 READY, **0 clean** (#233 alone: 8 READY, 4 clean) |
| Committee | `dist/aic.json` (session 2026-12-17, run 18 Dec 07:52 SGT; existing, not rerun) -> book source "AIC" | 273 reviewed: 0 advance, 96 hold, 177 skip. It reviewed main's Entry Scanner (191 set-up names), not the combined one |
| Trigger book | `dist/triggers.json` -> `stocks`, `triggers`, `candidates`, `held_book`, `funnel_gate` | 97 stocks, 336 triggers (Entry Scanner 24, AIC 20, Daily Scan 68, TrendScan 19, shortlist 74, Market read 5, Adhoc 12, Weather 16); held book 7 names |
| Pilot list | `dist/pilot_watch.json` -> book `candidates` | 237 names |
| Arm | `armed.json` (scratch; NOT pushed to triggers-data) -> monitor `armed.set` | 282 names, 848 levels; **74 able to GO (188 levels)**; 208 watch only; 0 stale |
| Premarket | `triggers_status.json` -> `premarket_confirm` (08:00 ET) | 7 cards, 0 not carded |
| Session | `triggers_status.json` -> `names`, `funnel_counts`, `held_book`, `paper` | at 11:25 ET: GO 0; TESTING 9 and WATCH 57 held by the funnel |

The paper book used is the state at the 17 Dec close: `paper.json` from triggers-data with HAS reopened (the PM closed it at 22:37 SGT
on 18 Dec). Inputs as at that close: `aic_live.json` from triggers-data commit c8c78ed8. It holds 6 live committee reads, all from 11 Dec
(old). The armed set was rebuilt by `watch.py arm` on the combined branch and matches the book that replay 2 used.

## Method (what is replayed and what is not)
- `run_replay.py` calls `monitor.run` itself at each 5-minute step. Only the FMP calls are answered from files:
  - quotes come from FMP's 5-minute bars, counting only bars completed by the check time;
  - daily history comes from the AQEv2 price file (to 17 Dec);
  - FMP's own daily bars are used for ^GSPC and ^VIX.
- **Not replayable (LOUD in the file):**
  - the premarket bid and ask (`aftermarket-quote`), so the premarket mid reads "no bid or ask";
  - the live breadth screener (2,400 prices a check), so `live_market` reads PARTIAL. The 11 sector funds and the pairs are replayed.
- 09:30 sharp is skipped (no 5-minute bar is complete). GitHub's own start delays are not modelled.
- Cross-check against the live monitor at 11:17 ET on main's code: GO 0, TESTING 5, WATCH 60. The replay at 11:15 ET on the combined code: GO 0, TESTING 9, WATCH 57.
  On main, ESE and NTCT were held by the 8% stop cap. That cap is removed on the combined branch (FUNNEL.md row 16), so the RS gate and the macro hold now bind them.
- FMP does serve extended-hours 5-minute bars (`extended=true`), so `execution_list.py`'s note "the FMP plan serves no extended-hours bars" is wrong.

Files: `triggers_status.json` (the 11:25 ET status, the monitor's schema plus `held_book`, `premarket_confirm` and `funnel_counts`), `timeline.json`
(the pushes, the five traces, and the Execution List premarket read), `../run_replay.py`, `../timeline.py`.
