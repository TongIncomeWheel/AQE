# Replay: 17 Dec close -> 18 Dec premarket -> 18 Dec session (combined branch `claude/e2e-integration`, after the 19 Dec fixes)

**Answer first: the PM would have been sent 189 pushes. 7 are GO crosses of a book level, all on Momentum Breakout lines (AVPT, PLTR, DUOL, PAY, APPN, GEN, SAIL); 178 are his 5-minute tactic signals (25 GO on 13 names: APPN, AVPT, CHKP, CVLT, DUOL, GEN, IOT, MGRT, PAY, PLTR, SAIL, SHOP, U; 153 held, each with its stopping stage).** Without Momentum Breakout in the book the same session gives 1 GO (CDW; that run reached Sat 19 Dec 01:20 SGT (12:20 ET)). The arm now counts 17 names able to GO (was 74), and every GO came from that list. Replayed through the last 5-minute bar: **Sat 19 Dec 02:35 SGT (13:35 ET)** (68 checks; the US session was still running).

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
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PANW-2026-12-18-break-464.84` | `signals.items[]` | PANW break the flag trendline 464.84 at 09:35 ET: 479.69, now 493.12, stop 479.69 (2.7%, 0.55 ranges); stretch 3.6 at the break, 4.1 now. Held: trigger (stretched) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PANW-2026-12-18-break-481.24` | `signals.items[]` | PANW break the base top 481.24 at 09:35 ET: 481.24, now 493.12, stop 479.69 (2.7%, 0.55 ranges); stretch 3.7 at the break, 4.1 now. Held: trigger (stretched) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PANW-2026-12-18-break-466.89` | `signals.items[]` | PANW break yesterday's high 466.89 at 09:35 ET: 479.69, now 493.12, stop 479.69 (2.7%, 0.55 ranges); stretch 3.6 at the break, 4.1 now. Held: trigger (stretched) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-S-2026-12-18-break-32.28` | `signals.items[]` | S break the flag trendline 32.28 at 09:35 ET: 32.97, now 33.68, stop 32.97 (2.1%, 0.42 ranges); stretch 3.9 at the break, 4.3 now. Held: trigger (stretched) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-S-2026-12-18-break-32.52` | `signals.items[]` | S break yesterday's high 32.52 at 09:35 ET: 32.97, now 33.68, stop 32.97 (2.1%, 0.42 ranges); stretch 3.9 at the break, 4.3 now. Held: trigger (stretched) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-DUOL-2026-12-18-break-173.36` | `signals.items[]` | DUOL break the flag trendline 173.36 at 09:35 ET: 173.36, now 173.07, stop 172.39 (0.4%, 0.07 ranges). Held: trigger (closed back under 173.36) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-DUOL-2026-12-18-break-173.43` | `signals.items[]` | DUOL break yesterday's high 173.43 at 09:35 ET: 173.43, now 173.07, stop 172.39 (0.4%, 0.07 ranges). Held: trigger (closed back under 173.43) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-CVLT-2026-12-18-break-177.42` | `signals.items[]` | CVLT break yesterday's high 177.42 at 09:35 ET: 177.42, now 177.97, stop 174.63 (1.9%, 0.41 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-AKAM-2026-12-18-break-113.74` | `signals.items[]` | AKAM break the flag trendline 113.74 at 09:35 ET: 113.74, now 114.39, stop 112.85 (1.3%, 0.29 ranges). Held: set-up (its themes are all trending down) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-AKAM-2026-12-18-break-114.84` | `signals.items[]` | AKAM break the base top 114.84 at 09:35 ET: 114.84, now 114.39, stop 112.85 (1.3%, 0.29 ranges). Held: set-up (its themes are all trending down) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-AKAM-2026-12-18-break-113.90` | `signals.items[]` | AKAM break yesterday's high 113.90 at 09:35 ET: 113.90, now 114.39, stop 112.85 (1.3%, 0.29 ranges). Held: set-up (its themes are all trending down) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-NEO-2026-12-18-break-18.48` | `signals.items[]` | NEO break the flag trendline 18.48 at 09:35 ET: 18.48, now 18.46, stop 18.16 (1.6%, 0.34 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ARQT-2026-12-18-break-32.54` | `signals.items[]` | ARQT break the flag trendline 32.54 at 09:35 ET: 32.85, now 32.91, stop 32.75 (0.5%, 0.11 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ATEN-2026-12-18-break-41.06` | `signals.items[]` | ATEN break yesterday's high 41.06 at 09:35 ET: 41.06, now 41.80, stop 40.87 (2.2%, 0.43 ranges). Held: set-up |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-AVPT-2026-12-18-break-18.78` | `signals.items[]` | AVPT break the flag trendline 18.78 at 09:35 ET: 18.78, now 18.81, stop 18.59 (1.2%, 0.31 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-BAH-2026-12-18-break-102.49` | `signals.items[]` | BAH break yesterday's high 102.49 at 09:35 ET: 102.74, now 102.91, stop 102.43 (0.5%, 0.13 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-BB-2026-12-18-break-11.79` | `signals.items[]` | BB break the flag trendline 11.79 at 09:35 ET: 11.79, now 12.09, stop 11.25 (6.9%, 1.40 ranges); wider than 1 range; stretch 3.7 at the break, 4.2 now. Held: trigger (stretched) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-BB-2026-12-18-break-11.81` | `signals.items[]` | BB break yesterday's high 11.81 at 09:35 ET: 11.81, now 12.09, stop 11.25 (6.9%, 1.40 ranges); wider than 1 range; stretch 3.8 at the break, 4.2 now. Held: trigger (stretched) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-BB-2026-12-18-undercut-reclaim-11.31` | `signals.items[]` | BB reclaim yesterday's low 11.31 at 09:35 ET: 12.09, stop 11.25 (6.9%, 1.40 ranges); wider than 1 range. Held: trigger (stretched 4.2 daily ranges above the EMA 50 now) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-BCO-2026-12-18-break-124.95` | `signals.items[]` | BCO break yesterday's high 124.95 at 09:35 ET: 124.95, now 124.22, stop 123.15 (0.9%, 0.29 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-CHKP-2026-12-18-break-168.44` | `signals.items[]` | CHKP break yesterday's high 168.44 at 09:35 ET: 170.16, now 174.23, stop 170.00 (2.4%, 0.68 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-COAG-2026-12-18-break-47.81` | `signals.items[]` | COAG break the flag trendline 47.81 at 09:35 ET: 49.49, now 49.37, stop 49.37 (0.0%, 0.00 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ETON-2026-12-18-break-71.06` | `signals.items[]` | ETON break the flag trendline 71.06 at 09:35 ET: 71.06, now 71.30, stop 70.35 (1.3%, 0.24 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ETON-2026-12-18-break-70.76` | `signals.items[]` | ETON break yesterday's high 70.76 at 09:35 ET: 70.76, now 71.30, stop 70.35 (1.3%, 0.24 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-FROG-2026-12-18-break-118.47` | `signals.items[]` | FROG break the flag trendline 118.47 at 09:35 ET: 119.93, now 120.50, stop 119.81 (0.6%, 0.09 ranges). Held: set-up (late in the run: base #5) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-FROG-2026-12-18-break-118.85` | `signals.items[]` | FROG break yesterday's high 118.85 at 09:35 ET: 119.93, now 120.50, stop 119.81 (0.6%, 0.09 ranges). Held: set-up (late in the run: base #5) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-GKOS-2026-12-18-undercut-reclaim-260.13` | `signals.items[]` | GKOS reclaim yesterday's low 260.13 at 09:35 ET: 262.19, stop 260.00 (0.8%, 0.18 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-GKOS-2026-12-18-undercut-reclaim-261.43` | `signals.items[]` | GKOS reclaim the EMA 9 261.43 at 09:35 ET: 262.19, stop 260.00 (0.8%, 0.18 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-HAE-2026-12-18-break-134.48` | `signals.items[]` | HAE break yesterday's high 134.48 at 09:35 ET: 134.48, now 133.33, stop 133.32 (0.0%, 0.00 ranges). Held: data |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-LIND-2026-12-18-break-40.37` | `signals.items[]` | LIND break the flag trendline 40.37 at 09:35 ET: 40.68, now 40.40, stop 40.40 (0.0%, 0.00 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-LIND-2026-12-18-break-40.40` | `signals.items[]` | LIND break yesterday's high 40.40 at 09:35 ET: 40.68, now 40.40, stop 40.40 (0.0%, 0.00 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-LIVN-2026-12-18-undercut-reclaim-97.46` | `signals.items[]` | LIVN reclaim the EMA 9 97.46 at 09:35 ET: 97.80, stop 97.08 (0.7%, 0.27 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-LIVN-2026-12-18-undercut-reclaim-97.62` | `signals.items[]` | LIVN reclaim today's opening gap (yesterday's close) 97.62 at 09:35 ET: 97.80, stop 97.08 (0.7%, 0.27 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-MBX-2026-12-18-undercut-reclaim-80.35` | `signals.items[]` | MBX reclaim yesterday's low 80.35 at 09:35 ET: 81.64, stop 80.09 (1.9%, 0.26 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-NET-2026-12-18-break-366.88` | `signals.items[]` | NET break yesterday's high 366.88 at 09:35 ET: 369.00, now 380.29, stop 369.00 (3.0%, 0.44 ranges). Held: set-up (late in the run: base #5) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-NTSK-2026-12-18-break-36.41` | `signals.items[]` | NTSK break the flag trendline 36.41 at 09:35 ET: 37.44, now 38.91, stop 37.39 (3.9%, 0.59 ranges). Held: trigger (stretched 4.7 daily ranges above the EMA 50 now) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-NTSK-2026-12-18-break-37.70` | `signals.items[]` | NTSK break the base top 37.70 at 09:35 ET: 37.70, now 38.91, stop 37.39 (3.9%, 0.59 ranges). Held: trigger (stretched 4.7 daily ranges above the EMA 50 now) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-NTSK-2026-12-18-break-36.54` | `signals.items[]` | NTSK break yesterday's high 36.54 at 09:35 ET: 37.44, now 38.91, stop 37.39 (3.9%, 0.59 ranges). Held: trigger (stretched 4.7 daily ranges above the EMA 50 now) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-OKTA-2026-12-18-break-213.44` | `signals.items[]` | OKTA break the flag trendline 213.44 at 09:35 ET: 217.50, now 224.95, stop 217.46 (3.3%, 0.48 ranges). Held: set-up (late in the run: base #6) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-OKTA-2026-12-18-break-216.31` | `signals.items[]` | OKTA break yesterday's high 216.31 at 09:35 ET: 217.50, now 224.95, stop 217.46 (3.3%, 0.48 ranges). Held: set-up (late in the run: base #6) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ONC-2026-12-18-break-445.86` | `signals.items[]` | ONC break the flag trendline 445.86 at 09:35 ET: 445.86, now 447.74, stop 445.02 (0.6%, 0.24 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ONC-2026-12-18-break-447.35` | `signals.items[]` | ONC break yesterday's high 447.35 at 09:35 ET: 447.35, now 447.74, stop 445.02 (0.6%, 0.24 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ORKA-2026-12-18-undercut-reclaim-115.60` | `signals.items[]` | ORKA reclaim yesterday's low 115.60 at 09:35 ET: 117.61, stop 115.50 (1.8%, 0.27 ranges). Held: data |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ORKA-2026-12-18-undercut-reclaim-116.51` | `signals.items[]` | ORKA reclaim today's opening gap (yesterday's close) 116.51 at 09:35 ET: 117.61, stop 115.50 (1.8%, 0.27 ranges). Held: data |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PRAX-2026-12-18-undercut-reclaim-360.42` | `signals.items[]` | PRAX reclaim the swing low of 12-08 360.42 at 09:35 ET: 365.99, stop 357.43 (2.3%, 0.34 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PRAX-2026-12-18-undercut-reclaim-359.07` | `signals.items[]` | PRAX reclaim the EMA 21 359.07 at 09:35 ET: 365.99, stop 357.43 (2.3%, 0.34 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-QLYS-2026-12-18-break-230.40` | `signals.items[]` | QLYS break the flag trendline 230.40 at 09:35 ET: 230.40, now 237.99, stop 230.30 (3.2%, 0.52 ranges). Held: set-up (late in the run: base #4) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-QLYS-2026-12-18-break-230.06` | `signals.items[]` | QLYS break yesterday's high 230.06 at 09:35 ET: 230.30, now 237.99, stop 230.30 (3.2%, 0.52 ranges). Held: set-up (late in the run: base #4) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-RELY-2026-12-18-break-25.75` | `signals.items[]` | RELY break the flag trendline 25.75 at 09:35 ET: 25.75, now 25.78, stop 25.53 (1.0%, 0.21 ranges). Held: set-up (late in the run: base #4) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-REPL-2026-12-18-undercut-reclaim-23.25` | `signals.items[]` | REPL reclaim yesterday's low 23.25 at 09:35 ET: 23.70, stop 23.01 (2.9%, 0.51 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-REPL-2026-12-18-undercut-reclaim-23.02` | `signals.items[]` | REPL reclaim the swing low of 12-11 23.02 at 09:35 ET: 23.70, stop 23.01 (2.9%, 0.51 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-REPL-2026-12-18-undercut-reclaim-23.28` | `signals.items[]` | REPL reclaim the EMA 21 23.28 at 09:35 ET: 23.70, stop 23.01 (2.9%, 0.51 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-SAIL-2026-12-18-break-25.69` | `signals.items[]` | SAIL break the flag trendline 25.69 at 09:35 ET: 25.74, now 26.93, stop 25.74 (4.4%, 0.67 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-SAIL-2026-12-18-break-25.89` | `signals.items[]` | SAIL break yesterday's high 25.89 at 09:35 ET: 25.89, now 26.93, stop 25.74 (4.4%, 0.67 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-TENB-2026-12-18-break-52.83` | `signals.items[]` | TENB break the flag trendline 52.83 at 09:35 ET: 55.24, now 55.79, stop 55.05 (1.3%, 0.23 ranges). Held: set-up (late in the run: base #5) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-TENB-2026-12-18-break-53.53` | `signals.items[]` | TENB break yesterday's high 53.53 at 09:35 ET: 55.24, now 55.79, stop 55.05 (1.3%, 0.23 ranges). Held: set-up (late in the run: base #5) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-VCEL-2026-12-18-undercut-reclaim-61.70` | `signals.items[]` | VCEL reclaim yesterday's low 61.70 at 09:35 ET: 62.08, stop 61.02 (1.7%, 0.50 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-VCEL-2026-12-18-undercut-reclaim-61.54` | `signals.items[]` | VCEL reclaim the EMA 9 61.54 at 09:35 ET: 62.08, stop 61.02 (1.7%, 0.50 ranges). Held: money |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ZS-2026-12-18-break-267.34` | `signals.items[]` | ZS break the flag trendline 267.34 at 09:35 ET: 274.53, now 283.34, stop 274.53 (3.1%, 0.54 ranges). Held: trigger (6.0% past the buy line 267.34) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-ZS-2026-12-18-break-270.63` | `signals.items[]` | ZS break yesterday's high 270.63 at 09:35 ET: 274.53, now 283.34, stop 274.53 (3.1%, 0.54 ranges). Held: trigger (6.0% past the buy line 267.34) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-FTNT-2026-12-18-break-179.22` | `signals.items[]` | FTNT break the flag trendline 179.22 at 09:35 ET: 183.11, now 188.44, stop 183.11 (2.8%, 0.56 ranges). Held: trigger (5.1% past the buy line 179.22) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-FTNT-2026-12-18-break-186.37` | `signals.items[]` | FTNT break the base top 186.37 at 09:35 ET: 186.37, now 188.44, stop 183.11 (2.8%, 0.56 ranges). Held: trigger (5.1% past the buy line 179.22) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-FTNT-2026-12-18-break-180.11` | `signals.items[]` | FTNT break yesterday's high 180.11 at 09:35 ET: 183.11, now 188.44, stop 183.11 (2.8%, 0.56 ranges). Held: trigger (5.1% past the buy line 179.22) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-IOT-2026-12-18-break-42.87` | `signals.items[]` | IOT break yesterday's high 42.87 at 09:35 ET: 42.87, now 43.16, stop 42.68 (1.1%, 0.23 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PAY-2026-12-18-break-35.65` | `signals.items[]` | PAY break the flag trendline 35.65 at 09:35 ET: 35.79, now 35.64, stop 35.64 (0.0%, 0.00 ranges). Held: trigger (closed back under 35.65) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PAY-2026-12-18-break-35.75` | `signals.items[]` | PAY break yesterday's high 35.75 at 09:35 ET: 35.79, now 35.64, stop 35.64 (0.0%, 0.00 ranges). Held: trigger (closed back under 35.75) |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PLTR-2026-12-18-break-195.59` | `signals.items[]` | PLTR break the flag trendline 195.59 at 09:35 ET: 195.59, now 197.00, stop 194.35 (1.3%, 0.30 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PLTR-2026-12-18-break-195.95` | `signals.items[]` | PLTR break yesterday's high 195.95 at 09:35 ET: 195.95, now 197.00, stop 194.35 (1.3%, 0.30 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-PLTR-2026-12-18-undercut-reclaim-194.80` | `signals.items[]` | PLTR reclaim today's opening gap (yesterday's close) 194.80 at 09:35 ET: 197.00, stop 194.35 (1.3%, 0.30 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `sig-U-2026-12-18-break-47.49` | `signals.items[]` | U break yesterday's high 47.49 at 09:35 ET: 47.49, now 47.52, stop 47.12 (0.8%, 0.14 ranges). GO |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `go-AVPT-2026-12-18` | `names[AVPT].changes[] -> go; names[AVPT].funnel_read.line` | GO AVPT: Entry Scanner momentum breakout, buy 18.78, stop 18.08; THROUGH 18.78 now: 18.81 (first seen Fri 18 Dec 22:35 SGT); volume 0.4× its 30-day pace for this time of day; stop 18.08, 3.9% away |
| Fri 18 Dec 22:35 SGT (09:35 ET) | `go-PLTR-2026-12-18` | `names[PLTR].changes[] -> go; names[PLTR].funnel_read.line` | GO PLTR: Entry Scanner momentum breakout, buy 195.59, stop 186.80; THROUGH 195.59 now: 197.00 (first seen Fri 18 Dec 22:35 SGT); volume 4.3× its 30-day pace for this time of day; stop 186.80, 5.2% away |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-MANE-2026-12-18-undercut-reclaim-146.99` | `signals.items[]` | MANE reclaim yesterday's low 146.99 at 09:40 ET: 147.00, stop 146.62 (0.3%, 0.05 ranges). Held: money |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-DUOL-2026-12-18-break-173.36-2` | `signals.items[]` | DUOL break the flag trendline 173.36 at 09:40 ET: 173.36, now 174.33, stop 172.39 (1.1%, 0.20 ranges). GO |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-DUOL-2026-12-18-break-173.43-2` | `signals.items[]` | DUOL break yesterday's high 173.43 at 09:40 ET: 173.43, now 174.33, stop 172.39 (1.1%, 0.20 ranges). GO |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-AKAM-2026-12-18-break-114.84-2` | `signals.items[]` | AKAM break the base top 114.84 at 09:40 ET: 114.84, now 115.77, stop 112.85 (2.5%, 0.55 ranges). Held: set-up (its themes are all trending down) |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-NEO-2026-12-18-break-18.48-2` | `signals.items[]` | NEO break the flag trendline 18.48 at 09:40 ET: 18.48, now 18.58, stop 18.16 (2.2%, 0.48 ranges). Held: money |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-NEO-2026-12-18-break-18.51` | `signals.items[]` | NEO break yesterday's high 18.51 at 09:40 ET: 18.51, now 18.58, stop 18.16 (2.2%, 0.48 ranges). Held: money |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-OC-2026-12-18-undercut-reclaim-127.60` | `signals.items[]` | OC reclaim the EMA 9 127.60 at 09:40 ET: 128.04, stop 127.04 (0.8%, 0.18 ranges). Held: money |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-AVPT-2026-12-18-break-18.83` | `signals.items[]` | AVPT break yesterday's high 18.83 at 09:40 ET: 18.83, now 18.92, stop 18.59 (1.7%, 0.47 ranges). GO |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-BCO-2026-12-18-break-124.95-2` | `signals.items[]` | BCO break yesterday's high 124.95 at 09:40 ET: 124.95, now 124.12, stop 123.15 (0.8%, 0.26 ranges). Held: money |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-CDW-2026-12-18-break-180.81` | `signals.items[]` | CDW break the flag trendline 180.81 at 09:40 ET: 180.81, now 182.18, stop 178.97 (1.8%, 0.43 ranges). Held: set-up (its themes are all trending down) |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-CDW-2026-12-18-break-180.77` | `signals.items[]` | CDW break yesterday's high 180.77 at 09:40 ET: 180.77, now 182.18, stop 178.97 (1.8%, 0.43 ranges). Held: set-up (its themes are all trending down) |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-GKOS-2026-12-18-undercut-reclaim-262.20` | `signals.items[]` | GKOS reclaim today's opening gap (yesterday's close) 262.20 at 09:40 ET: 264.88, stop 260.00 (1.8%, 0.41 ranges). Held: money |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-HNGE-2026-12-18-break-128.81` | `signals.items[]` | HNGE break yesterday's high 128.81 at 09:40 ET: 128.81, now 129.44, stop 128.00 (1.1%, 0.27 ranges). Held: money |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-NET-2026-12-18-break-381.59` | `signals.items[]` | NET break the flag trendline 381.59 at 09:40 ET: 381.59, now 384.51, stop 369.00 (4.0%, 0.60 ranges). Held: set-up (late in the run: base #5) |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-RELY-2026-12-18-break-25.82` | `signals.items[]` | RELY break yesterday's high 25.82 at 09:40 ET: 25.82, now 25.86, stop 25.53 (1.3%, 0.28 ranges). Held: set-up (late in the run: base #4) |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-SHOP-2026-12-18-break-167.51` | `signals.items[]` | SHOP break yesterday's high 167.51 at 09:40 ET: 167.51, now 168.34, stop 162.88 (3.2%, 0.62 ranges). GO |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-ZETA-2026-12-18-break-37.96` | `signals.items[]` | ZETA break the flag trendline 37.96 at 09:40 ET: 37.96, now 38.12, stop 37.14 (2.6%, 0.45 ranges). Held: set-up (late in the run: base #6) |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-ZETA-2026-12-18-break-38.02` | `signals.items[]` | ZETA break yesterday's high 38.02 at 09:40 ET: 38.02, now 38.12, stop 37.14 (2.6%, 0.45 ranges). Held: set-up (late in the run: base #6) |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-GEN-2026-12-18-break-31.46` | `signals.items[]` | GEN break yesterday's high 31.46 at 09:40 ET: 31.46, now 31.62, stop 31.18 (1.4%, 0.40 ranges). GO |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-PAY-2026-12-18-break-35.65-2` | `signals.items[]` | PAY break the flag trendline 35.65 at 09:40 ET: 35.73, now 35.77, stop 35.64 (0.4%, 0.09 ranges). GO |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `sig-PAY-2026-12-18-break-35.75-2` | `signals.items[]` | PAY break yesterday's high 35.75 at 09:40 ET: 35.75, now 35.77, stop 35.64 (0.4%, 0.09 ranges). GO |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `go-DUOL-2026-12-18` | `names[DUOL].changes[] -> go; names[DUOL].funnel_read.line` | GO DUOL: Entry Scanner momentum breakout, buy 173.36, stop 163.73; THROUGH 173.36 now: 174.33 (first seen Fri 18 Dec 22:40 SGT); volume 0.7× its 30-day pace for this time of day; stop 163.73, 6.1% away |
| Fri 18 Dec 22:40 SGT (09:40 ET) | `go-PAY-2026-12-18` | `names[PAY].changes[] -> go; names[PAY].funnel_read.line` | GO PAY: Entry Scanner momentum breakout, buy 35.65, stop 34.17; opened above 35.65 at 35.79 (gap +1.5%); now 35.77; volume 2.7× its 30-day pace for this time of day; stop 34.17, 4.5% away |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `sig-S-2026-12-18-break-34.19` | `signals.items[]` | S break the base top 34.19 at 09:45 ET: 34.19, now 34.22, stop 32.97 (3.7%, 0.73 ranges). Held: trigger (stretched 4.6 daily ranges above the EMA 50 now) |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `sig-DUOL-2026-12-18-break-175.56` | `signals.items[]` | DUOL break the base top 175.56 at 09:45 ET: 175.56, now 174.78, stop 172.39 (1.4%, 0.25 ranges). Held: trigger (closed back under 175.56) |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `sig-AZTA-2026-12-18-break-50.32` | `signals.items[]` | AZTA break the flag trendline 50.32 at 09:45 ET: 50.32, now 50.39, stop 49.53 (1.7%, 0.36 ranges). Held: money |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `sig-BCO-2026-12-18-break-124.95-3` | `signals.items[]` | BCO break yesterday's high 124.95 at 09:45 ET: 124.95, now 125.46, stop 123.15 (1.8%, 0.62 ranges). Held: money |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `sig-FROG-2026-12-18-break-122.67` | `signals.items[]` | FROG break the base top 122.67 at 09:45 ET: 122.67, now 122.85, stop 119.81 (2.5%, 0.38 ranges). Held: set-up (late in the run: base #5) |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `sig-ICLR-2026-12-18-undercut-reclaim-210.76` | `signals.items[]` | ICLR reclaim today's opening gap (yesterday's close) 210.76 at 09:45 ET: 212.08, stop 210.64 (0.7%, 0.19 ranges). Held: money |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `sig-APPN-2026-12-18-break-57.40` | `signals.items[]` | APPN break the flag trendline 57.40 at 09:45 ET: 57.40, now 57.51, stop 56.21 (2.3%, 0.45 ranges). GO |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `sig-GEN-2026-12-18-break-31.75` | `signals.items[]` | GEN break the flag trendline 31.75 at 09:45 ET: 31.75, now 31.84, stop 31.18 (2.1%, 0.61 ranges). GO |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `go-APPN-2026-12-18` | `names[APPN].changes[] -> go; names[APPN].funnel_read.line` | GO APPN: Entry Scanner momentum breakout, buy 57.40, stop 54.52; THROUGH 57.40 now: 57.51 (first seen Fri 18 Dec 22:45 SGT); volume 1.0× its 30-day pace for this time of day; stop 54.52, 5.2% away |
| Fri 18 Dec 22:45 SGT (09:45 ET) | `go-GEN-2026-12-18` | `names[GEN].changes[] -> go; names[GEN].funnel_read.line` | GO GEN: Entry Scanner momentum breakout, buy 31.75, stop 30.66; THROUGH 31.75 now: 31.84 (first seen Fri 18 Dec 22:45 SGT); volume 0.8× its 30-day pace for this time of day; stop 30.66, 3.7% away |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-DUOL-2026-12-18-break-175.56-2` | `signals.items[]` | DUOL break the base top 175.56 at 09:50 ET: 175.56, now 176.22, stop 172.39 (2.2%, 0.40 ranges). GO |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-AMC-2026-12-18-undercut-reclaim-3.56` | `signals.items[]` | AMC reclaim the EMA 9 3.56 at 09:50 ET: 3.58, stop 3.52 (1.7%, 0.25 ranges). Held: money (Undercut and rally set-up not in a strong sector: not) |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-ARGX-2026-12-18-undercut-reclaim-1127.92` | `signals.items[]` | ARGX reclaim yesterday's low 1127.92 at 09:50 ET: 1130.63, stop 1123.40 (0.6%, 0.21 ranges). Held: money |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-ARQT-2026-12-18-break-33.34` | `signals.items[]` | ARQT break yesterday's high 33.34 at 09:50 ET: 33.34, now 33.36, stop 32.75 (1.8%, 0.44 ranges). Held: money |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-AZTA-2026-12-18-break-50.41` | `signals.items[]` | AZTA break yesterday's high 50.41 at 09:50 ET: 50.48, now 50.24, stop 49.53 (1.4%, 0.30 ranges). Held: money |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-BB-2026-12-18-break-13.59` | `signals.items[]` | BB break the base top 13.59 at 09:50 ET: 13.59, now 13.50, stop 11.25 (16.7%, 3.75 ranges); wider than 1 range. Held: trigger (closed back under 13.59) |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-BIIB-2026-12-18-undercut-reclaim-296.52` | `signals.items[]` | BIIB reclaim today's opening gap (yesterday's close) 296.52 at 09:50 ET: 297.85, stop 295.38 (0.8%, 0.24 ranges). Held: money |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-SEPN-2026-12-18-undercut-reclaim-51.74` | `signals.items[]` | SEPN reclaim yesterday's low 51.74 at 09:50 ET: 52.43, stop 51.41 (1.9%, 0.37 ranges). Held: money |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-SNY-2026-12-18-undercut-reclaim-51.66` | `signals.items[]` | SNY reclaim the EMA 21 51.66 at 09:50 ET: 51.73, stop 51.48 (0.5%, 0.24 ranges). Held: money |
| Fri 18 Dec 22:50 SGT (09:50 ET) | `sig-APPN-2026-12-18-break-57.54` | `signals.items[]` | APPN break yesterday's high 57.54 at 09:50 ET: 57.67, now 57.87, stop 56.21 (2.9%, 0.58 ranges). GO |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-CHEF-2026-12-18-break-115.47` | `signals.items[]` | CHEF break the flag trendline 115.47 at 09:55 ET: 115.47, now 115.39, stop 113.75 (1.4%, 0.44 ranges). Held: money |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-CHEF-2026-12-18-break-115.53` | `signals.items[]` | CHEF break yesterday's high 115.53 at 09:55 ET: 115.53, now 115.39, stop 113.75 (1.4%, 0.44 ranges). Held: money |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-CPNG-2026-12-18-break-17.84` | `signals.items[]` | CPNG break yesterday's high 17.84 at 09:55 ET: 17.84, now 17.80, stop 17.54 (1.5%, 0.41 ranges). Held: money |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-OC-2026-12-18-break-129.98` | `signals.items[]` | OC break yesterday's high 129.98 at 09:55 ET: 129.98, now 130.16, stop 127.04 (2.4%, 0.55 ranges). Held: money |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-AXGN-2026-12-18-break-65.94` | `signals.items[]` | AXGN break yesterday's high 65.94 at 09:55 ET: 65.94, now 65.91, stop 65.00 (1.4%, 0.38 ranges). Held: data |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-HAE-2026-12-18-undercut-reclaim-133.67` | `signals.items[]` | HAE reclaim today's opening gap (yesterday's close) 133.67 at 09:55 ET: 133.81, stop 132.12 (1.3%, 0.47 ranges). Held: data |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-PRAX-2026-12-18-break-369.78` | `signals.items[]` | PRAX break yesterday's high 369.78 at 09:55 ET: 369.78, now 368.63, stop 357.43 (3.0%, 0.45 ranges). Held: money |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-SEPN-2026-12-18-break-52.95` | `signals.items[]` | SEPN break the flag trendline 52.95 at 09:55 ET: 52.95, now 52.74, stop 51.41 (2.5%, 0.48 ranges). Held: money |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-SNY-2026-12-18-break-51.80` | `signals.items[]` | SNY break yesterday's high 51.80 at 09:55 ET: 51.80, now 51.83, stop 51.48 (0.7%, 0.34 ranges). Held: money |
| Fri 18 Dec 22:55 SGT (09:55 ET) | `sig-VRDN-2026-12-18-break-40.81` | `signals.items[]` | VRDN break yesterday's high 40.81 at 09:55 ET: 40.81, now 40.84, stop 40.12 (1.8%, 0.43 ranges). Held: money |
| Fri 18 Dec 23:00 SGT (10:00 ET) | `sig-CHEF-2026-12-18-break-115.47-2` | `signals.items[]` | CHEF break the flag trendline 115.47 at 10:00 ET: 115.51, now 115.80, stop 113.75 (1.8%, 0.54 ranges). Held: money |
| Fri 18 Dec 23:00 SGT (10:00 ET) | `sig-CHEF-2026-12-18-break-115.53-2` | `signals.items[]` | CHEF break yesterday's high 115.53 at 10:00 ET: 115.53, now 115.80, stop 113.75 (1.8%, 0.54 ranges). Held: money |
| Fri 18 Dec 23:00 SGT (10:00 ET) | `sig-CPNG-2026-12-18-break-17.84-2` | `signals.items[]` | CPNG break yesterday's high 17.84 at 10:00 ET: 17.84, now 17.88, stop 17.54 (1.9%, 0.53 ranges). Held: money |
| Fri 18 Dec 23:00 SGT (10:00 ET) | `sig-AXGN-2026-12-18-break-65.94-2` | `signals.items[]` | AXGN break yesterday's high 65.94 at 10:00 ET: 65.94, now 66.16, stop 65.00 (1.8%, 0.48 ranges). Held: data |
| Fri 18 Dec 23:00 SGT (10:00 ET) | `sig-PRAX-2026-12-18-break-369.78-2` | `signals.items[]` | PRAX break yesterday's high 369.78 at 10:00 ET: 369.78, now 371.00, stop 357.43 (3.7%, 0.54 ranges). Held: money |
| Fri 18 Dec 23:00 SGT (10:00 ET) | `sig-REGN-2026-12-18-undercut-reclaim-1017.55` | `signals.items[]` | REGN reclaim yesterday's low 1017.55 at 10:00 ET: 1022.62, stop 1011.55 (1.1%, 0.40 ranges). Held: money |
| Fri 18 Dec 23:00 SGT (10:00 ET) | `sig-SEPN-2026-12-18-break-52.95-2` | `signals.items[]` | SEPN break the flag trendline 52.95 at 10:00 ET: 52.95, now 52.69, stop 51.41 (2.4%, 0.47 ranges). Held: money |
| Fri 18 Dec 23:05 SGT (10:05 ET) | `sig-ETON-2026-12-18-undercut-reclaim-70.35` | `signals.items[]` | ETON reclaim today's opening gap (yesterday's close) 70.35 at 10:05 ET: 70.93, stop 69.79 (1.6%, 0.28 ranges). Held: money |
| Fri 18 Dec 23:05 SGT (10:05 ET) | `sig-SEPN-2026-12-18-break-52.95-3` | `signals.items[]` | SEPN break the flag trendline 52.95 at 10:05 ET: 53.46, now 52.24, stop 51.41 (1.6%, 0.30 ranges). Held: money |
| Fri 18 Dec 23:05 SGT (10:05 ET) | `sig-SEPN-2026-12-18-break-53.34` | `signals.items[]` | SEPN break the base top 53.34 at 10:05 ET: 53.46, now 52.24, stop 51.41 (1.6%, 0.30 ranges). Held: money |
| Fri 18 Dec 23:10 SGT (10:10 ET) | `sig-XERS-2026-12-18-break-20.65` | `signals.items[]` | XERS break yesterday's high 20.65 at 10:10 ET: 20.65, now 20.66, stop 20.43 (1.1%, 0.31 ranges). Held: money |
| Fri 18 Dec 23:15 SGT (10:15 ET) | `sig-SEPN-2026-12-18-break-52.95-4` | `signals.items[]` | SEPN break the flag trendline 52.95 at 10:15 ET: 52.97, stop 51.41 (2.9%, 0.57 ranges). Held: money |
| Fri 18 Dec 23:20 SGT (10:20 ET) | `sig-AZTA-2026-12-18-break-50.41-2` | `signals.items[]` | AZTA break yesterday's high 50.41 at 10:20 ET: 50.41, now 50.42, stop 49.53 (1.8%, 0.38 ranges). Held: money |
| Fri 18 Dec 23:20 SGT (10:20 ET) | `sig-MGRT-2026-12-18-undercut-reclaim-158.00` | `signals.items[]` | MGRT reclaim today's opening gap (yesterday's close) 158.00 at 10:20 ET: 161.47, stop 157.32 (2.6%, 0.34 ranges). GO |
| Fri 18 Dec 23:25 SGT (10:25 ET) | `sig-AVPT-2026-12-18-break-19.29` | `signals.items[]` | AVPT break the base top 19.29 at 10:25 ET: 19.29, now 19.38, stop 18.59 (4.1%, 1.13 ranges); wider than 1 range. GO |
| Fri 18 Dec 23:25 SGT (10:25 ET) | `sig-KYMR-2026-12-18-undercut-reclaim-155.27` | `signals.items[]` | KYMR reclaim the EMA 21 155.27 at 10:25 ET: 156.56, stop 154.25 (1.5%, 0.26 ranges). Held: money |
| Fri 18 Dec 23:25 SGT (10:25 ET) | `sig-LIVN-2026-12-18-break-98.43` | `signals.items[]` | LIVN break yesterday's high 98.43 at 10:25 ET: 98.47, now 98.44, stop 96.85 (1.6%, 0.59 ranges). Held: money |
| Fri 18 Dec 23:25 SGT (10:25 ET) | `sig-ONC-2026-12-18-undercut-reclaim-444.58` | `signals.items[]` | ONC reclaim today's opening gap (yesterday's close) 444.58 at 10:25 ET: 447.11, stop 443.78 (0.7%, 0.30 ranges). Held: money |
| Fri 18 Dec 23:25 SGT (10:25 ET) | `sig-VKTX-2026-12-18-undercut-reclaim-38.80` | `signals.items[]` | VKTX reclaim yesterday's low 38.80 at 10:25 ET: 38.90, stop 38.08 (2.1%, 0.34 ranges). Held: money |
| Fri 18 Dec 23:30 SGT (10:30 ET) | `sig-BIIB-2026-12-18-break-301.66` | `signals.items[]` | BIIB break yesterday's high 301.66 at 10:30 ET: 301.66, now 300.31, stop 295.38 (1.6%, 0.47 ranges). Held: money |
| Fri 18 Dec 23:30 SGT (10:30 ET) | `sig-MRVI-2026-12-18-break-8.15` | `signals.items[]` | MRVI break the flag trendline 8.15 at 10:30 ET: 8.15, now 8.18, stop 7.92 (3.2%, 0.51 ranges). Held: money |
| Fri 18 Dec 23:30 SGT (10:30 ET) | `sig-MRVI-2026-12-18-break-8.16` | `signals.items[]` | MRVI break yesterday's high 8.16 at 10:30 ET: 8.16, now 8.18, stop 7.92 (3.2%, 0.51 ranges). Held: money |
| Fri 18 Dec 23:30 SGT (10:30 ET) | `sig-ZETA-2026-12-18-break-38.65` | `signals.items[]` | ZETA break the base top 38.65 at 10:30 ET: 38.65, now 38.53, stop 37.14 (3.6%, 0.63 ranges). Held: set-up (late in the run: base #6) |
| Fri 18 Dec 23:35 SGT (10:35 ET) | `sig-ARGX-2026-12-18-undercut-reclaim-1134.21` | `signals.items[]` | ARGX reclaim the EMA 9 1134.21 at 10:35 ET: 1134.22, stop 1123.40 (1.0%, 0.32 ranges). Held: money |
| Fri 18 Dec 23:35 SGT (10:35 ET) | `sig-VCEL-2026-12-18-break-62.85` | `signals.items[]` | VCEL break the flag trendline 62.85 at 10:35 ET: 62.85, now 63.41, stop 61.02 (3.8%, 1.13 ranges); wider than 1 range; stretch 3.9 at the break, 4.1 now. Held: money |
| Fri 18 Dec 23:35 SGT (10:35 ET) | `sig-VCEL-2026-12-18-break-62.99` | `signals.items[]` | VCEL break yesterday's high 62.99 at 10:35 ET: 62.99, now 63.41, stop 61.02 (3.8%, 1.13 ranges); wider than 1 range; stretch 3.9 at the break, 4.1 now. Held: money |
| Fri 18 Dec 23:40 SGT (10:40 ET) | `sig-HAE-2026-12-18-break-134.48-2` | `signals.items[]` | HAE break yesterday's high 134.48 at 10:40 ET: 134.51, now 134.46, stop 132.12 (1.7%, 0.66 ranges). Held: data |
| Fri 18 Dec 23:40 SGT (10:40 ET) | `sig-MRNA-2026-12-18-undercut-reclaim-234.78` | `signals.items[]` | MRNA reclaim the swing low of 12-03 234.78 at 10:40 ET: 237.40, stop 226.35 (4.7%, 0.56 ranges). Held: data |
| Fri 18 Dec 23:40 SGT (10:40 ET) | `sig-MRNA-2026-12-18-undercut-reclaim-234.48` | `signals.items[]` | MRNA reclaim the EMA 9 234.48 at 10:40 ET: 237.40, stop 226.35 (4.7%, 0.56 ranges). Held: data |
| Fri 18 Dec 23:40 SGT (10:40 ET) | `sig-MRNA-2026-12-18-undercut-reclaim-233.83` | `signals.items[]` | MRNA reclaim the EMA 21 233.83 at 10:40 ET: 237.40, stop 226.35 (4.7%, 0.56 ranges). Held: data |
| Fri 18 Dec 23:45 SGT (10:45 ET) | `sig-BCO-2026-12-18-break-127.11` | `signals.items[]` | BCO break the flag trendline 127.11 at 10:45 ET: 127.11, now 127.13, stop 123.15 (3.1%, 1.06 ranges); wider than 1 range. Held: money |
| Fri 18 Dec 23:45 SGT (10:45 ET) | `sig-REGN-2026-12-18-undercut-reclaim-1023.50` | `signals.items[]` | REGN reclaim the EMA 9 1023.50 at 10:45 ET: 1025.32, stop 1011.55 (1.3%, 0.50 ranges). Held: money |
| Fri 18 Dec 23:45 SGT (10:45 ET) | `sig-REGN-2026-12-18-undercut-reclaim-1023.72` | `signals.items[]` | REGN reclaim today's opening gap (yesterday's close) 1023.72 at 10:45 ET: 1025.32, stop 1011.55 (1.3%, 0.50 ranges). Held: money |
| Fri 18 Dec 23:50 SGT (10:50 ET) | `sig-ICLR-2026-12-18-break-214.45` | `signals.items[]` | ICLR break yesterday's high 214.45 at 10:50 ET: 214.45, now 213.80, stop 210.51 (1.5%, 0.43 ranges). Held: money |
| Fri 18 Dec 23:50 SGT (10:50 ET) | `sig-TENB-2026-12-18-break-58.43` | `signals.items[]` | TENB break the base top 58.43 at 10:50 ET: 58.43, now 58.40, stop 55.05 (5.7%, 1.05 ranges); wider than 1 range. Held: set-up (late in the run: base #5) |
| Fri 18 Dec 23:55 SGT (10:55 ET) | `sig-CHEF-2026-12-18-break-118.51` | `signals.items[]` | CHEF break the base top 118.51 at 10:55 ET: 118.51, now 118.61, stop 113.75 (4.1%, 1.29 ranges); wider than 1 range. Held: money |
| Fri 18 Dec 23:55 SGT (10:55 ET) | `sig-BIIB-2026-12-18-break-301.66-2` | `signals.items[]` | BIIB break yesterday's high 301.66 at 10:55 ET: 301.66, now 301.03, stop 295.38 (1.9%, 0.54 ranges). Held: money |
| Fri 18 Dec 23:55 SGT (10:55 ET) | `sig-TENB-2026-12-18-break-58.43-2` | `signals.items[]` | TENB break the base top 58.43 at 10:55 ET: 58.43, now 58.23, stop 55.05 (5.5%, 1.00 ranges). Held: set-up (late in the run: base #5) |
| Sat 19 Dec 00:00 SGT (11:00 ET) | `sig-CVLT-2026-12-18-break-181.03` | `signals.items[]` | CVLT break the flag trendline 181.03 at 11:00 ET: 181.03, now 181.45, stop 174.63 (3.8%, 0.84 ranges). GO |
| Sat 19 Dec 00:00 SGT (11:00 ET) | `sig-TENB-2026-12-18-break-58.43-3` | `signals.items[]` | TENB break the base top 58.43 at 11:00 ET: 58.43, now 58.72, stop 55.05 (6.3%, 1.15 ranges); wider than 1 range. Held: set-up (late in the run: base #5) |
| Sat 19 Dec 00:00 SGT (11:00 ET) | `sig-VCEL-2026-12-18-break-63.83` | `signals.items[]` | VCEL break the base top 63.83 at 11:00 ET: 63.83, now 63.86, stop 61.02 (4.4%, 1.34 ranges); wider than 1 range. Held: money |
| Sat 19 Dec 00:05 SGT (11:05 ET) | `sig-BIIB-2026-12-18-break-301.66-3` | `signals.items[]` | BIIB break yesterday's high 301.66 at 11:05 ET: 301.66, now 300.47, stop 295.38 (1.7%, 0.49 ranges). Held: money |
| Sat 19 Dec 00:15 SGT (11:15 ET) | `sig-MRNA-2026-12-18-undercut-reclaim-239.25` | `signals.items[]` | MRNA reclaim yesterday's low 239.25 at 11:15 ET: 239.42, stop 226.35 (5.5%, 0.66 ranges). Held: data |
| Sat 19 Dec 00:25 SGT (11:25 ET) | `sig-CDW-2026-12-18-break-188.86` | `signals.items[]` | CDW break the base top 188.86 at 11:25 ET: 188.86, now 189.31, stop 178.97 (5.5%, 1.38 ranges); wider than 1 range. Held: set-up (its themes are all trending down) |
| Sat 19 Dec 00:25 SGT (11:25 ET) | `sig-HAE-2026-12-18-break-134.48-3` | `signals.items[]` | HAE break yesterday's high 134.48 at 11:25 ET: 134.48, now 134.49, stop 132.12 (1.8%, 0.67 ranges). Held: data |
| Sat 19 Dec 00:30 SGT (11:30 ET) | `sig-REGN-2026-12-18-break-1032.82` | `signals.items[]` | REGN break the flag trendline 1032.82 at 11:30 ET: 1032.82, now 1032.31, stop 1011.55 (2.0%, 0.75 ranges). Held: money |
| Sat 19 Dec 00:35 SGT (11:35 ET) | `sig-REGN-2026-12-18-break-1032.82-2` | `signals.items[]` | REGN break the flag trendline 1032.82 at 11:35 ET: 1032.82, now 1032.86, stop 1011.55 (2.1%, 0.77 ranges). Held: money |
| Sat 19 Dec 00:40 SGT (11:40 ET) | `sig-ICLR-2026-12-18-break-214.45-2` | `signals.items[]` | ICLR break yesterday's high 214.45 at 11:40 ET: 214.45, now 214.17, stop 210.51 (1.7%, 0.47 ranges). Held: money |
| Sat 19 Dec 00:45 SGT (11:45 ET) | `sig-AZTA-2026-12-18-break-51.46` | `signals.items[]` | AZTA break the base top 51.46 at 11:45 ET: 51.46, now 51.53, stop 49.53 (3.9%, 0.84 ranges). Held: money |
| Sat 19 Dec 00:45 SGT (11:45 ET) | `sig-BIIB-2026-12-18-break-301.66-4` | `signals.items[]` | BIIB break yesterday's high 301.66 at 11:45 ET: 301.66, now 301.47, stop 295.38 (2.0%, 0.58 ranges). Held: money |
| Sat 19 Dec 00:45 SGT (11:45 ET) | `sig-ICLR-2026-12-18-break-214.45-3` | `signals.items[]` | ICLR break yesterday's high 214.45 at 11:45 ET: 214.45, now 214.84, stop 210.51 (2.0%, 0.56 ranges). Held: money |
| Sat 19 Dec 00:50 SGT (11:50 ET) | `sig-BIIB-2026-12-18-break-301.66-5` | `signals.items[]` | BIIB break yesterday's high 301.66 at 11:50 ET: 301.66, now 301.38, stop 295.38 (2.0%, 0.57 ranges). Held: money |
| Sat 19 Dec 00:55 SGT (11:55 ET) | `sig-BCO-2026-12-18-break-129.54` | `signals.items[]` | BCO break the base top 129.54 at 11:55 ET: 129.54, now 129.56, stop 123.15 (4.9%, 1.71 ranges); wider than 1 range. Held: money |
| Sat 19 Dec 00:55 SGT (11:55 ET) | `sig-BIIB-2026-12-18-break-301.66-6` | `signals.items[]` | BIIB break yesterday's high 301.66 at 11:55 ET: 301.66, now 301.82, stop 295.38 (2.1%, 0.62 ranges). Held: money |
| Sat 19 Dec 01:00 SGT (12:00 ET) | `go-SAIL-2026-12-18` | `names[SAIL].changes[] -> go; names[SAIL].funnel_read.line` | GO SAIL: Entry Scanner momentum breakout, buy 25.69, stop 23.92; opened above 25.69 at 25.74 (gap +0.2%); now 26.39; volume 1.0× its 30-day pace for this time of day; stop 23.92, 9.4% away |
| Sat 19 Dec 01:25 SGT (12:25 ET) | `sig-ETON-2026-12-18-break-72.66` | `signals.items[]` | ETON break the base top 72.66 at 12:25 ET: 72.66, now 73.04, stop 69.79 (4.4%, 0.81 ranges). Held: money |
| Sat 19 Dec 01:50 SGT (12:50 ET) | `sig-SEPN-2026-12-18-break-53.34-2` | `signals.items[]` | SEPN break the base top 53.34 at 12:50 ET: 53.34, now 53.09, stop 51.41 (3.2%, 0.61 ranges). Held: money |
| Sat 19 Dec 02:30 SGT (13:30 ET) | `sig-MGRT-2026-12-18-break-171.46` | `signals.items[]` | MGRT break yesterday's high 171.46 at 13:30 ET: 171.46, now 171.65, stop 157.32 (8.3%, 1.19 ranges); wider than 1 range. GO |
| Sat 19 Dec 02:30 SGT (13:30 ET) | `sig-SEPN-2026-12-18-break-53.34-3` | `signals.items[]` | SEPN break the base top 53.34 at 13:30 ET: 53.34, now 53.15, stop 51.41 (3.3%, 0.63 ranges). Held: money |
| Sat 19 Dec 02:35 SGT (13:35 ET) | `sig-SEPN-2026-12-18-break-53.34-4` | `signals.items[]` | SEPN break the base top 53.34 at 13:35 ET: 53.34, now 53.23, stop 51.41 (3.4%, 0.66 ranges). Held: money |

The premarket push carries `premarket_confirm.push_text` (one line under 200 characters); the cards hold the rest. Full texts: `timeline.json`.

## Momentum Breakout in the book: the GO count before and after

- Out of the book (`MB_IN_BEST = False`): 1 GO push: CDW at Sat 19 Dec 01:00 SGT (12:00 ET).
- In the book (`MB_IN_BEST = True`): 7 GO pushes: AVPT at Fri 18 Dec 22:35 SGT (09:35 ET); PLTR at Fri 18 Dec 22:35 SGT (09:35 ET); DUOL at Fri 18 Dec 22:40 SGT (09:40 ET); PAY at Fri 18 Dec 22:40 SGT (09:40 ET); APPN at Fri 18 Dec 22:45 SGT (09:45 ET); GEN at Fri 18 Dec 22:45 SGT (09:45 ET); SAIL at Sat 19 Dec 01:00 SGT (12:00 ET).
- Names that change: every GO with Momentum Breakout in is a Momentum Breakout line. CDW drops out: with an MB row it carries the Entry Scanner's warning "its themes are all trending down" as a block. PEB drops out of the able list: its MB stop is 1.01 daily ranges from the line, over the 1.0 limit (row 22).
- Budget: 769 names read MB WATCH as their best set-up on 17 Dec. An MB WATCH enters the book's own lane only when it also clears the strong-group and leader layers (the rule the moving-average set-ups follow), so the book has 159 names, not 854; ticked and armed names get it either way.

## PANW, NTSK and BB

| Name | 17 Dec night | 18 Dec session | Pushed? |
|---|---|---|---|
| PANW | MB READY, line 464.84, stop 440.54 (skip floor; swing 420.48 is 1.83 ranges away), base #3: able to GO | Testing, stopped at trigger: Trigger: opened above 464.84 at 479.69 (gap +2.9%); now 487.06; volume 1.2× its 30-day pace for this time of day; stop 440.54, 9.6% away; held: met, but past the scan's do-not-chase line 475.31; already 4.8% above 464.84: extended | no |
| NTSK | MB WATCH, line 36.41, stop 33.84, base #3: able to GO | Testing, stopped at trigger: Trigger: opened above 36.41 at 37.44 (gap +3.9%); now 39.25; volume 1.8× its 30-day pace for this time of day; stop 33.84, 13.8% away; held: met, but past the scan's do-not-chase line 36.76; already 7.8% above 36.41: extended; stretched 4.8 daily ranges above the EMA 50 at 39.25 (limit 4, PB 979) | no |
| BB | MB WATCH, line 11.79, stop 11.18: stopped at Trigger at the close (row 22: the stop 1.01 daily ranges from the line, over the 1.0 limit); the scanner's night stretch (4.1) is a preview, the stretch is read at the entry | Testing, stopped at trigger: Trigger: THROUGH 11.79 now: 12.57 (first seen Fri 18 Dec 22:35 SGT); volume 2.8× its 30-day pace for this time of day; stop 11.18, 11.1% away; held: already 6.6% above 11.79: extended; stretched 5.0 daily ranges above the EMA 50 at 12.57 (limit 4, PB 979); stop is 1.01 daily ranges away, over the 1 limit | no |

## His 5-minute tactics (phase 2): 16, 17 and 18 Dec, each from the night before

**Answer first: all three of his fills would have been pushed at 22:35 SGT (09:35 New York), the first check after the candle, and none would have been GO.** With the stretch now read at the entry (the night value is only a preview): PANW 17 Dec and NTSK 17 Dec stop at Set-up on the 16 Dec Entry Scanner's no-buy "the market reads risk off" (FUNNEL row 1, the PM's decision, unchanged); at their own prices they read 2.8 and 3.3 daily ranges over the EMA 50, inside the limit. BB 18 Dec stops at Trigger: 3.8 ranges at the break of 11.81 but 4.2 at the push price 12.09 (the candle's close), and the push price decides. On 18 Dec (the trigger book's own funnel, the monitor replayed to **18 Dec 13:30 ET**; the close is not in) 13 names gave a GO signal: APPN, AVPT, CHKP, CVLT, DUOL, GEN, IOT, MGRT, PAY, PLTR, SAIL, SHOP, U.

**Pushes per session (every signal is one push):**

| Session | Read | Signals pushed | GO | Held | Names GO |
|---|---|---|---|---|---|
| 16 Dec (night of 15 Dec) | the desk (night-list layers) | 118 | 0 | 118 | 0 |
| 16 Dec | WHAT-IF: the weather no-buy left out | 118 | 36 | 82 | 15 |
| 17 Dec (night of 16 Dec) | the desk (night-list layers) | 151 | 0 | 151 | 0 |
| 17 Dec | WHAT-IF: the weather no-buy left out | 151 | 39 | 112 | 20 |
| 18 Dec (night of 17 Dec, to 18 Dec 13:30 ET) | the desk (the monitor, the trigger book's funnel) | 178 | 25 | 153 | 13 |

A break whose candle closed back under its level is pushed held ("closed back under"), and a later re-cross is a new signal (id ending -2, -3 ...): on 18 Dec 33 of the pushes are such re-crosses.

**A rule conflict, reported and not changed:** FUNNEL.md row 1 says the weather "narrows the field; it never blocks on its own", but the Entry Scanner adds "the market reads risk off" as a no-buy whenever the Weather reads RISK OFF, and a no-buy holds the name at Set-up. On 15 and 16 Dec that line held every name. The WHAT-IF (labelled, not the desk's read) leaves only that line out; the PM decides.

### The three fills

Stretch = daily ranges above the EMA 50 (the night's EMA 50 and the Momentum Breakout's daily range: PANW 389.41 and 25.0; NTSK 26.48 and 2.48; BB 9.55 and 0.60). His price is his fill; the push price is the candle's close, what the PM could get when the push goes out.

| Fill | Pushed (SGT / New York) | Signal | Price, push price | Stop (day's low) | Stretch: his price / the signal / the push | Stops at |
|---|---|---|---|---|---|---|
| PANW 17 Dec 459.57 (about 09:40) | 22:35 SGT / 09:35 ET | break the flag trendline 455.60 (PB 478) | 461.57, 459.97 | 451.88 (1.8%, 0.32 ranges) | 2.8 at 459.57 / 2.89 / 2.82 | Stopped at Set-up: the market reads risk off |
| PANW 17 Dec 459.57 (about 09:40) | 22:35 SGT / 09:35 ET | break yesterday's high 459.26 (PB 658) | 461.57, 459.97 | 451.88 (1.8%, 0.32 ranges) | 2.8 at 459.57 / 2.89 / 2.82 | Stopped at Set-up: the market reads risk off |
| PANW 17 Dec 459.57 (about 09:40) | 22:35 SGT / 09:35 ET | undercut-reclaim today's opening gap (yesterday's close) 455.27 (PB 519; the gap's edge: ours) | 459.97, 459.97 | 451.88 (1.8%, 0.32 ranges) | 2.8 at 459.57 / 2.82 / 2.82 | Stopped at Set-up: the market reads risk off |
| NTSK 17 Dec 34.68 | 22:35 SGT / 09:35 ET | undercut-reclaim yesterday's low 34.62 (PB 650) | 34.68, 34.68 | 32.87 (5.2%, 0.73 ranges) | 3.3 at 34.68 / 3.31 / 3.31 | Stopped at Set-up: the market reads risk off; preview: 4.1 daily ranges stretched above its 50-day (limit 4) |
| NTSK 17 Dec 34.68 | 22:35 SGT / 09:35 ET | undercut-reclaim the EMA 9 33.80 (PB 548, 585) | 34.68, 34.68 | 32.87 (5.2%, 0.73 ranges) | 3.3 at 34.68 / 3.31 / 3.31 | Stopped at Set-up: the market reads risk off; preview: 4.1 daily ranges stretched above its 50-day (limit 4) |
| BB 18 Dec 11.82 (09:30 bar; 11.48 premarket) | 22:35 SGT / 09:35 ET | break the flag trendline 11.79 (PB 478) | 11.79, 12.09 | 11.25 (6.9%, 1.4 ranges); FLAG: wider than 1 range | 3.2 at 11.48 and 3.8 at 11.82 / 3.73 / 4.23 | Stopped at Trigger: stretched 4.2 daily ranges above the EMA 50 now; preview: 4.1 daily ranges stretched above its 50-day (limit 4; at the close, a preview) |
| BB 18 Dec 11.82 (09:30 bar; 11.48 premarket) | 22:35 SGT / 09:35 ET | break yesterday's high 11.81 (PB 658) | 11.81, 12.09 | 11.25 (6.9%, 1.4 ranges); FLAG: wider than 1 range | 3.2 at 11.48 and 3.8 at 11.82 / 3.77 / 4.23 | Stopped at Trigger: stretched 4.2 daily ranges above the EMA 50 now; preview: 4.1 daily ranges stretched above its 50-day (limit 4; at the close, a preview) |
| BB 18 Dec 11.82 (09:30 bar; 11.48 premarket) | 22:35 SGT / 09:35 ET | undercut-reclaim yesterday's low 11.31 (PB 650) | 12.09, 12.09 | 11.25 (6.9%, 1.4 ranges); FLAG: wider than 1 range | 3.2 at 11.48 and 3.8 at 11.82 / 4.23 / 4.23 | Stopped at Trigger: stretched 4.2 daily ranges above the EMA 50 now; preview: 4.1 daily ranges stretched above its 50-day (limit 4; at the close, a preview) |

- **PANW 17 Dec.** The first candle opened 461.57 over the 16 Dec close (455.27), flushed to 451.88 and closed 459.97, back over the gap's edge and VWAP: pushed at 09:35 New York; his 459.57 is 0.40 under. Stopped at Set-up by the weather no-buy only; GO in the WHAT-IF.
- **NTSK 17 Dec.** The first candle undercut the 16 Dec low (34.62) and the EMA 9 (33.80) and closed 34.68 over both and over VWAP: his fill to the cent. The night's "4.1 daily ranges stretched above its 50-day" (simple 50-day, at the 16 Dec close) is now a preview; at 34.68 it reads 3.3 on the EMA 50. Stopped at Set-up by the weather no-buy only; GO in the WHAT-IF.
- **BB 18 Dec.** The 09:30 candle broke the flag line (11.79) and yesterday's high (11.81); his 11.82 is one cent over, 3.8 ranges. The candle closed 12.09 (4.2), so the push is held at Trigger and says both numbers. The stop at the day's low (11.25) is 1.40 ranges under the push price: a flag, never a withhold. **His 11.48 fill was premarket: his text gives no premarket entry (PB 25, 345), so the tactics read from the 09:30 candle.** A separate reading of his chart (2.93 at 11.48, 3.37 at 11.82) is lower than ours (3.2 and 3.8); its EMA 50 and range are not on this machine; ours are the night's EMA 50 9.55 and the Momentum Breakout's range 0.60.

### Every GO signal and what happened to the last bar in hand (18 Dec 13:30 ET)

The result is a reading only (AQE makes no decision and sets no size): did the price trade under the stop after the push, the last price, and the move in R (the push price less the stop). 16 and 17 Dec are the WHAT-IF (the desk's read gave no GO those days).


**16 Dec (WHAT-IF, night of 15 Dec): 36 GO signals on 15 names.**

| Push (New York) | Name | Signal | Push price | Stop | Stop hit? | Last | Move |
|---|---|---|---|---|---|---|---|
| 09:35 | MGNI | undercut-reclaim the EMA 9 30.06 | 30.91 | 30.03 (0.75 ranges) | no | 32.96 (18 Dec 13:30 ET) | 6.6%, 2.33R |
| 09:35 | MGNI | undercut-reclaim today's opening gap (yesterday's close) 30.18 | 30.91 | 30.03 (0.75 ranges) | no | 32.96 (18 Dec 13:30 ET) | 6.6%, 2.33R |
| 09:35 | PANW | break the flag trendline 441.50 | 454.30 | 445.51 (0.35 ranges) | yes, 16 Dec 11:00 ET | 487.06 (18 Dec 13:30 ET) | 7.2%, 3.73R |
| 09:35 | PANW | break yesterday's high 448.12 | 454.30 | 445.51 (0.35 ranges) | yes, 16 Dec 11:00 ET | 487.06 (18 Dec 13:30 ET) | 7.2%, 3.73R |
| 09:35 | S | break the flag trendline 31.61 | 32.41 | 31.91 (0.28 ranges) | yes, 16 Dec 09:35 ET | 34.17 (18 Dec 13:30 ET) | 5.4%, 3.52R |
| 09:35 | S | break yesterday's high 32.04 | 32.41 | 31.91 (0.28 ranges) | yes, 16 Dec 09:35 ET | 34.17 (18 Dec 13:30 ET) | 5.4%, 3.52R |
| 09:35 | SAIL | undercut-reclaim today's opening gap (yesterday's close) 24.22 | 24.34 | 24.08 (0.15 ranges) | yes, 16 Dec 11:00 ET | 26.63 (18 Dec 13:30 ET) | 9.4%, 8.81R |
| 09:35 | TFX | undercut-reclaim yesterday's low 163.29 | 163.51 | 163.04 (0.1 ranges) | yes, 16 Dec 09:45 ET | 166.19 (18 Dec 13:30 ET) | 1.6%, 5.69R |
| 09:40 | KOD | break the flag trendline 121.12 | 121.48 | 117.59 (0.58 ranges) | no | 123.54 (18 Dec 13:30 ET) | 1.7%, 0.53R |
| 09:40 | KOD | undercut-reclaim yesterday's low 118.10 | 121.48 | 117.59 (0.58 ranges) | no | 123.54 (18 Dec 13:30 ET) | 1.7%, 0.53R |
| 09:40 | KOD | undercut-reclaim the EMA 9 118.01 | 121.48 | 117.59 (0.58 ranges) | no | 123.54 (18 Dec 13:30 ET) | 1.7%, 0.53R |
| 09:40 | MGNI | break yesterday's high 30.94 | 31.07 | 30.03 (0.88 ranges) | no | 32.96 (18 Dec 13:30 ET) | 6.1%, 1.82R |
| 09:40 | PVLA | undercut-reclaim today's opening gap (yesterday's close) 175.00 | 176.04 | 174.45 (0.18 ranges) | yes, 16 Dec 09:45 ET | 183.70 (18 Dec 13:30 ET) | 4.4%, 4.82R |
| 09:40 | SN | undercut-reclaim yesterday's low 241.23 | 242.81 | 241.00 (0.19 ranges) | yes, 16 Dec 09:40 ET | 250.56 (18 Dec 13:30 ET) | 3.2%, 4.28R |
| 09:45 | HAE | break the flag trendline 128.61 | 128.72 | 126.83 (0.55 ranges) | no | 133.27 (18 Dec 13:30 ET) | 3.5%, 2.41R |
| 09:45 | HAE | break yesterday's high 128.65 | 128.72 | 126.83 (0.55 ranges) | no | 133.27 (18 Dec 13:30 ET) | 3.5%, 2.41R |
| 09:45 | KOD | break the base top 123.00 | 123.89 | 117.59 (0.93 ranges) | no | 123.54 (18 Dec 13:30 ET) | -0.3%, -0.06R |
| 10:00 | BCO | undercut-reclaim yesterday's low 122.86 | 123.42 | 122.14 (0.34 ranges) | yes, 17 Dec 09:30 ET | 128.15 (18 Dec 13:30 ET) | 3.8%, 3.7R |
| 10:00 | BCO | undercut-reclaim the swing low of 12-03 122.15 | 123.42 | 122.14 (0.34 ranges) | yes, 17 Dec 09:30 ET | 128.15 (18 Dec 13:30 ET) | 3.8%, 3.7R |
| 10:00 | BCO | undercut-reclaim today's opening gap (yesterday's close) 123.20 | 123.42 | 122.14 (0.34 ranges) | yes, 17 Dec 09:30 ET | 128.15 (18 Dec 13:30 ET) | 3.8%, 3.7R |
| 10:05 | TFX | undercut-reclaim the swing low of 12-10 162.77 | 163.47 | 162.33 (0.25 ranges) | no | 166.19 (18 Dec 13:30 ET) | 1.7%, 2.38R |
| 10:05 | TFX | undercut-reclaim the EMA 21 162.87 | 163.47 | 162.33 (0.25 ranges) | no | 166.19 (18 Dec 13:30 ET) | 1.7%, 2.38R |
| 10:15 | FWONA | undercut-reclaim yesterday's low 105.91 | 105.98 | 104.83 (0.43 ranges) | no | 105.94 (18 Dec 13:30 ET) | -0.0%, -0.04R |
| 10:25 | LIVN | undercut-reclaim yesterday's low 97.00 | 97.03 | 96.30 (0.26 ranges) | yes, 17 Dec 09:30 ET | 98.09 (18 Dec 13:30 ET) | 1.1%, 1.45R |
| 10:25 | SN | undercut-reclaim the EMA 21 239.37 | 239.83 | 237.36 (0.26 ranges) | no | 250.56 (18 Dec 13:30 ET) | 4.5%, 4.34R |
| 10:40 | S | undercut-reclaim today's opening gap (yesterday's close) 31.83 | 32.06 | 31.44 (0.35 ranges) | yes, 16 Dec 11:05 ET | 34.17 (18 Dec 13:30 ET) | 6.6%, 3.4R |
| 10:55 | CHKP | undercut-reclaim the EMA 21 166.20 | 167.38 | 166.14 (0.19 ranges) | yes, 16 Dec 11:05 ET | 174.35 (18 Dec 13:30 ET) | 4.2%, 5.62R |
| 11:05 | AVPT | break yesterday's high 18.07 | 18.07 | 17.82 (0.36 ranges) | no | 19.02 (18 Dec 13:30 ET) | 5.3%, 3.81R |
| 11:15 | AVPT | break the flag trendline 18.09 | 18.17 | 17.82 (0.5 ranges) | no | 19.02 (18 Dec 13:30 ET) | 4.7%, 2.44R |
| 11:45 | SAIL | undercut-reclaim yesterday's low 23.60 | 24.17 | 23.45 (0.4 ranges) | no | 26.63 (18 Dec 13:30 ET) | 10.2%, 3.42R |
| 11:45 | SAIL | undercut-reclaim the EMA 21 23.49 | 24.17 | 23.45 (0.4 ranges) | no | 26.63 (18 Dec 13:30 ET) | 10.2%, 3.42R |
| 11:50 | CHKP | undercut-reclaim yesterday's low 165.44 | 166.44 | 164.68 (0.27 ranges) | yes, 16 Dec 15:45 ET | 174.35 (18 Dec 13:30 ET) | 4.8%, 4.49R |
| 14:35 | SN | undercut-reclaim today's opening gap (yesterday's close) 243.33 | 243.56 | 237.36 (0.66 ranges) | no | 250.56 (18 Dec 13:30 ET) | 2.9%, 1.13R |
| 15:00 | PVLA | break the flag trendline 179.89 | 180.35 | 173.19 (0.83 ranges) | no | 183.70 (18 Dec 13:30 ET) | 1.9%, 0.47R |
| 15:00 | PVLA | break the base top 179.95 | 180.35 | 173.19 (0.83 ranges) | no | 183.70 (18 Dec 13:30 ET) | 1.9%, 0.47R |
| 15:10 | MBX | break yesterday's high 83.64 | 83.64 | 80.60 (0.49 ranges) | yes, 17 Dec 15:50 ET | 79.80 (18 Dec 13:30 ET) | -4.6%, -1.26R |

**17 Dec (WHAT-IF, night of 16 Dec): 39 GO signals on 20 names.**

| Push (New York) | Name | Signal | Push price | Stop | Stop hit? | Last | Move |
|---|---|---|---|---|---|---|---|
| 09:35 | SEPN | break the flag trendline 52.95 | 53.14 | 52.36 (0.28 ranges) | yes, 17 Dec 09:40 ET | 53.23 (18 Dec 13:30 ET) | 0.2%, 0.12R |
| 09:35 | SEPN | break yesterday's high 52.97 | 53.14 | 52.36 (0.28 ranges) | yes, 17 Dec 09:40 ET | 53.23 (18 Dec 13:30 ET) | 0.2%, 0.12R |
| 09:35 | SEPN | undercut-reclaim today's opening gap (yesterday's close) 52.77 | 53.14 | 52.36 (0.28 ranges) | yes, 17 Dec 09:40 ET | 53.23 (18 Dec 13:30 ET) | 0.2%, 0.12R |
| 09:35 | AHR | undercut-reclaim the EMA 9 61.55 | 62.05 | 61.47 (0.43 ranges) | no | 63.73 (18 Dec 13:30 ET) | 2.7%, 2.9R |
| 09:35 | AVPT | undercut-reclaim today's opening gap (yesterday's close) 18.63 | 18.64 | 18.50 (0.19 ranges) | yes, 17 Dec 10:40 ET | 19.02 (18 Dec 13:30 ET) | 2.1%, 2.74R |
| 09:35 | ICLR | break yesterday's high 211.52 | 214.77 | 211.77 (0.38 ranges) | yes, 17 Dec 09:50 ET | 212.94 (18 Dec 13:30 ET) | -0.8%, -0.61R |
| 09:35 | NTSK | undercut-reclaim yesterday's low 34.62 | 34.68 | 32.87 (0.73 ranges) | no | 39.25 (18 Dec 13:30 ET) | 13.2%, 2.52R |
| 09:35 | NTSK | undercut-reclaim the EMA 9 33.80 | 34.68 | 32.87 (0.73 ranges) | no | 39.25 (18 Dec 13:30 ET) | 13.2%, 2.52R |
| 09:35 | PANW | break the flag trendline 455.60 | 459.97 | 451.88 (0.32 ranges) | no | 487.06 (18 Dec 13:30 ET) | 5.9%, 3.35R |
| 09:35 | PANW | break yesterday's high 459.26 | 459.97 | 451.88 (0.32 ranges) | no | 487.06 (18 Dec 13:30 ET) | 5.9%, 3.35R |
| 09:35 | PANW | undercut-reclaim today's opening gap (yesterday's close) 455.27 | 459.97 | 451.88 (0.32 ranges) | no | 487.06 (18 Dec 13:30 ET) | 5.9%, 3.35R |
| 09:35 | PVLA | break yesterday's high 181.58 | 188.47 | 183.85 (0.53 ranges) | yes, 17 Dec 10:00 ET | 183.70 (18 Dec 13:30 ET) | -2.5%, -1.03R |
| 09:35 | SAIL | undercut-reclaim today's opening gap (yesterday's close) 23.87 | 24.19 | 23.77 (0.24 ranges) | no | 26.63 (18 Dec 13:30 ET) | 10.1%, 5.81R |
| 09:35 | TRAX | break yesterday's high 49.17 | 50.27 | 49.31 (0.31 ranges) | yes, 18 Dec 09:50 ET | 49.26 (18 Dec 13:30 ET) | -2.0%, -1.05R |
| 09:40 | LIVN | undercut-reclaim today's opening gap (yesterday's close) 96.75 | 96.91 | 96.27 (0.23 ranges) | no | 98.09 (18 Dec 13:30 ET) | 1.2%, 1.84R |
| 09:40 | MGNI | break yesterday's high 31.63 | 31.79 | 31.50 (0.24 ranges) | yes, 17 Dec 09:45 ET | 32.96 (18 Dec 13:30 ET) | 3.7%, 4.03R |
| 09:45 | S | undercut-reclaim today's opening gap (yesterday's close) 31.85 | 32.01 | 31.50 (0.29 ranges) | no | 34.17 (18 Dec 13:30 ET) | 6.7%, 4.24R |
| 09:45 | VCEL | break the flag trendline 62.40 | 62.49 | 61.63 (0.39 ranges) | yes, 18 Dec 09:30 ET | 62.93 (18 Dec 13:30 ET) | 0.7%, 0.51R |
| 09:50 | ATEN | undercut-reclaim today's opening gap (yesterday's close) 39.71 | 40.19 | 39.44 (0.34 ranges) | no | 44.19 (18 Dec 13:30 ET) | 10.0%, 5.33R |
| 09:50 | AVPT | break the flag trendline 18.78 | 18.81 | 18.50 (0.43 ranges) | yes, 17 Dec 10:40 ET | 19.02 (18 Dec 13:30 ET) | 1.1%, 0.69R |
| 09:50 | BCO | undercut-reclaim yesterday's low 122.18 | 122.90 | 120.65 (0.61 ranges) | no | 128.15 (18 Dec 13:30 ET) | 4.3%, 2.33R |
| 09:50 | BCO | undercut-reclaim the swing low of 12-03 122.15 | 122.90 | 120.65 (0.61 ranges) | no | 128.15 (18 Dec 13:30 ET) | 4.3%, 2.33R |
| 09:50 | BCO | undercut-reclaim the EMA 21 122.14 | 122.90 | 120.65 (0.61 ranges) | no | 128.15 (18 Dec 13:30 ET) | 4.3%, 2.33R |
| 09:50 | MANE | break the flag trendline 148.75 | 149.18 | 145.73 (0.43 ranges) | yes, 18 Dec 11:55 ET | 146.18 (18 Dec 13:30 ET) | -2.0%, -0.87R |
| 09:50 | MANE | break yesterday's high 148.91 | 149.18 | 145.73 (0.43 ranges) | yes, 18 Dec 11:55 ET | 146.18 (18 Dec 13:30 ET) | -2.0%, -0.87R |
| 10:00 | SEPN | break the base top 53.34 | 53.61 | 52.30 (0.47 ranges) | yes, 17 Dec 14:15 ET | 53.23 (18 Dec 13:30 ET) | -0.7%, -0.29R |
| 10:00 | AHR | break yesterday's high 62.69 | 62.72 | 61.47 (0.93 ranges) | no | 63.73 (18 Dec 13:30 ET) | 1.6%, 0.81R |
| 10:10 | SAIL | break yesterday's high 24.66 | 24.92 | 23.77 (0.66 ranges) | no | 26.63 (18 Dec 13:30 ET) | 6.9%, 1.49R |
| 10:10 | TFX | undercut-reclaim the EMA 9 165.58 | 165.61 | 164.84 (0.17 ranges) | no | 166.19 (18 Dec 13:30 ET) | 0.3%, 0.75R |
| 10:25 | MBX | undercut-reclaim today's opening gap (yesterday's close) 83.49 | 84.08 | 82.67 (0.23 ranges) | yes, 17 Dec 10:40 ET | 79.80 (18 Dec 13:30 ET) | -5.1%, -3.04R |
| 10:25 | VCEL | break yesterday's high 62.64 | 62.71 | 61.63 (0.5 ranges) | yes, 18 Dec 09:30 ET | 62.93 (18 Dec 13:30 ET) | 0.4%, 0.2R |
| 11:35 | HAE | undercut-reclaim today's opening gap (yesterday's close) 131.07 | 132.46 | 130.89 (0.44 ranges) | no | 133.27 (18 Dec 13:30 ET) | 0.6%, 0.52R |
| 11:45 | PVLA | undercut-reclaim today's opening gap (yesterday's close) 181.20 | 183.64 | 178.21 (0.63 ranges) | yes, 18 Dec 09:40 ET | 183.70 (18 Dec 13:30 ET) | 0.0%, 0.01R |
| 12:10 | ATEN | break the flag trendline 40.24 | 40.31 | 39.44 (0.4 ranges) | no | 44.19 (18 Dec 13:30 ET) | 9.6%, 4.46R |
| 12:10 | NTSK | break the flag trendline 36.12 | 36.20 | 32.87 (1.34 ranges) | no | 39.25 (18 Dec 13:30 ET) | 8.4%, 0.92R |
| 12:30 | NTSK | break yesterday's high 36.30 | 36.30 | 32.87 (1.38 ranges) | no | 39.25 (18 Dec 13:30 ET) | 8.1%, 0.86R |
| 12:30 | SAIL | break the flag trendline 25.76 | 25.79 | 23.77 (1.15 ranges) | no | 26.63 (18 Dec 13:30 ET) | 3.3%, 0.42R |
| 13:05 | BOX | break yesterday's high 45.68 | 45.73 | 44.67 (0.61 ranges) | no | 45.22 (18 Dec 13:30 ET) | -1.1%, -0.48R |
| 14:00 | S | break the flag trendline 32.37 | 32.39 | 31.50 (0.5 ranges) | no | 34.17 (18 Dec 13:30 ET) | 5.5%, 2.0R |

**18 Dec (the desk's read: the monitor, night of 17 Dec): 25 GO signals on 13 names.**

| Push (New York) | Name | Signal | Push price | Stop | Stop hit? | Last | Move |
|---|---|---|---|---|---|---|---|
| 09:35 | CVLT | break yesterday's high 177.42 | 177.97 | 174.63 (0.41 ranges) | no | 178.71 (18 Dec 13:30 ET) | 0.4%, 0.22R |
| 09:35 | AVPT | break the flag trendline 18.78 | 18.81 | 18.59 (0.31 ranges) | no | 19.02 (18 Dec 13:30 ET) | 1.1%, 0.97R |
| 09:35 | CHKP | break yesterday's high 168.44 | 174.23 | 170.00 (0.68 ranges) | no | 174.35 (18 Dec 13:30 ET) | 0.1%, 0.03R |
| 09:35 | SAIL | break the flag trendline 25.69 | 26.93 | 25.74 (0.67 ranges) | no | 26.63 (18 Dec 13:30 ET) | -1.1%, -0.25R |
| 09:35 | SAIL | break yesterday's high 25.89 | 26.93 | 25.74 (0.67 ranges) | no | 26.63 (18 Dec 13:30 ET) | -1.1%, -0.25R |
| 09:35 | IOT | break yesterday's high 42.87 | 43.16 | 42.68 (0.23 ranges) | no | 43.64 (18 Dec 13:30 ET) | 1.1%, 1.0R |
| 09:35 | PLTR | break the flag trendline 195.59 | 197.00 | 194.35 (0.3 ranges) | no | 203.91 (18 Dec 13:30 ET) | 3.5%, 2.61R |
| 09:35 | PLTR | break yesterday's high 195.95 | 197.00 | 194.35 (0.3 ranges) | no | 203.91 (18 Dec 13:30 ET) | 3.5%, 2.61R |
| 09:35 | PLTR | undercut-reclaim today's opening gap (yesterday's close) 194.80 | 197.00 | 194.35 (0.3 ranges) | no | 203.91 (18 Dec 13:30 ET) | 3.5%, 2.61R |
| 09:35 | U | break yesterday's high 47.49 | 47.52 | 47.12 (0.14 ranges) | no | 49.55 (18 Dec 13:30 ET) | 4.3%, 5.06R |
| 09:40 | DUOL | break the flag trendline 173.36 | 174.33 | 172.39 (0.2 ranges) | no | 180.36 (18 Dec 13:30 ET) | 3.5%, 3.11R |
| 09:40 | DUOL | break yesterday's high 173.43 | 174.33 | 172.39 (0.2 ranges) | no | 180.36 (18 Dec 13:30 ET) | 3.5%, 3.11R |
| 09:40 | AVPT | break yesterday's high 18.83 | 18.92 | 18.59 (0.47 ranges) | no | 19.02 (18 Dec 13:30 ET) | 0.5%, 0.31R |
| 09:40 | SHOP | break yesterday's high 167.51 | 168.34 | 162.88 (0.62 ranges) | no | 167.24 (18 Dec 13:30 ET) | -0.7%, -0.2R |
| 09:40 | GEN | break yesterday's high 31.46 | 31.62 | 31.18 (0.4 ranges) | no | 32.11 (18 Dec 13:30 ET) | 1.5%, 1.11R |
| 09:40 | PAY | break the flag trendline 35.65 | 35.77 | 35.64 (0.09 ranges) | yes, 18 Dec 10:00 ET | 35.34 (18 Dec 13:30 ET) | -1.2%, -3.31R |
| 09:40 | PAY | break yesterday's high 35.75 | 35.77 | 35.64 (0.09 ranges) | yes, 18 Dec 10:00 ET | 35.34 (18 Dec 13:30 ET) | -1.2%, -3.31R |
| 09:45 | APPN | break the flag trendline 57.40 | 57.51 | 56.21 (0.45 ranges) | yes, 18 Dec 12:50 ET | 55.42 (18 Dec 13:30 ET) | -3.6%, -1.61R |
| 09:45 | GEN | break the flag trendline 31.75 | 31.84 | 31.18 (0.61 ranges) | no | 32.11 (18 Dec 13:30 ET) | 0.8%, 0.41R |
| 09:50 | DUOL | break the base top 175.56 | 176.22 | 172.39 (0.4 ranges) | no | 180.36 (18 Dec 13:30 ET) | 2.3%, 1.08R |
| 09:50 | APPN | break yesterday's high 57.54 | 57.87 | 56.21 (0.58 ranges) | yes, 18 Dec 12:50 ET | 55.42 (18 Dec 13:30 ET) | -4.2%, -1.48R |
| 10:20 | MGRT | undercut-reclaim today's opening gap (yesterday's close) 158.00 | 161.47 | 157.32 (0.34 ranges) | no | 172.86 (18 Dec 13:30 ET) | 7.1%, 2.74R |
| 10:25 | AVPT | break the base top 19.29 | 19.38 | 18.59 (1.13 ranges) | no | 19.02 (18 Dec 13:30 ET) | -1.8%, -0.45R |
| 11:00 | CVLT | break the flag trendline 181.03 | 181.45 | 174.63 (0.84 ranges) | no | 178.71 (18 Dec 13:30 ET) | -1.5%, -0.4R |
| 13:30 | MGRT | break yesterday's high 171.46 | 171.65 | 157.32 (1.19 ranges) | no | 172.86 (18 Dec 13:30 ET) | 0.7%, 0.08R |

**18 Dec, where the 178 signals stopped:** GO 25; money 91; setup 27; trigger 23; data 12.
Two names were GO on a signal and not counted able to GO at the close: CHKP and CVLT. Their close read stopped at Trigger because the Entry Scanner set-up's own stop was 2.4 and 2.5 daily ranges away (row 22, unchanged; BB also reads row 22 at the close, 1.01 over 1.0). The tactic carries its own stop, the day's low (0.68 and 0.43 ranges), and the PM ruled that a wide tactic stop is a flag, so the close's Trigger hold does not carry to the signal. AXGN, HAE, MRNA and ORKA are on the night list (a Momentum Breakout in the last 10 sessions, a strong group and a leader) but not in the trigger book: their signals are pushed and stopped at Data ("not in the trigger book").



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

GO 2; stopped at Data 1; stopped at Money 301; stopped at Set-up 80; stopped at Committee 1; stopped at Trigger 32; held (7 open trades) 7.

## Method
- `run_replay.py` calls `monitor.run` itself at each 5-minute step; only FMP calls are answered from files (5-minute bars with extended hours, the AQEv2 price file to 17 Dec, FMP daily bars for funds and indexes). New: `historical-chart/5min` is answered for the Execution List's premarket read.
- The 17 Dec book, pilot list and arm were rebuilt on this branch's code (entry scanner, book with the paper book as at the 17 Dec close, `watch.py list`, `watch.py arm`).
- Not replayable (LOUD in the file): the premarket bid and ask; the live breadth screener.
- His tactics: `signals` in the status file (the monitor's own read, every 5-minute check from the 09:30 candle). 16 and 17 Dec: `../tactics_replay.py` on that night's Entry Scanner and Execution List, files in `../tactics/`.
- Files: `triggers_status.json` (the last check), `timeline.json` (pushes and traces), `../run_replay.py`, `../timeline.py`, `../tactics_replay.py`.
