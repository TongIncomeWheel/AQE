# Valen's Momentum Breakout, as written: results (18 Dec 2026)

Build and test only. Nothing is armed. Nothing is in the trigger book or the funnel: the grade is kept out of the
Entry Scanner's `best` set-up (`entry_scanner.MB_IN_BEST = False`), and that `best` set-up is what the Triggers read.

## Answer first

- **The grader was blind to long bases, and that is fixed.** It only looked 25 sessions back for the top of a base,
  so BB's five-month base (top 13.59 on 1 Jul, base 13 Jul to 27 Nov) was invisible and BB read "no base" on 15, 16
  and 17 Dec. It now looks back about 6 months (ours: his text sets no limit), reads a flag on top of a long base as
  its own base, and names the base it sits on. **BB was READY on the night of 14 Dec**: buy line 10.98, top of the
  flag 11.47, a 7-session flag sitting on the 115-session base from 13.59.
- **The answer on edge does not change.** With the fix, the no-hindsight row V0 has 2,093 trades (was 730): 34.0%
  rose 15% within 20 sessions and 49.6% fell 10%, average R +0.04 (luck range -0.18 to +0.26). Any day in his
  universe: 34.0% and 48.4%. The scan's Momentum high Watch grades: 32.4% and 48.5%. Long bases (26+ sessions) read
  34.1 / 48.9, short bases 33.9 / 50.3, flags on top of an older base 37.3 / 54.5: all inside luck of each other.
- **The rows that look good still use the day's final low or close** (hindsight; see Limits).
- **PANW was READY on the night of 17 Dec** (unchanged): buy line 464.84, top of base 481.24, skip if the day's low is
  under 440.54, swing low 420.48. **NTSK** was WATCH all four nights (volume not drying up).
- The 17 Dec Execution List holds 8 READY names; 4 are clean (PANW, S, MANE, ATRC, as before). OC reads READY on a
  119-session base but closed 5.4 daily ranges under its line, so it is shown and labelled, not counted.

## 18 Dec fix: why BB read "no base"

The old `setups.mb_read` (commit 5c430632, lines 489-495) took the top of the base as the highest high of the last
25 sessions, then returned nothing when that top was under 5 sessions old:

    w0 = t - MB_BASE_MAX_BARS                     # 25
    top = w0 + int(np.argmax(h[w0:t + 1]))
    base_len = t - top
    if base_len < MB_BASE_MIN_BARS:               # 5
        return None

| Night | Window it looked at | Top it found | Sessions since the top |
|---|---|---|---|
| 15 Dec | 9 Nov to 15 Dec | 15 Dec itself, 11.49 (over the 3 Dec high 11.47) | 0: no base |
| 16 Dec | 10 Nov to 16 Dec | 16 Dec itself, 11.59 | 0: no base |
| 17 Dec | 11 Nov to 17 Dec | 17 Dec itself, 11.81 | 0: no base |

So the 13.59 top and the 13 Jul to 27 Nov base were never seen, and the pole was measured only 40 sessions back from
whatever top it found. The trigger path did not fire on 15 Dec either, because the 14 Dec read (top 11.47, 7-session
flag, 48.8% pole from the 20 Nov low 7.71, line 10.98) was WATCH: it failed "higher lows" as the last three lows
(10.50, 10.30, 10.54), a measure chosen after reading PANW.

### What his text says (and where it is silent)

| Question | His text | Built as (fixed) |
|---|---|---|
| How long can a base be? | No number for a momentum breakout. "A strong stock rests in a base, then clears the top of it. The high tight flag is the fast version" (PB 406). Examples only: "rests for a week or two" (HTF, PB 478); APPS "three and a half weeks of rest" (PB 482); TWLO "five weeks of rest after the earnings gap" (PB 336, 372). The archived handbook's HTF flag is "3-5 weeks, not much past 8" (HSP 68) | at least 5 sessions (ours); the top may be up to 130 sessions (~6 months) back (ours, so a long base is never missed) |
| How deep relative to the run? | Silent for the momentum breakout. VCP: the last pullback 10% or less, each "roughly halving" (VCP checklist; PB 435). HTF flag 20-25% at most (HSP 67). "The base is wide and loose: sellers still inside it" is a no-buy (PB 981), with no number | shown, not gated: "Base: 7 sessions, 11% deep; on top of a 115-session base from 13.59 (45% deep)" |
| Base on base / flag on top of a base | Silent on the shape. Only the count: "I buy during the 1st, 2nd or 3rd base. A 4th base is late in the run" (PB 389, 980; MB 58) | ours: a newer top is a new base on top of the older one only if price ran 30%+ into it from the low after the older top (his MB 56 rule applied again); otherwise it is a lower high inside the same base. The older bases are listed |
| What is "the prior move"? | "Prior pole: big move 30% or more into the base" (MB 56); "First a big move, 30% or more, then the stock rests" (PB 435); "Pole linear: clean advance" (MB 57). No time window. APPS "more than double in seven weeks" (PB 484); TWLO's move was an earnings gap (PB 372) | the lowest low in the longer of 40 sessions and the base's own length before the top (ours); for a flag on a base, the low after the older top |
| Higher lows into the pivot | "Higher lows forming into the pivot" (MB 63), no measure | ours, new default: the base's lowest low is at least 2 sessions old and today's low is above the low 2 sessions back. The old last-3 reading is V6b; the halves reading is V6 |

A breakout day no longer reads "no base" either: for 10 sessions after a base's line is crossed, the grade names
that base (PAST_PIVOT) unless price has fallen back under the base's low (ours).

## The rows (full history, 2020-10-15 to 2026-11-18 entries, 1,936 stocks)

His universe each night: price over $3, 20-day dollar volume over $50M, 20-day daily range over 3.5%, strength over 90
on the 1, 3, 6 or 9-month window (PB 246-250), above the 50-day EMA (PB 217) and the 200-day (PB 977). A READY night
is followed by the next session. "Luck range" = the middle 90% of 2,000 re-draws of whole calendar months. The old
figures (before the fix) are in brackets after the trade count.

| Row | What | Trades (old) | Up 15% | Down 10% | Avg R (20 sessions) | Avg R, his management | Median stop | Stops inside 3% / 5% / 8% / 10% |
|---|---|---|---|---|---|---|---|---|
| **V0** | **No hindsight**: buy line (or the open if above it, no more than 5% past), stop one range under the entry, entry day tested, no volume check | 2,093 (730) | **34.0%** (29.6-38.6) | **49.6%** (45.3-54.2) | **+0.04** (-0.18 to 0.26) | +0.06 | 4.4% | 0% / 70% / 98% / 100% |
| V0b | V0 with the old higher-lows reading (last 3 lows) | 1,352 | 35.0% (30.3-39.7) | 49.6% (45.0-54.6) | +0.09 (-0.14 to 0.34) | +0.08 | 4.5% | 0% / 69% / 97% / 100% |
| V1 | His stop read as the entry day's final low, within one range; volume above the day before | 1,121 (405) | 37.1% | 46.4% | +4.48 (hindsight) | +3.95 | 2.1% | 75% / 96% / 100% / 100% |
| V2 | V1 without the volume check | 1,836 (653) | 35.0% | 47.0% | +2.70 (hindsight) | +2.41 | 2.1% | 73% / 96% / 100% / 100% |
| V3 | V1 with the buy point at the top of the base (the handbook's horizontal) | 308 (161) | 36.4% | 48.7% | +10.68 (hindsight) | +5.80 | 2.7% | 61% / 95% / 100% / 100% |
| V4 | V1 with the swing-low stop (within one range) | 37 (38) | 35.1% | 54.1% | -0.46 | -0.31 | 4.0% | 11% / 86% / 97% / 97% |
| V5 | V1 without the one-range skip | 1,325 (469) | 35.5% | 49.7% | +3.71 (hindsight) | +3.24 | 2.4% | 63% / 86% / 96% / 98% |
| V6 | V1 with higher lows read as the base's second half over its first | 782 (521) | 37.9% | 47.4% | +6.44 (hindsight) | +3.90 | 2.2% | 74% / 97% / 100% / 100% |
| V6b | V1 with the old higher-lows reading (last 3 lows) | 706 | 38.2% | 45.8% | +6.56 (hindsight) | +3.74 | 2.0% | 76% / 96% / 100% / 100% |
| V7 | V1 and his trigger-day checklist met at the close | 127 (39) | 54.3% | 35.4% | +10.65 (hindsight) | +6.16 | 2.0% | 72% / 97% / 100% / 100% |
| Base | Any day in his universe (every fifth day), bought at the next open | 26,582 | 34.0% (31.4-36.5) | 48.4% (45.6-51.3) | | | | |
| MH 8 | Momentum high Ready, re-measured on the same years, stop 1.2 ranges | 3,234 | 36.8% | 51.1% | +0.03 | | 6.2% | 0% / 9% / 87% / 97% |
| MH 11 | Momentum high Building (PANW's grade on 17 Dec) | 31,700 | 34.4% | 50.7% | +0.02 | | 5.9% | 0% / 12% / 91% / 98% |
| MH 12 | Momentum high Watch | 27,575 | 29.4% | 45.6% | -0.01 | | 5.7% | 0% / 15% / 94% / 99% |
| MH Watch | All three Watch-list grades | 62,509 | 32.4% (29.2-35.6) | 48.5% (45.5-51.4) | +0.01 | | 5.8% | 0% / 13% / 92% / 98% |

V0 by the kind of base: short (5-25 sessions) 1,077 trades, 33.9 / 50.3, R -0.04; long (26+ sessions) 1,016 trades,
34.1 / 48.9, R +0.13 (-0.16 to 0.43); on top of an older base (BB's shape) 391 trades, 37.3 / 54.5, R -0.13. In a
leading theme (the desk's flag), V0 reads 34.6 / 52.4 on 803 trades, R +0.07 (-0.24 to 0.42). All inside luck.

V0 by year (up 15% / down 10%, trades): 2020 68/14 (84), 2021 29/54 (323), 2022 16/55 (245), 2023 31/42 (214),
2024 29/53 (243), 2025 46/45 (392), 2026 34/55 (592). His universe, same years: 2020 48/32, 2021 29/51, 2022 24/51,
2023 28/47, 2024 34/45, 2025 40/46, 2026 35/54. It pays in strong tapes and bleeds in weak ones, like the base rate.

READY nights: 4,792 on 653 stocks (was 1,305 on 461). 1,270 of the old nights are still READY; 35 dropped; 3,522
are new (2,679 of them on a base longer than 25 sessions, 672 on a flag sitting on an older base). The line traded
the next day on 2,188 (was 765); 49 of those opened more than 5% past it. What stops a base from reaching READY
(75,349 base reads): not surfing the rising 10/20/50-day lines 51,471; volume not drying up 32,686; lows not rising
32,043; day before not narrow or down 18,075; stretched 8,602; fewer than 3 narrow days 2,551.

The full READY-night list: `aqev2/daily_scan/pack/valen_mb_ready_nights.csv` (one row per night: ticker, night,
line, top, base length, depth, pole, daily range, swing stop, the older bases it sits on, whether the next session
traded through the line, and the other two higher-lows readings).

## The three names, 14-17 Dec (fixed grader)

| | 14 Dec | 15 Dec | 16 Dec | 17 Dec |
|---|---|---|---|---|
| BB | **READY**: line 10.98, top 11.47, 7-session flag (11% deep) on the 115-session base from 13.59 (45% deep), 54% run off the base low, skip floor 10.38, swing low 10.29 | traded through 10.98 (high 11.49); WATCH on his trigger-day list: the bar was not bigger than the last 5, closed at 51% of the day's range | WATCH on the 117-session base from 13.59: line 11.57; only the day before the trigger not narrow or down | WATCH: line 11.79; stretched 4.05 ranges over the 50-day |
| PANW | past its 3 Dec breakout through 410.23 | WATCH: line 441.50 on the new base from 481.24; 2 narrow days, lows not rising, not surfing | WATCH: line 455.60; 2 narrow days, lows not rising | **READY**: line 464.84, top 481.24, 7-session base off a 59.7% run, skip floor 440.54, swing low 420.48 |
| NTSK | WATCH: line 36.30; volume, lows, not surfing | WATCH: line 36.10; volume, not surfing | WATCH: line 36.12; volume, stretched | WATCH: line 36.41; volume not drying up |

Before the fix BB read "no base" on 15-17 Dec and was not graded on 14 Dec as READY.

## The 17 Dec Execution List (full list, `aqev2/dist/execution_list.json`)

| Ticker | Close | Buy line | Ranges to the line | Top of base | Base (sessions) | Skip if the low is under | Swing low (ranges) | Dollar volume | Clean? |
|---|---|---|---|---|---|---|---|---|---|
| PANW | 465.99 | 464.84 | -0.05 | 481.24 | 7 | 440.54 | 420.48 (1.83) | $2,855m | yes |
| S | 32.06 | 32.28 | 0.13 | 34.19 | 7 | 30.56 | 29.69 (1.50) | $331m | yes |
| MANE | 148.83 | 151.78 | 0.37 | 156.63 | 25 | 143.75 | 124.40 (3.41) | $92m | yes |
| ATRC | 61.88 | 64.11 | 0.72 | 67.23 | 9 | 61.00 | 58.89 (1.68) | $44m | yes |
| CHEF | 114.38 | 115.47 | 0.29 | 118.51 | 53 | 111.70 | 103.65 (3.14) | $47m | no: not in a strong group |
| NEO | 18.21 | 18.48 | 0.31 | 20.15 | 51 | 17.62 | 16.73 (2.03) | $29m | no: its themes are all trending down |
| CPNG | 17.52 | 18.76 | 1.94 | 19.61 | 127 | 18.12 | 17.10 (2.60) | $236m | no: weak sector, themes trending down |
| OC | 129.26 | 159.79 | 5.38 | 159.91 | 119 | 154.12 | 124.89 (6.15) | $151m | no: weak sector, themes down, 5.4 ranges under the line |

New with the fix: CHEF, NEO, CPNG and OC (long bases). MANE's swing low moved from 135.28 to 124.40 because the swing
low is now the lowest low of the base's last 5 sessions (ours). "Ranges to the line" is new (ours): his text is silent
on how far under the line a READY name may close; more than 2 daily ranges under it cannot trigger in a normal
session, so it is shown and kept out of the clean count.

The premarket read (`execution_list.premarket_confirm`) turns each into confirmed / waiting / stretched against a
premarket price; with no price it says "not read, check by hand". It is not scheduled and nothing is armed.

## His rules, line by line

| Rule | His text | Built as |
|---|---|---|
| Prior pole | big move of 30% or more into the base (MB 56; PB 435) | lowest low in the longer of 40 sessions and the base's length before the top, 30%+ (ours, 18 Dec fix); for a flag on an older base, the low after the older top |
| Base length and depth | no number for a momentum breakout (PB 406; examples PB 478, 482, 336) | at least 5 sessions; the top up to 130 sessions back (ours); length, depth and the bases it sits on shown, not gated |
| Linear pole | MB 57, no number | information (R squared) |
| Young trend | 1st to 3rd base (MB 58; PB 389, 980) | information: how to count a base is not in his material |
| Tightening | 3 or more narrow days (MB 60; PB 436) | narrow = range under the base's average range (ours) |
| Volume drying up | MB 61; PB 390, 508 | base average volume under the 50-day average at the top (ours) |
| Orderly base | MB 62, no number | information |
| Higher lows | MB 63; PB 436 | ours (18 Dec fix): the base's lowest low at least 2 sessions old and today's low above the low 2 sessions back. The old last-3 reading (chosen after reading PANW, and it failed BB's flag) is V6b; the halves reading is V6 |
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
base: 36.4% / 48.7% on 308 trades, the same as the line within luck.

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
a minute), `pack/valen_mb_odds.json` (every number above), `pack/valen_mb_ready_nights.csv` (every READY night),
`tests/test_valen_momentum_breakout.py`.
