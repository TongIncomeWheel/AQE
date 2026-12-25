# Dashboard — section memory

## What it is
One dense screen, first in the rail and the desk's landing route (`#dashboard`; an empty hash now lands here, not on
Summary). PM's brief (9 Dec 2026): "like a Bloomberg terminal" as a LAYOUT idea only (dense, dark, multi-panel); every
word, number and colour is ours (palette: `aqev2/design/_shared/spec.md`).

## Panels and sources (nothing recomputed)
| Panel | Reads |
|---|---|
| Answer line + tape | Weather (`data.weather_one`), live FMP quotes SPY QQQ IWM RSP ^GSPC ^VIX, open risk, monitor GO names |
| Market | `weather_one`, latest `house_view.days`, `brief.technicals` 20/50/200-day (SPY QQQ IWM; RSP has none), `stage_weather.market` stage + distribution days, RSP and IWM vs SPY today |
| Where the money is | 11 sector funds live (else `brief.sectors.rows` chg_1d), heat map, strong = `brief.sectors.strong_etfs` (the ONE definition), `money_status.json` headline, leading themes = `themes.baskets[].leading` |
| Open risk and performance | `ppRows()` (paper) + journal stock positions; risk = (entry − stop) × shares; taken today = entry session = this US session (`trCtxNow`); by sector/industry via `sector_query` members, then `triggers.js` stocks, then `aic.js` names |
| Held positions | Paper: `ppRows()` marks (page live > monitor > close), confirmed on the close = `ppMark.confirm`. Real: `data.journal.open_positions` (stop = `stop_live_broker` / `stop_reference`) and option legs. Filter Paper / Real / All in browser store `dsh-held` |
| Shortlist and alerts | `slAll()`, `trArmCur()`, monitor `TRS.names[].tier` (go / ready / broken), `TRS.items` state NEAR |
| Key levels | `triggers.js` market triggers from Market read on ^GSPC; acts / wrong-if levels on held + ticked + armed names, nearest first |
| News and macro | FMP `news` (general-news, search-stock-news on held + watched), `economics` economics-calendar (US, High/Medium, UTC → SGT); fallback `brief.calendar.ahead` |
| Desk view | `aic.js` chair verdict (first sentence) + counts, house view daily / money / weekly headlines |

Refresh: on first open and on the Refresh button; every 5 minutes while the US market is open and the tab is visible.
About 23 quote calls + 3 news/calendar calls a refresh, one symbol a call, paced.

## Log
- 2026-12-09 — Built v1 on branch `claude/aqe-dashboard` (draft PR). Preview artifact "AqE Dashboard (preview)",
  separate from the pinned desk. Page capability for the preview: FMP `quote`, `aftermarket-quote`, `news`, `economics`;
  Github MCP Connector `get_file_contents`, `create_or_update_file`; `db`, `user`, `comments`. Open: the real book reads
  the journal from the last data build (25 Nov, 14 days old at build) and flags its age; the journal has 0 stock
  positions and 43 option legs. RSP has no 20/50/200-day in `brief.technicals` (shown as –). Not checked live in Claude
  (the connector calls only run in the viewer): the news and economics reply shapes were read from real calls in-session.
- 2026-12-09 (v2, PM via the conductor) — (1) **VIX, live** in the Market card: level, change, vs its 50- and 200-day (live quote's
  priceAvg50/200, else fear_greed.js), 90-session line with dashed 20 and 30, word calm <15 / normal 15-20 / nervous 20-30 /
  fearful 30+ (written on the card). (2) **Fear and greed**, our own 0-100 gauge: `aqev2/fear_greed.py` (ONE definition, recorded
  in SHARED.md) -> `dist/fear_greed.js`; hooked into build.py after money_live and into bundle.py's file list; tests
  `aqev2/tests/test_fear_greed.py`. The card re-scores the five price inputs live (`dshFGParts`, same formula, the builder's
  one-year low/high, `ma50_live` / `ma125_live` = mean of the last 49 / 124 closes, `base_live` = close 20 sessions back);
  breadth stays at the close. (3) Financial-UI checklist: semantic CSS names (--pos --neg --warn --info --surface --surface-2
  --text --text-2 --muted) mapped to the desk tokens; tabular numbers; ▲/▼ beside every coloured change; tick flash (data-k
  cells, ~400 ms, CSS only; the card re-renders and the moved cells flash); each card's header badge LIVE / STALE (>10 min in
  market hours, card dimmed) / NOT LIVE / CONNECTING / CLOSE with the reason on hover; Compact / Comfortable toggle (store
  `dsh-comfy`); titles, tickers, tiles and the tape link to their desk section; checked in dark and light at 1440 and 1920.
  Layout: Market 4 · Fear and greed 3 · Money 5 / Risk 4 · Shortlist 4 · Levels 4 / Held 12 / News 8 · Desk view 4.
  Quotes now also read HYG and IEF (25 calls a refresh).
- 2026-12-09 (v2b) — News and macro: the US macro calendar now covers the next 5 trading days (`dshNext5`, the desk's own session
  calendar). Earnings within 5 trading days on held, paper and shortlisted names from FMP `calendar` earnings-calendar: a pill
  "earnings Thu 11 Dec" on the Held, Shortlist and Key-levels rows and a list at the top of the News card. If the endpoint fails
  (or no connector), LOUD band and fallback to the build's `brief.calendar.earnings` list. Capability now needs FMP `calendar` too.
  Layout held as is: the conductor drew a canvas proposal (https://claude.ai/artifact/Rbqc3G9HzgQaALNSfTaxbQ); wait for the PM's
  choice between it and this preview before any layout rework.
- 2026-12-09 (PM: "where the money should have the Sector / Industry / Theme - the latter 2 in text is a bit hard to read") —
  Where the money is card now has three tabs (store `dsh-mt`): Sector (heat map of the 11 funds, as before), Industry (all
  127 industries from `data.stock_industries`, strong first then 6-month gain, bar from zero, % above the 50-day, STRONG tag),
  Theme (all 96 baskets from `data.themes`, leading first then one-month strength, bar of the 1-month return, "Today" = the
  monitor's intraday theme move where it watches it (marked monitor) else the 1-day close, LEADING tag). One ranked-bar
  renderer `dshBarRows`. Strong / leading are the desk's ONE definitions; nothing re-ranked.
- 2026-12-09 (conductor, PM: "bring the module in to see open/Live positions on the dashboard. the only position in
  AQE/AEGIS book is BB. everything else is separate") — Real positions already flowed from `data.json journal.open_positions`
  (live FMP mark, broker stop `stop_live_broker`); the journal was empty because the Aegis Daily scheduled task was paused
  after 25 Nov. The task is back on (Stages 1-2 only, v1 stage removed; the Aegis book is BB only, every option leg and other
  equity ruled outside Aegis). Added to the risk card: "Real P&L today" and "Real P&L open" boxes (only when a Real row
  exists). Real P&L today needs a live quote (q.prev); off-line it reads "no price". Checked with BB injected: open risk
  3.38R ($2,097) = paper $1,842 + BB $255; BB row 700 @ 10.76, stop 10.40, +$249 (+0.40R).

## 9 Dec 2026: BB stop raised to breakeven (PM, by hand in the Tiger app)
- BB stop moved from $10.40 to $10.75 (entry $10.764): 700 sh, GTC, same order. A hit now costs about $10 (0.02R), down from $255 (0.41R).
- Lesson: the Tiger connector cannot cancel or amend this order. Its id (45592638845094910) is longer than a JSON number holds exactly, so the id is rounded and Tiger answers "order does not exist". Never guess nearby ids. Never place a second stop beside the live one: two sells of 700 could leave the account short. Ask the PM to modify the order in the Tiger app, then check it with get_open_orders.
- The desk shows the new stop after the next Aegis Daily journal (05:30 SGT) and a rebuild.

- 2026-12-25 — Mission control folded into the desk (PM). This section gained: the status strip under the title (mcHud): paper book from dshBook, armed from trArmCur, so it matches the cards. Code: index.html block "MISSION CONTROL ON THE DESK"; data: dist/mission.js (aqev2/mission/build.py); details in where_the_money_is/MEMORY.md.
