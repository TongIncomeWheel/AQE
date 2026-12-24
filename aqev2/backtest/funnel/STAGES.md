# Funnel test: stage readings, UNCHECKED (23 Dec 2026)
Not for the PM until the conductor has reproduced them. **They describe; none is a finding** (`PLAN.md`). Same 300 nights, same GO, cost and exit code. Averages in % a trade after costs, luck range in brackets.

**Reading: no step separates itself from chance.** Each gap below has zero inside its luck range. Random stocks from the same night's list, put through the same take-back entry and exit, did about as well as the full funnel.

| Group | Trades | Average | Funnel less this group |
|---|---|---|---|
| The funnel | 2820 | -0.24 (-0.47 to +0.00) | |
| Not in a leading group | 1618 | -0.28 (-0.59 to +0.03) | +0.03 (-0.21 to +0.28) |
| Not a leader | 2751 | -0.38 (-0.56 to -0.20) | +0.14 (-0.09 to +0.36) |
| No set-up, or on the no-buy list | 815 | -0.31 (-0.83 to +0.26) | +0.07 (-0.47 to +0.55) |
| Random list stocks (take-back entries only) | 2831 | -0.22 (-0.42 to +0.02) | -0.03 (-0.29 to +0.20) |

| Other readings | Trades | Average |
|---|---|---|
| Signals the three tests held back | 2509 | -0.17 (-0.43 to +0.09) |
| - held by the stop test | 1177 | -0.15 (-0.45 to +0.18) |
| - held by the stretch test | 1331 | -0.18 (-0.49 to +0.14) |
| Entered one candle later | 2773 | -0.21 (-0.46 to +0.04) |
| GOs before 10:00 New York | 1208 | -0.21 (-0.50 to +0.11) |
| GOs from 10:00 | 1639 | -0.23 (-0.56 to +0.11) |
| Breaks | 610 | -0.37 (-0.72 to -0.04) |
| Take-backs | 2210 | -0.21 (-0.49 to +0.09) |
| Weather price half healthy | 1540 | -0.12 (-0.50 to +0.25) |
| Weather price half not healthy | 1280 | -0.40 (-0.67 to -0.10) |
| Also a scan pullback or momentum name | 679 | -0.13 (-0.70 to +0.57) |
| Not one | 2141 | -0.28 (-0.49 to -0.08) |

Scan name less not one: +0.15 (-0.44 to +0.86). Weather healthy less not: +0.28 (-0.24 to +0.76). Both have zero inside.

## Notes
- The first scan reading was wrong and was thrown away: the older rebuild never produced ranks 8 to 12. `scan_nights.py` uses scan.py's own functions; on 22 Dec it gives 50 of 50 live names with the same ranks.
- The direct gaps were added after the first run was read, so the groups could be compared on the same quarters. No group or rule was changed for it.
- Ranks one by one are in `stages.json`. Rank 8 looks worst and rank 11 best; with this many slices some will look special by luck, so neither is to be acted on.
- Stops differ in width between groups (median 1.38% funnel, 1.07% to 1.77% elsewhere), so compare percent first and R second. The stop test's held-back signals have very tight stops, so their R looks far worse than their percent.
- The gaps are about a quarter to half a percent wide either way: a small help from a step could be hidden here. A large one is unlikely, less so for the set-up step (815 trades).
- Not every comparison name had usable 5-minute bars (5% to 7% did not).

## The rows
`stage_trades.csv`: one line per name and night, with its group. `list`, `no_money`, `no_leader`, `no_setup`, `floor` hold every name with its status; `held_back` and `one_candle_later` hold only the trades those readings use. `counted` = 1 is a trade in the averages
(0 = a GO on a name that group already held). `spy_pct` is the S&P 500 fund, open of the session to close of the exit day. `scan_rank` is for list names; blank = not on the scan that night. Exits are on split-adjusted prices.
