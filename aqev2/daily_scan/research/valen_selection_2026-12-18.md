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

## Results

(not yet run)
