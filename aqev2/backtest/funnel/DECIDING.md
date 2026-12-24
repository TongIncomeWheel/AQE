# Funnel test: deciding row, REPRODUCED by the conductor (23 Dec 2026)
Rules and mark: `PLAN.md`, amended before any pull.

**The conductor's check (their figures).** Trade file re-scored with their own statistics: -0.245% (-0.478 to 0.018), less the S&P 500 fund -0.390 (-0.563 to -0.202), R -0.178, same years. Then 16 evenly spaced nights rebuilt with their own
price download and stock list (top 1,940 by traded dollars, not B1): 588 names against 611 here, 506 on both. On the 483 common names with usable bars GO or no GO agrees on every one; all 127 common GOs agree on entry and stop, 126 on the result.
The one that differs is BGC, night of 18 Mar 2024. On 22 Mar the 21-day average was 7.947 and breakeven with fees 7.96, so `paper.trail` keeps the breakeven stop here; a breakeven a cent or two lower gives the 21-day line instead
(likely cause; the conductor's breakeven figure was not seen).

- 300 nights, 10,355 list names, 2,820 trades. **Verdict by the mark: not shown.** All four parts fail, and average R is below zero.
- Average per trade after costs -0.245% (luck range -0.473 to 0.000); less the S&P 500 fund -0.390% (-0.561 to -0.208); average R -0.18. Before costs -0.04%.
- Years above zero: 2023 (+0.01%) and 2024 (+0.38%), so 2 of 6. Without the best 1% of trades: -0.675%.
- Exits rebuilt by `recheck.py`: average -0.243%, 6 of 2,820 trades differ by more than 0.3 points or by exit date (not traced one by one; all six are 21-day-line exits).

## Known gaps
- 531 list names (5%) had no usable 5-minute bars: 340 empty at the source (mostly renamed or merged companies, 2021-22), 80 where the 5-minute and daily prices are on different scales, 111 with part of the day missing. They are left out, not guessed.
- Sector labels are today's; themes are off; committee picks and the PM's own choice among GOs are not in the test.
