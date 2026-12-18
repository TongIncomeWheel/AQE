# The rules in force (aqev2/PROCESS.md, 19 Dec 2026)

The process page is `aqev2/PROCESS.md`; this file lists each rule the code runs, where it comes from, and where it lives in the code.
If a rule is not here, it does not block and it does not push. Tags: **his** (his text, with the line), **PM** (a PM ruling, with the date),
**desk** (a desk reading or default: ours, labelled, for the PM to confirm or change). The old 41-row audit is in `FUNNEL_HISTORY.md`.

## 1. The Execution List (built at the close; `daily_scan/execution_list.py`, called by `triggers/book.py`)

| # | Rule | Source | Code |
|---|---|---|---|
| 1 | The Execution List is the only list: "a handful. The setup is complete and waiting for a trigger. I write the trigger and the stop the night before." | his, PB 220, PB 22 | `execution_list.build` |
| 2 | Money: in a leading group (one of the 3 sectors leading over the last 5 sessions, a leading theme, or strong on the long test and not fading) | desk (the desk's merged money rule, `stages.money_for`); PM 18 Dec "follow the money" | `money_of` in `book.build_execution_list` |
| 3 | Money: a leader (above its 50- and 150-day lines and its 50-day EMA, strength 80+ on 1, 3 and 6 months, near its high) | desk (the Entry Scanner's leader layer, built on his text) | `layers.leader.ok` |
| 4 | Set-up: one of his set-ups reads complete and waiting on the Entry Scanner's graders (READY) | his set-ups, graded by the Entry Scanner | `setup_read` |
| 5 | Set-up: his Momentum Breakout READY but for "Not stretched" at the close: on the list, the stretch is checked at the entry | desk reading of PB 986 ("I run it before the order exists"), PM to confirm | `setup_read` (BB, 17 Dec) |
| 6 | Set-up: triggered in the last 10 sessions and the close still within 5% of the buy point | 5%: his, PB 979; 10 sessions: **desk default** (his text gives no window; `setups.MB_PAST_LOOKBACK`) | `setup_read` |
| 7 | Not on his no-buy list (PB 976-987) as the Entry Scanner writes it | his, PB 976-987 | `no_buys` |
| 8 | ...except the Weather (never a block) | PM 19 Dec ("Drop weather as block") | `WEATHER_RE` |
| 9 | ...and except the stretch and past-the-buy-point lines: checked at the entry (section 3) | desk reading of PB 986 | `PREVIEW_RE` |
| 10 | The PM's own shortlist is on the list, tagged "added by you": same levels, same checks | PM (PROCESS.md section 1) | `added` |
| 11 | Levels written at the close. Break: his buy point (the flag line for the Momentum Breakout), the base top, yesterday's high. Support: yesterday's low, the latest unfilled gap's edge, the swing low, the 9- and 21-day lines | his, PB 407, 411, 478, 519, 548, 585, 650, 658; the gap's edge and the 2-bar swing low: desk | `tactics.levels_for` |
| 12 | Reads beside each name, never gates: the Weather, the committee, the Daily Scan, TrendScan, the day's dollar volume, his $1 billion line (a flag) | PM 18-19 Dec (report only); his "ideally more than $1 billion", PB 220 | `reads_of` |
| 13 | Never capped; a long list is said with its count and why | PM 14 Dec (no caps) | the headline and `funnel` counts |
| 14 | A list that could not be built is MISSING with its reason, never an empty list | PM (a missing source is LOUD) | `book.build_execution_list`; the monitor's alarm |

## 2. The check (every 5 minutes, list names only; `triggers/tactics.read`, run by `triggers/monitor.py`)

| # | Rule | Source | Code |
|---|---|---|---|
| 15 | A break: a 5-minute candle CLOSES above a break level | PROCESS.md section 2 (his tactics, PB 420-431); see the note on PB 421 below | `read` |
| 16 | A take-back: the day's low undercuts a support, then a 5-minute candle closes back above it and above VWAP ("A close, not a touch") | his, PB 517-536, 527 | `read` |
| 17 | A candle that closes back under its level is not a signal; a later re-cross is a new one (id -2, -3) | PROCESS.md section 3 | `read` |
| 18 | One level, one tactic, one signal; every level is its own push | PM 19 Dec | the signal id |
| 19 | No time-of-day filter: every finished candle from 09:30 to the close | PM 19 Dec (notify on every signal) | `bars_regular` |
| 20 | A held position is managed, never entered again | PM 18 Dec | `held_skipped` |

## 3. The three tests, at the level's own price (`tactics.tests`)

| # | Rule | Source |
|---|---|---|
| 21 | The tests run at the level's own price, also when the candle opened above it | desk reading of PB 986, PM to confirm |
| 22 | Stop: the day's low so far, no more than one daily range under the level; a day's low not yet under the level is "no usable stop yet" (read again each bar) | his, PB 477, 901, 985 |
| 23 | Stretch: under 4 daily ranges above the 50-day line (the EMA 50 of his charts) | his, PB 979; EMA: his charts, PB 387 (our reading) |
| 24 | Not chased: no more than 5% past his buy point (a name added by you with no set-up has no buy point: nothing to chase) | his, PB 979 |
| 25 | All pass: GO. Any fails: held with the one reason | PROCESS.md section 3 |
| 26 | Volume is reported on every signal, never a test | PM 18 Dec ("Just report the volume") |

## 4. The push (`monitor.push_feed`; the status file's `pushes`)

| # | Rule | Source |
|---|---|---|
| 27 | A GO is pushed at once: ticker, tactic, level, time, price at the level and now, stop, stop distance, the Weather in two words; a limit passed only at the price now is said. Under 200 characters | PROCESS.md section 4 |
| 28 | A held signal is not pushed; it is on the desk with its reason | PM 19 Dec |
| 29 | Held-book alerts (stop hit, giveback, 21-day line) are pushed once each, ever | PM 18 Dec |
| 30 | One premarket push: the list for tonight, the held stops to confirm, one health clause | PROCESS.md (the day) |
| 31 | Something broke: pushed, loud (no list, no 5-minute bars, the held book not read, a monitor more than 20 minutes late) | PROCESS.md section 4; the 20 minutes: desk default |

## 5. The record (`triggers/go_record.py`)

| # | Rule | Source |
|---|---|---|
| 32 | Every GO is scored at the close and at 5, 10 and 20 sessions: a low under the signal's stop is -1R; otherwise R = (close - entry) / (entry - stop). The entry is the close of the signal's candle (the price at the push), not the level: the tests run at the level, the score from where the PM could act | PROCESS.md section 5; the entry price: desk default |
| 33 | A GO that cannot be scored is named with the reason | PM (LOUD) |

## Where his text and PROCESS.md differ (for the PM: the page changes first, then the code)

- **PB 421 / 477** (his 5-minute opening range break): "Price breaks above the high of the first 5-minute candle of the day, on volume."
  PROCESS.md section 2: "a 5-minute candle closes above a break level" (the night's levels, any candle, no volume test).
- **PB 529** (his VWAP reclaim, MACD column): "Must be turning back up." PROCESS.md's take-back has no MACD test.
- **PB 426, 429, 530**: his 620 MACD and 30-minute pivot tactics are not on PROCESS.md, so they are not run.
- **PB 976** (no-buy): "The market colour says no new entries: Amber without a financed pilot, Orange, Red." PM ruled 19 Dec: the Weather never blocks.
- **PB 982** (no-buy): "The breakout has no volume behind it." PM ruled 18 Dec: volume is reported, never a gate.
- **PB 983, 984** (earnings, open-risk limit): ruled out by the PM (19 Dec no news or earnings; 14 Dec no caps).
- **"Triggered and still inside his buy range"**: his text gives no window; the desk uses 10 sessions (row 6).
