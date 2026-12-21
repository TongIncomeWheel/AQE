# Triggers: one list, one check, one push

The process is `aqev2/PROCESS.md` (PM, 19 Dec 2026: "Why are you creating so many layers for a relatively simple and straightforward
funnel process"; "We need a good design functioning daily process"). The rules in force, each with its source and its place in the code,
are in `FUNNEL.md`. If a rule is not there, it does not block and it does not push. AQE makes no decision and sets no size.

## The day (Singapore time)

| When | Code | What it writes | What the PM gets |
|---|---|---|---|
| After the US close, with the build (07:07) | `book.py` -> `build_execution_list` -> `daily_scan/execution_list.build` | `dist/execution_list.json` (+ `.js`); the whole list also rides in `dist/triggers.json` as `execution_list` | The desk. No push unless something failed |
| Before the open (08:00 New York) | `monitor.py` (GitHub job, every 5 minutes) | `execution_list` with each name's premarket read (extended-hours 5-minute bars, at most every 30 minutes) | ONE push: the list, the held stops to confirm, one health clause |
| The session (every 5 minutes) | `monitor.py` -> `tactics.read` | `signals.items[]`: every signal, GO or held with its reason | One push per GO; held-book alerts once each |
| After the close (the settle run) | `monitor.py` -> `go_record.update` | `go_record`: every GO at the close, 5, 10 and 20 sessions | The GO record on the desk |

## The Execution List (the only list)

`daily_scan/execution_list.build(rows, session, money_of, levels_of, reads_of)` on the Entry Scanner's rows at the close. A name is on it
when it is a leader in a leading group (`stages.money_for` + the leader layer), one of his set-ups reads complete and waiting (or triggered in
the last 10 sessions and still within 5% of the buy point), and nothing on his no-buy list applies but the Weather (never) and the stretch /
chase (checked at the entry). His Undercut and rally waiting for the undercut is on it too (`unr_waiting`: a leader in a leading group
with no other set-up, clear of the no-buy list, with a gap, swing low or 9/21-day line under the close; PB 394, 520, 570, 583). The PM's
shortlist is a desk read, not a source (PROCESS.md section 1, 19 Dec). A level gives one GO a session: later re-crosses carry
`repeat: true` and the reason "already signalled at HH:MM SGT", shown on the desk and not pushed.
Each name carries `breaks`, `supports`, `range`, `ema50`, `buy` (his buy point, the chase test), `line` (the premarket read's line),
`stop_rule`, `skip_floor` and `reads` (Weather, committee, Daily Scan, TrendScan, dollar volume, his $1 billion line). The file also carries
`headline`, `funnel` (how many names passed each rule) and `near` (one rule short, with the rule). Never capped. A list that could not be built
is `MISSING` with its `reason`; the monitor then pushes an alarm.

## The check and the push

`tactics.read(entry, bars, session, seen, weather)` on the session's finished regular 5-minute bars: a break is a candle CLOSING above a break
level; a take-back is an undercut of a support, then a candle closing above it and above VWAP. Every signal runs the three tests at the price an
order would fill (`tactics.tests`; a break at its level, a take-back at the close of its candle, PB 585): stop (the day's low) within one daily range, under 4 ranges above the 50-day, no more than 5% past the buy point.
All pass: GO (`pushed: true`). Any fails: held with its one `reason` (not pushed). `price` is the tests' price (a break's level, a take-back's candle close), `price_bar` the
signal candle's close (the push; the record scores from it), `price_now` the last finished bar. Ids: `sig-<ticker>-<session>-<tactic>-<level>[-n]`.

The status file has ONE push feed, `pushes`:
`{session_date, items[{id, kind, at, text, ticker, new}], new[ids], by_kind, sent_ids}`. Kinds: `go`, `held_book` (`held.py` alert ids),
`premarket` (`premarket-<session>`), `alarm` (`alarm-list-`, `alarm-bars-`, `alarm-held-`, `alarm-late-`). Every `text` is under 200 characters.
An id is pushed once, ever. The alerts session sends `pushes.new`.

The three id lists and what each holds (they are meant to differ):
- `items`: every push of THIS session so far (each with `new` true if this check added it). Cleared when the session changes.
- `new`: the ids THIS check added. Empty at a check that found nothing to push (the settle run usually), not a fault.
- `sent_ids`: every id ever pushed, across sessions (the last 3,000), so a held-book alert or a GO id is never sent twice. It is longer than
  `items` from the second session on: in the 18 Dec replay 12 ids against 10 items, the 2 extra being earlier sessions' held-book alerts (DIS under its 21-day line on 16 Dec, HAS giving back its gain on 9 Dec).
The dispatcher keeps its own sent file and sends what is in `new` and not in it.

One sample alarm item (no list at the open, `test_an_alarm_item_is_built_when_the_list_was_not_built` builds it):

```json
{"id": "alarm-list-2026-12-18", "kind": "alarm", "at": "2026-12-18T22:46+08:00", "ticker": null, "new": true,
 "text": "ALARM: no Execution List for 2026-12-18: dist/execution_list.json is not on the desk: the list was not built at the close. Nothing is watched until it is rebuilt."}
```

Push wording, for the phone (ticker and level first, one decimal on ranges, the Weather LIVE while open, else the close read with its date):
- Break: "BB through the flag line 11.79 (09:35 ET). GO at 11.79, stop 11.25 (4.6%, 0.9 of a day's range). Now 12.09, already past his stretch limit at this price. Weather neutral."
- Take-back: "NTSK back above yesterday's low 34.62 (09:35 ET). GO at 34.68, stop 32.87 (5.2%, 0.7 of a day's range). Weather risk off."
- A stop under 0.25 of a daily range adds "Stop only 0.3% away." (`tactics.CLOSE_STOP_RANGES`, a desk default for the wording only, never a
  gate: his text gives no minimum stop distance; PB 871-886 favour tight stops).
- The premarket push names a stock not read ("CHEF not read premarket"; "3 of 9 not read premarket: A, B, C" past 4).

The tactic follows the set-up (PB 431): a name's `tactics` on the list says what GOes. A break on an Undercut and rally waiting, or a take-back
on a breakout set-up, is shown on the desk ("a break, not his entry for this set-up (PB 431)", `off_setup: true`), never pushed. A name with
both set-ups keeps both. The opening gap's edge (yesterday's close, known the night before, PB 411) is a support on a day that opens above it.

## The status file (`triggers_status.json` on branch `triggers-data`)

`status`, `reason`, `process`, `checked_at(_iso)`, `phase`, `session_date`, `execution_list`, `signals`, `pushes`, `go_record`, `held_book`,
`paper`, `premarket_confirm` (the held stops to confirm), `health` (one `{status, reason}` per stage: list, check, held_book, paper, go_record,
reference, monitor) and `health_line` ("Health: list from the 17 Dec close, 79 names, data OK."), `calls` (FMP calls per stage at this check).
`quotes_wanted`, `quotes_ok`, `quotes_missing` and `checked_at`: what THIS check asked for and got (the list names' 5-minute bars while open,
their premarket bars before it, and the held symbols' quotes) and when it ran; the dispatcher's dead-man bell reads them. `weather_now`:
`{word, met, of, live, at, push, line}`, the Weather word at this check (live while open, by the desk's one rule in `weather_one.py`; otherwise
the close read with its date) and the word a push carries. Context only: it never blocks.
The old book's board (`items`, `log`, `names`, `summary`, `gate`, `weather`, `flag`, `live_market`, `vol`, `radius`, `reference`) is priced
once a day at the settle run (or `--force`) and carried through the day for the desk's **Levels (reference)** tab: no GO, never pushed.

## The Cockpit block (21 Dec 2026)
`status["cockpit"]` is built by `aqev2/trade_cockpit/block.py` in step 8 of `monitor.run` (after the pushes): the paper book's tiles, positions
with the suggestion line, pending paper stops, the focus list (tonight's list by set-up, the held names, SPY/QQQ/IWM/RSP, the shortlist as
tracking) with each name's stop choices and 20-day average daily range, the activity log and the closed-trade R curve. It reads and does
arithmetic on the PM's own 1R; it writes no order and never changes `paper.json`. If it cannot be built the key is
`{status: MISSING, reason}` and the rest of the check is untouched. Its extra calls: about 10 a check while open (5-minute bars for the held
names and the index funds), about 22 once a session (daily bars for the average daily range). `load_holidays()` now reads FMP's table on top
of the desk's own calendar (`common.HOLIDAYS`, `common.EARLY_CLOSES`), because FMP's table ended on 27 Nov 2026. Details: `aqev2/trade_cockpit/README.md`.

## Data calls (FMP, the shared 300-a-minute limit; paced at 4 a second)

With 77 list names and 7 held names: about 88 calls an open check (one 5-minute history per list name, a quote and a daily history per held
name), about 84 at a premarket read (every 30 minutes; 7 otherwise), and about 270 at the settle run (the list's bars, the held book, the GO
record's daily bars, and the old book's board: about 168 end-of-day bars, the live market read and the Weather checks). Before 19 Dec an
open check made about 460 (about 360 quotes for the old book, 76 five-minute histories, 11 extended, 17 for the live market).

## The desk

The Monitor (`#triggers`) leads with tonight's Execution List (levels, stop rule, premarket state, the reads), today's signals (GO first,
then held with reasons), the held book and the GO record, then the pushes of the session and the health line. The old trigger book is on
**Levels (reference)** (`#trig-levels`), for reading only. Page code: `prList`, `prListHtml`, `prSignalsHtml`, `prRecordHtml`,
`prPushesHtml`, `prHealthHtml`, `prMonitorHtml`, `triggersTab`, `trLevelsTab` in `dist/index.html`.

## Modules

In the process: `tactics.py` (the check), `go_record.py` (the record), `monitor.py` (the job), `book.py` (the build step), `held.py` and
`paper.py` (the held book), `stages.py` (`money_for`), `shortlist_sync.py` (the shortlist, a desk read), `common.py`.
To retire (the old book's board, still priced once a day for Levels (reference), or still used by the build): `sources.py`, `candidates.py`,
`check.py`, `tier.py`, `funnel.py`, `review.py`, `radius.py`, `weather.py`, `flag.py`, `live_market.py`, `armed.py` (the arm step is retired:
`pilot/watch.py arm` only prints the list).

## Tests and replays

`python -m pytest aqev2/triggers/tests -q`. The process: `test_process.py` (premarket push with health, GO pushed and held not, missing or
stale list is an alarm, late monitor and missing bars, push ids once ever, the record at the close and at 5/10/20 sessions),
`test_tactics.py` (levels, break on a close, take-back over VWAP, the three tests at the level, no usable stop yet, re-cross), the list in
`daily_scan/tests/test_valen_momentum_breakout.py`, `test_weather_never_blocks.py`.
Replays (not part of the daily run): `replay/run_replay.py list | symbols | fetch | run` drives `monitor.run` itself over a past session from that
close's list; `replay/timeline.py` lists every push. `replay/2026-12-18/` holds the 16-18 Dec replay under this process
(`TIMELINE.md`: the lists, the pushes by kind, the named cases, the record). Page tests (Playwright): `tests/ui_parity.js STATUS` needs a
status file whose reference board was priced (a settle run, or `git show 56edb239^:aqev2/triggers/replay/2026-12-18/triggers_status.json`).

The earlier README and the old funnel audit are in `FUNNEL_HISTORY.md`.
