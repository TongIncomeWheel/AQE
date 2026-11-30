# VALEN Market Desk: cloud migration pack (2026-11-30)

Read this first in the cloud session. It replaces the laptop session's memory: everything the next
session needs to carry the desk forward is here or linked from here.

## 0. Why we are moving it

1. **Merge** the desk with the rest of the AQE cloud work (one repo, one `main`).
2. **Make it the front end of the Daily PMA desk**: the Valen weather voice, the Playbook, the
   committee's output, and the rebuilt AQE testing scenarios all read on this page.
3. **Bring the held book and the journal in**: live positions, stops, P&L history in the same page.

The page stays what it is today: one static `index.html` that reads one `data.json`. New things join
as new keys in `data.json` and new modules in the page; they never change how the page loads.

## 1. Where it is

| What | Where |
|---|---|
| Code | `valen_ui/` on branch `claude/youthful-dirac-uhh8oy` (TongIncomeWheel/AQE). 24 commits ahead of `main`; `main` has moved by one data-only commit (voice packets 2026-11-28), so a rebase or merge is clean. |
| Live page (PM's reading copy) | Pinned artifact "VALEN Market Desk", https://claude.ai/artifact/T1rE7gtB34MyBJEhnppuiq (slug `d2abf11c-46a0-4cd4-9bb0-299abeef5cb2`, private to the PM). Republish with `publish_files`: `index.html`, `data.js`, `data.json`, `house_view.js` (plus `cs_view.js` only from the PM's laptop). |
| House-view writing skill | `.claude/skills/market-brief/SKILL.md` (force-added: `.claude/skills` is gitignored, use `git add -f`). |
| Older handover (v1 build, Valen capture) | `valen_ui/HANDOVER.md`, `valen_ui/README.md`, `valen_ui/reference/*.md` |

## 2. What the page has today

Left rail, top to bottom:

| Group | Module | Hash | What it shows |
|---|---|---|---|
| Market read | Summary | `#summary` (default) | The call (Outlook rating + headline + why), 30-second read, sharp turns since the weekly brief, Key indexes (S&P 500, QQQ, IWM cards; US100 cash card says it is not on the FMP Starter plan, ^NDX answers 402), "Where the macro read is" (Technical market read = the Valen trend/extension read + SPY put/call walls and flip; Crown macro read beside it), tiles: Weather, Where the money is headline, next releases |
| | Weekly brief | `#weekly` | 1 30-second read · 2 Risks not priced · 3 Levels (S&P 20/50/100/200-day, SPY put/call walls + flip, Crown headlines) · the week in numbers · 04 scorecard · 05 sentiment · 06 breadth · 07 technicals · 08 multi-asset · 09 week ahead. Week picker. |
| | Daily brief | `#daily` | The macro read for a chosen day: 1 Weather today (one 16-signal reading, ✓ holding left / ✗ not holding right per section) · 2 Against the weekly brief (table) · the day in numbers · 3 Next sessions |
| | Daily market action | `#action` | What moved that day: market action table, sectors best → worst, theme movers; leadership (leading groups + fresh surge as header lines, leading themes table). Shares the day picker with Daily brief. |
| Where the money is | Summary | `#money` | Claude's write-up + top/bottom tables: sectors 5/5, industry groups 10/10, themes 10/10 |
| | Sectors / Industry rank / Theme leaders | `#sectors #industry #themes` | Tables plus lollipop charts with a Strongest / Weakest toggle |
| Playbook & model book | Playbook / Model book | `#playbook #model-book` | **v1, due a rebuild** (section 6) |
| Journal | Journal | `#journal` | Closed Aegis trades from the trade journal: win rate, average win/loss, profit factor, cumulative and monthly P&L, new-entry form (browser only) |

## 3. How the data is built

```
GitHub main (AQE nightly outputs)            FMP (prices, quotes, calendar)
  aegis/output/aqe_valen_dashboard.json        data/panel_daily.parquet (not in git; rebuilt from FMP)
  aegis/output/aqe_daily_export.json
  aegis/output/aqe_crown_macro.json
  aegis/output/aqe_stage_weather.json
  aegis/output/macro_scenarios.json
  aegis/output/aqe_sector_map.json
  aegis/data/persistent/aegis_trade_journal_ARCHIVE_master.json
  aegis/data/journal/*.json
                 \                         /
                  valen_ui/build.py  ->  valen_ui/dist/data.json + data.js
                       |  brief.py (Market Brief: scorecard, breadth, multi-asset, calendar, levels)
                       |  week.py (one snapshot per session -> dist/archive/<date>.json; weekly + daily views)
                       |  weather_one.py (the ONE Weather reading: VALEN checks + brief confirmation checks)
                       |  cockpit.py (latest session vs its week's weekly brief: compare, sharp turns, exec_auto)
                       |  house_view.py (validates dist/house_view.json -> house_view.js: Claude's written notes)
                       v
                  valen_ui/dist/index.html (no libraries; reads data.js, falls back to data.json)
```

- `valen_ui/server.py` (laptop only today): 127.0.0.1:8765, a "Build data & refresh" button that
  downloads the GitHub files into `valen_ui/.inputs/`, refreshes prices with AQE's panel builder,
  then runs `build.py` with `VALEN_INPUT_ROOT=valen_ui/.inputs`.
- Manual build from the repo root:
  `VALEN_INPUT_ROOT="$PWD/valen_ui/.inputs" PYTHONIOENCODING=utf-8 python valen_ui/build.py`
  (without `VALEN_INPUT_ROOT` it reads the copies in the checkout, which in the cloud is the same thing).
- `data.json` top-level keys: `meta`, `brief`, `week` (current/previous, each `weekly` snapshot +
  `days`), `cockpit`, `weather_one`, `weather` (incl. `gex`), `themes`, `industry`, `playbook`,
  `model_book`, `journal`. Every section carries `status` (`OK` / `UNAVAILABLE` / `PARTIAL`) and a
  `reason`: **a missing source is loud, never an empty table** (AQE rule).
- Claude's own writing lives in `dist/house_view.json` (`weeks[monday]`, `days[session]`,
  `money[session]`), written by the market-brief skill on the PM's subscription. **No separate API.**
  Required per week/day: `for_session, written_at, headline, outlook, outlook_why, exec`. Outlook is one of
  BULLISH / MILDLY BULLISH / NEUTRAL / MILDLY BEARISH / BEARISH.

## 4. What does not travel (and what to do about it)

| Item | Why it stays local | In the cloud |
|---|---|---|
| FMP key (`.env` / `FMP.env`) | secret, never committed, never logged | set `FMP_API_KEY` as a cloud environment secret (same name as the HF/GitHub secrets) |
| `data/panel_daily.parquet` | large, not in git | rebuilt by AQE's panel builder with the key; brief sections show UNAVAILABLE until then |
| `dist/cs_view.json` / `cs_view.js` | facts from the PM's paid CS Weekly PDF; gitignored | none. The page loads `cs_view.js` only if present; CS facts are inputs to our one report, never a second view. Keep it out of git. |
| `reference/` screenshots, saved pages, CSS | Valen's material; gitignored (specs `*.md` are in git) | layout notes in `reference/*/spec.md` are enough. Never copy his text, charts or branding. |
| `valen_ui/.inputs/` | a download cache | recreated by the build |

## 5. House rules (the PM's, non-negotiable)

- **Valen colours only.** Same palette and look as Valen's VIV app (tokens in `reference/_shared/spec.md`).
- **Plain English, no jargon.** Summaries are sentences built from the numbers ("8 of 16 signals are
  good"), never codes, never "flat no lean". The final assessment comes first, then the numbers.
- **One integrated report.** No "Valen vs CS" or "AQE vs CS" views; outside sources are inputs. One
  Weather reading, not two.
- **Intelligence, not data dumps.** A mechanical view (built from the numbers) plus Claude's house view
  on top; the house view replaces the auto text when written.
- **Setups belong in the Model book**, not in the briefs.
- **AQE makes no decision and sets no size.** Readings and levels only; the calculator is arithmetic on
  the PM's own 1R ($620, `aegis/plugin/aegis-core/config/aegis_fund.md`).
- **No terminal for the PM.** Everything is a button or a double-click.
- **Check before shipping:** extract every `<script>` block and run `node --check`; one stray apostrophe
  in a single-quoted JS string blanks the whole page. Then look at it in a browser.
- Commits end with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## 6. Integration plan (the three goals)

### 6.1 Merge into AQE main
1. `git fetch origin && git rebase origin/main` on `claude/youthful-dirac-uhh8oy` (one data-only commit to absorb).
2. Run `pytest -q` (the repo rule before anything reaches `main`) and a desk build; open a PR to `main`.
3. Nightly: call `valen_ui/build.py` from the daily orchestrator after Step 6i (wrapped like Crown/QS so a
   desk failure can never take the export down), commit `dist/data.json`, `data.js`, the new
   `dist/archive/<date>.json`, then republish the artifact.

### 6.2 Front end of the Daily PMA desk
What already exists in the repo and where it would show:

| PMA piece | Source in the repo | Where on the desk |
|---|---|---|
| Valen weather voice | `aegis/plugin/aegis-voices/skills/weather-valen`, artifact `aqe_valen_dashboard.json` | already the base of Weather today; keep ONE reading (`weather_one.py`) |
| Crown weather voice | `aegis/plugin/aegis-voices/skills/weather-crown`, `aqe_crown_macro.json` | Weekly brief Levels (gamma walls, Crown headlines); candidate for Summary tile |
| Market frame | `aegis/plugin/aegis-core/skills/pma/stages/S2_market_frame.md` | should read the same Weather + Outlook the desk shows, so the committee and the page agree |
| Committee verdicts / brief | `aegis-core` committee-desk, brief-writer outputs (`aegis/output/`) | new Market read or Playbook module: today's verdict table (ADVANCE / HOLD / PASS with conditions) |
| Playbook | desk `#playbook` (v1) | rebuild: six layers as a short checklist, each with a one-line answer and a link to its module (no repeated tables); layer 1 uses the one Weather reading; "Setups today" moves here from the Model book; keep the size calculator and no-buy list |
| Model book | desk `#model-book` (v1 = live setup gallery) | rebuild as the PM's own library like Valen's "Your Book": add-entry form, per-setup checklist with stars, "Pull from grader" from `src/valen/setups.py`, before/after charts, thesis + lesson, filters by setup / grade / outcome; closed Journal trades offered as starting entries. Spec: `reference/model_book/spec.md` |
| AQE testing scenarios (to be rebuilt) | to be decided in the cloud session | its own module under Playbook, reading a new `data.json` key with status + reason |

### 6.3 Held book and journal
- Live positions: `held_positions` + `held_positions_status` in `aqe_daily_export.json`; hedge view
  `src/analyzer/held_book.py`; committee held-book stage `aegis/plugin/aegis-core/skills/pma/stages/S3H_held_book.md`.
- Journal: PTJ files `aegis/data/journal/aegis_journal_*.json` + `aegis/data/persistent/aegis_trade_journal_ARCHIVE_master.json`
  (already read by `build_journal()` in `build.py`).
- Proposed module: **Held book** (positions, stop, distance to stop, first target, U&R status, stage,
  committee exit line, beta-adjusted exposure) beside **Journal** (closed trades, stats, and later the
  Model book link: each closed trade can become a book entry). `held_positions_status` other than `live`
  must show a loud warning, never an empty table.

## 7. Open items carried over
- Playbook and Model book rebuild (6.2), PM said yes in principle; order not yet chosen.
- Nightly automation + artifact republish (6.1 step 3).
- House view is written per session by the market-brief skill; the 2026-11-30 week and 2026-11-27 day
  notes and the 27 Nov money write-up are in `dist/house_view.json`.
- `valen_ui/HANDOVER.md` section 3 (older) still lists v1 gaps; this file supersedes it where they differ.

## 8. Kick-off prompt for the cloud session

> Read `valen_ui/CLOUD_MIGRATION.md` in TongIncomeWheel/AQE on branch `claude/youthful-dirac-uhh8oy`
> and follow its house rules. Rebase the branch on `main`, run the tests and a desk build (FMP_API_KEY
> is a secret in this environment), and open a PR. Then plan the Daily PMA desk integration in
> section 6: committee verdicts, Playbook rebuild, Model book rebuild, testing scenarios, held book +
> journal. Show me the plan before building.
