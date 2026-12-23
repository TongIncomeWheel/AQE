# Test plan: the whole funnel, night by night (23 Dec 2026)

Committed before any 5-minute bar is pulled for it and before any return is read. The PM's direction, relayed by the conductor: "Again you made the scanner a "standalone" with no concept of the
funnel." So there is **one** test: the real daily process (`aqev2/PROCESS.md`), from the night's list to the closed trade. Nothing is judged on its own.

## The question
If the desk had run this process on past nights, taking its GOs with the PM's fixed risk and one account, would it have made money after costs, beyond luck, and more than the same dollars in the S&P 500?

## Is it really our funnel? (checked before writing this)
`night.py` runs the desk's own code on prices cut to a past close. For both nights that exist under today's process it gives **the same names as the real list: 21 of 21 on 21 Dec and 21 of 21 on 22 Dec**, nothing
missing, nothing extra. Levels: 124 of 139 identical on 22 Dec, the rest within 0.2% (late price corrections).

| Step | Code, unchanged |
|---|---|
| Sectors, industries, themes | `brief._sectors`, `market_v2.stages / sector_funnel / industry_funnel`, `engine.themes.compute_theme_block` |
| Money | `leadership.build` -> `stages.money_table` -> `stages.money_for` |
| Leader, set-ups, no-buy list | `entry_scanner.run` (all graders) |
| Execution List and levels | `execution_list.build`, `tactics.levels_for` |
| The check and the three tests | `tactics.read` on the session's finished 5-minute bars |
| Size | `trade_cockpit.engine.size` at 1R = $620 |
| Exit | `paper.trail`'s rule: the stop; breakeven with fees after a close at +1R; out on a close under the 21-day average once a close has reached +2R |

`triggers/replay` was checked: it replays a session through `monitor.run`, but needs that night's saved Entry Scanner file, which exists only from December. Its money rule and list builder are the ones used here.

## What cannot be rebuilt, and what is done instead
- **Themes.** Their members are today's, chosen knowing what rose. **The deciding run has themes off:** money reads sectors only, and the "its themes are all trending down" no-buy is off. On 21 and 22 Dec that still
  gives all 21 real names, plus 2 and 1 extra. A second run with themes on is shown, labelled as flattered.
- **Committee picks:** no past committee. Left out. **The PM's own choice among GOs** cannot be known: every GO is taken in time order while there is cash.
- **Weather:** shown as context on each result, never a block. **News, earnings:** out, as live.
- Sector and industry labels are today's. His rules were written down in December 2026 from recent examples, so 2026 is not unseen.

## Nights and stocks
- **Nights:** every 5th session from 4 Jan 2021 to the last close with a session after it: about 300, fixed by that rule. The signal session is the next one.
- **Stock list each night:** the as-it-stood list B1 (`scan_edge/PLAN.md`, third and fifth additions), failed companies included. **Every name on every night's list is run.** No sampling inside the funnel.

## The stages, each inside the one before (counts at every stage)
1. Any stock on the list that night with prices. (Not "4% movers": the live funnel has no such test, and 7 of the 23 names on 22 Dec would fail one.)
2. In a leading group. 3. A leader in it. 4. A set-up of his, or an Undercut and rally waiting, clear of the no-buy list = **the Execution List**. 5. A GO that passes the three tests: the day's first GO on a name; a
   name the account holds is not entered again. 6. Closed by the live exit. No time limit, as live; still open on 22 Dec 2026 is marked at that close and counted apart; a stock that stops trading is sold at its last price.

## The account (what is judged)
- Starts at $66,699 (`aegis_fund.md`, `dyncap_usd`), no borrowing. Risk $620 a trade, fixed. The PM's half-risk rule for unconfirmed volume is not applied: PROCESS.md reports volume and tests nothing on it.
- GOs are taken in time order; in the same candle, in the list's own order. Shares = the engine's size, or what the cash buys if less. Skipped if cash buys under half the planned shares. Skips are counted.
- Entry at the close of the GO candle. Costs: the paper book's fee schedule each side, plus 0.05% of price each side for spread and slippage. A gap through a stop fills at the open.
- Beside it: the S&P 500 fund with the same dollars over the same days for each trade, and simply held over the whole period.

## The one pass mark, for the whole funnel, themes off
All four, on the trades the account closed: (1) average result per trade in R above zero at the lower end of the luck range (middle 90% of 2,000 re-draws of whole quarters); (2) total profit above the same dollars in the S&P 500 over the same days;
(3) positive in at least 4 of the 6 years; (4) still positive without its best 5 trades.
- Under 200 closed trades: **"too few to say"**, with the number of further nights needed at the rate seen. Nights are then added by the next offset (every 5th session, one later), decided on the count alone.
- Not met: **"not shown"**, with the range. Met: a reason to continue the paper pilot, not proof, because his rules were shaped on recent charts.

## Readings that describe and do not decide
- **Every GO,** as if cash were unlimited: average R and percent. With results this uneven, about 2,000 GOs can show an edge of roughly +0.25R and not less.
- **What each stage adds.** The same GO and exit rules on names that pass everything except that one stage: not in a leading group; not a leader; no set-up or on the no-buy list; and, for the three tests, signals the tests held back
  (where the day's low is under the price). Up to 20 a night each by a fixed hash. Also 20 random list stocks a night as the floor.
- **The scan's place, inside the funnel:** among GOs on the list, names the Daily Scan also carries that night as a pullback or momentum type (ranks 3-5, 7, 8, 10-12), against names it does not.
- By set-up, by tactic, by the Weather's price half, by year; GOs from 10:00 New York only; entry one candle later (a push takes minutes to reach the PM).
- The account's luck of the draw: 200 runs with the order inside each session shuffled.
Nothing in this section can become a finding. At most it picks the next question.

## Order of work
Lists for all nights first (about 90 minutes, prices already here). Then 5-minute bars: list names first, comparison names after. Downloads stop at 12:40 UTC and may resume after 21:15 UTC. The gate in `aqev2/backtest/README.md` applies: the
conductor reproduces the account and a fixed set of trades before the PM sees anything.

## Amendment before any pull (23 Dec, on the conductor's check; it replaces "The account" and "The one pass mark" above)
At $620 a trade with stops this tight, one position is most of the account, so the result would hang on which one or two GOs came first. That is a lottery. So:

**THE MARK is on every GO off the list** (themes off; one entry a name while it is held), all four:
(a) average result in percent of price after costs, lower end of the luck range above zero; (b) the same less the S&P 500 fund over the same days, lower end above zero; (c) positive in at least 4 of the 6 years;
(d) still positive without the best 1% of trades. Average R is printed beside it and must also be above zero. Under 200 closed trades: "too few to say". Luck range as before: whole quarters re-drawn 2,000 times.
The S&P 500 leg runs from the GO's session to the exit's session: that session's close for the exit; for the entry, the fund's open of the GO session (its price at the GO minute is not pulled).

**THE ACCOUNT is shown beside it, not judged:** risk $310 a trade and no position over one eighth of the account, the way the PM's paper book is run today (8 names open, about $300 to $310 risked on each). $66,699, no borrowing, GOs in
time order, with 200 shuffles of the order inside each session as a range. **The one eighth is ours, read off the current book. It is arithmetic for this test, not a rule for the desk.** A second version at $620 with the cash rule above may be
printed as description.

**Settled:** stage 1 is any stock; themes off decides; no time limit on the exit; no half-risk for volume (the later rulings govern: 18 Dec "Just report the volume", and PROCESS.md of 19 Dec).
**Order:** lists; 5-minute bars for list names (each night's as soon as its list exists); the deciding row and the trade file to the conductor, unchecked; comparison names after that.

## Reserved nights (23 Dec, after the deciding row was reproduced; asked for by the conductor)
The 300 nights used are every 5th session from 4 Jan 2021. **The other four sessions in five are not to be scored, for any reason,** until the PM has chosen one change to test. They are kept for that one test, whose rule and mark are committed first.
This replaces "nights are then added by the next offset", which was not needed (2,810 closed trades). All stage readings use the 300 nights only. Two limits: the reserved nights share the same market years and often the same moves, so they are a
fresh sample, not a fresh market; and the `scan_edge/` and `in_process/` tests already read returns on many of those dates, though not of this funnel.

## Themes-on run: dropped (23 Dec, agreed with the conductor)
Dropped before it was scored. Its lists had been started and were stopped; none was finished, no price was pulled for it and no return was read. Reason: it is flattered by design (today's theme members were chosen knowing what rose) and cannot change the verdict.
