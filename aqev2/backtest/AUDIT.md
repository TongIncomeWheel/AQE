# First audit of the daily process (23 Dec 2026)

Read from the documents, the code and the committed results. No new backtest was run. Two small checks were made with live prices:
the six earlier committee picks, and whether our data plan serves delisted stocks.

> **Corrections, later on 23 Dec.** (1) Sell-offs are not where the scan's lead comes from. Against volatile stocks on the *same day* they show no lead; the
> figures below are against the S&P 500 and mostly reflect buying after market falls. The lead comes from pullbacks in strong stocks and from heavy buying near highs
> (`scan_edge/`), and even that is not shown once failed companies are included (`RESULTS.md`). (2) The data plan's delisted list holds only the latest 100 names. A wider set of inactive names comes from its stock screener; its completeness is unknown.

> **Stops, corrected 23 Dec:** the tests do not show that the tight stop costs profit. The arithmetic on cost and position size below stands (`RESULTS.md`).

## Answer first

**The desk is well built and honest about what it does not know, but nothing in the path that sends an alert has shown an edge.** The parts
that decide an alert (leading group, leader, set-up, break or take-back, tight stop) have each been tested in some form, and none beat simply
buying similar stocks on the same days by more than luck. The exit rule has not been tested at all.

"No edge shown" is not "proven not to work". The breakout tests are large enough to say any edge is small. The live record is far too
small to say anything.

| Stage | How well proven | Biggest gap |
|---|---|---|
| Data | Sound for today, weak for history | Past tests use today's list of $2B+ companies, so failures are missing and later winners are included early |
| Scan | Best evidence on the desk, not confirmed | Rules were picked after seeing all the years; no stops, costs or luck range |
| Money (leading groups) | Tested, no lift shown | It is a hard gate anyway: with the leader test it cut 130 set-ups to 7 on 22 Dec |
| Set-ups | Tested, no edge shown | Most of the list is not a set-up: 16 of 20 names are "leader with a support below" |
| Committee | Too few to say | 12 advances in 15 runs; the 3,411 hold and skip calls have never been scored |
| Entry alert | Close cousins tested, no edge shown | The exact live rule was never tested; stops are too tight for costs and for the account |
| Trade management | No evidence | The live exit rule is not the one the tests used |
| Record-keeping | Clean, but cannot answer the question | No comparison group, no rule version, repeats counted as separate trades |

## The three gaps that matter most to profit

1. **We alert on the part with no shown edge, and leave the best-measured part as reading matter.** In the scan's own table, sharp sell-offs in
   volatile stocks ("Flush") beat the S&P 500 by 3.4 to 7.3 points on average over 20 sessions. Stocks near their highs beat it by 0.7 to 3.2, except one
   small, very volatile group (6.1, with as many 10% falls as 15% rises). Any eligible stock beat it by 1.2. The alert list takes leaders near their
   highs, plus committee picks. Caution: Flush is also the group most flattered by missing
   failures, and its first four live days were poor (39% up 15%, 62% down 10%, against 56% and 49% expected). It has to be re-tested on a clean
   stock list before anyone leans on it.
2. **The stop is too tight for the costs and for the account.** The 22 Dec alerts had stops 0.4% to 1.5% away. At that distance a 0.1%
   round-trip cost takes 0.07R to 0.24R a trade, as large as the best average any test found (+0.12R to +0.19R). A full 1R position would have
   run from about 0.6 to 2.2 times the account in the fund file. The new quarter-of-a-range minimum helps but does not settle it: on a stock that moves
   under about 3.7% a day, a full 1R at the minimum stop is still larger than the whole account (7 of the 23 names on the 22 Dec list).
3. **The exit has never been tested, and exits decide this style.** In the 5-minute tests about 9 of 10 trades lost and a few very large winners carried
   the average. The live rule moves the stop to breakeven after a close at +1R. That could protect the book or cut off exactly those winners.
   Nobody knows which.

## Stage by stage

### 1. Data

- **Measured:** prices are complete; a failed pull is loud and never replaces the good file (`aqev2/feed.py`, `main`).
- **Assumed:** the odds text says the missing failures flatter every row "by about a point" (`daily_scan/scan_spec.py:58`;
  `daily_scan/pack/AQEv2_build_spec.md:116`). I found no calculation behind that figure.
- **Most serious weakness:** the list is "over $2B today" (`feed.py:49`, `:113`), applied to 2020 onward by `daily_scan/research/deep_history.py`. Two
  errors: companies that failed or shrank are gone, and small companies that later grew are included before anyone could have known. It cannot be equal
  across rows. It should flatter "buy the crash" most, because only the crashes that recovered are on the list.
- **Fixable now:** our data plan serves a delisted-companies list, prices for a failed name (checked on Silicon Valley Bank, March 2023) and past market values
  (checked on Apple, January 2021). How complete that coverage is has not been checked.
- **Also:** theme baskets are today's members (`engine/themes.py` index, used in #237's selection rows), so a "leading theme" in 2021 was chosen with
  2026 knowledge. And a top-up pull re-reads only the last 7 days (`feed.py:52`), so after a stock split the older prices would stay on the old
  scale. The morning routine starts from a fresh pull and avoids this; a laptop top-up would not. This is read from the code, not observed.

### 2. Scan

- **Measured:** 12 ranked set-ups with the chance of +15% and of -10% in 20 sessions, by year (`daily_scan/pack/AQEv2_odds.csv`). All three Flush rows beat
  the "any eligible stock" row on both average and excess return.
- **Assumed:** that the odds hold on new data. The spec itself says the top ranks and removal rules were chosen after seeing all five years, with no
  untouched data left (`AQEv2_build_spec.md:117`).
- **Most serious weakness:** every stock-day counts as a case (`:111`), so one sell-off fills the table with near-copies of one event. "672 cases" may be a
  few dozen independent ones. The table shows no luck range.
- **Live check:** the page says "in line with the backtest", but the range it allows is 19% to 74% (`dist/track.json`, `verdict_all`), from 4 scan days. Almost
  nothing could fail that. Underneath, the Main list has done worse than the Watch list so far: -10% came first on 98 of 174 signals against 52 of 166.
  Four days is too few to conclude from. The record has no S&P 500 or same-day comparison (`daily_scan/track.py`).
- **TrendScan:** two years, 99 weeks, 60-session windows, so about eight separate periods. A scan is "held" if it beat random in both years
  (`chart_scans/research/measure.py:123-128`); by pure luck a scan beats random in both years about one time in four. 4 of 16 held. 32 rows are in the file and
  none carries a luck range.

### 3. Money

- **Measured:** the desk's own work found that a leading industry did not improve the scan's set-ups (`daily_scan/picks.py:14`;
  `agents/daily_scan/MEMORY.md:64`). Breakouts in a leading theme: +0.07R, inside luck (`research/valen_momentum_breakout_2026-12-18.md`).
- **Assumed:** that requiring a leading group helps. It is a gate (`daily_scan/execution_list.py`, `build`), and together with the leader test it cut 130 set-ups to 7 on 22 Dec.
- **Most serious weakness:** the leader half of the gate resembles things the desk measured as slightly worse than random: the trend template (-2.2 points per
  100 picks) and new relative-strength highs (-3.9), `chart_scans/odds.json`. Two years only, and not the identical rule, so this is a reason to test it, not to drop it.
- **Open question:** #237 found that his full selection makes stocks move more in both directions (45% up 15%, 56% down 10%, against 35% and 48%). That is
  useful for an exit that lets winners run, and harmful with a tight stop.

### 4. Set-ups

- **Measured:** 2,093 daily-bar breakouts, +0.04R, luck range -0.18 to +0.26; same rise and fall rates as any day in the same universe. Confirmed from
  the results file and code. The +4.5R version used the day's final low and volume. Confirmed as hindsight.
- **Assumed:** the other patterns on the list (tight coil, high tight flag, episodic pivot, lines bunched, crossing soon) have no published odds.
- **Most serious weakness:** "Undercut and rally, waiting" needs only a gap, swing low, 9-day or 21-day line somewhere under the close, at any distance
  (`execution_list.py:123-135`). Most rising stocks have one. On 22 Dec, 16 of the 20 names were on the list this way, so for most of the list the set-up
  test does no work.

### 5. Committee

- **Measured:** the six earlier picks (ADPT, GEO, SN, TMO, GKOS, GD). My check to the 22 Dec close: 5 up, average +2.1% against +0.1% for the
  S&P 500 from the pick's close; +1.8% against -0.1% from the next open, which is what could have been bought.
- **Assumed:** that 3 of 7 is the right bar. It was lowered from 4 of 7 after the first run advanced nothing (`aic/README.md:41`).
- **Most serious weakness:** only advances are followed. The 15 archived runs hold 1,340 HOLD and 2,071 SKIP calls (the same names repeat). If the committee has
  judgement, HOLD should beat SKIP. That is the cheapest useful test on the desk.

### 6. Entry alert

- **Measured (#236):** break of his line, stop at the day's low, 1,639 trades, -0.08R; -0.23R after a 0.1% cost. Confirmed.
- **Measured (#237):** take-back, 9,648 trades, +0.12R (luck range -0.04 to +0.30). Two corrections to how it has been quoted:
  - The "+0.09R for buying at the open" uses a stop about 5% wide; the take-back's is 1% to 2%. An R means a different amount of price in each, so
    they are not like for like. In price terms the plain purchase earned more per dollar held.
  - 2020 supplies almost half of it. Without 2020 I get about +0.07R before costs and about zero after.
- **The live rule is not the tested rule:**

| | Tested in #236 and #237 | Live |
|---|---|---|
| Time | to 11:30 New York | all day |
| Break | price touches the line | a 5-minute candle closes above it |
| Levels | his line; yesterday's low; 21-day line | also base top, yesterday's high, gap edges, swing low, 9-day line |
| Minimum stop | none | a quarter of a daily range |

- **Most serious weakness:** rules were adjusted on the same few days used to prove them. The opening gap's edge became a level on 19 Dec after the check
  missed PANW on 17 Dec (`agents/triggers/MEMORY.md:98`). The final replays of 16-18 Dec showed +0.46R to +0.74R a day
  (`triggers/replay/2026-12-18/TIMELINE.md:32-34`). The first live
  session gave -0.74R, and both alerts from that new level (CHKP, CACI) hit their stops. One day proves nothing either way; it shows why a rule needs data
  it was not shaped on.
- **Late alerts:** the first ZS alert reached the phone 1 hour 41 minutes after its candle but was scored from the candle's price.

### 7. Trade management

- **Measured:** nothing on the live rule.
- **Assumed:** breakeven after a close at +1R, then the 21-day line after +2R (`triggers/paper.py:45-48`). The tests used a different rule: sell a third at
  +3R, stop to breakeven, rest out under the 21-day or 9-day line (`research/valen_mb_measure.py:138`).
- **Paper book at the 22 Dec close:** flat. 4 closed trades lost $1,637; 8 open are up $1,622, of which one name (ALKS) is $1,073. None of the 12 trades came
  from an alert of the current check, so the book does not yet test the current process.
- **Most serious weakness:** besides the untested exit, a stop here is an alert, not an order. HAS closed at 109.04 on a 110.74 stop: a loss of 1.34 times the
  planned risk. The record scores every stopped alert at exactly -1R (`triggers/go_record.py:6`).
- **Fill prices:** GKOS and GD were entered on paper at the previous night's close, a price that could no longer be bought.

### 8. Record-keeping

- **Measured:** every alert, at the close and after 5, 10 and 20 sessions, with source kept. Good discipline, rare on a small desk.
- **The 8 alerts:** the figures are right (6 stopped, -0.74R) but they are 6 names on one day. DUOL and ZS each count twice, and the second ZS was logged after
  the close at the closing price, so it scores 0.00R by construction. Counting each name once: 5 of 6 stopped, -0.82R.
- **Most serious weakness:** it cannot say which part works.
  - Held signals and list names that never triggered are not scored (`go_record.py:69`), so the three tests have nothing to be compared with.
  - Entries carry no rule version. The quarter-range rule changed the process on 23 Dec, and old and new alerts will be averaged together.
  - It is described as "how the pilot is judged" (`PROCESS.md:118-119`). With 9 in 10 trades losing and rare large winners, at least 200 independent alerts are
    needed to tell a true +0.5R from zero, and thousands for +0.1R. The pilot ends today with one session of alerts.

## What the evidence supports leaving alone

- **The Weather not blocking.** The take-back made +0.12R, +0.11R and +0.13R in good, neutral and poor Weather (#237).
- **No tuning of the frozen odds,** and saying "no edge" in public when a test fails. Few desks do either.
- **Volume at 10:00 as something to watch.** +0.19R, lower bound zero, best of nine variants tried. Not an edge.

## What I would do first (for the PM to choose; nothing is started)

1. Rebuild the past stock list as it stood at the time, failures included. Every other test depends on it.
2. Score the committee's HOLD against SKIP, and score held signals and untriggered list names beside the alerts.
3. Test exits on one fixed set of entries: the live rule, the tested rule, a time stop, and simply holding 20 sessions.
4. Re-test the sell-off set-ups on the clean list with stops and costs.

These wait for the PM's own material (objective 2). No method list is fixed.

## How this was checked, and what was not

- Read: the process and module documents, the agent memories, the scan, list, check, record, paper and research code, the results files,
  the diffs of #236 and #237, and `triggers-data` as of 23 Dec 05:02 SGT.
- Recounted from files: the 8 alerts, the paper book, the committee verdicts, the live scan record, TrendScan verdicts, the 22 Dec list.
- Not re-run: any backtest. #236 and #237 are checked by reading their code and arithmetic only.
- "Without 2020" and "per dollar held" are worked out from rounded published figures and are approximate. So is the 200-alert figure, which assumes
  winners average about 11R as in #237; more uneven winners would need more alerts.
