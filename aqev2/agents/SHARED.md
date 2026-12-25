# AQEv2 — shared memory for every section agent

Read this first, then your section's `MEMORY.md`. Update your section's memory (not this file) at the end of
every piece of work: what changed, which files, which PM decision, what is open. Dated entries, newest last.

## The system
- **AQEv2** = the clean-slate rebuild of AQE (PM, 30 Nov 2026). AQE v1 is retired and frozen in branch
  `archive/aqe-v1`; read it for formulas, never run it. The desk is one static page, `aqev2/dist/index.html`,
  reading data files beside it (`data.js`, `house_view.js`, `cs_view.js`, `insights.js`, `ev_finder.js`,
  `scan.js`). `aqev2/bundle.py` packs page + data into `aqev2/dist/AQEv2.html`.
- **Sections and owners**
  | Section (left rail) | Tabs | Agent |
  |---|---|---|
  | Market read | Summary, Weekly brief, Daily brief, Daily market action, Adhoc insights | `aqev2-market-read` |
  | Where the money is | Summary, Sectors, Industry rank, Theme leaders | `aqev2-where-the-money-is` |
  | Daily Scan | Daily Scan (scan, reason per stock, Top picks = the playbook overlay) | `aqev2-daily-scan` |
  | EV Finder | EV Finder (independent; its own session, branch `claude/ev-finder`) | `aqev2-ev-finder` |
  | Journal | hidden by the PM until he asks for it back | — |
- **Conductor**: the "AQEv2 UI" session owns `main`, the shared plumbing below, merges and publishing.

## Shared plumbing (conductor-owned; change only with the conductor)
| File | What |
|---|---|
| `aqev2/feed.py` | Stock list (NYSE/Nasdaq, mcap ≥ $2B, ETFs/funds out, dropped if no bar in 5 sessions) + daily OHLCV from FMP → `aqev2/data/panel_daily.parquet`, `universe.json`, `feed_status.json` (all gitignored). First pull ~3 years (~15 min), later top-ups. Needs `pyarrow`. |
| `aqev2/build.py` | Builds `dist/data.json` + `data.js` from the AQEv2 feed (trend/breadth/stages via `market_v2.py`), then insights, EV view, the Daily Scan, bundle. |
| `aqev2/market_v2.py` | Trend checks, whole-market breadth, stages (weekly close vs 30-week average) from the price file. |
| `aqev2/bundle.py` | One-file desk `dist/AQEv2.html` (gitignored). |
| `aqev2/server.py` + `run_aqev2.bat` | PM's laptop: "Build data & refresh" button (Aegis journal from GitHub → feed → build). |
| `aqev2/data/theme_baskets.json` | 96 theme baskets + 155 group ETFs. |

## How the PM sees the desk
The pinned artifact **"AQEv2"** (slug `d2abf11c-46a0-4cd4-9bb0-299abeef5cb2`). After ANY desk change: rebuild,
then republish with `publish_files` (index.html, data.js, data.json, house_view.js, cs_view.js, insights.js, mission.js,
ev_finder.js, scan.js, chart_scans.js). Check its read value first (`get_artifact`); pass `shared_live` only if it is not `owner`.
File cards sent in chat are snapshots and do NOT update; the PM does not want new cards or new file names.

## Data access
- FMP: header `apikey: proxy-injected` (the environment injects the key), base `https://financialmodelingprep.com/stable`,
  ≤ 4.5 calls/s (300/min shared). Do NOT trust the screener's `isActivelyTrading` (it marks live names dead).
  Not on the plan: `income-statement-ttm`, `^NDX`.
- FRED: send a plain User-Agent (`aqev2-desk/1.0`); FRED stalls browser-like ones.

## PM rules (never violate)
- **Everything is v2 (PM 30 Nov).** No v1 file, field or wording on the desk: no `aegis/output/` inputs, no Crown macro
  engine, no v1 stage weather, no option walls (no v2 source), no Longlist/Elder focus dots, no v1 Playbook or Model book.
  Trend, breadth, stages: `aqev2/market_v2.py`. If a v2 source does not exist yet, leave the item out; never fall back to v1.
- **Writing rule (PM 30 Nov) for anything the PM reads on the desk:** bottom line first with the call in bold; plain headers; tables for comparisons; say what every number means; no trading shorthand; disagreements as what each side waits for; end with what would change the call. Full text: `.claude/skills/market-brief/SKILL.md`.
- No terminal for the PM; buttons and double-clicks only.
- Plain English, answer first, numbers in sentences; no jargon, codes or "verbal vomit". Executive tone.
- One integrated report: outside sources are inputs, never rival views. One Weather reading.
- A missing source is LOUD (`status` + `reason`), never an empty table.
- Sizing is the PM's (1R = $620, `aegis/plugin/aegis-core/config/aegis_fund.md`). Readings and levels; the PM
  now WANTS recommended Top picks from the Daily Scan (30 Nov) — recommendations, never sizes.
- No outside branding: the product is AQEv2 (never "Valen"). Valen agent/code is decommissioned.
- The repo is public and the PM has ruled that CS Weekly facts and Adhoc insights ARE committed and the pinned
  page MAY be public with everything on it (not copyright).
- Show full lists when asked; never cap at 25.
- **ONE definition of a strong sector (PM 5 Dec 2026):** "All of 1, 2 and 3 are the funnel to find strong. That is the funnel
  top, so that is the definition of strong to be used in downstream assessments." Strong = (1) at least half the sector's
  stocks above their 50-day; (2) the sector fund in a rising trend AND its strength against the S&P 500 rising (4 weeks);
  (3) top 5 of the survivors on breadth. Built once in `market_v2.sector_funnel`, published in `data.json brief.sectors`
  (`strong`, `strong_etfs`, `funnel`, `rows[].strength`). Every section that calls a sector strong reads it (Where the money
  is, Daily Scan chip, Top picks, Entry Scanner gate 2 + `strong_sector`, live money, Triggers UnR watch); none ranks sectors
  on its own. The breadth label for half-or-more-above-the-50-day but not strong is BROAD. An empty list is a valid answer.
- **ONE definition of a strong theme (PM 6 Dec):** the Theme leaders tab's own `leading` flag (basket trending up and in the top 20%
  on 1-month strength). No section cuts its own top N.
- **ONE definition of a strong industry (PM 6 Dec, route b, "agree to rule"):** industries = the stocks' own industry labels
  (3+ stocks). Strong = at least half its stocks above the 50-day AND an average 6-month gain in the top 30% (percentile 70+).
  Built once in `market_v2.industry_funnel` -> `data.json stock_industries` (strong, rows, steps, rule); shown on the Industry
  rank tab and the Where the money is Summary. The Industry rank tab's group funds show where fund money moves; they do NOT
  define a strong industry (half of their 'leading' list are sectors, market slices or the dollar). FMP serves no fund holdings.
- Before shipping a page change: `node --check` every inline script of index.html, open it in a browser
  (Playwright pre-installed), then republish. Commits end with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Work on your own branch; the conductor merges to `main`.
- 2026-12-09 — PM STANDING PROCEDURE, BEFORE ANY ENTRY (paper or real). PM's words: "Before any entry, check what the market is doing for the day, including where money is flowing. This is intraday" and "Total risk and today's taken risk, where is it sector or segment exposed. This is to prevent over trading". Show, intraday, beside the size:
  1. Market today: SPY / QQQ / IWM / RSP % change; the S&P 500 against its 50- and 200-day and the house-view lines; money flow = the 11 SPDR sector funds ranked by today's % change (leaders and laggards); breadth = RSP vs SPY and IWM vs SPY.
  2. Risk: total open risk ($ and R on the 1R of $620), risk taken TODAY (this US session), and exposure by sector and by industry (sum of risk), including the new entry.
  Also standing (PM 8 Dec): no volume confirmation (the time-of-day prorated pace under the set-up's multiple) means max ½R ($310) on the entry. Readings and arithmetic only: the PM sets no caps yet, AQE sets none.
- **ONE definition of fear and greed (PM 9 Dec 2026, via the Dashboard):** the desk's own 0-100 gauge, no outside index. Built once in
  `aqev2/fear_greed.py` -> `dist/fear_greed.js` (window.AQE_FG). Six inputs, each scored 0-100 by where today's value sits in its own
  one-year range (252 sessions; 0 = the year's most fearful reading): VIX against its 50-day (reversed); SPY against its 125-day;
  breadth (average of the % of AQEv2 stocks above the 50-day and new highs less new lows); RSP less SPY, HYG less IEF and SPY less IEF
  over 20 sessions. Gauge = the average of the inputs read; a missing input is LOUD ("k of 6 inputs"). Bands: 0-24 Extreme fear,
  25-44 Fear, 45-55 Neutral, 56-75 Greed, 76-100 Extreme greed. The Dashboard re-scores the five price inputs live with the same
  formula and the builder's reference numbers; breadth stays at the close. VIX words (same file): under 15 calm, 15-20 normal,
  20-30 nervous, 30+ fearful. Any section that shows fear and greed or a VIX word reads this; none builds its own.
- 2026-12-10 — PM STANDING RULE ON MERGES: "stop asking me for merges unless it's a new feature; daily data update is normal". The conductor merges daily data and run PRs (build outputs, house view, AIC runs, archives, memory notes, small fixes to existing behaviour) without asking, then resets the working branch to main. Ask the PM only for a PR that adds a new feature, a new tab or module, or changes how a reading is computed; anything touching `aegis/` still needs the PM's word.
