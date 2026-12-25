# AQEv2: the desk

One static page (`dist/index.html`) that reads one data file (`dist/data.json`, or `dist/data.js`
when opened straight from the folder). New features join as new keys in `data.json` and new modules
in the page; they never change how the page loads.

## What the page has today

| Group | Module | What it shows |
|---|---|---|
| Market read | Summary | The call (Outlook + headline + why), 30-second read, sharp turns since the weekly brief, key indexes, market trend (stage + index trend), tiles |
| | Weekly brief | 30-second read, risks not priced, levels, the week in numbers, scorecard, sentiment, breadth, technicals, multi-asset, week ahead |
| | Daily brief | ONE Weather reading for the day (16 checks), against the weekly brief, the day in numbers, next sessions |
| | Daily market action | What moved: market action, sectors best to worst, theme movers, leadership |
| | Adhoc insights | Guru updates a peer forwards, summarised by Claude, each marked agrees / adds / challenges against our read, plus food for consideration |
| Where the money is | Summary, Sectors, Industry rank, Theme leaders | Claude's write-up plus top/bottom tables and charts |
| | Money flow | Mission control map: the 11 sector funds and the four special-watch groups against the S&P 500 (last session, week, 1 and 3 months, today live) |
| Triggers | Signal engines | Mission control map: every level the monitor watches, by the module that wrote it; confirmed, near and wrong-if counts live |
| AIC | Committee board | Mission control map: one name at a time, the seven voices' votes, conviction, cases and QA challenges |
| Dashboard | Status strip | One line of the desk under the Dashboard title (call, S&P 500, breadth, fear and greed, paper book, armed alerts, committee, money flow); each cell opens its tab |
| Daily Scan | Daily Scan | The AQEv2 scan: set-up, rank, backtested odds and a plain reason for every stock, with Top picks (the playbook overlay) on top. Module `daily_scan/` (see its README) |
| EV Finder | EV Finder | A peer's weekly growth list (bear / base / bull valuation, 3-year expected return, labels, Top 10 capped at 2 per sector), recalculated by AQEv2 on FMP + SEC data and shown in his format, with his own published list and the calibration beside it |
| Journal | Journal | **Hidden** (PM 2026-11-30) until the PM asks for it back. Code kept: closed Aegis trades, win rate, P&L |

## How the data is built

```
aqev2/data/panel_daily.parquet + universe.json (feed.py, FMP)   aqev2/data/theme_baskets.json (96 themes, 155 groups)
aegis/data/journal/*.json + persistent ARCHIVE (Aegis trade journal: the only non-AQEv2 input)
                     \                                               /
                      aqev2/build.py  ->  aqev2/dist/data.json + data.js
                        market_v2.py    trend checks, whole-market breadth, stages (weekly close vs 30-week average)
                        brief.py        Market Brief: scorecard, breadth, multi-asset, calendar, levels
                        week.py         one snapshot per session -> dist/archive/<date>.json
                        weather_one.py  the ONE Weather reading (16 checks, one count, one word)
                        cockpit.py      latest session vs its week's weekly brief
                        house_view.py   validates dist/house_view.json (Claude's notes) -> house_view.js
                        insights.py     validates dist/insights.json (Adhoc insights) -> insights.js
                        feed.py         stock list + daily prices from FMP (run first)
                        bundle.py       packs the page + data into dist/AQEv2.html for the Claude app
                        engine/         theme + industry-group ranking
```

Every section carries `status` (`OK` / `UNAVAILABLE` / `PARTIAL`) and a `reason`. **A missing source
is loud, never an empty table.**

**Everything is v2 (PM, 30 Nov 2026).** Nothing on the desk reads AQE v1 (archived in branch `archive/aqe-v1`).
Where no v2 source exists yet (options data for put/call walls), the item is left out, never filled from v1.

## Running it

- **Laptop:** double-click `aqev2/run_aqev2.bat`. It starts a small server on http://127.0.0.1:8765/
  with a **Build data & refresh** button: (1) pulls the Aegis trade journal from GitHub `main` into
  `aqev2/.inputs/`, (2) pulls fresh prices from FMP (`feed.py`), (3) runs
  `build.py` (data, trend, breadth, stages, the Daily Scan), (4) reloads the page.
- **Without the server:** double-click `dist/index.html`; it shows the last built data.
- `aqev2/build_aqev2.bat` rebuilds `data.json` from the files in the checkout.

## EV Finder (weekly, Saturdays)

- **Runs in the cloud** (PM 30 Nov: nothing runs from the laptop): `python aqev2/ev_finder.py`, then
  `ev_view.py` and `bundle.py`, then republish the desk. A fresh pull is about 9,800 FMP calls: 35-40 minutes at
  FMP's full speed, up to 2 hours when other jobs share the 300-a-minute allowance (the engine slows itself down
  on "too many requests"). Reruns within 7 days reuse `data/ev_cache/` (about 740 calls, a few minutes).
- SEC: declared User-Agent with a generic contact, at most 5 requests a second; a 403/429 waits 10 minutes, then
  retries once. FRED refuses cloud machines, so the T-bill falls back to FMP's 3-month yield, labelled.
- `ev_finder.py`: universe -> SEC going-concern / 8-K Item 4.02 / leverage filters -> sector routing -> growth
  tests -> bear/base/bull valuation -> data checks -> labels -> rank score -> Top 10 (2 per sector) -> reference
  rates (SPY, QQQ, 3-month T-bill from FRED, FMP fallback). Writes `dist/ev_finder.json` + `archive/ev_finder/<date>_aqev2.json`.
  Every number the peer states is in `STATED` (never tuned); every gap we filled is in `ASSUMPTIONS`, with its
  reason, and ships in the output. Checks that cannot run are listed in `checks_not_run`, never counted as passed.
- `ev_calibrate.py`: reruns the model as of 20 Nov 2026 and scores it against the peer's 447 names
  (`archive/ev_finder/2026-11-21_published.json`); tunes ONLY `ASSUMPTIONS`; writes `archive/ev_finder/calibration_2026-11-21.json`.
- `ev_view.py` packs ours + his + the calibration into `dist/ev_finder.js` for the page.

## Where the money is, live (market hours, every 5 minutes)

The PM (4 Dec) wants to see during the US session where money is going: each sector and theme against today's open,
the last close and last week's close. `aqev2/money_live.py` does the data; the Triggers > Monitor page shows it.

- **At the build** (`build.py` runs `python aqev2/money_live.py`, no network, about a second): picks the groups and
  writes their reference closes to `dist/money_live_ref.json` (+ `.js`, `window.AQE_MONEY_REF`). Watched: the market
  (S&P 500, Nasdaq 100, Russell 2000 funds), all 11 sector funds ranked as the Summary ranks them (share of stocks
  above their 50-day; top 5 strong, bottom 5 weak), and the 8 strongest and 5 weakest themes by the Summary's score
  (1-month strength + this week's thrust), each followed through its 5 largest members, equal weight. About 77 symbols.
- **While the market is open** the Triggers monitor job on GitHub runs it right after the trigger check:
  `python aqev2/money_live.py --ref aqev2/dist/money_live_ref.json --prev tdata/money_status.json --out tdata/money_status.json`.
  One FMP quote per symbol, 4 a second (about 78 calls, 25-30 seconds). Writes `money_status.json` to branch
  `triggers-data`. Outside market hours it writes nothing. A failure never stops the triggers (`continue-on-error`).
- **What the file says:** a one-sentence headline (where money is going since the open, any turn against the build
  ranking, the S&P 500 on the day); per group the move since the open, on the day and on the week, its rank at the
  close and now; `into` / `out_of` = the 2 sectors and 2 themes up or down the most since the open, only if the move is
  0.5% or more; `changes` = each time a group enters or leaves those lists today. Missing prices: status `PARTIAL` or
  `MISSING` with the reason, and each group says how many of its members were priced.
- Tests: `python -m pytest aqev2/triggers/tests -q` (no network).

## Short-term leadership and rotation (every build)

PM, 17 Dec: the desk ranked Health Care first (the strong-sector test reads the 50-day and a 4-week strength line, a
slow read) while money had moved into technology, chips and cyber security for three days. `aqev2/leadership.py`
(run by `build.py` right after `data.json` is written; no network, about a second) is the fast read beside it.

- **What it measures:** the 11 sector funds and the 96 theme baskets (the Theme leaders tab's own equal-weight index)
  over the last 1, 3 and 5 sessions, close to close, at the last completed US close. `rank_3d` / `rank_5d`: 1 = the
  biggest gain. `leaders_short` = the 3 sectors ranked top on 5 sessions.
- **The longer rank** (`rank_long`, `rank_long_basis`): the desk's strong-sector test order from `data.json`
  `brief.sectors` (the one definition): sectors that pass its first two steps come first, in the test's own order, the
  rest follow by share of stocks above the 50-day. If `data.json` is missing or from another close, the longer rank is
  not read and the file says so (status `PARTIAL`).
- **The rotation rule** (kept simple on purpose):
  - *Moving up* (`rotation: "rising"`) = in the top 3 over 5 sessions but outside the top 3 on the longer rank.
  - *Fading* (`rotation: "fading"`) = in the top 3 on the longer rank but outside the top 5 over 5 sessions.
  - The flag (`rotation.flag`) is on when the sector **first** on the longer rank is fading. A fading second or third is
    named in the sentence but does not raise the flag: on a rough check over 120 sessions, "any of the top 3 fading"
    was on 3 days in 4 and would be noise; "the first is fading" was on about 1 day in 4.
  - `rotation.text` is the plain-English sentence the page shows, e.g. "Money is rotating: Technology leads the last 5
    days (+6.2%), while Health Care, first on the longer rank, is 9th (-0.7%)."
- **Output:** `dist/leadership.json` + `.js` (`window.AQE_LEAD`): `status` OK / PARTIAL / UNAVAILABLE + `reason`,
  `as_of`, `built_at` (SGT), `sectors[]`, `themes[]` (full list), `leaders_short`, `leaders_short_themes`, `rotation`.
  Other sections (Triggers, Dashboard) read these names. Readings only: no decision, no size.
- **On the page:** Where the money is Summary (rotation line under the title, the 11-sector table after the strong
  tests) and Sectors (rotation line under the title; section 3 sectors, section 4 themes with the full list).
- Tests: `python -m pytest aqev2/tests/test_money_leadership.py -q` (no network).

## Mission control on the desk (every build; PM 25 Dec 2026)
The separate Mission control page (10 Dec) is retired; the PM: "Fold it into the desk as planned". Its four parts sit where
the PM agreed on 10 Dec: **Money flow** (Where the money is, `#money-flow`), **Signal engines** (Triggers, `#trig-engines`),
**Committee board** (AIC, `#aic-board`) and the **status strip** at the top of the Dashboard.
- **Builder:** `aqev2/mission/build.py` -> `dist/mission.js` (`window.AQE_MISSION`): sector and watched-group returns, breadth,
  strong-sector checks, leading industries and strength leaders; every trigger level tagged with the module(s) that wrote it;
  each module's measured record. Run by `build.py` after the trigger book. About 220 KB.
- **Live:** no poller of its own. Money flow's "Today, live" reads the money file and Signal engines reads the monitor file
  the Triggers section already loads every minute. The Committee board reads `aic.js` directly, so it is always the latest run
  and keeps the seven cases for every name, skips included. The status strip reads the Dashboard's own sources, so its paper
  book and armed count are the same numbers as the Dashboard's risk and shortlist cards.
- **Rules:** every line, light and size encodes a number (written under each map); the map keeps a night ground in both themes;
  reduced motion stops the animation. A missing file is LOUD on the tab. Readings only: no decision, no size.

## Claude's house view

`dist/house_view.json` (`weeks[monday]`, `days[session]`, `money[session]`) is written by the
`market-brief` skill (`.claude/skills/market-brief/SKILL.md`) on the PM's subscription; no separate
API. The house view replaces the auto text when written. Outlook is one of BULLISH / MILDLY BULLISH
/ NEUTRAL / MILDLY BEARISH / BEARISH.

## Private content

- `dist/cs_view.*` (CS Weekly facts) and `dist/insights.*` (Adhoc insights) are committed by PM decision
  (2026-11-30). The repo is public, so anyone can read them.
- The raw layout capture (screens, saved pages, CSS) behind `design/*.md` stays out of git.

## Design notes

`design/*.md`: layout and colour tokens per module (`_shared/spec.md` holds the palette). Layout
and interaction only; every word, number and chart on the page is AQE's own.
