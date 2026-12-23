# Test plan: do the scanner's names improve the daily process? (23 Dec 2026)

Committed before any data for it was pulled. The PM's direction, relayed by the conductor: "I have this sense you are building a standalone signal rather than part of the daily
process". So this tests one change to one step: let two scanner groups onto the Execution List, then everything downstream runs as it does today.

## The two questions
1. Do these names give better GOs than the names the list has now?
2. Does our GO entry and stop help or hurt them, compared with simply buying the next open?

## The groups (each a fixed sample chosen by hash, 1,500 stock-days, signals 2021-01-04 to the last day with 20 sessions ahead)
| Group | Who |
|---|---|
| **Scanner** | the scan's R2 (strong stock pulling back on low volume) or M3 (near its high with heavy buying), every signal day |
| **List today** | a stand-in for tonight's list: a leader (above its 50- and 150-day averages and 50-day EMA, strength 80+ over 1, 3 and 6 months, within 15% of its 52-week high) whose sector fund is one of the top 3 of 11 over 5 sessions, with a support under the close |
| **Matched** | for each Scanner stock-day, another stock from the same day with the same daily-range band (4-5, 5-7, 7-10, 10-15%) that is in neither group |

The stand-in leaves out leading themes (their members are today's, chosen with hindsight), the completed set-ups (4 of 20 names on 22 Dec) and the no-buy list. The stock list is the
as-it-stood one if `scan_edge` finishes with it, otherwise today's list, and the result says which.

## What is run
- **The live check itself:** `triggers/tactics.py` `levels` and `read`, unchanged, on that session's finished 5-minute bars, with today's rules (stop at the day's low between 0.25 and 1 range; under
  4 ranges over the 50-day; no more than 5% past the level). Both tactics may GO, as for a committee pick, because a scanner name has no set-up of his. Break level: yesterday's high. Take-back
  levels: the desk's own supports. List-today names may GO only on a take-back, as live. The first GO of the day is the trade.
- **Entry:** the close of the signal's candle, as the GO record does. Second reading: only signals from 10:00 New York, because the PM does not trade the first 30 minutes.
- **Exit:** the live rule: stop; breakeven after a close at +1R; out on a close under the 21-day line only after a close at +2R; otherwise the close of session 20. Gaps through the stop fill at the open.
- **Against:** the same stock-days bought at the next open with a stop two ranges away and the same live exit.
- **Cost:** 0.1% of price a round trip.

## Measures
- Percent of price per trade (comparable between stop widths), and R (what a fixed $620 risk earns). Both are shown; **percent decides question 1 and 2**, R is shown beside it.
- How often a stock-day gives a GO, and the result per stock-day on the list with no GO counted as zero.
- Question 2 is decided by comparisons that could have been traded (amended, below), not by the paired one.
- Luck range: middle 90% of 2,000 re-draws of whole quarters.

## Pass marks
- Question 1, "improves the GOs": Scanner GOs beat both List-today GOs and Matched GOs in percent per trade, lower end above zero against each, and lead in at least 4 of 6 years.
- Question 2: see the amendment. A mark that is not met reads "not shown", with its range. It does not read "no edge".
- Under 300 GOs in a group: add stock-days in the same hash order, 500 at a time, up to 5,000. The count of GOs alone triggers this; results are not looked at first.
  Still under 300 at 5,000: "too few to say".
Reported whatever they show, plus R2 and M3 apart, break and take-back apart, and which of the three tests holds the names back (description only).

## Amendment before any data was pulled (23 Dec, on the conductor's objection, which is right)
The first version paired each GO with the open of the same day. Nobody knows at the open that a GO will come, and a break GO exists only on days the price has already risen, so that comparison hands
the open entry a free gain. Question 2 is now decided this way, on the Scanner group:

- **(a) Policy against policy, over all stock-days.** "Buy only on a GO" against "buy every one at the next open, stop two ranges". Shown per trade taken and per stock-day (no GO = zero).
  Per trade decides, because the PM's capital and attention are limited; per stock-day is shown beside it, since trading less often also earns less in a rising market.
- **(b) Does the GO carry information?** Each GO against a Scanner stock-day in the same daily-range band that had no GO by that clock time, bought at that same time, on the nearest date available (20
  sessions at most, each used once), with the same stop width in ranges and the same exit.
- **Entry apart from stop**, four cells, all with the live exit:

| | Tight stop | Stop two ranges away |
|---|---|---|
| GO entry | the day's low, as live | two ranges under the GO price |
| Next-open entry | the group's median GO stop width in ranges (the day's low is not known at the open) | two ranges under the open |

- **"The GO entry helps" or "hurts":** (a) per trade and (b) point the same way and both ranges exclude zero. **"The tight stop helps" or "hurts":** GO entry, tight against two ranges, on the same
  trades, range excludes zero; this pairing is fair because both are chosen at the same moment. Anything else: "not shown".
- The paired same-day figure is still printed, labelled "knows the GO in advance: description only".
