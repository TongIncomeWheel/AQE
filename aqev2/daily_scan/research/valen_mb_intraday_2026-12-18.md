# Valen's Momentum Breakout on 5-minute bars: results (18 Dec 2026)

Research only. No gate, no page, no Triggers file. Nothing is armed.

## Answer first

- **No. His tight intraday stop does not hold an edge that daily bars hid.** Bought the way he trades it (the first
  5-minute break of his line between 09:35 and 11:30, stop at the low of the day so far, skip if that stop is more than
  one daily range away or the fill is more than 5% past the line), 1,639 trades from 2020 to 2026 average **-0.08R**
  over 20 sessions (luck range -0.30 to +0.17). His own management (a third off at 3R, stop to breakeven, the rest out
  on a daily close under the 21-day line) averages **-0.04R** (-0.23 to +0.17). 33.3% rose 15% and 49.2% fell 10%:
  the same as any day in his universe (34.0% / 48.4%).
- **The +4.5R on daily bars was all hindsight.** On the same 935 trades, the daily test that reads the day's final low
  as the stop (V1) shows +4.48R. The real intraday stop on those trades gives +0.43R. The stop is tight (median 1.5% of
  the price), and it is hit within 20 sessions on 92 of every 100 trades, more than half of them on the entry day.
- **The no-hindsight daily test (V0) on the same trades: +0.08R.** The intraday version is no better (-0.08R).
- **Waiting until 10:00 (the PM's habit) does not change it:** 1,406 trades, +0.11R (-0.21 to +0.47); his management
  -0.02R.
- **One reading sits at the edge of luck and needs a live check before anyone leans on it.** His literal entry (buy
  the 09:30 bar's high when it is above the line) with his volume gate acted on at 10:00 (sell or skip when volume by
  10:00 is under a normal day's pace) gives 1,020 trades, **+0.19R (0.00 to +0.40)**; his management +0.13R (-0.01 to
  +0.27); after a 0.1% trading cost +0.10R. The pace threshold is ours (his text gives no number), it is one of nine
  readings tried, and its lower luck bound is zero. That is not an edge you can bank; it is a reason to watch the
  volume gate in the pilot, nothing more.

**Coverage: 2,151 of the 2,188 trades (98.3%) had usable 5-minute bars.** 37 did not: FMP served no bars for 21, no
09:30 bar for 8, prices that did not match the daily bar (more than 2% apart) for 7, and fewer than 40 bars for 1.
Our FMP plan serves 5-minute bars back to at least 2010 (checked on 2010, 2013, 2015, 2017, 2018, 2020 days), so the
whole 2020-2026 test is covered. 1-minute bars are NOT on the plan (FMP answers "restricted endpoint").

## The trade list

The READY nights come from the fixed grader (commit `0c2f2f34`, the long-base fix): 4,792 READY nights, and the next
session's daily high crossed the line on **2,188**. This run rebuilds that list itself by importing
`valen_mb_measure.walk_one` and checks it against `pack/valen_mb_ready_nights.csv`: the same 2,188 nights, none
missing, none extra. The earlier 765-night run on the old grader is void and is not used here.

What happened to the 2,151 covered nights, main reading (I1):

| | Nights |
|---|---|
| Measured | 1,639 |
| Line not crossed between 09:35 and 11:30 (crossed in the 09:30 bar only, or after 11:30) | 347 |
| Fill more than 5% past the line | 59 |
| Stop more than one 20-day average daily range away | 52 |
| Stop not under the fill (the price fell under every earlier low and opened there) | 20 |
| 20 sessions not run yet | 34 |

Entry times (I1): 1,024 in the 09:35 bar (the first bar after the opening range), 207 in the 09:40-09:45 bars, 117 in
the 09:50-09:55 bars, 291 from 10:00 to 11:25.

## The rows

Entry = the first 5-minute bar after the opening range whose high crosses the level, filled at the level or at the
bar's open if it opened above it. Up 15% / down 10% = touched within 20 sessions from the entry day (the daily test's
count). Average R = the stop, or the close of session 20. Luck range = the middle 90% of 2,000 re-draws of whole
calendar months.

| Row | What | Trades | Up 15% | Down 10% | Avg R, 20 sessions | Avg R, his management (21-day line) | Same, 9-day line | Median stop | Stopped within 20 sessions | Of them, on the entry day |
|---|---|---|---|---|---|---|---|---|---|---|
| **I1** | **As briefed**: break of his line 09:35-11:30, stop the low so far | 1,639 | 33.3% (29.1-37.7) | 49.2% (44.9-53.4) | **-0.08** (-0.30 to 0.17) | **-0.04** (-0.23 to 0.17) | -0.09 | 1.46% | 91.8% | 53.8% of all trades |
| I1 strict | I1, entry bar's low counted after the fill when the bar opened under the line | 1,639 | 33.3% | 49.2% | -0.08 (-0.30 to 0.17) | -0.05 | -0.10 | 1.46% | 91.9% | 54.5% |
| **I2** | **I1, no entry before 10:00** (the PM's habit) | 1,406 | 32.4% (27.9-37.1) | 48.6% (43.9-53.5) | **+0.11** (-0.21 to 0.47) | **-0.02** (-0.24 to 0.22) | -0.08 | 1.82% | 89.9% | 39.5% |
| I3 | His wording: buy the 09:30 bar's high when it is above the line | 1,352 | 33.1% | 48.5% | +0.06 (-0.19 to 0.34) | +0.04 (-0.17 to 0.27) | -0.01 | 1.81% | 89.4% | 41.9% |
| I4 | I3, no entry before 10:00 | 1,096 | 31.7% | 48.3% | +0.01 (-0.26 to 0.30) | -0.01 (-0.24 to 0.25) | -0.04 | 2.13% | 88.1% | 29.5% |
| I1 + volume | I1 with his 10:00 volume gate acted on (below) | 1,364 | 34.3% | 49.3% | +0.05 (-0.10 to 0.22) | +0.02 (-0.09 to 0.15) | 0.00 | 1.28% | 49.9% | |
| **I3 + volume** | **I3 with his 10:00 volume gate acted on** | 1,020 | 34.3% (29.9-39.0) | 48.9% (44.2-53.8) | **+0.19** (0.00 to 0.40) | **+0.13** (-0.01 to 0.27) | +0.10 | 1.68% | 37.4% | |
| I2 + volume | I2, only when the pace by 10:00 is at least normal | 334 | 38.6% | 54.5% | +0.27 (-0.16 to 0.79) | +0.16 (-0.18 to 0.51) | +0.08 | 2.09% | 86.8% | |
| I4 + volume | I4, only when the pace by 10:00 is at least normal | 231 | 36.4% | 53.2% | +0.49 (-0.02 to 1.08) | +0.32 (-0.08 to 0.75) | +0.23 | 2.61% | 83.1% | |
| Universe | Any day in his universe, next open (from the daily test) | 26,582 | 34.0% (31.4-36.5) | 48.4% (45.6-51.3) | | | | | | |

After a 0.1% round-trip trading cost (spread and slippage, taken off R): I1 -0.23, I2 -0.01, I3 -0.02, I3 + volume
+0.10. The cost bites hard because the stops are tight: 10.6% of I1's stops are under half a percent of the price.

The average hides a lottery. The median trade is -1R in every row; I1 wins on 8.1% of trades. Its five best trades
made 41R to 59R each; without them I1 averages -0.23R.

**The volume gate.** His rule: "buy the opening-range high, confirm with volume ... No volume, no trade" (PB 345-347),
read at 10:00, "by each time of the morning, a set share of a normal day's volume must already have traded" (PB 654,
no number). Ours: the 5-minute volume from 09:30 to 10:00 against 15% of the 20-day average daily volume. In the
"+ volume" rows a trade not yet filled at 10:00 is skipped when the pace is under normal, and a trade already filled is
sold at the 10:00 bar's open unless its stop came first. FMP's 5-minute volume adds up to about 70-90% of the daily
volume (no auctions), so this gate is a little stricter than a full-tape reading. Reading only the trades the gate
keeps (I1): pace at least normal 419 trades +0.42R (-0.09 to 0.97); under normal 1,220 trades -0.25R (-0.47 to 0.00).

## Against the daily test, on the same trades

| On these trades | Trades | Up 15% | Down 10% | Avg R | Avg R, his management (9-day line, as #233) | Median stop |
|---|---|---|---|---|---|---|
| I1, intraday | 1,633 | 33.3% | 49.4% | -0.08 (-0.30 to 0.17) | -0.09 | 1.47% |
| V0 daily (stop one range under the entry) | 1,633 | 34.0% | 48.6% | +0.08 (-0.12 to 0.30) | +0.07 | 4.41% |
| V1's stop (the day's final low), no filters | 1,639 | 34.1% | 48.6% | +2.53 (hindsight) | +1.92 | 2.10% |
| I1, intraday, on V1's own 935 trades | 935 | 36.3% | 46.8% | +0.43 (0.07 to 0.80) | +0.28 | 1.51% |
| V1 daily (final low within one range, volume above the day before) | 935 | 37.8% | 46.1% | +4.48 (hindsight) | +2.78 | 1.95% |

V1's 935 trades are chosen with two facts known only at the close: the day's full volume beat the day before, and the
day's final low stayed within one range. Taken one at a time on I1: the full-day volume filter alone gives +0.29R
(-0.03 to 0.63) on 1,047 trades; the final-low filter alone gives 0.00R on 1,508. So what is left of V1 after the
real stop is mostly the day's volume, and the 10:00 pace (the version he can actually see) carries only part of it.

With the whole list, the daily test reads V0 34.0% / 49.6%, +0.04R on 2,093 trades, and V1 +4.42R on 1,110 (this run's
own count from the same walk; the build agent's file shows V1 as 1,121 trades and +4.48R. V0 matches exactly; the
11-trade gap in V1 is not explained here and does not touch the answer).

## By year (I1, I2 and I3 + volume)

| Year | I1 trades | I1 up / down | I1 avg R | I1 his mgmt | I2 trades | I2 avg R | I3 + volume trades | I3 + volume avg R |
|---|---|---|---|---|---|---|---|---|
| 2020 | 67 | 69% / 12% | +0.32 | +0.25 | 61 | +2.05 | 41 | +0.66 |
| 2021 | 262 | 29% / 53% | -0.03 | -0.25 | 220 | -0.17 | 183 | +0.27 |
| 2022 | 196 | 17% / 53% | -0.51 | -0.46 | 169 | +0.28 | 111 | -0.36 |
| 2023 | 171 | 33% / 41% | +0.69 | +0.51 | 148 | +1.02 | 107 | +0.77 |
| 2024 | 195 | 26% / 55% | +0.19 | +0.21 | 169 | -0.02 | 106 | +0.61 |
| 2025 | 302 | 43% / 47% | -0.30 | -0.21 | 269 | -0.41 | 190 | +0.15 |
| 2026 | 446 | 35% / 53% | -0.23 | +0.05 | 370 | -0.05 | 282 | -0.07 |

No year pattern you could trade ahead of time: the good years (2020, 2023) and the bad (2022, 2025) swap between rows.

## By the Weather (night before)

The desk's Weather is archived only from 13 Nov 2026. For 2020-2026 this run rebuilds the trend-and-breadth half of it
night by night with the desk's own checks (`market_v2.weather`: QQQ daily, weekly and 5-day trend; 4% risers against
fallers today and over 5 days; net new highs rising; over half the stocks above their 40-day line): Risk on at 5 or more
of 7, Risk off at 2 or fewer. The cross-asset checks and the PM's own trades are not in it.

| Weather | I1 trades | I1 up / down | I1 avg R | I1 his mgmt | I2 trades | I2 avg R | I3 + volume trades | I3 + volume avg R |
|---|---|---|---|---|---|---|---|---|
| Risk on | 1,053 | 36% / 48% | +0.01 | -0.05 | 904 | +0.33 | 657 | +0.19 |
| Neutral | 428 | 29% / 53% | -0.29 | -0.09 | 365 | -0.34 | 269 | +0.10 |
| Risk off | 158 | 27% / 48% | -0.07 | +0.19 | 137 | -0.12 | 94 | +0.38 |

Risk on lifts the chance of a 15% rise (36% against 27-29%), as the daily test found, but it does not turn the tight
stop into a positive average on I1.

By base (I1): long bases (26+ sessions) 650 trades +0.12R; short bases 673 trades -0.15R; a flag on top of an older
base (BB's shape) 316 trades -0.31R. In a leading theme 632 trades -0.07R; outside 1,007 trades -0.08R.

## How it was measured

- Script: `aqev2/daily_scan/research/valen_mb_intraday.py` (imports the grader and walk on this branch; about 12
  minutes the first time for the 5-minute pull, about a minute after that). Raw 5-minute bars stay in a scratch folder
  and are never committed.
- 5-minute bars: FMP `historical-chart/5min`, one session per call, times in New York. A session counts as covered when
  it has a 09:30 bar, at least 40 bars (half sessions have 42), and its first open and highest high are within 2% of the
  daily bar.
- Stop, main reading: when the entry bar opened above the level, its own low came after the fill, so the stop is the
  low of the bars before it and the entry bar can stop the trade. When the entry bar opened under the level, 5-minute
  bars cannot tell whether its low came before or after the break; the main reading counts it in the stop, the strict
  reading leaves it out and counts the trade stopped. They differ on almost nothing (-0.08R both).
- "One daily range" for the skip is the 20-day average of high minus low at the night of the read, as briefed (the
  daily test used the 14-day Wilder range).
- After the fill, the rest of the entry day is walked on 5-minute bars, then daily bars to the end of session 20 (and
  to 60 sessions for his management). A bar that holds both the stop and a target counts the stop. A daily bar that
  opens under the stop exits at its open.
- His management (PB 891-919): at 3R a third off, which banks 1R; stop to the entry; the rest out on the first daily
  close under the 21-day line (main) or the 9-day line (as the daily test did), at most 60 sessions.

## Limits

- The volume gate threshold is ours. His text sets the rule but no number. Nine readings were tried (I1 to I4, strict,
  four with volume); the best of nine with a lower bound of zero is what luck alone would often produce.
- Fills are at the line or the bar's open with no slippage in the main rows; the 0.1% cost row shows how much tight
  stops suffer from it. Real fills on a break are usually worse, not better.
- Survivorship: the stock list is today's ($2B+ that still trade), as in the daily test.
- FMP's 5-minute volume is not the full tape; the pace reading uses it as served.
- His other entry tactics (VWAP reclaim, 6-20-9 MACD, 30-minute pivot, PB 425-431) and his premarket checks are not
  tested; for breakouts he names the 5-minute opening-range break (PB 431).
