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
| `weekly_ma.py` | **Moving-average set-ups in layer 5** (PM 4 Dec 2026: ONE Entry Scanner, no separate panel). Graded like the archived set-ups (status, buy point, stop, checklist with its own volume test) and passed through the same layers: **Lines bunched** (10/21/30-week, or 10/20/50-day, within 1.5%; buy = top line, stop = bottom line; triggered = closed above the top today, ready = within 2% under), **Crossing soon** (10-week under the 21- or 30-week by < 1% and closing, 4-week slopes cross within 3 weeks = ready (1 week) / watch (3 weeks); crossed this week = triggered, last week = ready; entry the close, stop the lowest low of the last two weeks), **UnR on a weekly line** (an undercut-and-rally whose low is within 1% of a weekly line or reclaimed it; stop = that line, limit 1 daily range). Rows carry `setups_all` (every live set-up) and `ma` (the best set-up's line details). Weekly / 10-20-50 charts go to `dist/entry_scanner_ma.js` (window.AQE_ESMA). `entry_scanner.json` → `ma_setups.counts` (per type, strong side, by status) and `strong_group` (the desk-wide strong group: layer 2 strong side or an industry in the top 30% by 6-month gain; `tickers` read by the Daily Scan, Entry Scanner and TrendScan chips) |
| `archive_entry_scanner/` | One Entry Scanner record per session |

**Runs:** inside the **Build data & refresh** button (after `build.py` writes the data), or double-click
`aqev2/run_daily_scan.bat` to rerun on the prices already on the PC.

**Inputs:** `aqev2/data/panel_daily.parquet` + `universe.json` (feed), `aqev2/dist/data.json` (themes, Weather word)
and `aqev2/dist/ev_finder.js` (EV Finder labels). A missing input is LOUD on the page, never an empty table.
