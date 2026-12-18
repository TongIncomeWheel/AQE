# Valen's Momentum Breakout, as written: results (18 Dec 2026)

Build and test only. Nothing is armed. Nothing is in the trigger book or the funnel: the grade is kept out of the
Entry Scanner's `best` set-up (`entry_scanner.MB_IN_BEST = False`), and that `best` set-up is what the Triggers read.

## Answer first

- **His grader, run as written and measured without hindsight, does no better than simply being in his universe.**
  Over 2020 to 2026 (730 trades, 344 stocks), buying the break of his buy line with a stop one daily range under
  the entry: 34.9% rose 15% within 20 sessions and 51.9% fell 10%, average R about zero (-0.01). Any day a stock
  sits in his universe, bought at the next open: 34.0% and 48.4%. The scan's Momentum high Watch grades:
  32.4% and 48.5%, average R about zero.
- **The rows that look good use the day's final low or close.** With his "low of the day" stop read from daily bars,
  the average R reads +8.8. That figure is not real: the entry day can never stop out, and a day that opened at its
  low gives a tiny risk and a huge R. Adding his trigger-day checklist read at the close (V7) gives 56% up / 33% down,
  but nobody can know the close at 09:35.
- **PANW was READY on the night of 17 Dec**: buy line 464.84, top of base 481.24, skip if the day's low is under
  440.54 (one range), swing low 420.48. It opened 18 Dec at 479.69, 3.2% past the line: inside his 5% limit, so his
  rules allowed the premarket buy. **NTSK** was WATCH all three days (volume not drying up, lows not rising).
  **BB** had no base to grade (it was making new highs).
- The 17 Dec Execution List holds 4 names: PANW, S, MANE, ATRC (full list below).

## The rows (full history, 2020-10-15 to 2026-11-18 entries, 1,936 stocks)

His universe each night: price over $3, 20-day dollar volume over $50M, 20-day daily range over 3.5%, strength over 90
on the 1, 3, 6 or 9-month window (PB 246-250), above the 50-day EMA (PB 217) and the 200-day (PB 977). A READY night
is followed by the next session. "Luck range" = the middle 90% of 2,000 re-draws of whole calendar months.

| Row | What | Trades | Up 15% | Down 10% | Avg R (20 sessions) | Avg R, his management | Median stop | Stops inside 3% / 5% / 8% / 10% |
|---|---|---|---|---|---|---|---|---|
| **V0** | **No hindsight**: buy line (or the open if above it, no more than 5% past), stop one range under the entry, entry day tested, no volume check | 730 | **34.9%** (29.6-39.8) | **51.9%** (46.5-57.6) | **-0.01** (-0.26 to 0.24) | -0.02 | 4.6% | 0% / 63% / 96% / 100% |
| V1 | His stop read as the entry day's final low, within one range; volume above the day before | 405 | 36.3% | 48.6% | +8.77 (hindsight) | +4.84 | 2.0% | 76% / 97% / 100% / 100% |
| V2 | V1 without the volume check | 653 | 35.4% | 49.6% | +5.40 (hindsight) | +2.99 | 2.1% | 73% / 97% / 99% / 100% |
| V3 | V1 with the buy point at the top of the base (the handbook's horizontal) | 161 | 36.0% | 48.4% | +17.95 (hindsight) | +9.16 | 2.7% | 62% / 94% / 99% / 100% |
| V4 | V1 with the swing-low stop (within one range) | 38 | 39.5% | 50.0% | -0.86 | -0.59 | 4.3% | 13% / 82% / 95% / 100% |
| V5 | V1 without the one-range skip | 469 | 35.6% | 52.0% | +7.46 (hindsight) | +4.07 | 2.3% | 65% / 87% / 96% / 97% |
| V6 | V1 with higher lows read as the base's second half over its first | 521 | 37.8% | 45.3% | +6.20 (hindsight) | +4.60 | 2.2% | 74% / 97% / 100% / 100% |
| V7 | V1 and his trigger-day checklist met at the close | 39 | 56.4% | 33.3% | +26.8 (hindsight) | +13.7 | 2.0% | 72% / 97% / 100% / 100% |
| Base | Any day in his universe (every fifth day), bought at the next open | 26,582 | 34.0% (31.4-36.5) | 48.4% (45.6-51.3) | | | | |
| MH 8 | Momentum high Ready, re-measured on the same years, stop 1.2 ranges | 3,234 | 36.8% | 51.1% | +0.03 | | 6.2% | 0% / 9% / 87% / 97% |
| MH 11 | Momentum high Building (PANW's grade on 17 Dec) | 31,700 | 34.4% | 50.7% | +0.02 | | 5.9% | 0% / 12% / 91% / 98% |
| MH 12 | Momentum high Watch | 27,575 | 29.4% | 45.6% | -0.01 | | 5.7% | 0% / 15% / 94% / 99% |
| MH Watch | All three Watch-list grades | 62,509 | 32.4% (29.2-35.6) | 48.5% (45.5-51.4) | +0.01 | | 5.8% | 0% / 13% / 92% / 98% |

In a leading theme (the desk's flag), V0 reads 38.8% up / 53.4% down on 232 trades, average R +0.22 (luck range
-0.18 to 0.65): a little better, inside luck.

V0 by year (up 15% / down 10%): 2020 53/3 (30 trades), 2021 32/60, 2022 17/68, 2023 17/56, 2024 27/58, 2025 53/44,
2026 36/50. It pays in strong tapes and bleeds in weak ones, as his weather rule says it should.

What stops a base from reaching READY (52,702 base reads): not surfing the rising 10/20/50-day lines 41,300; lows
not rising 36,327; volume not drying up 22,399; day before not narrow or down 10,905; stretched 5,148; fewer than 3
narrow days 2,478. 1,305 READY nights on 461 stocks; the line traded the next day on 765; 13 of those opened more
than 5% past it.

## The three names, 15-17 Dec

| | 15 Dec | 16 Dec | 17 Dec |
|---|---|---|---|
| BB | no base (new highs) | no base | no base |
| PANW | WATCH: line 441.50; 2 narrow days, lows not rising, not surfing | WATCH: line 455.60; 2 narrow days, lows not rising | **READY**: line 464.84, top 481.24, 7-session base off a 59.7% pole, skip floor 440.54, swing low 420.48, range 24.30 |
| NTSK | WATCH: line 36.10; volume not drying up, lows not rising, not surfing | WATCH: line 36.12; volume, lows, stretched 4.12 ranges | WATCH: line 36.41; volume not drying up, lows not rising |

All three were in his universe and in a leading theme on all three days.

## The 17 Dec Execution List (full list, `aqev2/dist/execution_list.json`)

| Ticker | Close | Buy line | Top of base | Skip if the low is under | Swing low (ranges) | Dollar volume |
|---|---|---|---|---|---|---|
| PANW | 465.99 | 464.84 | 481.24 | 440.54 | 420.48 (1.83) | $2,855m |
| S | 32.06 | 32.28 | 34.19 | 30.56 | 29.69 (1.50) | $331m |
| MANE | 148.83 | 151.78 | 156.63 | 143.75 | 135.28 (2.06) | $92m |
| ATRC | 61.88 | 64.11 | 67.23 | 61.00 | 58.97 (1.65) | $44m |

The premarket read (`execution_list.premarket_confirm`) turns each into confirmed / waiting / stretched against a
premarket price; with no price it says "not read, check by hand". It is not scheduled and nothing is armed.

## His rules, line by line

| Rule | His text | Built as |
|---|---|---|
| Prior pole | big move of 30% or more into the base (MB 56; PB 435) | lowest low in the 40 sessions before the top to the top, 30%+. The 40 is ours (PB 482 example, the handbook's 8 weeks) |
| Linear pole | MB 57, no number | information (R squared) |
| Young trend | 1st to 3rd base (MB 58; PB 389, 980) | information: how to count a base is not in his material |
| Tightening | 3 or more narrow days (MB 60; PB 436) | narrow = range under the base's average range (ours) |
| Volume drying up | MB 61; PB 390, 508 | base average volume under the 50-day average at the top (ours) |
| Orderly base | MB 62, no number | information |
| Higher lows | MB 63; PB 436 | the last 3 lows each higher (ours, **chosen after reading PANW's chart**; the halves reading is V6) |
| Day before narrow or down | MB 64 | as written |
| Inside bar, lines converging | MB 65, 66 (bonus) | information |
| Surfing the 10/20/50 | MB 67 | above each, each higher than 5 sessions ago (ours) |
| Buy point | the trendline across the flag highs, not a horizontal level (PB 407, 478) | the line from the top of the base across the lower highs, its value for the next session |
| Trigger day | range 4%+ bigger than the last 5, no more than 2 up days, close in the top 30%, volume above the day before (MB 69-72) | checked on the trigger day |
| Stop | the low of the day or the swing low (PB 419, 477, 662) | the trigger day's low; the swing low shown |
| Skip | the stop more than one daily range away (PB 985, 388) | skip if the day's low is under buy line minus one range |
| Stretched | 4+ ranges above the 50-day, or more than 5% past the buy point (PB 979) | both checked |
| Execution List | the night before, ideally $1B a day (PB 22, 220) | `dist/execution_list.json`, $1B shown as a mark, not a filter |
| Volume pace by 10:00 | PB 345 | not on daily bars |

**The handbook and the Playbook disagree on the buy point.** The handbook (as the archive transcribed it) says the
pattern high, not the flag trendline; the Playbook says the trendline across the flag highs, not a horizontal level,
with the APPS example (PB 478, 482). This build uses the Playbook's line as briefed; V3 shows the handbook's top of
base: 36.0% / 48.4% on 161 trades, the same as the line within luck.

## Other findings

- **8% stop cap (Triggers `tier.py GO_STOP_CAP = 8.0`, not changed).** At the monitor's last read on 17 Dec PANW's
  stop was 420.85, 9.6% away, over the cap. Its tight stop (the 17 Dec low, 451.73) was 3.1%. His one-range skip
  leaves 96% of V0 stops inside 8% and 63% inside 5%.
- **Gap lookback (one line):** the catalyst window counts today plus 9 sessions, so PANW's and NTSK's 3 Dec gaps fell
  out of it on 17 Dec; the PM rules it would make little difference, since the trade is technical.
- **Loosening the archive graders (findings only, `pack/grader_loosening_2026-12-18.json`):** a 5-session VCP base
  changes nothing for the three names; reading the base count as 1 gives PANW and NTSK an undercut-and-rally watch on
  15 Dec only; requiring both parabolic conditions removed BB's warning on 16-17 Dec.
- **Parabolic warning now needs all four of his conditions** (v1 proposal line 98: a 50%+ run, 3+ up days, 4+
  ranges above the rising lines, and the first big red bar). On 17 Dec it fires for 0 names (11 before: ALKS, XENE,
  ERAS, KOD, TXG, RLAY, BB, NTSK and others). The AIC QA card (`aic/voices/steenbarger.md` line 8) treats any parabolic
  warning as fatal; its wording can stay, because the warning now appears only on a cracked day. Left to the AIC agent.

## Limits

- Hindsight in V1 to V7, as above. V0 is the fair test.
- Survivorship: the stock list is today's ($2B+ that still trade). Names that fell away are missing, which flatters
  every row equally.
- Daily bars: the entry stands in for his 5-minute opening-range break; the volume pace at 10:00 cannot be read.
- His universe is his top-gainers scan only; his growth scan needs earnings data and is left out here.
- History: deep bars 2020-01-02 to 2023-11-21 (`research/deep_history.py`, 2,635 stocks), then the desk's price file
  to 2026-12-17. Base reads start 2020-10-15 (a 200-day line and a year of strength needed first).
- The Momentum high grades are re-measured with the reference scan's code on the same years; they are not the frozen
  ladder's figures.

Files: `daily_scan/setups.py` (grader, constants with sources), `daily_scan/entry_scanner.py` (wired, out of `best`),
`daily_scan/execution_list.py`, `dist/execution_list.json`, `research/valen_mb_measure.py` (this measurement, about
a minute), `pack/valen_mb_odds.json` (every number above), `tests/test_valen_momentum_breakout.py`.
