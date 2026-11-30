# AQEv2: the desk

One static page (`dist/index.html`) that reads one data file (`dist/data.json`, or `dist/data.js`
when opened straight from the folder). New features join as new keys in `data.json` and new modules
in the page; they never change how the page loads.

## What the page has today

| Group | Module | What it shows |
|---|---|---|
| Market read | Summary | The call (Outlook + headline + why), 30-second read, sharp turns since the weekly brief, key indexes, the technical and macro read, tiles |
| | Weekly brief | 30-second read, risks not priced, levels, the week in numbers, scorecard, sentiment, breadth, technicals, multi-asset, week ahead |
| | Daily brief | ONE Weather reading for the day (16 checks), against the weekly brief, the day in numbers, next sessions |
| | Daily market action | What moved: market action, sectors best to worst, theme movers, leadership |
| Where the money is | Summary, Sectors, Industry rank, Theme leaders | Claude's write-up plus top/bottom tables and charts |
| Playbook & model book | Playbook, Model book | v1 of each, due a rebuild |
| Journal | Journal | Closed Aegis trades: win rate, average win/loss, profit factor, cumulative and monthly P&L |

## How the data is built

```
aegis/output/*.json (frozen AQE v1 outputs, last run 2026-11-28)   aqev2/data/panel_daily.parquet (prices)
aegis/data/journal/*.json + persistent ARCHIVE (trade journal)     aqev2/data/theme_baskets.json (96 themes, 116 groups)
                     \                                               /
                      aqev2/build.py  ->  aqev2/dist/data.json + data.js
                        brief.py        Market Brief: scorecard, breadth, multi-asset, calendar, levels
                        week.py         one snapshot per session -> dist/archive/<date>.json
                        weather_one.py  the ONE Weather reading (16 checks, one count, one word)
                        cockpit.py      latest session vs its week's weekly brief
                        house_view.py   validates dist/house_view.json (Claude's notes) -> house_view.js
                        engine/         theme + industry-group ranking
```

Every section carries `status` (`OK` / `UNAVAILABLE` / `PARTIAL`) and a `reason`. **A missing source
is loud, never an empty table.**

**Data gap to close next:** AQE v1 is switched off (archived in branch `archive/aqe-v1`). The desk
reads v1's last outputs in `aegis/output/` (28 Nov 2026) and the price file, and both are now
frozen. The v2 data feed (prices from FMP, weather, export) is the first thing to build.

## Running it

- **Laptop:** double-click `aqev2/run_aqev2.bat`. It starts a small server on http://127.0.0.1:8765/
  with a **Build data & refresh** button: (1) pulls the latest files from GitHub `main` into
  `aqev2/.inputs/`, (2) prices (v2 feed not built yet, so this step says *skipped*), (3) runs
  `build.py`, (4) reloads the page.
- **Without the server:** double-click `dist/index.html`; it shows the last built data.
- `aqev2/build_aqev2.bat` rebuilds `data.json` from the files in the checkout.

## Claude's house view

`dist/house_view.json` (`weeks[monday]`, `days[session]`, `money[session]`) is written by the
`market-brief` skill (`.claude/skills/market-brief/SKILL.md`) on the PM's subscription; no separate
API. The house view replaces the auto text when written. Outlook is one of BULLISH / MILDLY BULLISH
/ NEUTRAL / MILDLY BEARISH / BEARISH.

## Private files (never in git; the repo is public)

- `dist/cs_view.json`, `dist/cs_view.js`: facts from the PM's paid CS Weekly PDF.
- The raw layout capture (screens, saved pages, CSS) behind `design/*.md`. Only the written specs are tracked.

## Design notes

`design/*.md`: layout and colour tokens per module (`_shared/spec.md` holds the palette). Layout
and interaction only; every word, number and chart on the page is AQE's own.
