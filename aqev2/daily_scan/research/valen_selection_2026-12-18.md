# Valen's selection and his reclaim entry, on 5-minute bars: results (18 Dec 2026)

Research only. No rule, gate, page or Triggers file changed. Nothing is armed.

## Pre-registration (written and committed in this file BEFORE any result was computed)

The question: the 5-minute test (#236) found no edge in his Momentum Breakout bought on the line with the stop at the
day's low so far (I1: 1,639 trades, -0.08R). That test left out what made him pick BB, PANW and NTSK, and his other
entry, the undercut and reclaim. These rows test only that. Definitions his text does not fix are marked **(ours)**
and are fixed here; they will not be tuned after the results are seen.

### Hypotheses

- H1. His selection (leading group, strength on three periods, worst-days strength) lifts the Momentum Breakout
  entry above its own base rate and above zero average R.
- H2. His undercut-and-reclaim entry on the names in his universe has a positive average R, above its base rate.
- H3. The reclaim entry is better again on his selection, or in the desk's Risk-on Weather.

### Definitions

- **His universe:** the top-gainers scan exactly as #233 (`valen_mb_measure.his_universe`): price over $3, 20-day
  average dollar volume over $50M, 20-day average daily range over 3.5%, strength over 90 on 1, 3, 6 or 9 months,
  above the 50-day EMA and the 200-day average. Read at the close of the night before (session t).
- **Top-5 theme (PB 184, "top 5 on the 1-week or 1-month list, the day before entry"):** the desk's theme baskets
  (`aqev2/data/theme_baskets.json`, index built by `engine/themes._index`, today's constituents). Each night t the
  baskets are ranked by their 5-session return and by their 21-session return; a stock qualifies if it is a constituent
  of a basket in the top 5 of either list. (The desk's own "leading theme" flag is a different rule; PB 184's top 5 is
  used here as briefed.)
- **Strength 90+ on all three (PB 227-228, 277):** percentile rank (0-100) of the 21-, 63- and 126-session return
  across the whole AQEv2 stock list that night; 90 or more on all three **(ours: 90 counts as 90+)**.
- **Worst-days strength (PB 229) (ours):** over the last 10 sessions up to and including t, take the 3 sessions with
  SPY's lowest close-to-close return; the stock's low held above its prior day's low on at least 2 of the 3.
- **The row-2 selection** = his universe AND top-5 theme AND strength 90+ on all three AND worst-days strength.
- **The reclaim entry (PB 411, 517-536, 548):** on session b = t+1, for a name in his universe at t:
  - support levels: the prior day's low (low of t), and the 21-day EMA of closes at t **(ours: the EMA counts as
    support only if t closed above it)**;
  - the first 30 minutes trade under a level: a 5-minute bar starting 09:30 to 09:55 New York has a low under it;
  - the reclaim: the first 5-minute bar from that undercut bar on (the undercut bar itself may count, NTSK's case),
    starting no later than 11:25 (it ends by 11:30), that closes above the level AND above the session VWAP
    **(ours: VWAP from 09:30, typical price (high+low+close)/3 weighted by 5-minute volume)**;
  - when both levels trigger, the earlier reclaim bar is taken; on the same bar, the higher level **(ours)**;
  - fill at that bar's close **(ours)**; stop at the day's low so far (09:30 through the reclaim bar);
  - skip if the stop is more than one daily range away (the 20-day average of high minus low at t, as #236).
  - One trade per name per day.
- **Risk-on Weather:** #236's night-by-night rebuild of the trend-and-breadth half of the desk's Weather
  (`valen_mb_intraday.rebuilt_weather`), RISK ON at t.

### The rows (the only ones tested)

| Row | What |
|---|---|
| 1 | #236's I1 trades (break of his line 09:35-11:30, stop at the low so far) restricted to: top-5 theme AND strength 90+ on 1, 3 and 6 months, at t |
| 2 | Row 1 plus worst-days strength |
| 3 | Row 2 plus earnings acceleration. **DROPPED before any result was seen, by PM ruling 18 Dec: "news doesn't factor. That's emotional noise".** No earnings or catalyst input is used in any row |
| 4 | The reclaim entry on every name in his universe |
| 5 | Row 4 restricted to the row-2 selection |
| 6 | Row 4 on Risk-on Weather nights only |
| 7 | (added in this pre-registration, within the cap of 8) The row-2 selection with no entry pattern: bought at the next session's open, stop one daily range (20-day average) under the open. Tests the selection on its own |

### Outcomes (exactly as #236)

- Up 15% / down 10%: touched within 20 sessions counted from the entry day (the rest of the entry day after the fill,
  then daily bars).
- Average R over 20 sessions: the stop (or the open if a day gaps under it), else the close of session 20. A bar that
  holds both the stop and a target counts the stop.
- His management (PB 891-919): at 3R a third off (1R banked), stop to the entry, the rest out on the first daily close
  under the 21-day EMA; at most 60 sessions.
- After costs: 0.1% of the price for the round trip, taken off R.
- Luck range: the middle 90% of 2,000 re-draws of whole calendar months (`valen_mb_measure.month_ranges`).
- **Base rate, on the same days:** every name in his universe on the same nights t, bought at the next open with a
  stop one daily range (20-day average) under the open, same outcomes; each night weighted by the row's number of
  trades that night.

### Honesty rules fixed in advance

- Under 150 trades in a row: "too few to tell", whatever the average.
- The best row is named, with whether its lower luck bound clears zero.
- Six rows are tested; the best of six will look better than it is (multiple testing).
- Survivorship: the stock list and the theme baskets are today's; names that died or delisted are missing.
- History: as far back as the price file goes (the research bars start 2 Jan 2020; the theme ranks need 21 sessions,
  the strength ranks 126, so selection rows start mid-2020).

### Amendments made before any result was seen

- **Rows 4 and 6 run on a fixed one-in-three sample of name-weeks** (a hash of the name and the week's Monday,
  `valen_selection_test.in_sample`). Why: the reclaim needs 5-minute bars for about 61,000 sessions; at the rate FMP
  allowed (it answered "too many requests" above about 2 calls a second, the plan's limit being shared) the full pull
  would have taken about four hours. Row 5 (the selection) uses every candidate. No definition changed.
- **Check on the known fills, before the run:** the reclaim rule as written finds NTSK's 17 Dec fill exactly (the
  09:30 candle closes at 34.68 back above the 16 Dec low of 34.62 and above VWAP; stop 32.87, 0.75 of a range). It
  does **not** find PANW's 17 Dec fill: PANW flushed under the 16 Dec close and high, not under the 16 Dec low (439.70)
  or the 21-day EMA (415.46). It does not find BB's 18 Dec add either: BB undercut the 17 Dec low (11.31) at 11.25, but
  the reclaim's stop is more than one daily range away. The rule was left as briefed.

## Results (run 18 Dec 2026, after the pre-registration and the amendment above were committed)

### Answer first

- **No. Neither his selection nor his reclaim entry carries an edge we can measure.** No row's luck range clears zero,
  and no row beats its own base rate (any name in his universe, bought at the next open on the same days) by more than
  luck allows.
- **His selection on top of the breakout (rows 1 and 2) is too rare to tell:** 54 and 20 trades in seven years. Both
  are negative (-0.27R and -0.53R), but with this few trades that means nothing either way.
- **The reclaim entry (row 4) is the best-sampled reading, and it is flat:** 9,648 trades, **+0.12R** (luck range
  -0.04 to +0.30). After the 0.1% cost it is +0.05R (-0.12 to +0.23). The base rate on the same days is +0.09R. It is
  better than the breakout (I1, -0.08R), but no better than buying any of his names at the open.
- **His selection makes stocks move more, not better (row 7):** in his selection, 45.0% of names rose 15% and 56.3% fell
  10% within 20 sessions. On the same days the rest of his universe did 35.1% and 48.0%. Both tails grow, so the
  average is +0.16R against the base's +0.10R (luck range -0.06 to +0.40).
- **Best row: row 7 (the selection alone, +0.16R). Its lower bound (-0.06) does not clear zero.** The best reclaim row
  (4 and 6, both +0.12R) does not clear zero either.

### The rows

Up 15% / down 10% = touched within 20 sessions from the entry day. Average R = the stop, or the close of session 20.
Luck range = the middle 90% of 2,000 re-draws of whole calendar months. Base = every name in his universe on the same
nights, bought at the next open with a stop one daily range under it, nights weighted by the row's trades.

| Row | What | Trades | Up 15% | Down 10% | Avg R, 20 sessions | Avg R, his management | After 0.1% cost | Base on the same days: up / down / avg R | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| I1 | #236's breakout, all (the parent; matches #236 exactly) | 1,639 | 33.3% | 49.2% | -0.08 (-0.30 to +0.17) | -0.04 (-0.23 to +0.17) | -0.23 | 32.7% / 49.2% / +0.08 | No edge (#236) |
| **1** | I1 in a top-5 theme with strength 90+ on 1, 3 and 6 months | **54** | 38.9% (25.0-53.5) | 59.3% (45.7-71.2) | -0.27 (-1.19 to +1.09) | +0.18 (-0.56 to +1.33) | -0.36 | 32.8% / 53.1% / +0.11 | **Too few to tell** |
| **2** | Row 1 plus worst-days strength | **20** | 25.0% (10.0-44.4) | 55.0% (32.1-81.2) | -0.53 (-1.26 to +0.15) | -0.23 (-0.69 to +0.22) | -0.65 | 35.0% / 41.9% / +0.42 | **Too few to tell** |
| 3 | Row 2 plus earnings acceleration | | | | | | | | **Dropped by PM ruling before any result** |
| **4** | The reclaim entry, every name in his universe (one-in-three sample) | 9,648 | 34.1% (31.5-36.7) | 48.2% (45.2-51.2) | **+0.12** (-0.04 to +0.30) | +0.09 (-0.06 to +0.25) | +0.05 (-0.12 to +0.23) | 34.9% / 48.1% / +0.09 | No edge |
| **5** | Row 4 on the row-2 selection (every candidate) | 913 | 45.8% (40.5-51.4) | 51.6% (45.5-57.7) | +0.04 (-0.24 to +0.34) | -0.11 (-0.32 to +0.10) | -0.01 | 35.5% / 46.8% / +0.17 | No edge |
| **6** | Row 4 on Risk-on Weather nights | 4,570 | 34.0% (30.7-36.9) | 47.9% (44.0-52.1) | +0.12 (-0.11 to +0.36) | +0.09 (-0.10 to +0.27) | +0.05 (-0.19 to +0.28) | 35.3% / 47.8% / +0.11 | No edge |
| **7** | The row-2 selection alone: next open, stop one daily range under | 4,646 | 45.0% (40.5-49.3) | 56.3% (51.4-61.7) | **+0.16** (-0.06 to +0.40) | +0.05 (-0.12 to +0.24) | +0.14 (-0.09 to +0.38) | 35.1% / 48.0% / +0.10 | No edge; more movement both ways |

Row 7's R is on a wide stop (median 5.0% of the price) and is comparable only with its base, which uses the same stop.
Rows 1-6 use the tight intraday stop (median 1.0-2.1%).

**How each row's trades end:**

| Row | Median trade | Trades that made money | Stopped within 20 sessions | Stopped on the entry day | Avg R without its best 5 trades |
|---|---|---|---|---|---|
| I1 | -1R | 8.1% | 91.8% | 53.8% | -0.23 |
| 1 | -1R | 5.6% | 94.4% | 55.6% | -1.21 |
| 2 | -1R | 10.0% | 90.0% | 55.0% | -1.23 |
| 4 | -1R | 9.3% | 90.6% | 48.8% | +0.07 |
| 5 | -1R | 9.4% | 90.1% | 45.1% | -0.22 |
| 6 | -1R | 8.8% | 91.0% | 48.4% | +0.05 |
| 7 | -1R | 21.3% | 77.8% | 20.3% | +0.11 |

As in #236, the averages are lotteries: the median trade loses the full stake in every row, and the few big winners
(row 4's best five made 72R to 102R each) carry the mean.

### What the reclaim candidates did (row 4 sample)

Of 20,358 sampled name-days where the daily low went under a level, 19,747 had usable 5-minute bars (97.0%). Of
those: 5,918 never traded under the level in the first 30 minutes, 3,972 undercut it but did not close back above it
and above VWAP by 11:30, 209 were skipped for a stop more than one daily range away, and 9,648 were measured. The
row-2 selection: 2,016 of 2,065 covered (97.6%), 913 measured.

Readings inside row 4, shown for completeness. They are **not** pre-registered, so they are not findings:

| Inside row 4 | Trades | Up 15% / down 10% | Avg R | His management |
|---|---|---|---|---|
| Level: prior day's low | 7,827 | 33.3% / 47.4% | +0.11 | +0.07 |
| Level: 21-day EMA | 1,821 | 37.2% / 51.3% | +0.18 | +0.17 |
| Reclaim before 10:00 | 7,057 | 35.0% / 47.8% | +0.19 | +0.13 |
| Reclaim 10:00 to 11:30 | 2,591 | 31.6% / 49.2% | -0.08 | 0.00 |
| Weather Risk on | 4,570 | 34.0% / 47.9% | +0.12 | +0.09 |
| Weather Neutral | 2,863 | 32.5% / 50.4% | +0.11 | +0.13 |
| Weather Risk off | 2,215 | 36.3% / 45.8% | +0.13 | +0.05 |

The desk's Risk-on Weather changes nothing for this entry: +0.12R in Risk on, +0.11R in Neutral, +0.13R in Risk off.

**By year, row 4:** 2020 +1.43R (364 trades), 2021 -0.29R, 2022 -0.23R, 2023 +0.13R, 2024 +0.26R, 2025 +0.44R,
2026 -0.01R (2,955). Row 7: 2020 +1.12R, 2021 +0.14R, 2022 -0.04R, 2023 +0.07R, 2024 +0.48R, 2025 +0.44R,
2026 -0.19R. The good years (2020, 2024-2025) and the bad ones (2021-2022, 2026) are the same in both rows; there is
no year pattern you could act on ahead of time.

### Did our definitions pick his three names?

The night before each fill (16 Dec for PANW and NTSK, 17 Dec for BB):

| Name | His universe | Top-5 theme | Strength 90+ on all three | Worst days (ours) | Reclaim rule finds the fill |
|---|---|---|---|---|---|
| NTSK | yes | yes | yes | yes | **yes**, 34.68 at the 09:30 close, stop 32.87 |
| PANW | yes | yes | yes | **no** | **no**: it undercut the 16 Dec close and high, not the low or the 21-day EMA |
| BB | yes | yes | yes | **no** | **no**: the undercut of the 17 Dec low was there, but the stop was more than one range away |

Our worst-days measure (2 of SPY's 3 worst days in 10 sessions) did not pass BB, even though his text calls BB's
higher lows on 14-16 Dec the clearest tell. It was fixed in advance and was not changed. A different worst-days
measure could pass BB, but choosing one after seeing BB would be fitting to one case. Rows 1 and 2 are too small to
test in any case.

### Honesty notes

- **Too few:** rows 1 (54 trades) and 2 (20) are under 150; they say nothing. His full selection plus his breakout
  fires about three times a year on a $2B+ stock list.
- **Multiple testing:** six rows were tested (1, 2, 4, 5, 6, 7). Even if one had cleared zero, the best of six would
  overstate it. None did, so the answer does not depend on a correction.
- **Sampling:** rows 4 and 6 are a fixed one-in-three sample of name-weeks (set before any result). With 9,648 and
  4,570 trades the sample is large; the luck range already carries the sampling error by month.
- **Survivorship:** the stock list and the theme baskets are today's. Names that died, were bought out or fell under
  $2B are missing. That flatters every row, the base included.
- **History:** research bars from 2 Jan 2020 to 17 Dec 2026 (1,936 stocks). The theme ranks start 3 Feb 2020 (96
  baskets, today's members), the 6-month strength rank about July 2020.
- **Fills:** the reclaim fills at the 5-minute close with no slippage; the 0.1% cost row is the honest reading, and
  real fills on a fast reclaim are usually worse.
- **What is not tested:** his own discretion (which reclaim he trusts, his reading of the tape), the volume gate on
  the reclaim, the 30-minute pivot and 6-20-9 MACD tactics, and the prior day's close or high as a level (PANW's case).
  Earnings and news are out by PM ruling.

### What would change the call

A selection or entry rule that, fixed before the test, clears zero on its lower luck bound with at least 150 trades,
and beats its own same-day base. Nothing here does. The one live question is the one #236 already left open: the
10:00 volume gate. It is a reason to keep watching in the pilot, not an edge.

## How it was measured

- Script: `aqev2/daily_scan/research/valen_selection_test.py`. It rebuilds #236's I1 trades with #236's own code
  (`valen_mb_intraday.ready_trades`, `simulate`) and gets the same 1,639 trades and -0.08R. About 2.5 minutes once the
  5-minute bars are in the cache; the first pull took about 2.5 hours at the rate FMP allowed.
- 5-minute bars: FMP `historical-chart/5min`, one call per name per Monday-Friday week (checked: identical to five
  one-day calls), cut into the same per-day cache files as #236. A session is covered by #236's rule (a 09:30 bar,
  40+ bars, prices within 2% of the daily bar). Raw bars stay in a scratch folder and are never committed.
- Outcome walk: identical to #236's `simulate` (after the fill, the rest of the day on 5-minute bars, then daily bars;
  a bar holding both the stop and a target counts the stop; a daily gap under the stop exits at the open). His
  management: #236's `his_management` with the 21-day EMA (and the 9-day, in the JSON).
