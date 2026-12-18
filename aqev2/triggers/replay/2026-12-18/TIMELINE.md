# Replay of 16, 17 and 18 Dec 2026 under aqev2/PROCESS.md (his rules only; the tactic follows the set-up, PB 431; held names are not entries)

Replayed 19 Dec 2026 (SGT) with the monitor's own code (`run_replay.py run`, every 5 minutes from 08:00 ET to the close, then the
settle at 16:10 ET). Each night's Execution List was built with the list builder itself (`run_replay.py list`). The files here are
the 18 Dec run: `triggers_status.json` (the last status, after the settle) and `timeline.json` (every push, in Singapore time).

**Answer first.** The lists hold 2, 10, 15 entries a night, plus the 2 you hold (DIS, MGNI), managed in the held book.
A name GOes only on his entry for its set-up (PB 431): 22 GOs over the three sessions, 2 of them hit the stop by the close.
All three of his fills (PANW and NTSK on 17 Dec, BB on 18 Dec) gave a GO push on the first 5-minute candle (22:36 SGT).
The Weather in each push is the close read with its date: a replay has no live market read (no recorded screener).

## The list each night

| Session | List from the close of | Entries | His breakout set-ups (GO on a break) | His Undercut and rally waiting (GO on a take-back) | Held (not entries) |
|---|---|---|---|---|---|
| Wed 16 Dec | 15 Dec | 2 | FWONA | AHR | MGNI, DIS |
| Thu 17 Dec | 16 Dec | 10 | none | AHR, ATEN, AVPT, BOX, CVLT, GCT, NTSK, PANW, S, SAIL | MGNI, DIS |
| Fri 18 Dec | 17 Dec | 15 | BB, CVLT, DUOL, PANW, S | AHR, ATEN, AVPT, CHKP, NTSK, PI, SAIL, SHOP, SONO, ZS | DIS, MGNI |

## The pushes each session, by kind

| Session | GO | Held book | Premarket | Alarm | Total | Held by a test | Not his entry for the set-up (PB 431) | Re-crosses after a GO |
|---|---|---|---|---|---|---|---|---|
| 16 Dec | 5 | 1 | 1 | 0 | 7 (was 7) | 0 | 1 | 8 |
| 17 Dec | 9 | 1 | 1 | 0 | 11 (was 12) | 0 | 26 | 9 |
| 18 Dec | 8 | 1 | 1 | 0 | 10 (was 16) | 8 | 24 | 1 |

Only GO, held-book, premarket and alarm items are pushed; the last three columns are on the desk only.

## The record at the close

- Wed 16 Dec: 5 GOs so far; at the close 0 of 5 hit the stop, 5 were up, average +0.62R. (before: 5 GOs so far; at the close 0 of 5 hit the stop, 5 were up, average +0.76R.)
- Thu 17 Dec: 9 GOs so far; at the close 2 of 9 hit the stop, 7 were up, average +0.74R. (before: 10 GOs so far; at the close 2 of 10 hit the stop, 6 were up, average +0.33R.)
- Fri 18 Dec: 8 GOs so far; at the close 0 of 8 hit the stop, 6 were up, average +0.46R. (before: 14 GOs so far; at the close 0 of 14 hit the stop, 9 were up, average +0.31R.)

## Every GO at the close (entry = the close of the signal's candle, the price at the push)

| Session | Stock | Signal | Push (SGT) | Entry | Stop | Close | R |
|---|---|---|---|---|---|---|---|
| 16 Dec | AHR | take-back of the 9-day line 61.45 | 23:01 | 61.46 | 61.20 | 61.92 | +1.77 |
| 16 Dec | FWONA | break of the flag line 105.52 | 23:06 | 105.8 | 104.83 | 106.82 | +1.05 |
| 16 Dec | FWONA | break of the base top 106.52 | 23:36 | 106.72 | 104.83 | 106.82 | +0.05 |
| 16 Dec | AHR | take-back of yesterday's low 61.78 | 00:56 | 61.8 | 61.20 | 61.92 | +0.20 |
| 16 Dec | AHR | take-back of the opening gap's edge (yesterday's close) 61.86 | 01:01 | 61.89 | 61.20 | 61.92 | +0.04 NEW |
| 17 Dec | AHR | take-back of the 9-day line 61.55 | 22:36 | 62.05 | 61.47 | 63.4 | +2.33 |
| 17 Dec | AVPT | take-back of the opening gap's edge (yesterday's close) 18.63 | 22:36 | 18.64 | 18.50 | 18.48 | -1.00 (stop hit) NEW |
| 17 Dec | NTSK | take-back of yesterday's low 34.62 | 22:36 | 34.68 | 32.87 | 36.05 | +0.76 |
| 17 Dec | NTSK | take-back of the 9-day line 33.80 | 22:36 | 34.68 | 32.87 | 36.05 | +0.76 |
| 17 Dec | PANW | take-back of the opening gap's edge (yesterday's close) 455.27 | 22:36 | 459.97 | 451.88 | 465.85 | +0.73 NEW |
| 17 Dec | SAIL | take-back of the opening gap's edge (yesterday's close) 23.87 | 22:36 | 24.19 | 23.77 | 25.67 | +3.52 NEW |
| 17 Dec | S | take-back of the opening gap's edge (yesterday's close) 31.85 | 22:46 | 32.01 | 31.50 | 32.07 | +0.12 NEW |
| 17 Dec | ATEN | take-back of the opening gap's edge (yesterday's close) 39.71 | 22:51 | 40.19 | 39.44 | 40.53 | +0.45 NEW |
| 17 Dec | CVLT | take-back of the opening gap's edge (yesterday's close) 173.18 | 03:46 | 175.87 | 172.70 | 172.78 | -1.00 (stop hit) NEW |
| 18 Dec | BB | break of the flag line 11.79 | 22:36 | 12.09 | 11.25 | 12.72 | +0.75 |
| 18 Dec | BB | break of yesterday's high 11.81 | 22:36 | 12.09 | 11.25 | 12.72 | +0.75 |
| 18 Dec | CVLT | break of yesterday's high 177.42 | 22:36 | 177.97 | 174.63 | 179.45 | +0.44 |
| 18 Dec | PANW | break of the base top 481.24 | 22:36 | 493.12 | 479.69 | 487.4 | -0.43 |
| 18 Dec | DUOL | break of the flag line 173.36 | 22:41 | 174.33 | 172.39 | 176.62 | +1.18 |
| 18 Dec | DUOL | break of yesterday's high 173.43 | 22:41 | 174.33 | 172.39 | 176.62 | +1.18 |
| 18 Dec | DUOL | break of the base top 175.56 | 22:51 | 176.22 | 172.39 | 176.62 | +0.10 |
| 18 Dec | CVLT | break of the flag line 181.03 | 00:01 | 181.45 | 174.63 | 179.45 | -0.29 |

NEW = not a GO in the run before (19 Dec, take-back tested at its candle's close).

## GO before, not now

| Session | Stock | Signal | R at the close before | Now |
|---|---|---|---|---|
| 16 Dec | FWONA | take-back of yesterday's low 105.91 | +0.73 | a take-back, not his entry for this set-up (PB 431) |
| 17 Dec | PANW | break of yesterday's high 459.26 | +0.73 | a break, not his entry for this set-up (PB 431) |
| 17 Dec | CVLT | break of yesterday's high 173.89 | -1.00 (stop hit) | a break, not his entry for this set-up (PB 431) |
| 17 Dec | AHR | break of yesterday's high 62.69 | +0.54 | a break, not his entry for this set-up (PB 431) |
| 17 Dec | GCT | break of yesterday's high 69.98 | -1.00 (stop hit) | a break, not his entry for this set-up (PB 431) |
| 17 Dec | SAIL | break of yesterday's high 24.66 | +0.65 | a break, not his entry for this set-up (PB 431) |
| 17 Dec | ATEN | break of yesterday's high 40.33 | -0.07 | a break, not his entry for this set-up (PB 431) |
| 17 Dec | BOX | break of yesterday's high 45.68 | -0.43 | a break, not his entry for this set-up (PB 431) |
| 18 Dec | SAIL | break of yesterday's high 25.89 | +0.38 | a break, not his entry for this set-up (PB 431) |
| 18 Dec | AHR | break of yesterday's high 63.41 | -0.78 | a break, not his entry for this set-up (PB 431) |
| 18 Dec | AVPT | break of yesterday's high 18.83 | +1.15 | a break, not his entry for this set-up (PB 431) |
| 18 Dec | SHOP | break of yesterday's high 167.51 | -0.48 | a break, not his entry for this set-up (PB 431) |
| 18 Dec | AVPT | break of the base top 19.29 | -0.10 | a break, not his entry for this set-up (PB 431) |
| 18 Dec | PI | break of yesterday's high 210.60 | +0.52 | a break, not his entry for this set-up (PB 431) |

The 5, 10 and 20-session scores are pending: those sessions have not happened yet.
