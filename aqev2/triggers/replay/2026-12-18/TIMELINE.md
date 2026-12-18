# Replay of 16, 17 and 18 Dec 2026 under aqev2/PROCESS.md (his rules only, one GO per level per session; a take-back tested at its candle's close)

Replayed 19 Dec 2026 (SGT) with the monitor's own code (`run_replay.py run`, every 5 minutes from 08:00 ET to the close, then the
settle at 16:10 ET). Each night's Execution List was built with the list builder itself (`run_replay.py list`). The files here are
the 18 Dec run: `triggers_status.json` (the last status, after the settle) and `timeline.json` (every push, in Singapore time).

**Answer first.** The lists hold his names only: 4, 12 and 17 names, under his "up to twenty" (PB 658). They give 7, 12 and 16 pushes a
session, of which 5, 10 and 14 are GO pushes. All three of his fills (PANW and NTSK on 17 Dec, BB on 18 Dec) are on the list the night
before, and each gave a GO push on the first 5-minute candle (22:36 SGT). Of the 29 GOs, 2 hit their stop by the close. The averages at
the close were +0.76R, +0.33R and +0.31R.

## The list each night

| Session | List from the close of | Names | His set-up complete and waiting | His Undercut and rally waiting for the undercut |
|---|---|---|---|---|
| Wed 16 Dec | 15 Dec | 4 | FWONA, MGNI (held) | AHR, DIS (held) |
| Thu 17 Dec | 16 Dec | 12 | MGNI (held) | AHR, ATEN, AVPT, BOX, CVLT, DIS (held), GCT, NTSK, PANW, S, SAIL |
| Fri 18 Dec | 17 Dec | 17 | BB, CVLT, DUOL, PANW, S | AHR, ATEN, AVPT, CHKP, DIS (held), MGNI (held), NTSK, PI, SAIL, SHOP, SONO, ZS |

Held positions on the list are managed, never entered again (MGNI, DIS).

## The pushes each session, by kind

| Session | GO | Held book | Premarket | Alarm | Total | Held by a test (not pushed) | Re-crosses after a GO (not pushed) |
|---|---|---|---|---|---|---|---|
| 16 Dec | 5 | 1 | 1 | 0 | 7 | 0 | 6 |
| 17 Dec | 10 | 1 | 1 | 0 | 12 | 10 | 10 |
| 18 Dec | 14 | 1 | 1 | 0 | 16 | 18 | 9 |

## His three fills

- **PANW, 17 Dec**: on the 16 Dec close list as his Undercut and rally waiting (its gap of 12-03, swing low, 9- and 21-day lines under the
  close). The 09:30 candle broke yesterday's high 459.26: GO pushed at 22:36 SGT, stop 451.88 (0.30 ranges). Its four later re-crosses
  are on the desk, not pushed. +0.73R at the close.
- **NTSK, 17 Dec**: on the 16 Dec close list as his Undercut and rally waiting. The 09:30 candle took back yesterday's low 34.62 and the
  9-day line 33.80: two GO pushes at 22:36 SGT, both at the candle's close 34.68 (his fill), stop 32.87 (0.73 ranges). Its breaks of 36.30 were held six times: the stop was
  1.38 ranges away (PB 985). +0.76R at the close.
- **BB, 18 Dec**: on the 17 Dec close list as his Momentum Breakout, READY but for the stretch at the close. The 09:30 candle broke the
  flag line 11.79 and yesterday's high 11.81: two GO pushes at 22:36 SGT. Each push says "Now 12.09: 4.2 daily ranges above the 50-day,
  past his limit at this price". +0.75R at the close. The same candle took back yesterday's low 11.31; a take-back is tested at its
  candle's close ("Buy the close above VWAP", PB 585): at 12.09 the stop is 1.40 ranges away and it is 4.2 ranges stretched, so it is held.

## Every GO at the close (entry = the close of the signal's candle, the price at the push)

| Session | Stock | Signal | Push (SGT) | Entry | Stop | Close | R |
|---|---|---|---|---|---|---|---|
| 16 Dec | AHR | take-back of the 9-day line 61.45 | 23:01 | 61.46 | 61.20 | 61.92 | +1.77 |
| 16 Dec | FWONA | break of the flag line 105.52 | 23:06 | 105.80 | 104.83 | 106.82 | +1.05 |
| 16 Dec | FWONA | take-back of yesterday's low 105.91 | 23:16 | 105.98 | 104.83 | 106.82 | +0.73 |
| 16 Dec | FWONA | break of the base top 106.52 | 23:36 | 106.72 | 104.83 | 106.82 | +0.05 |
| 16 Dec | AHR | take-back of yesterday's low 61.78 | 00:56 | 61.80 | 61.20 | 61.92 | +0.20 |
| 17 Dec | AHR | take-back of the 9-day line 61.55 | 22:36 | 62.05 | 61.47 | 63.40 | +2.33 |
| 17 Dec | NTSK | take-back of yesterday's low 34.62 | 22:36 | 34.68 | 32.87 | 36.05 | +0.76 |
| 17 Dec | NTSK | take-back of the 9-day line 33.80 | 22:36 | 34.68 | 32.87 | 36.05 | +0.76 |
| 17 Dec | PANW | break of yesterday's high 459.26 | 22:36 | 459.97 | 451.88 | 465.85 | +0.73 |
| 17 Dec | CVLT | break of yesterday's high 173.89 | 22:46 | 174.54 | 173.39 | 172.78 | -1.00 (stop hit) |
| 17 Dec | AHR | break of yesterday's high 62.69 | 23:01 | 62.72 | 61.47 | 63.40 | +0.54 |
| 17 Dec | GCT | break of yesterday's high 69.98 | 23:01 | 70.20 | 68.62 | 66.45 | -1.00 (stop hit) |
| 17 Dec | SAIL | break of yesterday's high 24.66 | 23:11 | 24.92 | 23.77 | 25.67 | +0.65 |
| 17 Dec | ATEN | break of yesterday's high 40.33 | 01:21 | 40.61 | 39.44 | 40.53 | -0.07 |
| 17 Dec | BOX | break of yesterday's high 45.68 | 02:06 | 45.73 | 44.67 | 45.27 | -0.43 |
| 18 Dec | BB | break of the flag line 11.79 | 22:36 | 12.09 | 11.25 | 12.72 | +0.75 |
| 18 Dec | BB | break of yesterday's high 11.81 | 22:36 | 12.09 | 11.25 | 12.72 | +0.75 |
| 18 Dec | CVLT | break of yesterday's high 177.42 | 22:36 | 177.97 | 174.63 | 179.45 | +0.44 |
| 18 Dec | PANW | break of the base top 481.24 | 22:36 | 493.12 | 479.69 | 487.40 | -0.43 |
| 18 Dec | SAIL | break of yesterday's high 25.89 | 22:36 | 26.93 | 25.74 | 27.38 | +0.38 |
| 18 Dec | DUOL | break of the flag line 173.36 | 22:41 | 174.33 | 172.39 | 176.62 | +1.18 |
| 18 Dec | DUOL | break of yesterday's high 173.43 | 22:41 | 174.33 | 172.39 | 176.62 | +1.18 |
| 18 Dec | AHR | break of yesterday's high 63.41 | 22:41 | 63.66 | 63.11 | 63.23 | -0.78 |
| 18 Dec | AVPT | break of yesterday's high 18.83 | 22:41 | 18.92 | 18.59 | 19.30 | +1.15 |
| 18 Dec | SHOP | break of yesterday's high 167.51 | 22:41 | 168.34 | 162.88 | 165.71 | -0.48 |
| 18 Dec | DUOL | break of the base top 175.56 | 22:51 | 176.22 | 172.39 | 176.62 | +0.10 |
| 18 Dec | AVPT | break of the base top 19.29 | 23:26 | 19.38 | 18.59 | 19.30 | -0.10 |
| 18 Dec | PI | break of yesterday's high 210.60 | 23:26 | 212.00 | 206.60 | 214.81 | +0.52 |
| 18 Dec | CVLT | break of the flag line 181.03 | 00:01 | 181.45 | 174.63 | 179.45 | -0.29 |

The 5, 10 and 20-session scores are pending: those sessions have not happened yet.

## Open for the PM (PROCESS.md, not code)

1. PB 431 says the undercut and rally "usually goes in on the take-back". PROCESS.md gives every list name both its break levels and its
   support levels, so a name on the list for an Undercut and rally also pushes a break of yesterday's high. On 17 Dec that was 7 of the
   10 GOs (PANW, CVLT, AHR, GCT, SAIL, ATEN, BOX).
2. One candle crossing several levels gives one push per level (BB had two at 22:36 SGT on 18 Dec).
