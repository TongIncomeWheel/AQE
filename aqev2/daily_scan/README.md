# Daily Scan module

The AQEv2 Daily Scan and its Top picks. Shown on the desk under **Playbook & model book → Daily Scan**.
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

**Runs:** inside the **Build data & refresh** button (after `build.py` writes the data), or double-click
`aqev2/run_daily_scan.bat` to rerun on the prices already on the PC.

**Inputs:** `aqev2/data/panel_daily.parquet` + `universe.json` (feed), `aqev2/dist/data.json` (themes, Weather word)
and `aqev2/dist/ev_finder.js` (EV Finder labels). A missing input is LOUD on the page, never an empty table.
