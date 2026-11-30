# VALEN dashboard: handover (2026-11-30)

Branch: `claude/youthful-dirac-uhh8oy` (TongIncomeWheel/AQE). Everything below is committed and pushed there.

## 1. The goal (PM's words, condensed)

Replicate the **look, feel and features** of Valen's VIV dashboard (valensontrades.com) so it can be
integrated into AEGIS/AQE once that is rebuilt. Single user, so the backend does not need to match;
the **UI/UX** does. The page must load **here in Claude or in Claude Chat** (artifact), with its source in
its **own GitHub folder**. **No Google Drive.**

In scope: **Theme Leaders, Industry Rank, Playbook, Model Book (without mentor mode), Journal** (for future
trade management). Out of scope: Notebook, Members section.

**Deadline pressure:** the PM's Valen subscription is about to end. Capturing his members-area screens
is the urgent part.

## 2. What is built (v1, running on AQE's own data)

**Live page:** VALEN Market Desk, https://claude.ai/artifact/T1rE7gtB34MyBJEhnppuiq
(artifact slug `d2abf11c-46a0-4cd4-9bb0-299abeef5cb2`, version `1796003885-3f29`, private to the PM).
Republish with `publish_files` (files `index.html` + `data.json`, slug + base_version); call `list_files` first.

| File | Role |
|---|---|
| `valen_ui/dist/index.html` | The whole page. Six hash-routed tabs: `#weather #themes #industry #playbook #model-book #journal`. Reads only `data.json`. No libraries. Light/dark via `light-dark()`. |
| `valen_ui/dist/data.json` | Built data (~660 KB). Snapshot of the 2026-11-28 run, prices to 2026-11-27. |
| `valen_ui/build.py` | Builds `data.json`. Reuses `src.valen.themes.compute_theme_block` / `compute_group_block`; adds only per-member leader rows and Model Book chart bars. A missing source sets that tab to `UNAVAILABLE` + reason (loud, never empty). |
| `valen_ui/build_valen_ui.bat` | Double-click rebuild (the PM uses no terminal). |
| `valen_ui/README.md` | Tab-by-tab source map. |

Sources read by `build.py`: `aegis/output/aqe_valen_dashboard.json`, `aegis/output/aqe_daily_export.json`,
`data/panel_daily.parquet`, `aegis/data/persistent/aegis_trade_journal_ARCHIVE_master.json`,
`aegis/data/journal/aegis_journal_*.json`, and `one_r_usd` from `aegis/plugin/aegis-core/config/aegis_fund.md` ($620).

Tabs as built:
- **Weather**: stance chip + "n of 8 checks" score card (Trend on QQQ ×3, whole-market breadth ×4, last 5 trades net
  positive), with a "Show what's behind it" expander. Also breadth bars with a 50 marker, index trend, then-and-now,
  SPY gamma, what would change the reading, caveats. The handbook's sizing line is labelled as quoted doctrine.
- **Theme Leaders**: 96 baskets with 1D/1W/1M/3M heat cells (blue = money in, pink = out), RS 1M, thrust, flag,
  % above 50d. Click a row for its members, split at $500M/day, with dots: focus (strong + on Longlist and Elder),
  strong (above the 50d and 150d), mediocre (between them), weak (below both). Search, sector filter, leading-only toggle.
- **Industry Rank**: 154 group ETFs. A thrust-vs-RS-1M map, the leading / fresh-surge / cooling lists, and a ranked
  table with universe buttons.
- **Playbook**: six layers with today's live answer, a position-size calculator (arithmetic only; 1R defaults to $620),
  valid-bracket entries with a "Size it" button, the funnel, and a searchable no-buy list.
- **Model Book**: 21 non-FAILED setup grades shown as cards: candlestick chart with pivot/stop lines, checklist,
  and a notes box (localStorage).
- **Journal**: 34 closed trades (archive + journal files, de-duplicated on `TICKER-exitdate`). Win rate, average
  win/loss, profit factor, cumulative and monthly P&L, closed-trade table, open options, and a new-entry form
  (localStorage + Copy as JSON).

Verified: headless Chromium at 1280 and 400 px, no page errors, no horizontal scroll on any tab.

Also on this branch: `src/valen/explain.py` now states a negative ATR-from-50-day multiple as "below"
(the old artifact said "sits -1.88 ATRs above"). Test: `tests/test_valen.py::test_extension_sentence_says_below_when_the_multiple_is_negative`.
`build.py` also patches that wording in pre-fix artifacts. VALEN tests: 330 passed (after `pip install pyarrow streamlit`).

## 3. What is NOT done

1. **Matching Valen's actual look.** v1's layout follows his public `/playbook` page only (six layers,
   Green/Yellow/Amber/Orange/Red score bands, blue-in/pink-out, strong/mediocre/weak/focus dots,
   Thrust % / 1M RS % / Off 52W % columns, dark/light). His members screens have **not been seen**.
   Nothing was copied from his text, charts or branding; keep it that way (layout and interaction only).
2. **Capture of his members area** (the urgent step); see section 4.
3. **Nightly refresh.** `data.json` is a snapshot. Next: call `valen_ui/build.py` from the daily orchestrator after
   Step 6i (wrapped like Crown/QS so it can never take the export down), then republish the artifact.
4. Optional: Weather score bands are our 8 checks + stance word, not Valen's 0-10 scale. Don't invent his bands
   onto our count without PM sign-off.
5. Note for the PM: "Cooling" (resting leaders) can overlap "Leading". That is `compute_group_block`'s own definition.

## 4. Remote Control: where it stands, and the next step

- The PM's desktop app has Remote Control on, "Let your phone and claude.ai start sessions here" on,
  and **Valen Dashboard** pinned (`C:\Users\ashtz\OneDrive\Documents\Valen Dashboard`, computer **AT-Laptop**).
- From a **cloud** session, `list_computer_folders` shows all AT-Laptop folders as `not_available` (the laptop doesn't
  offer them to cloud sessions; the probable cause is the Windows app version, unconfirmed). So a cloud session
  **cannot attach** it.
- **What works:** start a NEW session that RUNS ON the laptop: claude.ai/code → New session → environment
  **AT-Laptop → Valen Dashboard**. Claude in Chrome must be installed and logged into valensontrades.com.

Paste this as that session's first message:

```
Open https://www.valensontrades.com in my Chrome (I'm logged in) using Claude in Chrome. Work through these modules only: Theme Leaders, Industry Rank, Playbook, Model Book (skip mentor mode), Journal. Skip Notebook and Members.

For each module:
1. Save the full page with its styling (Ctrl+S, "Webpage, Complete") into a subfolder named after the module.
2. Take full-page screenshots in Dark and Light mode, and of every tab, sort, filter, expanded row, tooltip and legend.
3. Write spec.md in that subfolder covering: layout; every column with its exact header; colour meanings (including hex values from the saved CSS); fonts; badges and dots; how sorting and filtering work; and what happens on click.

Then copy everything into the GitHub repo TongIncomeWheel/AQE, on branch claude/youthful-dirac-uhh8oy, under valen_ui/reference/<module>/, and push.

Do not trade, change settings or post anything on the site. Read and capture only.
```

## 5. After the capture lands (for the next session)

1. `git fetch origin claude/youthful-dirac-uhh8oy` and read `valen_ui/reference/*/spec.md` + screenshots.
2. Restyle each tab of `valen_ui/dist/index.html` to his layout, columns, colours and interactions, keeping AQE's
   data and wording. Add any missing columns to `build.py` from fields AQE already computes. Never fabricate a field.
3. Re-run `python valen_ui/build.py`, re-check at 1280/400 px, commit, and republish the artifact (same slug).
4. Then wire the nightly refresh (section 3, item 3).

## 6. Rules to keep (from CLAUDE.md)

No terminal for the PM (use .bat or in-app buttons). AQE makes no decisions and no sizing; readings and levels only.
A failed fetch is loud, never silently empty. SGT timestamps. Don't cap lists at 25. Never commit `.env`.
Stage files explicitly (never `git add .`).

**Housekeeping:** the container also has uncommitted pipeline files (`data/universe.txt`, `data/sector_map.json`,
two `data/earnings_*.json`, four `output/*.json`) that pre-date this work. They were deliberately not committed;
the stop hook keeps flagging them. Commit them only if the PM asks ("commit the data snapshot").
