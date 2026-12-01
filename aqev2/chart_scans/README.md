# Chart scans module (weekly)

Fifteen chart, strength and valuation scans across the AQEv2 stock list, run once a week on Friday's close.
Shown on the desk under **Daily Scan → Chart scans (weekly)**. Each scan is a list of ideas with its levels
drawn on the chart, and its own past record measured on our price history. Readings and levels only: AQEv2
makes no decision and sets no size. The chart scans never change the Daily Scan; a name on both is tagged on each side.

PM decision (1 Dec 2026): build these ourselves rather than buy a charting package ("we pull and compute most of the
data already"); all three plan options yes: show unmeasured scans with a label, check held names against floors,
and a weekly run. PM: the lists can be long, so the page needs **filters by theme, sector, industry** (done:
sector, theme, industry, in a leading theme, 12-month strength floor, pattern, pattern status, past record, kind,
chart, held, also on the Daily Scan, search; every filter applies to every scan).

| File | What |
|---|---|
| `spec.py` | Frozen rules, the 15 scans (key, title, chart, kind, plain description), verdict wording, limits |
| `engine.py` | Point-in-time engine: per-stock context (daily + weekly bars, averages, ATR, RSI, swing points, stage series, anchored VWAP sums, P/E history from fundamentals), line fitting, the 15 scan functions, strength percentiles |
| `fundamentals.py` | FMP quarterly income statements (20 quarters) + annual EPS estimates, cached in `aqev2/data/fund_cache/` (gitignored). Refreshes only names that reported since the last pull (earnings calendar) or older than 45 days |
| `run.py` | The weekly run: `python aqev2/chart_scans/run.py [--force] [--no-fund]`. Writes `dist/chart_scans.json` + `chart_scans.js` and `archive/<session>.json` |
| `research/measure.py` | Replays every scan at each week's last session over our history; +15% / −10% within 60 trading days from the next open, against every stock on the same dates -> `odds.json`. Once a year |
| `odds.json` | The frozen past records the page shows |
| `archive/` | One run per week (without chart data) |

## The scans
| Scan | Chart | What it finds |
|---|---|---|
| Leader back at its 50-week average | Weekly | Top-15% 12-month strength in the last 6 months, ran 30%+ above a rising 50-week average, first touch in 6 months |
| First test of an anchored VWAP | Daily | VWAP from the 52-week low, 3-year low or an earnings-style gap (4%+ gap on 2x volume): first test after price pulled 2+ ATR clear, holding |
| Back into a rising trend (Stage 2) | Weekly | Stage series (same rule as `market_v2.stage`) turned 2 in the last 2 weeks, from Stage 3 or 1 |
| Downtrend line broken | Daily | Falling line through 2+ swing highs, close above it this week on 1.3x+ the 50-day volume |
| Triangle or wedge (daily / weekly) | Both | Converging lines, 6+ touches (3+ on one line), range at most half its start; forming (60%+ of the way to the apex) or broken this week (daily) / last two weeks (weekly). Ascending, descending, symmetrical triangle; falling, rising wedge |
| Thin-volume zone overhead | Daily | Rising price at or into a band of the last year's volume-by-price under 40% of the median bin, at least 2 ATR tall |
| Weekly squeeze near the 50-week | Weekly | Bollinger (20, 2) inside Keltner (20, 1.5 ATR) for 3+ weeks, within 1.5 weekly ATR of a rising 50-week average |
| Weekly bullish divergence | Weekly | Lower weekly low, weekly RSI higher by 3+ from below 40, latest low in the last 6 weeks |
| Trend template | Daily (list) | The eight trend checks + 12-month strength top 30% |
| Top 10% over the last quarter | Daily (list) | 63-day gain percentile 90+ |
| Relative strength at a 30-day high | Daily (list) | Stock / S&P 500 line at a new 30-day high this week, price above its 50-day |
| Floor broken (risk) | Weekly | 3+ swing lows within 2% (or 0.6 weekly ATR) over 26+ weeks, weekly close 0.3 ATR below this week or last. Held names first; held names within 1 weekly ATR of a floor listed at the top of the tab |
| Valuation at its own 3-year low | Weekly | Trailing P/E (close / trailing-4-quarter EPS by filing date, split-adjusted shares) in its lowest 10% of 3 years, revenue up on a year ago, next fiscal year EPS forecast above the trailing EPS |
| Revenue growth speeding up | Weekly | Year-on-year revenue growth up three quarters running, to 5%+, latest quarter filed in the last 100 days |

**Runs:** inside the **Build data & refresh** button every build; it runs itself only when due (Friday's close not yet
scanned, or the last run over 7 days old). Double-click `aqev2/run_weekly_scan.bat` to run it now. A midweek build
uses only completed weeks for the weekly charts. ~20 seconds for the scans, plus the fundamentals refresh.

**Inputs:** `aqev2/data/panel_daily.parquet` + `universe.json` (feed), `aqev2/data/fund_cache/`, `aqev2/dist/data.json`
(held book from the Aegis journal; theme baskets and which are leading). A missing input is LOUD on the page.

## Changes 1 Dec 2026 (PM review)
- **Past record is now a trade, not two separate chances.** Each past pick is bought at the next open with a +15% target and a
  -10% stop, held up to 60 trading days: of 100 picks, how many hit the target first, the stop first, or neither (both on one
  day counts as the stop). "Net vs random" = (target-first minus stop-first) less the same for a random stock on the same
  dates. Verdicts use this. The old touched-anytime numbers stay in odds.json (`rise`, `drop`).
- **Your held names** card at the top: every name in the journal (stock or options), with trend stage, moves, floor distance,
  the scans it is on, and one plain paragraph each; ordered Look first / Watch / Check / In order; one summary line.
- Top table and scan sections grouped Weekly first, then Daily. Plain verdict wording ("Beat random in both years").
- Revenue panel (quarterly revenue bars with growth on a year ago, green when faster than the quarter before) on the
  revenue-acceleration and valuation cards; a legend under every chart (also on the Daily Scan cards).
- 1 Dec (later): 16th scan **Fell into a falling trend (Stage 4)** (risk list; mirror of the Stage 2 re-entry). Measured:
  +5.6 per 100 vs random, better in both years: like floor breaks, fresh Stage 4 names more often reversed than kept falling.
  The stage rule now comes from `aqev2/market_v2.stage_arrays` (one copy for the whole desk; output proven identical).
  Held names are read whatever their price (GRAB, under $5, was wrongly shown as "not on our list").
