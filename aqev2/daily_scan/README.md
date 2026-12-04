# Daily Scan module

The AQEv2 Daily Scan and its Top picks. Shown on the desk under **Daily Scan → Daily Scan, Entry Scanner**.
Readings and recommendations only: AQE makes no decision and sets no size.

| File | What |
|---|---|
| `scan.py` | The scan. `python aqev2/daily_scan/scan.py [YYYY-MM-DD]` (default: latest session in the price file). Writes `aqev2/dist/scan.json` + `scan.js` (the page) and `archive/<date>.json` (the record) |
| `scan_spec.py` | Frozen rules and the 12-rank odds ladder (PM-approved 30 Nov 2026). Never tuned between yearly re-measures |
| `aqe_fields.py` | The three AQE scores, bullish divergence count and 30-week slope, ported verbatim from v1 |
| `picks.py` | Top picks: market backdrop from breadth (washout / mixed / constructive), applied to the ladder only where it held every year; a pick's chance of +15% must beat its chance of −10%; themes and EV Finder shown as context |
| `playbook.py` | The entry overlay (PM 30 Nov): entry rules from the review, levels per Main-list name (skip above, better below, optional limit, 1R stop, +15% and 2R lines, set-up check), sector and theme strength per name, and where the last 5 scans' signals stand |
| `pack/` | Source pack from the AQE Backtest and Scoring Review (spec, odds, reference scan, 18 Nov sample), the acceptance test, and `backdrop_odds.json` (Top picks research) |
| `research/backdrop_odds.py` | Rebuilds `pack/backdrop_odds.json` from the price file (~10 minutes) |
| `archive/` | One scan per session |
| `research/track_ranges.py` | Normal-luck ranges for the track record's verdict, from runs of consecutive scan days in our own history -> `pack/track_ranges.json` (about a minute; re-run when the ladder is re-measured). Its split-history check: 74% |
| `research/track_verdict_check.py` | Checks for the verdict: same input same output, too early under 10 closed windows, in line / worse on made-up records, the split-history figure |
| `track.py` | **Live track record** (PM 2 Dec 2026): every archived scan (Main + Watch + Top picks) measured like the backtest (next open, 20 sessions, +15% / -10%, which first), per rank against the frozen ladder, all-days and first-appearance views. Writes `dist/track.json` and folds it into `scan.json` / `scan.js` as `track`. Never changes the odds. Each rank, All set-ups and Top picks carry a verdict (Too early to tell / In line / Worse / Better than the backtest): a FLAG, NOT A GATE (PM 2 Dec) |
| `setups.py` | The four entry patterns (VCP, high tight flag, undercut and rally, episodic pivot) + two long-only risk warnings, ported line for line from the archived setup graders; thresholds frozen until measured |
| `entry_scanner.py` | **Entry Scanner** (PM 1 Dec 2026): the archived Playbook's six layers on the AQEv2 price file, independent of the scan. Stocks from the 5 strongest and 5 weakest sectors (share above the 50-day) and themes (1-month strength rank); layers: Weather, sectors and themes, leaders (above the 50- and 150-day), catalyst (10%+ gap or 4%+ earnings day in 10 sessions), set-up (`setups.py`), entry and risk (stop within 1 daily range, the Playbook's no-buy list, possible takeover). Writes `dist/entry_scanner.json/js` and `archive_entry_scanner/<date>.json`. `python aqev2/daily_scan/entry_scanner.py [YYYY-MM-DD]` |
| `tags.py` | **Row tags** (PM 4 Dec 2026): on every scan row, `strong_theme` (+ name; 8 strongest theme baskets on 1-month strength), `strong_group` (+ name; industry among the 8 strongest by mean 6-month gain of its stocks, 3+ stocks), `strong_sector` (+ name; 8 strongest of the 11 sector funds by share above the 50-day), `rs_leader` + `rs_pct` (12-month strength percentile >= 80), `tt_pass` (0-8), `tt_all`, `tt_missing`, `tt_levels` {ma50, ma150, ma200, hi52, lo52} (sector_query.trend_checks, same rule as the Sector drill-down). Summary in `scan.json` → `tags` (definitions, today's top 8 lists, counts). Called by `scan.py`; the Daily Scan page's three filter chips and the Triggers module read these fields |
| `weekly_ma.py` | **Weekly lines** inside the Entry Scanner (PM via conductor, 3 Dec 2026), on the Entry Scanner's own universe: (1) undercut-and-rally set-ups whose undercut low (the set-up's stop) is within 1% of the 10-week, 21-week or 30-week line, or dipped under it with the close back above; (2) lines bunched: 10/21/30-week within 3% (highest / lowest - 1), and the daily 10/20/50-day as a second view; (3) the 10-week line crossing the 21- or 30-week in the last 3 weekly bars, up and down apart. 10- and 30-week are simple, 21-week exponential; weeks end Friday and the forming week counts with its latest close. Called by `entry_scanner.py`: readings go in `entry_scanner.json` → `weekly_ma` (rules, counts, hits); the charts (40 weekly bars, 60 daily bars for the daily view, compact: first/last date, no volume) go in `dist/entry_scanner_ma.js` (`window.AQE_ESMA`). Readings only; thresholds are first settings |
| `archive_entry_scanner/` | One Entry Scanner record per session |

**Runs:** inside the **Build data & refresh** button (after `build.py` writes the data), or double-click
`aqev2/run_daily_scan.bat` to rerun on the prices already on the PC.

**Inputs:** `aqev2/data/panel_daily.parquet` + `universe.json` (feed), `aqev2/dist/data.json` (themes, Weather word)
and `aqev2/dist/ev_finder.js` (EV Finder labels). A missing input is LOUD on the page, never an empty table.
