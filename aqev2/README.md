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
