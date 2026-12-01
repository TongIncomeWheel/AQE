# Daily Scan module

The AQEv2 Daily Scan and its Top picks. Shown on the desk under **Daily Scan → Daily Scan, Playbook, Entry Scanner**.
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
| `setups.py` | The four entry patterns (VCP, high tight flag, undercut and rally, episodic pivot) + two long-only risk warnings, ported line for line from the archived setup graders; thresholds frozen until measured |
| `entry_scanner.py` | **Entry Scanner + Playbook** (PM 1 Dec 2026). A chart layer on today's scan: grades only the scan's names (Main and Watch) with `setups.py`, adds a possible-takeover check, keeps each name's scan odds (patterns carry none). Writes `dist/entry_scanner.json` + `entry_scanner.js` and `archive_entry_scanner/<date>.json`; then builds the Playbook funnel (`funnel.py`) into the same file. `python aqev2/daily_scan/entry_scanner.py [YYYY-MM-DD]` |
| `funnel.py` | **Playbook: six questions before any buy** (Weather → sector and theme → AQEv2 scan → entry pattern → entry → risk). Every name on today's scan shows how many it clears; the shortlist clears all six |
| `archive_entry_scanner/` | One Entry Scanner + Playbook record per session |

**Runs:** inside the **Build data & refresh** button (after `build.py` writes the data), or double-click
`aqev2/run_daily_scan.bat` to rerun on the prices already on the PC.

**Inputs:** `aqev2/data/panel_daily.parquet` + `universe.json` (feed), `aqev2/dist/data.json` (themes, Weather word)
and `aqev2/dist/ev_finder.js` (EV Finder labels). A missing input is LOUD on the page, never an empty table.
