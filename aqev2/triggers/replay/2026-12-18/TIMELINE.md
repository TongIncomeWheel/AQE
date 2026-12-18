# Replay of 16, 17 and 18 Dec 2026 under aqev2/PROCESS.md (one list, one check, one push)

Replayed 19 Dec 2026 (SGT) with the monitor's own code (`run_replay.py run`, every 5 minutes from 08:00 ET to the close, then the
settle at 16:10 ET). Each night's Execution List was built with the list builder itself (`run_replay.py list`). The files here are
the 18 Dec run: `triggers_status.json` (the last status, after the settle) and `timeline.json` (every push, in Singapore time).

**Answer first.** His rules put 2, 1 and 5 names on the list on the three nights. Every other name on the list (74 a night) was
added by the PM's shortlist, which was ticked 3-9 Dec and never cleared. The check gave 169, 147 and 138 GO pushes. Most of them
came from shortlist names (163, 147 and 128) and from re-crosses of the same level (90, 87 and 65). His-rule names gave 6, 0 and
10 GOs. None of those hit its stop by the close; their average was +0.34R on 16 Dec and +0.47R on 18 Dec.

## The list each night

| Session | List from the close of | His rules | Added by you | Entry Scanner rows / a set-up of his / and money / and no no-buy |
|---|---|---|---|---|
| Wed 16 Dec | 15 Dec | 2: FWONA, MGNI | 74 | 1227 / 83 / 3 / 2 |
| Thu 17 Dec | 16 Dec | 1: MGNI (held, so skipped) | 74 | 1270 / 105 / 2 / 1 |
| Fri 18 Dec | 17 Dec | 5: BB, CVLT, DUOL, PANW, S | 74 (PANW is on both; 77 names in all) | 1373 / 132 / 6 / 5 |

## The pushes each session, by kind

| Session | GO | Held book | Premarket | Alarm | GO on his-rule names | GO that were re-crosses |
|---|---|---|---|---|---|---|
| 16 Dec | 169 | 1 (HAS gave back its gain) | 1 | 1 (no 5-minute bars for UPS at 09:36 ET) | 6 (FWONA) | 90 |
| 17 Dec | 147 | 1 (HAS gave back its gain) | 1 | 0 | 0 | 87 |
| 18 Dec | 138 | 1 (HAS stop 110.74 hit) | 1 | 0 | 10 (BB 3, CVLT 3, DUOL 3, PANW 1) | 65 |

Held signals (not pushed): 9, 32 and 32. Most were "no usable stop yet" (the day's low not under the level); the others had a stop more
than 1 daily range away or were stretched 4 or more ranges.

## The GO record at the close (entry = the close of the signal's candle, the price at the push)

| Session | GOs | Hit the stop | Up at the close | Average |
|---|---|---|---|---|
| 16 Dec | 169 | 47 | 87 | +0.21R |
| 17 Dec | 147 | 26 | 80 | +0.34R |
| 18 Dec | 138 | 39 | 50 | -0.01R |

The 5, 10 and 20-session scores are pending: those sessions have not happened yet.

## The named cases

- **PANW, 17 Dec**: on the list only as added by you. His rules read "no set-up of his complete and waiting". It broke yesterday's high
  459.26 on the 09:30 candle: GO pushed 22:36 SGT, stop 451.88 (0.30 ranges). It re-crossed four more times (-2 to -5, the last at
  00:41 SGT): five GO pushes for one level. Close: +0.73R on the first.
- **NTSK, 17 Dec**: added by you. It took back yesterday's low 34.62 and the 9-day line 33.80 on the 09:30 candle: two GO pushes at
  22:36 SGT, stop 32.87 (0.71 and 0.37 ranges). A third came at 22:46 for a re-cross of 34.62. Breaks of 36.30 from 12:40 ET were held
  six times: the stop was 1.38 ranges away (PB 985). Close: +0.76R.
- **BB, 18 Dec**: on the list by his rules (Momentum Breakout READY but for the stretch at the close, which is checked at the entry,
  PB 986). The 09:30 candle broke the flag line 11.79 and yesterday's high 11.81, and took back yesterday's low 11.31. It closed at
  12.09. All three passed the tests at their levels: three GO pushes at 22:36 SGT. Each push says "Now 12.09: 4.2 daily ranges
  above the 50-day, past his limit at this price". Close 12.72: +0.75R from 12.09.
- **PANW, 18 Dec** (his rules): it gapped over the buy point 464.84. Those breaks were held: "no usable stop yet" (low 479.69). The
  break of 481.24 was GO at 22:36 SGT (stop 479.69, 3.5% past the buy point). The push says it is now 4.1 ranges stretched. Close: -0.43R.

## What the PM may want to rule on (PROCESS.md, not code)

1. The shortlist adds 74 names a night. Unticking names in the shortlist is the one thing in his text and the page that narrows the list.
2. PROCESS.md makes every re-cross after a close under the level a new signal. That gave 65 to 90 of the GO pushes a day (KMB 7 on
   18 Dec, IOT 10 on 16 Dec). His text sets no limit on re-crosses.
3. One candle crossing several levels gives one push per level (BB had three at 22:36 SGT).
4. A GO on the closing candle (15:55 to 16:00 ET) is pushed after the bell (0, 1 and 2 a day).
