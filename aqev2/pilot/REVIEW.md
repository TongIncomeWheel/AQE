# Two-week pilot: the final review (10 to 23 Dec 2026)

Written 24 Dec 2026, Singapore time, on the 23 Dec close. Paper only. Every price result below was counted twice, by two separate
scripts, from the same price file; a sample of 13 names was checked against the data provider and matched.

## The answer
**The daily system works. The signals have not yet shown they make money.**
- The desk was updated for all ten sessions, eight on time and two late.
- The committee sorts better names from worse ones, but it advanced only nine, too few to judge.
- The GO signals lost 0.38R each on average by the close. That is 17 signals over two sessions, so it is a warning, not a verdict.
- The paper book is down $814: $1,888 lost on five closed trades, $1,075 up on eleven open ones. One trade, ALKS, holds all of the open gain.
- **Stay on paper.**

## 1. Did the daily system run?
| | Result |
|---|---|
| Sessions updated | 10 of 10 |
| On time (the next morning) | 8. The 10 Dec update finished at 11:25 and the 18 Dec update two days late, after a stalled session |
| Live price checks | every name priced on every logged close but one (331 wanted, 330 read) |
| Own pilot record | the 11 Dec session has no record of its own; the file named 10 Dec holds its closing check |

What failed, and where it stands:
- **Alerts arrived late.** GitHub's own timer runs the check only once or twice a session. Another session starts it every five minutes. A timer
  that needs no session is still to be built.
- **Two alerts were false: ZS and CVLT on 23 Dec.** The price feed's first copy of a five-minute price can be wrong and is corrected later. The fix is built and
  tested, and waits for the PM.
- **The MP stop was missed for some minutes** for the same reason: the first price copy read about 43.81 when the stock was near 39.4.
- **The junk-bond spread was not read for nine sessions.** The source closes the connection, so the Weather runs on 15 of its 16 signals.
- **The process changed during the pilot.** The one-list process went live on 22 Dec and the quarter-range stop rule on 23 Dec. Results from before
  and after are not the same system.

## 2. Were the signals right?
**The committee, 9 to 22 Dec.** Result against the S&P 500 over the same days:

| Verdict | Names | After 1 session | After 5 sessions |
|---|---|---|---|
| Advance | 9 | -0.2% | one name only (TMO, -2.5%) |
| Hold | 969 | -0.1% | -1.2% (413 names, 6 nights) |
| Skip | 1,573 | -0.4% | -2.6% (1,078 names, 6 nights) |

- **Its order is right.** Holds beat skips on 5 of the 6 nights we can measure over five sessions, by 1.5 points on average.
- **It has not beaten the market.** Even the holds trailed the S&P 500. The rebound of 16 to 18 Dec was led by a few very large companies, and most stocks trailed it.
- GKOS and GD, advanced on 18 Dec, are up 4.6% and 3.2% in three sessions, against about 1% for the S&P 500.
- The same names appear on many nights and the nights overlap, so this is far less evidence than the counts suggest.

**Buy levels confirmed by a close, 9 to 22 Dec.** 298 confirmations: level with the S&P 500 the next day (-0.05 points), 1.6 points behind after five
sessions (113 of them, 4 nights). No module can be called best: the largest groups are too small and too close together. The event log holds at most 400
lines a session, so some confirmations are missing.

**GO signals, 22 and 23 Dec.** 21 GOs; 17 could be scored at the close. 8 hit their stop the same day, 5 finished up, and the average was -0.38R. None has reached
five sessions. Six of the eight stops were on 22 Dec, before the quarter-range stop rule.

**The longer test agrees.** Over 300 past nights the full process shows no edge taking every GO (-0.24% a trade after costs), and 64 of every 100 trades
end at their first stop.

## 3. Did trade management work?
The whole paper book since it opened on 8 Dec:

| Paper book | Trades | Result |
|---|---|---|
| Closed | 5 (MORN, GMAB twice, HAS, FOX) | -$1,888, -3.05R |
| Open | 11 | +$1,075, +1.73R |
| **Together** | **16** | **-$814, -1.31R** |

- **ALKS is +$1,151 on its own.** Without it the open book is slightly down.
- **The trail rule did its job on ALKS**: the stop moved above the entry after a one-risk gain, and the trade could keep running.
- **Tight stops hurt most.** FOX's stop was 0.6% away and MP's 4.0%, and both went within a session. MP fell through its stop in seconds, so
  the loss is larger than the plan: about $685 at the close against a planned $303.
- MP is still open on paper at the 23 Dec close, under its stop, waiting for the PM.

## 4. What to do next
1. Stay on paper.
2. Put the price-copy fix live (PM's decision).
3. Test wider stops with fewer shares, inside the full process, on nights not used so far (PM's decision). The first stop is where most trades end.
4. Build a timer for the alerts that needs no session.
5. Score the 22 and 23 Dec GOs again at five sessions (30 and 31 Dec).

## What this review cannot say
Ten sessions in one market, which fell to 6,893 and rebounded to 7,378, cannot prove or disprove an edge. The daily update carries on after the pilot, because the evening list depends on it,
until the PM says stop.
