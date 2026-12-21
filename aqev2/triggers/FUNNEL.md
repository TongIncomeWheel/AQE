# The rules in force (aqev2/PROCESS.md, 19 Dec 2026; committee picks added 21 Dec 2026)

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
| 10 | Set-up: his Undercut and rally WAITING FOR THE UNDERCUT: a leader in a leading group, clear of the no-buy list, with no other set-up of his, and one of his supports under the close (a gap, the previous swing low, the 9- or 21-day line). He marks that level the night before the undercut: "Mark it the night before" (PB 583), "That line is the level I am watching" (PB 570, INTC on 11 Sep, before its 14 Sep undercut), "confirmation, never anticipation: I wait for the take-back" (PB 520), "I find it the night before" (PB 394). No distance to the level: his text gives none (INTC closed 6.5% over its 21-day line the night before). The Entry Scanner's grader reads the set-up only after a daily undercut, a day late for his intraday take-back | his, PB 394, 411, 519-520, 569-586 | `unr_waiting` |
| 10b | The PM's own shortlist is a desk read, not a source of the list | PROCESS.md section 1 (19 Dec) | none |
| 11 | Levels written at the close. Break: his buy point (the flag line for the Momentum Breakout), the base top, yesterday's high. Support: yesterday's low, the latest unfilled gap's edge, the swing low, the 9- and 21-day lines; on a day that opens above yesterday's close, the opening gap's edge (yesterday's close, known the night before) | his, PB 407, 411, 478, 519, 548, 585, 650, 658; the gap's edge, the opening gap's edge at yesterday's close and the 2-bar swing low: desk | `tactics.levels_for` (`if_opens_above`) |
| 12 | Reads beside each name, never gates: the Weather, the committee, the Daily Scan, TrendScan, the day's dollar volume, his $1 billion line (a flag) | PM 18-19 Dec (report only); his "ideally more than $1 billion", PB 220 | `reads_of` |
| 13 | Never capped; a long list is said with its count and why | PM 14 Dec (no caps) | the headline and `funnel` counts |
| 14 | A list that could not be built is MISSING with its reason, never an empty list | PM (a missing source is LOUD) | `book.build_execution_list`; the monitor's alarm |
| 14b | **Committee picks.** A name the committee (AIC) ADVANCED is on the list as its own source, "Committee pick". It needs neither the money test (rows 2, 3) nor a set-up of his (rows 4-6, 10), and his no-buy list (row 7) does not take it off | PM 21 Dec 2026: "Bring in committees advance picks" | `execution_list.build(committee=, acts_of=)`, `committee_read` |
| 14c | Only a committee run on the list's own session counts. A run for another session, a committee file that is missing or not OK: no pick is added, and the list's `committee` block says so (`status` STALE or MISSING + `reason`); the monitor's health and the premarket push carry it | PM 21 Dec; PM (a missing source is LOUD) | `committee_read`; `monitor.health_clause`, `health.committee_picks` |
| 14d | A pick's levels are the "acts" levels the trigger book already carries for it (each price a committee voice acts at, and the buy levels the Daily Scan, the Entry Scanner and TrendScan wrote: the levels the old arm took). One the close is not through is a break level; one the close is already through is a support for a take-back. The desk's own standard levels and its supports (yesterday's low, the lines) are never a pick's level | PM 21 Dec (conductor's design); "never invent a level" | `execution_list.pick_levels`; `acts_of` in `book.build_execution_list` |
| 14e | A pick with no such level, or with no daily bars (no daily range, no 50-day line), is on the list with the reason and cannot GO (`no_level`); the monitor does not check it and the committee block reads PARTIAL | PM 21 Dec; PM (LOUD) | `build` (`no_level`), `monitor.signals_block` |
| 14f | The line says "Committee pick, 3 of 7" (voices that advanced it, of the voters) and what the desk's own rules read for it in words: "money is not in its group", "not a leader", "no set-up by his rules", each no-buy line. A name on the list by his rules that the committee also advanced is ONE row: his set-up and his levels govern, the line adds the count | PM 21 Dec | `desk_read`, `pick_text`; `committee_pick` on the row |

## 2. The check (every 5 minutes, list names only; `triggers/tactics.read`, run by `triggers/monitor.py`)

| # | Rule | Source | Code |
|---|---|---|---|
| 15 | A break: a 5-minute candle CLOSES above a break level | PROCESS.md section 2 (his tactics, PB 420-431); see the note on PB 421 below | `read` |
| 16 | A take-back: the day's low undercuts a support, then a 5-minute candle closes back above it and above VWAP ("A close, not a touch") | his, PB 517-536, 527 | `read` |
| 17 | A candle that closes back under its level is not a signal; a later cross can still be the level's first GO. Once a level has given its GO it is done for the session: later re-crosses (id -2, -3) are on the desk ("already signalled at 22:35 SGT"), not pushed | PROCESS.md section 3 (19 Dec) | `read` (`go_at`, `repeat`) |
| 18 | One level, one tactic, one signal; every level is its own push | PM 19 Dec | the signal id |
| 19 | No time-of-day filter: every finished candle from 09:30 to the close | PM 19 Dec (notify on every signal) | `bars_regular` |
| 20 | A held position is not an entry: on the list as "held: managed in the held book, not an entry", out of the count ("15 names, plus 2 you hold"), never checked for a GO or a held signal | PROCESS.md section 2 (19 Dec) | `execution_list.build(held=)`, `held_skipped` |
| 20b | The tactic follows the set-up: a breakout set-up (Momentum Breakout, VCP, tight coil, HTF, EP) GOes on a break; an Undercut and rally waiting GOes on a take-back; a row with a second set-up of his READY or TRIGGERED keeps both. The other kind is on the desk ("not his entry for this set-up"), never pushed | his, PB 431 ("Breakouts, VCPs and episodic pivots usually go in on the 5-minute opening range break. The undercut and rally usually goes in on the take-back"); PROCESS.md section 2 | `tactics_for`, `off_setup` |
| 20c | A committee pick has no set-up of his to follow: both tactics can GO on it (a break of a break level; a take-back of a level already closed through). A held pick is not an entry (row 20) | PM 21 Dec | `PICK_TACTICS`; `tactics` on the row |

## 3. The three tests, at the price an order would fill (`tactics.tests`)

| # | Rule | Source |
|---|---|---|
| 21 | The tests run at the price an order would fill: a break at its level, also when the candle opened above it (a stop order there fills there); a take-back at the close of the take-back candle ("Buy the close above VWAP") | desk reading of PB 986, PM to confirm; the take-back: his, PB 585 (PROCESS.md section 3, 19 Dec) |
| 22 | Stop: the day's low so far, no more than one daily range under the entry price; a day's low not yet under the level is "no usable stop yet" (read again each bar) | his, PB 477, 901, 985 |
| 23 | Stretch: under 4 daily ranges above the 50-day line (the EMA 50 of his charts) | his, PB 979; EMA: his charts, PB 387 (our reading) |
| 24 | Not chased: no more than 5% past his buy point (an Undercut and rally waiting has no buy point but its support: a take-back is tested at the support, a break has nothing to chase) | his, PB 979 |
| 24b | On a committee pick each level is its own buy point: the 5% is measured from the level that traded (a break: 0% at its own level; a take-back: the candle's close against the level taken back) | **desk reading**, PM to confirm (a pick has no single buy point of his; with one buy point per name GD's breaks at 380.51 and 382.46 would sit 5.1% and 5.6% past 362.03 and could never GO) |
| 25 | All pass: GO. Any fails: held with the one reason | PROCESS.md section 3 |
| 26 | Volume is reported on every signal, never a test | PM 18 Dec ("Just report the volume") |

## 4. The push (`monitor.push_feed`; the status file's `pushes`)

| # | Rule | Source |
|---|---|---|
| 27 | A GO is pushed at once, for the phone: ticker and level first, the candle's time, GO at the fill, the stop with its distance (one decimal of a day's range), where it is now when that differs (a limit passed only there is said), the Weather (the LIVE read while open; the close read with its date otherwise). No advice words. Under 200 characters | PROCESS.md section 4; wording: conductor 19 Dec |
| 27b | A stop under 0.25 of a daily range adds "Stop only 0.3% away". Wording only, never a gate: his text gives no minimum stop distance (PB 871-886 favour tight stops: "A tight stop comes at a price: it gets hit more often") | **desk default** (0.25) | `tactics.CLOSE_STOP_RANGES` |
| 27c | A GO on a committee pick says so after the stop: "Committee pick, 3 of 7: money is not in its group; not a leader." When the push runs past 199 characters the reasons shorten to the first one ("2 more"), then a plain "Now X." goes, then the Weather; a limit passed at the price now is kept ahead of the reasons; the pick and its count never go. A his-rules name the committee also advanced adds "Also a committee pick, 5 of 7." | PM 21 Dec; the order of what gives way: **desk default** | `tactics.text` |
| 28 | A held signal is not pushed; it is on the desk with its reason | PM 19 Dec |
| 29 | Held-book alerts (stop hit, giveback, 21-day line) are pushed once each, ever | PM 18 Dec |
| 30 | One premarket push: the list for tonight, the held stops to confirm, one health clause | PROCESS.md (the day) |
| 31 | Something broke: pushed, loud (no list, no 5-minute bars, the held book not read, a monitor more than 20 minutes late) | PROCESS.md section 4; the 20 minutes: desk default |

## 5. The record (`triggers/go_record.py`)

| # | Rule | Source |
|---|---|---|
| 32 | Every GO is scored at the close and at 5, 10 and 20 sessions: a low under the signal's stop is -1R; otherwise R = (close - entry) / (entry - stop). The entry is the close of the signal's candle (the price at the push), not the level: the tests run at the level, the score from where the PM could act | PROCESS.md section 5; the entry price: desk default |
| 33 | A GO that cannot be scored is named with the reason | PM (LOUD) |
| 33b | Every GO keeps its source ("His rules" or "Committee pick") and the committee's count; a committee pick is scored exactly like any GO; the summary gives the same counts per source (`by_source`) | PM 21 Dec | `go_record.entry_of`, `summary` |

## Where his text and PROCESS.md differ (for the PM: the page changes first, then the code)

- **Committee picks (PM, 21 Dec)** are not in his text at all: his list is the set-up names he wrote himself (PB 220). A pick is on the
  list on the committee's word, and the line says what his rules read for it. Two desk readings ride on it, both for the PM to confirm:
  the 5% chase is measured from each level (row 24b), and a voice's "a close above X" is read on the 5-minute candle like every other
  level (the voice may have meant the day's close), with no volume test (a voice's "on volume above normal" is reported, never a gate).

- **PB 421 / 477** (his 5-minute opening range break): "Price breaks above the high of the first 5-minute candle of the day, on volume."
  PROCESS.md section 2: "a 5-minute candle closes above a break level" (the night's levels, any candle, no volume test).
- **PB 529** (his VWAP reclaim, MACD column): "Must be turning back up." PROCESS.md's take-back has no MACD test.
- **PB 426, 429, 530**: his 620 MACD and 30-minute pivot tactics are not on PROCESS.md, so they are not run.
- **PB 976** (no-buy): "The market colour says no new entries: Amber without a financed pilot, Orange, Red." PM ruled 19 Dec: the Weather never blocks.
- **PB 982** (no-buy): "The breakout has no volume behind it." PM ruled 18 Dec: volume is reported, never a gate.
- **PB 983, 984** (earnings, open-risk limit): ruled out by the PM (19 Dec no news or earnings; 14 Dec no caps).
- **"Triggered and still inside his buy range"**: his text gives no window; the desk uses 10 sessions (row 6).
- **PB 182-184** (his group rule): "I hunt inside the top 10 industry groups. In-theme = top 5 on the 1-week or 1-month list, the day before
  entry." The desk's money rule (row 2) reads 11 sector funds (one of the 3 leading over 5 sessions), a leading theme, or strong on the long
  test and not fading. On 16 Dec it passed 14 of the 105 set-up names; the Entry Scanner's groups layer (strong sector, leading theme or
  strong industry) passed 54. His leader checks (row 3) follow his text: strength on 1, 3 and 6 months at 80+ ("Top 20% of the market at
  minimum ... Three periods", PB 227-228), above the 50- and 150-day lines (PB 267), above the EMA 50 (PB 217); "near its highs" (PB 276)
  has no number in his text, the desk uses his growth scan's 15% (PB 238).
- **PB 431** ("The setup picks the stock and the level ... The undercut and rally usually goes in on the take-back"): resolved 19 Dec.
  PROCESS.md section 2 now says the tactic follows the set-up (row 20b); a break on an Undercut and rally waiting is shown, not pushed.
