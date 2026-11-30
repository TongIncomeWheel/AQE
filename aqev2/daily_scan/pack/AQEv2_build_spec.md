# AQEv2 — build spec

Status: approved by the PM on 2026-11-30 for build. Supersedes ANCHOR1 (the same scanner plus three approved updates).
Owner of the numbers: the AQE backtest and scoring review session. Owner of the build: ENG.

## 1. What AQEv2 is

A daily scan, run after the US close, that answers one question for each stock:
**which set-up is it in, and what has that set-up done historically?**

Each stock on the scan shows its set-up, its rank, and four backtested numbers:

| Number | Meaning |
|---|---|
| Chance of a 15% rise | Of 100 past cases, how many traded at least 15% above the next day's open at some point in the following 20 trading days |
| Chance of a 10% drop | Of 100 past cases, how many traded at least 10% below the next day's open at some point in the same 20 days |
| Typical best rise | The highest point reached in those 20 days; half of past cases got at least this far |
| Typical worst dip | The lowest point reached in those 20 days; half of past cases dipped at least this far |

AQEv2 makes no decisions and no sizing. It does not time the entry and does not read the market. Those are later layers.

## 2. The daily process

**Step 1 — Eligible stocks.** The AQE universe of the day. Price at least $5. ATR(14) between 1.5% and 15% of price.

**Step 2 — Keep stocks that move.** ATR(14) at least 4% of price. (The Coil is the one exception: it is quiet today by design, so it is tested on its 100-day ATR instead; see the table.)

**Step 3 — Sort into a set-up type, or drop.**

| Set-up | Grade | Rule |
|---|---|---|
| Retrace | Watch (not shown) | Passes Step 2. 50-day average above 100-day above 200-day. Price above the 200-day. Price at least 2 ATR below its 20-day high. Price below its 20-day average. |
| Retrace | Building | Watch, and up more than 100% over 252 sessions |
| Retrace | Ready | Building, and 20-day average volume below 80% of the 100-day average |
| Retrace | Ready oversold | Ready, and RSI(14) below 40 |
| Momentum high | Watch | Passes Step 2. Up more than 50% over 252 sessions. Close within 10% of the 52-week high. Above the 50-day and 200-day averages. |
| Momentum high | Building | Watch, and industry rank at least 0.80 |
| Momentum high | Ready | Building, and today's close down 3% or more |
| Momentum high | Money flow | Watch, and ATR(14) above 7% of price, CMF(20) above 0.10, MFI(14) above 60 |
| Flush | Building | Eligible. ATR(14) above 7% of price. RSI(14) below 30. |
| Flush | Ready | Building, and ADX(14) above 35, and today's close down 3% or more |
| Coil | (one grade) | Eligible. 100-day ATR at least 4% of price. ATR(14) below 85% of the 100-day ATR. 20-day volume below 90% of 100-day volume. Above the 50-day average. Close within 15% of the 52-week high. |

**Step 4 — Remove the weak names.** Each rule has a trading reason.

| List | Removed when | Reason | What the removed names did (rise / drop) |
|---|---|---|---|
| Flush | AQE relative-strength-vs-SPY score in the bottom fifth | A flush in a stock that was already lagging is a downtrend continuing, not a shake-out | 31% / 56% |
| Momentum high | AQE accumulation score in the bottom fifth | Price at highs while volume flows out is distribution | 30% / 53% |
| Momentum high | AQE FIP quality in the bottom fifth AND the 30-week average up 9% or more over 4 weeks | A choppy trend on a steep slope is overextended and unstable | 42% / 65% |

"Bottom fifth" and "top fifth" mean the stock's percentile rank on that day among all stocks passing Step 2 (bottom fifth: rank at or below 0.20; top fifth: rank at or above 0.80).

Nothing is removed from Retrace or Coil.

**Step 5 — Rank. Each stock appears once, at its highest rank.**

| Rank | List | Set-up shown | Condition | Chance of 15% rise | Chance of 10% drop | Typical best rise | Typical worst dip | Names a day | Past cases |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Main | Flush, with bullish divergence | Flush Building, and bullish divergence on 2 or more of the 5 oscillators | 66% | 45% | +20.8% | -8.8% | 0.6 | 672 |
| 2 | Main | Flush Ready | Flush Ready | 62% | 46% | +19.3% | -9.1% | 0.9 | 1,113 |
| 3 | Main | Retrace Ready, with divergence or accumulation | Retrace Ready, and (bullish divergence on 2 or more oscillators, or accumulation score in the top fifth) | 56% | 49% | +16.9% | -9.7% | 0.6 | 664 |
| 4 | Main | Retrace Ready oversold | Retrace Ready oversold | 52% | 50% | +15.6% | -10.0% | 0.5 | 581 |
| 5 | Main | Momentum high Money flow | Momentum high Money flow | 61% | 61% | +20.2% | -13.1% | 1.3 | 1,590 |
| 6 | Main | Flush Building | Flush Building | 50% | 52% | +15.2% | -10.6% | 4.7 | 5,702 |
| 7 | Main | Retrace Ready | Retrace Ready | 47% | 53% | +13.7% | -10.7% | 1.7 | 2,075 |
| 8 | Watch | Momentum high Ready | Momentum high Ready | 42% | 49% | +12.3% | -9.8% | 1.7 | 2,031 |
| 9 | Watch | Coil | Coil | 33% | 41% | +10.0% | -7.6% | 2.4 | 2,830 |
| 10 | Watch | Retrace Building | Retrace Building | 45% | 54% | +13.2% | -10.9% | 12.3 | 14,820 |
| 11 | Watch | Momentum high Building | Momentum high Building | 38% | 49% | +11.5% | -9.8% | 16.9 | 20,356 |
| 12 | Watch | Momentum high Watch | Momentum high Watch | 31% | 44% | +9.8% | -8.8% | 13.0 | 15,615 |
| — | — | Any stock passing Step 2 (for comparison) | — | 36% | 46% | +10.9% | -9.2% | — | 59,074 |

The odds in this table are for names **shown at that rank**, meaning names not already taken by a higher rank. They are frozen in `AQEv2_odds.csv` and the scan looks them up; it never recomputes them.

Ranking rule: highest chance of a rise against lowest chance of a drop.

## 3. What the scan shows

One row per stock, sorted by rank. Columns: rank, list (Main or Watch), set-up, ticker, industry, close, chance of 15% rise, chance of 10% drop, typical best rise, typical worst dip, ATR as % of price, RSI(14), 12-month gain, distance from the 52-week high, pullback from the 20-day high in ATRs, bullish divergence count.

A status line states how many stocks were eligible, how many passed Step 2, how many are on the scan, and how many were removed in Step 4 and why. Removed names are not listed.

Sample: `AQEv2_sample_scan_2026-11-18.csv` (78 names: 33 Main, 45 Watch).

## 4. Indicator definitions (exact)

| Indicator | Definition |
|---|---|
| True range | Largest of: high minus low; absolute high minus prior close; absolute low minus prior close |
| ATR(14) | **Simple** average of true range over 14 sessions (minimum 7). Not Wilder. |
| 100-day ATR | Simple average of true range over 100 sessions (minimum 60) |
| Averages | Simple moving averages of the close: 20, 50, 100, 200 sessions |
| 20-day high, 52-week high | Highest **high** over 20 sessions; over 252 sessions (minimum 200) |
| 12-month gain, 6-month gain | Close divided by the close 252 (126) sessions earlier, minus 1 |
| RSI(14), ADX(14) | Wilder smoothing (alpha 1/14, minimum 14 sessions) |
| CMF(20) | Sum over 20 sessions of ((2 x close - high - low) / (high - low)) x volume, divided by the sum of volume |
| MFI(14) | Typical price (high + low + close) / 3 times volume, split by whether typical price rose or fell; 100 - 100 / (1 + up sum / down sum) over 14 sessions |
| Pullback in ATRs | (20-day high minus close) divided by ATR(14) |
| Industry rank | Average 6-month gain of the eligible stocks in the stock's industry, ranked as a percentile across all stocks that day |
| Bullish divergence count | `div_bull_count` from `src/engines/divergence.py` on the trailing 400 daily bars |
| 30-week average slope | `slope_pct` from `src/stages/classify.py::stage_series` on weekly (Friday) bars, completed weeks only |
| AQE fields | `rs_spy_score_v2`, `accum_score_v2`, `fip_quality_v2` as delivered in the research extract of 2026-11-21 |

`AQEv2_reference_scan.py` implements all of the above from raw daily bars. Its set-up flags match the research run on 100% of 174,008 stock-days.

## 5. How this was tested

- Data: AQE daily panel, 1,618 stocks, signals from January 2022 to October 2026.
- Entry for every measurement: the next day's open. No stops, no costs, no sizing.
- Every stock-day counts, so a stock that sits in a set-up for several days counts several times.
- Each set-up was compared with every stock passing Step 2 on the same days, and checked year by year.

## 6. Limits — read before relying on the numbers

1. **The stock list is today's list.** Stocks that failed or shrank before today are missing. This flatters every row by roughly a point. Results point the same way on stocks of $5bn and above.
2. **Ranks 1 and 3 and the Step 4 removal rules were chosen after seeing all five years.** There is no untouched data left to confirm them. Expect the live gap to be smaller, perhaps half.
3. **Ranks 1, 3 and 4 rest on roughly 580 to 670 cases each.** Treat their exact order as approximate.
4. **The Coil has no dependable lean.** It failed in 2022 and 2026. It is on the Watch list for completeness.
5. **Momentum high Watch, shown at its own rank, is no better than any stock.** Whether to keep showing it is a PM call.
6. **The odds are frozen as of this spec.** Re-measure once a year; do not tune thresholds in between.
7. **The three AQE fields are the corrected (`_v2`) versions.** The rules were not tested on the older live versions of those fields.

## 7. Build notes for ENG

- Build AQEv2 as an addition. Do not remove or change the existing engines, lists or export fields; retiring anything is a separate PM decision.
- Freeze every threshold and the odds table in one spec module with no runtime tuning, the same discipline as `qs_spec.py`.
- A failed input must be loud. If the AQE fields, the divergence count or the 30-week slope cannot be computed for a stock, say so on the row and in a status field; do not let a missing reading pass as "no divergence" or "not weak".
- Acceptance tests: (a) set-up flags equal the reference file's on a fixed sample of dates; (b) the 2026-11-18 scan reproduces `AQEv2_sample_scan_2026-11-18.csv` when run on the same universe and inputs; (c) the odds shown equal `AQEv2_odds.csv`.
- AQEv2 outputs data only: set-up, rank and odds. No disposition and no size.

## 8. Open items (PM)

- Does AQEv2 run alongside the current AQE lists or replace them? This spec assumes alongside.
- Keep or drop Momentum high Watch from the scan.
- Entry layer and market weather: not in this build.

## Files in this pack

| File | What it is |
|---|---|
| `AQEv2_build_spec.md` | This document |
| `AQEv2_odds.csv` | Frozen odds per rank, with year-by-year and $5bn+ checks |
| `AQEv2_reference_scan.py` | Reference implementation of the rules, from raw daily bars |
| `AQEv2_sample_scan_2026-11-18.csv` | Sample scan for the close of 18 November 2026 |
