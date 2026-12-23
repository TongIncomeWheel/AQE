# Funnel test: deciding row, UNCHECKED (23 Dec 2026)
Not for the PM until the conductor has reproduced it with separate code (`aqev2/backtest/README.md`). Rules and mark: `PLAN.md`, amended before any pull.

- 300 nights, 10,355 list names, 2,820 trades. **Verdict by the mark: not shown.** All four parts fail, and average R is below zero.
- Average per trade after costs -0.245% (luck range -0.473 to 0.000); less the S&P 500 fund -0.390% (-0.561 to -0.208); average R -0.18. Before costs -0.04%.
- Years above zero: 2023 (+0.01%) and 2024 (+0.38%), so 2 of 6. Without the best 1% of trades: -0.675%.
- Exits rebuilt by `recheck.py`: average -0.243%, 6 of 2,820 trades differ by more than 0.3 points or by exit date (not traced one by one; all six are 21-day-line exits).

## Known gaps
- 531 list names (5%) had no usable 5-minute bars: 340 empty at the source (mostly renamed or merged companies, 2021-22), 80 where the 5-minute and daily prices are on different scales, 111 with part of the day missing. They are left out, not guessed.
- Sector labels are today's; themes are off; committee picks and the PM's own choice among GOs are not in the test.
