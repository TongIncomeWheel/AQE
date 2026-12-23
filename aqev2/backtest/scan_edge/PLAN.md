# Test plan: does the scan's Main list have an edge on an honest stock list? (23 Dec 2026)

Written and committed before any result of this test was seen by this agent. The conductor's first pass was known beforehand (survivors only: Main families
+1.71 points over 20 sessions, range 0.8 to 2.7; 2021 alone +0.38, range -1.1 to 1.5). So this is an attempt to break a known result, not a blind discovery.

## The question
Bought at the next open and held 20 sessions, do the frozen scan's Main names beat the average volatile stock on the same day, once failed, bought-out and
shrunken companies are put back?

## Rules
- **Scan:** the live code, unchanged: `scan.indicators`, `scan.setups`, `scan.assign` with the three AQE fields, the divergence count and the 30-week slope.
  Main = ranks 1 to 7. Simple = F1 or R2 or M3 with none of those extras (the conductor's version).
- **Stock lists:** (A) today's list (`universe.json`), as the conductor used. (B) as it stood: NYSE and Nasdaq stocks from the FMP screener, active and inactive, any size today,
  counted on a day only if market value that day was $2B or more. Renamed duplicates of a live stock are removed. No market value: left out and counted.
- **Entry and cost:** next session's open; 0.1% round trip. Signals 2021-01-04 to the last day with 20 sessions ahead.
- **A stock that stops trading inside the window** is sold at its last price. Second reading: if that price is under half its entry, it is scored as a total loss.
- **Bad data:** a case is dropped if an overnight move inside the window is over +300% or under -90% while the stock keeps trading (a scale fault). Counted.
- **Lead** = the case's result less the average of all movers (the scan's step 2) on the same day and list. Every signal day weighs the same.
- **Luck range** = middle 90% of 2,000 re-draws of whole quarters.

## Pass mark, on list B with the full scan
All four: (1) lower end of the range above zero; (2) lead positive in at least 5 of the 6 years 2021 to 2026; (3) still positive without its best quarter; (4) lead of at least
0.5 points after cost. Fewer than 300 cases or 12 quarters: "too few to say". Otherwise: "no edge shown".

## Reported whatever they show
1. A and B, simple and full, all of Main and each rank. The all-Main row on list B is the one that decides; ranks are description (seven looks).
2. 2021 alone. The original scan tests began in January 2022. The conductor has now looked at 2021 on list A, so it is no longer untouched.
3. Exits on list B, full Main, 2-range stop, each against same-day movers under the same exit: hold; the conductor's exit (breakeven after a close at +1R, out on any close under
   the 21-day line); the live rule (breakeven after +1R, the 21-day line only after a close at +2R). And how many retrace names are already under the 21-day line at entry.
4. Entry at 10:00 New York: the open-to-10:00 move of Main names less that of same-day movers, on a fixed sample chosen by hash. A positive figure is lead given up by waiting.

## What this cannot settle
No untouched past data is left: only the live record is truly new. The screener's inactive list may itself be incomplete. Industry labels are today's.

## Addition (23 Dec, after list A was seen, before any list B result)
Asked for by the conductor, whose own figures on list A are: 1,699 signals, +15% before the stop 46% against 32%, lead +2.10; +3.06 in a healthy market, +0.27 otherwise.
- **Fresh signal:** R2 or M3 today and neither the session before (simple grades, no AQE removals). Also shown for full ranks 3, 4, 5 and 7.
- **+15% before the stop:** within 20 sessions the high reaches 15% over the entry before the low touches a stop two daily ranges under it. Both on one day counts as the stop.
- **Healthy market:** the S&P 500 fund above its 200-day average and at least half of today's-list stocks above their 50-day average, at the signal's close.
- These are extra readings chosen after seeing list A. They describe; the pass mark above still decides.

## Second addition (23 Dec, before any list B result): the volatility attack
A stock that moves more reaches +15% more often whether or not the signal is any good, and near-high names must move over 7% a day while the same-day movers need only 4%. So every main
row is also shown against same-day movers **of similar movement**: daily range 4-5%, 5-7%, 7-10% or 10-15% of price (at least 3 others in the group, else the case is left out). If the
lead disappears there, it was payment for volatility, not selection. This does not replace the pass mark; if the two disagree, both are reported and the stricter one is used in any proposal.
