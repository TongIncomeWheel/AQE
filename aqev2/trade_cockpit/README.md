# The AQEv2 Cockpit (phase A: the paper book)

One screen (`#cockpit`, in the rail's Triggers group) that sizes a trade from the PM's own 1R, attaches the stop and helps manage the
position. It does not pick stocks and it does not trade: the Execution List picks the names and the levels, and every write is the PM's
click. AQE makes no decision; the only size is arithmetic on the PM's 1R.

**Phase A (built, 21 Dec 2026).** The broker is a pretend one: the desk's paper book (`paper.json` on branch `triggers-data`). "Buy" writes
a paper trade, never an order. Nothing in this folder can reach a broker.
**Phase B (not built).** A real broker adapter and a local program on the PM's laptop. Only on the PM's word, after phase A is proven.

## The law
Every rule lives in the Python engine, not on the page. The page runs JavaScript mirrors of the engine (between `MIRROR START` and
`MIRROR END` in `aqev2/dist/index.html`), and `tests/ui_cockpit.js` holds the two together case by case. Change the engine first.

## Files
| File | What |
|---|---|
| `config.json` | Settings: risk (1R normal, half reduced, 10-point curve), reminders (3 trades a day, 3 at risk), the fee schedules, the spread allowance, entry and manage limits, the rule set for the suggestion line, the index funds. The 1R and the account are NOT here: they are read, read only, from `aegis/plugin/aegis-core/config/aegis_fund.md` |
| `engine.py` | Pure functions: `size` (the whole loss at the stop: distance, spread, both fees; rounded down; refused when one share is over), `fee`, `breakeven`, `stop_choices` (day's low; last FINISHED 5, 15, 30-minute candle; last finished candle under VWAP; pre-market low; typed), `session_at` (New York rules, Singapore display, holidays and early closes from `triggers/common.py`, refuses past the calendar), `position_row` / `lots_view` (R from the ORIGINAL stop), `totals`, `reminders`, `closed_r`, `risk_mode`, `review_entry`, `suggestion` |
| `paperbook.py` | What one click does to the paper book: `enter`, `trim` (the stop gets smaller first), `move_stop`, `to_breakeven`, `close_all`, and `check_trade` (the engine's own read of every Cockpit trade at the monitor's next check) |
| `weather_table.py` | The Market weather view (PM, 22 Dec 2026): every Weather check at the last close against now, what turned, index funds, and the 11 sectors' places then and now. No new rule and no new data call; a check that is not live says why |
| `block.py` | The `cockpit` block the 5-minute monitor writes into `triggers_status.json`: tiles, positions with the suggestion line, pending paper stops, the focus list with each name's stop choices and 20-day average daily range, activity, the closed-trade R curve |
| `broker.py` | One small interface (`positions, orders, place_bracket, place_order, amend, cancel, fills`) and `PretendBroker`, which keeps its book in the paper book's shape and can be told to fill, part-fill, not fill, drop the connection or load positions slowly |
| `orders.py` | `Cockpit`: the order logic against that interface (review, enter as a bracket, trim, move stop, breakeven, close all, the watchdog). Used by the tests now and by phase B later; the page does not call it |
| `tests/` | `test_engine.py`, `test_orders.py`, `test_paperbook.py`, `test_block.py` (pytest) and `ui_cockpit.js` + `cockpit_gen.py` (Playwright: mirrors against the engine, then the page end to end with a mocked GitHub connector) |

## How a paper trade is written
1. The monitor writes the block every 5 minutes. The page draws it and keeps the ticket's numbers current (it recomputes every 5 seconds).
2. Orders switch: OFF on every load, never stored. With it off the ticket only sizes.
3. Buy: the page sends the numbers the PM was looking at through `tcReviewEntry` against the same numbers worked out again (orders on,
   review under 15 seconds old, same session, the price read under 12 minutes old, stop not moved, price not jumped by more than a
   quarter of the stop distance, never more shares than seen). One reason refuses.
4. `ppWrite` reads `paper.json` fresh, `tcPaperEnter` adds the lot (entry, stop, original stop, stop source, shares seen, review id), saves.
   A review id writes once; the same ticker is locked for 5 seconds.
5. At its next check the monitor runs `paperbook.check_trade` on every Cockpit lot. One it refuses is named in red on the position and
   at the top of the page. The monitor never changes the paper book and never closes a trade.

A trim is its own CLOSED record (`trim_of` = the lot's id), so the paper book's marking code is unchanged and R counts the trims in.

## One thread: money, set-up, committee, trigger, position
PM, 22 Dec 2026: "i can see the sector and where the money is alignment ... it still feels like our process vs trade management is isolated".
- `block.money_of` gives every name one answer: With the money / Money arriving today / Money leaving today / Not where the money is. It is
  `stages.money_for` (the rule that puts a name on the Execution List), turned by today's sector ranks with the desk's live rule. A reading, never a hold.
- `block.money_strip` is the line above the watchlist: who leads, who fades, and how many list names and positions are with it.
- The ticket shows the thread for the name picked; each position shows today's read beside the case it was bought on. That case is `thread` on the
  paper trade, written by the Buy click. Trades from before 22 Dec have none, and the page says so.

## Honest limits (also on the page)
- Prices are the monitor's 5-minute read, not a live feed. A price older than 12 minutes is greyed, marked old, and cannot be written on.
- A paper "fill" is written at that read (a limit at its limit). There is no bid and ask: the spread is a typed allowance (default 1 cent).
- The Python engine cannot sit in a static page's click path: the mirror refuses at the click, the engine reads the trade 5 minutes later.
- The risk lock (Follow results / Lock 1R / Lock half) lives in the browser; the monitor's block always shows the curve's own answer.
- Long only on the page. Not built: live orders, any broker connection, waiting entries, shorting on the page, leveraged-fund columns, options.
- The watchlist (PM, 22 Dec 2026) replaced the grouped focus list: one table filtered and sorted by state, sector, set-up, source list and
  committee vote. States: GO, Watch (on the Execution List), GO stop hit (a later 5-minute candle traded at or under the GO's own stop), You
  hold, Tracking (your shortlist, not priced). Sector and vote of held and shortlist names come from the last committee run.
- The Cockpit is the ONE screen for market hours (PM, 22 Dec 2026): its Alerts view shows the monitor's one feed (`pushes.items`), word for word, and
  the page says OUT OF STEP when an armed name or a GO alert is not on it. Any alert sent to the phone must come from that feed.
- Committee picks (PM, 21 Dec 2026) are on the Execution List as their own source, so they are in the focus list as their own group
  ("Committee pick", with the count, their levels and the same stop choices as any list name).
- Shortlist names are listed as tracking and are not priced by the monitor: type the entry and the stop to size one (it cannot be written).
- Early closes in `triggers/common.py` (`EARLY_CLOSES`) were typed from the published NYSE calendar and are not machine-checked.

## Run the checks
    python -m pytest aqev2/trade_cockpit/tests -q
    NODE_PATH=$(npm root -g) node aqev2/trade_cockpit/tests/ui_cockpit.js

## FMP calls the block adds to a monitor run
Open or settle: one 5-minute call for each held name and each index fund not already read (about 10). Once a session: one daily call for
each list name and index fund (the average daily range; about 22, cached in the block). Premarket: one extended-hours call for each held
name and index fund. A run stays near 115 to 130 calls, inside the shared 300 a minute.
