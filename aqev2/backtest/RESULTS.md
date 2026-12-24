# Combined result of the two tests (23 Dec 2026): REPRODUCED

**The conductor reproduced this with separate code on 23 Dec and the verdicts stand. No rule change follows.** Their notes:
- **Main list:** own price pull and own list (the day's top 1,940 by dollar volume, traded price $5+, no market values): +0.26 (-0.57 to 1.17), movement-matched +0.42 (-0.46 to 1.33), 31,205 cases, against
  +0.45 and +0.72 here on B3. Pullback ranks matched +1.47 (0.14 to 2.89), but +0.77 (-0.43 to 1.99) with a two-range stop. **The market-value list B1, which carried the mark, was not rebuilt.**
- **GO trades:** 240 rebuilt from raw 5-minute bars (120 scanner, 60 list, 60 matched). Every GO, tactic, entry and stop agrees; 239 of 240 results within 0.1 point. EAT on 25 Mar 2021 differs by 0.8, not explained.
- **Tight stop on scanner GOs:** survives stop fills 0.25% worse (+0.92, 0.05 to 1.64), not 0.5% worse, and is ahead in only 3 of 6 years, the falling ones. Read it as protection in weak markets, not an edge.
 Plans, with every change and when it was made: `scan_edge/PLAN.md`, `in_process/PLAN.md`.

## Reading, against the marks set in advance
| Question | Mark | Reading |
|---|---|---|
| Does the scan's Main list lead same-day volatile stocks, failures included? | Not met | **Not shown** |
| Would scanner names give better GOs than today's list? | Not met | **Not shown** |
| Does our GO entry help scanner names? | Met as written, but only together with the tight stop | The entry alone adds nothing measurable |
| Does the day's-low stop help or hurt scanner names? | Met: helps | Loses less than a two-range stop on the same trades |

Nothing here supports a change to the live process. No group of GOs made money beyond luck.

## 1. The Main list (`scan_edge`), 20 sessions, next open, after 0.1% cost, points of lead
| Stock list | Lead | Range | Years ahead | Against stocks that move as much |
|---|---|---|---|---|
| Today's survivors | +1.69 | 0.62 to 2.87 | 6 of 6 | +0.17 (-0.77 to 1.21) |
| **B1, as it stood (decides)** | **+1.15** | **-0.02 to 2.34** | **3 of 6** | +1.21 (0.37 to 2.12) |
| B2, dollar volume | +0.57 | -0.25 to 1.41 | 4 of 6 | +0.79 (-0.08 to 1.66) |
| B3, the day's 1,940 most traded | +0.45 | -0.35 to 1.31 | 3 of 6 | +0.72 (-0.07 to 1.61) |

- B1 fails the mark on the lower end (by a hair) and clearly on years. B2 and B3 agree in direction and are weaker.
- **Pullback ranks (3, 4, 7), movement-matched:** +1.89 (0.51 to 3.50), +2.21 (1.04 to 3.56), +2.04 (0.69 to 3.55) on B1, B2, B3. The steadiest row found, but one of many looked at, behind in 2022 and about
  flat or behind in 2026, weaker with a two-range stop, and not visible when only the first day of a signal is counted (+0.61, +0.22, +0.53, all inside luck).
- **Sell-off ranks (1, 2, 6):** no return lead, and they reach +15% before a two-range stop 6 to 7 points less often than stocks that move as much, on every list.
- **Fresh R2 or M3, +15% before a two-range stop, movement-matched:** +2.8 (0.5 to 4.8), +2.6 (0.3 to 4.7), +3.2 (1.3 to 5.1) points on B1, B2, B3. Survivors alone said +6.7.
- Movement-matched leads shift a lot with small changes to the list: survivors read +1.20 before the $5 test used traded prices and +0.17 after. Treat any single matched figure as rough.

## 2. The daily process (`in_process`), live `tactics.py`, B1 list, percent of price a trade after cost
| Group | Stock-days covered | GOs | Per GO | Range | R a GO | Without its best 5 |
|---|---|---|---|---|---|---|
| Scanner (R2 or M3) | 1,384 | 839 | +0.43 | -0.44 to 1.50 | +0.18 (-0.15 to 0.59) | -0.31 |
| Today's list (stand-in) | 1,405 | 468 | -0.14 | -0.70 to 0.52 | -0.05 (-0.44 to 0.39) | -0.66 |
| Matched stocks | 1,317 | 896 | -0.35 | -0.80 to 0.15 | -0.15 (-0.35 to 0.07) | -0.78 |

- **Question 1.** Scanner less today's list +0.56 (-0.37 to 1.56), ahead in 3 of 6 years; less matched +0.78 (0.02 to 1.69). Both had to clear zero: not shown. 2025 carries it (+5.16; four of six years negative).
- **Question 2 (a)** GO policy less buying every open, per trade: +1.05 (0.10 to 1.86). **(b)** GO less a no-GO bought at the same time, same stop width: +0.81 (0.30 to 1.58). Both clear zero.
  With a two-range stop on both sides the same two read +0.03 (-0.71 to 0.70) and -0.08 (-1.57 to 1.04). So the gain comes with the tight stop, not from the moment of entry.
- **Stop:** day's low less two ranges, same scanner GOs: +1.02 (0.18 to 1.74). For today's list it is -0.42 (-1.34 to 0.52): not shown either way. In this sample the typical stock fell, so a tight stop won by
  losing less, not by winning more.
- **From 10:00 New York** (the PM's habit): (a) +0.84 (-0.07 to 1.64), (b) +0.62 (0.00 to 1.49). Not shown.
- Per stock-day on the list: +0.88 (-0.23 to 1.74), not shown.
- Paired with the same day's open, which knows the GO in advance: +0.13 (-0.70 to 0.89). Description only.

## Corrections this makes to the audit
The audit called the stop "too tight" for profit. On scanner names the test points the other way, and on today's list it shows nothing. What stands is the arithmetic: cost in R, and a full 1R position larger than
the account at the tightest stops.

## Limits
- "List today" is a stand-in. The live list also takes completed set-ups, leading themes and committee picks, and leaves out his no-buy names.
- About 7% of stock-days had no usable 5-minute bars. Fills are at the candle's close, with no slippage beyond the 0.1%.
- Known gaps in the failed-company set: Signature Bank, Mallinckrodt, Silvergate, Bed Bath & Beyond, Cano Health.
- Order of events: a first run with bad market values was seen and voided; one B3 row was seen before the last completeness pass. The marks were never changed.
- Not run: the separate open-to-10:00 sample (`scan_edge/PLAN.md`, item 4). The from-10:00 rows above cover the practical question.
