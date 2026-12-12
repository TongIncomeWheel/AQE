# AQEv2

AQEv2 is the clean-slate rebuild of AQE, to the PM's new specs. Today it is one thing: **the desk**
(`aqev2/`), a single static page that reads one data file. It grows from here, one module at a time.

**AQE v1 is retired (2026-11-30).** Its full code, workflows and docs are frozen in branch
`archive/aqe-v1` (commit `f152a78`). Read it for reference; never run it, never merge it back.
v1's automations are off: GitHub workflows removed from `main`, the Claude scheduled task
"AQE daily pipeline trigger (05:35 SGT)" disabled. The HF Space (`AQE-Aegis/aqe`) must be paused by the PM in HF settings.

This repo also holds the **Aegis PMA desk** (`aegis/`). AQEv2 and Aegis are one project; leave
`aegis/` as it is unless the PM asks. The desk reads Aegis files (trade journal, fund config).

## Layout

| Path | What |
|---|---|
| `aqev2/` | The desk: `dist/index.html` (the page), `build.py` + `market_v2.py brief.py week.py weather_one.py cockpit.py house_view.py` (builders), `engine/` (theme + group ranking), `server.py` (laptop button), `data/theme_baskets.json`, `dist/archive/` (one snapshot per session), `dist/house_view.json` (Claude's notes). Details: `aqev2/README.md` |
| `aqev2/daily_scan/` | The Daily Scan module: scan, frozen odds ladder, Top picks, review pack, archive. Runs inside the Build button; `aqev2/run_daily_scan.bat` reruns it. Details: `aqev2/daily_scan/README.md` |
| `aqev2/chart_scans/` | **TrendScan** (PM 3 Dec: renamed from "Chart scans" because it holds weekly and daily scans; folder and data names unchanged). Chart scans (weekly): 15 chart, strength and valuation scans with drawn levels, each with its measured past record (`odds.json`), filters by sector/theme/industry. Runs inside the Build button when due (Friday's close); `aqev2/run_weekly_scan.bat` reruns it. Details: `aqev2/chart_scans/README.md` |
| `aqev2/sector_query.py` | Sector drill-down (Where the money is): every stock in each SPDR sector fund, what drives it (largest weights), week's movers, industries inside it, each name's trend and its 8 trend-template checks (the Daily Scan's trend-template filter reads these). Runs every build |
| `aqev2/stage_weather.py` | Stage weather (Market read): v1's stage analysis rebuilt on v2. Market (SPY/QQQ/IWM stage, change in progress, strength vs S&P, distribution days 4-in-25 line), stage breadth across ~1,950 stocks now vs 1 and 4 weeks (Confirms / Narrowing / Improving underneath), 11 sectors, this week's stage changes, held names. ONE stage rule for the desk: `market_v2.stage_arrays`. Runs every build |
| `.claude/skills/market-brief/` | Writes the daily/weekly house view + money write-up into `dist/house_view.json` |
| `.claude/skills/adhoc-insight/` | Turns a guru update the PM drops in chat into an Adhoc insights entry (`dist/insights.json`) |
| `aqev2/aic/` | The AIC module: packet, voice cards, contracts, tally, run helper, archive. Details: `aqev2/aic/README.md` |
| `aqev2/triggers/` | **Triggers** (PM 3 Dec): trigger book from six sources (`book.py`), the Trigger terminal at the top of the Monitor (triggers, execution review, levels, impact radius from `radius.py`), 30-minute monitor (`monitor.py`, run by `.github/workflows/triggers-monitor.yml`, results to branch `triggers-data`), tests, README. Details: `aqev2/triggers/README.md` |
| `aqev2/pilot/` | **Two-week pilot** (PM, 10-23 Dec 2026, while travelling): `watch.py` builds the day's pilot watch list (strong-sector RS leaders, strong-sector module names, Gaming / Ad Tech / Cyber special watch), arms it with the shortlist headlessly, and writes the daily pilot log (`log/`). `RUNBOOK.md` is the routine a scheduled session runs each weekday morning SGT |
| `aegis/` | Aegis PMA desk (committee, journal, fund config). Not AQEv2 code |

## Section agents (PM, 30 Nov 2026)
Each desk section has its own agent and durable memory. Read `aqev2/agents/SHARED.md`, then the section's memory:
| Section | Agent (`.claude/agents/`) | Memory |
|---|---|---|
| Market read | `aqev2-market-read` | `aqev2/agents/market_read/MEMORY.md` |
| Where the money is | `aqev2-where-the-money-is` | `aqev2/agents/where_the_money_is/MEMORY.md` |
| Daily Scan (scan, reason lines, Top picks, Playbook funnel, Entry Scanner, TrendScan, Today's shortlist) | `aqev2-daily-scan` | `aqev2/agents/daily_scan/MEMORY.md` |
| AIC (AI Committee: 7 voices + QA review the Daily Scan Main/Watch and Entry Scanner set-up names; tally by code; CIO write-up; on demand, "run the AIC") | `aqev2-aic` (skill `.claude/skills/aic`) | `aqev2/agents/aic/MEMORY.md` |
| Dashboard (first in the rail, the landing route `#dashboard`: market, money, held positions Paper/Real, open risk, shortlist and alerts, key levels, news and macro, AIC in one line) | `aqev2-dashboard` | `aqev2/agents/dashboard/MEMORY.md` |
| Triggers (levels from the Daily Scan, Entry Scanner, today's shortlist, TrendScan, Market read and AIC; 30-minute monitor on GitHub; Trigger book / Market triggers / Log) | `aqev2-triggers` | `aqev2/agents/triggers/MEMORY.md` |
| EV Finder (independent) | `aqev2-ev-finder` (own session, branch `claude/ev-finder`) | `aqev2/agents/ev_finder/MEMORY.md` |
Update the section memory at the end of every piece of work.

## PM rules (never violate)

- **No terminal for the PM.** Everything is a button or a double-click (`.bat`).
- **Plain English, answer first.** Summaries are sentences built from the numbers ("8 of 16 signals
  are good"), never codes, labels or jargon. Final assessment first, then the evidence.
- **One integrated report.** Outside sources are inputs to one call, never rival views. ONE Weather reading.
- **Intelligence, not data dumps.** A mechanical view built from the numbers, with Claude's house view on top.
- **Everything on the desk is v2 (PM, 30 Nov).** Nothing reads v1 files (`aegis/output/`); v1 code is reference only.
  Trend, breadth and stages come from `aqev2/market_v2.py` on the AQEv2 price file. The desk reads one Aegis
  input: the PM's trade journal.
- **Setups belong on the Daily Scan**, not in the briefs.
- **AQE makes no decisions and sets no size.** Readings and levels only. Any calculator is arithmetic
  on the PM's own 1R ($620, `aegis/plugin/aegis-core/config/aegis_fund.md` → `one_r_usd`).
- **A missing source is LOUD**: `status` + `reason`, never an empty table that reads as "nothing today".
- **No outside branding.** The product is AQEv2. Layout ideas may come from elsewhere; every word,
  number and chart is ours. Palette: `aqev2/design/_shared/spec.md`.
- **Singapore time** (`ZoneInfo("Asia/Singapore")`); data is US close-of-day.
- **Show the full list** when asked for a list; never cap at 25.
- **FMP key** lives in `.env` (gitignored) or the `FMP_API_KEY` secret. Never commit or print it.
- **The repo is public.** The CS Weekly facts (`aqev2/dist/cs_view.*`) and the Adhoc insights (`aqev2/dist/insights.*`) ARE committed by PM decision (2026-11-30: private content, not under copyright). The raw layout capture stays out of git.

## Before shipping a page change

1. Extract every `<script>` block from `aqev2/dist/index.html` and run `node --check` on it (one stray
   apostrophe in a single-quoted JS string blanks the whole page).
2. Open the page in a browser (Playwright is pre-installed in cloud sessions) and look at it.
3. `git add` only the files you touched; never `git add .` without checking what is staged.

## Next builds (agreed direction; plan with the PM before building)

1. **v2 data feed**: done (30 Nov). Prices from FMP into `aqev2/data/panel_daily.parquet`; weather, breadth and
   stages computed from it (`aqev2/market_v2.py`). Still to add: options data for put/call walls, if wanted.
2. **Committee verdicts** on the desk (ADVANCE / HOLD / SKIP with conditions; "skip" was "pass" before 12 Dec).
3. **Held book** (positions, stop and distance, first target, stage, exit line) beside the **Journal**.
4. **Playbook (six-gate funnel) and Entry Scanner on the AQEv2 scan** (PM, 1 Dec; built by the Daily Scan agent).
   The Entry Scanner shows which AQEv2 names are forming an entry pattern (tight coil, high tight flag, undercut-and-
   rally, episodic pivot) on their charts; it carries no odds of its own: the odds are the scan's. Never "Model book".
5. **Testing scenarios** module (scope to be set with the PM).
6. Nightly build + republish of the pinned desk artifact (slug `d2abf11c-46a0-4cd4-9bb0-299abeef5cb2`).
