# Where the data comes from: the reference site vs our build

Written 2026-11-30 after inspecting the network calls of the PM's logged-in the reference app session and
`aqev2/build.py`. Field-level detail for the basket feed is in `_shared/ref_baskets_data_schema.json`.

## 1. How the reference site gets its data (observed)

| Data | How it reaches the page |
|---|---|
| Theme baskets (all four views) | A **static file built nightly**: `assets/baskets-data-*.js` exports one `BASKETS` object (`asof 2026-11-27`, `built 2026-11-28 13:38`). Source stated in the file: *daily OHLCV (public feed), base-100 equal-weight line*. Basket charts are a separate static `/baskets-charts.json` (~2.2 MB). |
| Market tier / score (Situational Awareness) | `GET /api/situational`, a small server function (returns `{ok, doc}`; empty when called outside the app). |
| Industry Rank page (indexes, breadth, COT, rotation) | A code chunk (`Indexes-*.js`, exports `barsFor`, `maSeries`): data bundled at build time, charts drawn in the browser. |
| Member's own data: trades, open positions, setup grades, settings, Model Book | **Supabase** (hosted Postgres): tables `trades`, `positions`, `setup_grades`, `daily_setups`, `user_settings`, `profiles`, `ibkr_sync_state`, `live_trade_events`. Trades sync from IBKR. |
| Charts | lightweight-charts 4.1.3 (from unpkg) for candles; Recharts for line/bar charts. |

So: **market data is computed offline once a day after the US close and shipped as static files**;
only the user's own records are live. That is the same shape as our plan.

### His basket methodology (from the feed's own `rules` block)
Useful for matching numbers; definitions, not text to reproduce on our page.
- Basket line = equal-weight average of members' daily % changes, chained from 100, rebalanced daily.
- ATR% = 14-day ATR of the line (synthetic high/low = equal-weight member high/low vs prior close).
  ATRX = today's % move ÷ ATR%.
- Position = line vs 9 EMA and 21 EMA (above both / between / below both).
- Daily trend light vs 9 EMA, 21 EMA, 50 SMA, 200 SMA: green all above, red all below, blue = above
  50/200 but under a short average, purple = under 50/200 but over a short average, orange = mixed.
- Weekly light vs weekly 9 EMA, 21 EMA, 30/40/50 SMA.
- A/D light = running sum of daily net advancers (% of members) vs its 4-day average; W A/D the same
  weekly vs 4 weeks. Breadth RSI = 14-day RSI of that sum (85 late, 15 washed out).
- Bull flag ON when line > 9 EMA and 21 EMA and ≥ half the members are above their own 21 EMA; OFF
  only when the line closes under both the 21 EMA and the 50 SMA (sticky in between).
- Gold cell = that value changed today.

## 2. How OUR page gets its data (the rule)

```
FMP (API key in AQE's .env)  ─┐
Tiger / AEGIS journal files  ─┼─► AQE nightly run ─► aegis/output/*.json + data/panel_daily.parquet
other AQE feeds (Crown, QS)  ─┘                          │
                                                         ▼
                                         aqev2/build.py  ─►  aqev2/dist/data.json
                                                                         │
                                         index.html reads ONLY data.json ▼
                                                     republish the artifact (same slug)
```

- **The page never calls FMP itself.** It runs as a Claude artifact; an API key in the page would be
  exposed, and the page must work offline from one file. FMP is used **upstream**, by AQE's nightly
  run (and by `build.py` if we add fields), with the key in `.env` (never committed).
- **The FMP connector in Claude** (the `fmp-price-data` / `fmp-research-data` skills) is for checking
  and prototyping inside a Claude session, not a runtime dependency. Checked today: it returns EOD
  bars to the 27 Nov close (BUG 49.25), intraday bars, ETF information, and earnings calendars.
- A missing source is loud (`UNAVAILABLE` + reason), never an empty table (AQE rule).
- **What AQE already has (from the repo's CLAUDE.md):** `src/data/fmp_client.py` is the one FMP
  client; `src/data/panel_builder.py` builds `data/panel_daily.parquet` / `panel_weekly.parquet` from
  FMP for the universe (mcap >= $2B, 10-day volume >= 500K, NASDAQ/NYSE, rebuilt daily) + the GICS
  ETFs + every theme-basket member + every held ticker. COT comes from **cftc.gov** (Crown,
  `data/crown_cot.parquet`), the VIX family from **cboe.com**, because the FMP **Starter** plan gates
  them. Reuse these; do not add a second FMP client in `aqev2/`.
- **Starter-plan caution:** before relying on any FMP endpoint marked "core API" below
  (`etf-holdings`, index constituents, COT), confirm the plan serves it; Crown found several gated.

## 3. Field-by-field map

Legend: **AQE** = already in AQE outputs or `build.py` · **calc** = computable in `build.py` from
`panel_daily.parquet` (daily OHLCV for the AQE universe) · **FMP** = needs an FMP pull upstream
(endpoint named) · **gap** = no source yet; show `UNAVAILABLE`, never invent.

### Industry Rank (his market-read page)
| Reference element | Our source |
|---|---|
| Tier colour + score, 60-session tier calendar | **AQE**: `aqe_ref_dashboard.json` → `stance`, `history`, the 8 checks. Our scale is 8 checks + stance word, not his 0–10 / five colours. Keep ours unless the PM signs off a mapping (handover §3.4). |
| Breadth: up/down 4% today, 25% month, 25% quarter | **Population caveat:** The breadth reading is meant to be whole-market (~2,850 names on the reference app); AQE's panel is the curated universe (~800). The repo marks real whole-market breadth as a pending PM decision (widen `ma_scanner.py`). Whatever AQE's `breadth` block carries must keep its `population` + `n` label on the page. Month/quarter counts: **calc** from the panel, labelled with the same population. |
| 5-day / 10-day ratios, % above 50-day, day table | 5-day: **AQE**; 10-day and >50-day %: **calc**. |
| Washed-out lines: T2108, all stocks > 20-day, S&P 500 > 20-day, Nasdaq-100 > 20-day | T2108: **AQE**. All stocks > 20d: **calc**. S&P / NDX > 20d need index membership: **FMP** `sp500-constituent`, `nasdaq-constituent` (core API; not exposed by the Claude connector). |
| COT positioning (large specs / comm / small, 0–100 over 3 yrs) | **AQE**: Crown already pulls COT from cftc.gov into `data/crown_cot.parquet` (16 contracts, percentile window). Read it in `build.py`; no new source. |
| Indexes table (SPY QQQ IWM ARKK RSP QQQE DIA VIX), MA arrows, avg open-to-close | **calc** from the panel / `spy_daily.parquet` for the ETFs that are in it; any missing (ARKK, QQQE?) via **FMP** `historical-price-eod-full` in `panel_builder`. VIX from Crown's Cboe leg. |
| Trading pattern (time of the day's high/low, 15-min, 21 sessions) | **FMP** `intraday-15-min` for QQQ and SPY: a new pull, ~21 × 26 bars each. |
| Sector rotation ribbon + full table (Thrust %, 1M RS %, Days 80+, 1M price sparkline, 1M RS bars, Intra/1D/1W/1M/3M/6M/YTD %, Off 52W, State) | **AQE**: `aqev2/engine/themes.py.compute_group_block` (154 group ETFs vs his 116) gives Thrust, 1M RS, leading / fresh surge / cooling. Daily RS history for the ribbon and Days 80+, returns, Off 52W, sparklines: **calc** (panel has 260+ bars). |
| Row ▸ holdings (ETF constituents + weights) | **FMP** `etf-holdings` (core API; the Claude connector has only `information`, `sector-weighting`, `country-weighting`). Weekly pull is enough. |
| Liquid Leaders (stocks, Long / Short leveraged ETF chips) | Stocks and RS: **AQE** daily export. Leveraged-ETF mapping: **gap**, needs a small static map file we maintain. |

### Theme Leaders (baskets)
| Reference element | Our source |
|---|---|
| 96 baskets, sector, members | **AQE**: `compute_theme_block` (also 96). |
| 1D/1W/1M/3M, ATR%, ATRX, 9/21/50/200 position, daily/weekly lights, D A/D, W A/D, bull sessions, breadth RSI, Bollinger lows, reclaimed/lost today, "changed today" | Check which fields `compute_theme_block` already returns (not visible from here). Anything missing is **calc** from member OHLCV in the panel using the method in §1. No FMP needed. |
| Bullish-share-by-sector line chart, Timeline strips | **calc**: needs the bull flag history per basket (130 sessions). |
| Basket detail charts (candles, MAs, Bollinger, volume, A/D panel, breadth RSI) | **calc** from the panel (synthetic basket OHLC as in §1). |
| Holdings table (close, 1D/1W/1M, 21/50 arrows, 20-day turnover) | **AQE/calc**: `_member_stats` already has close, returns, dollar volume. |
| "Find the baskets a stock is in" | **AQE**: membership lists. |

### Model Book
| Reference element | Our source |
|---|---|
| Setup cards, checklist, pivot/stop | **AQE**: `aqe_ref_dashboard.json` → `house.setups[].grades` (checks / fails). |
| Charts | **calc**: panel bars (`_bars`). |
| Captured %, run-up %, days held, R | **AQE journal** for closed trades; run-up: **calc** from the panel. |
| Personal entries, thesis / lesson, before/after charts | Browser `localStorage` (as v1), with Copy as JSON. Not Supabase: single user, no backend. |
| Earnings / catalyst context | **AQE** (`days_to_earnings`); **FMP** `earnings-company` if more is needed. |

### Journal
| Reference element | Our source |
|---|---|
| Closed trades, P&L, R, win rate, profit factor, cumulative / daily P&L, drawdown, distribution | **AQE**: archive ledger + `aegis/data/journal/*.json` (Tiger, not IBKR). |
| Open positions, marks, open P/L | **AQE** journal `open_positions` / `option_positions` (marks from Tiger at journal time). |
| Risk budget, ROTE, risk-to-stop | 1R from `aegis_fund.md` ($620); stops from journal or brackets. Readings only: AQE makes no sizing decisions. |
| Trade-review tags (emotions, conviction, entry tactic, root cause, …) | **gap**: not in AEGIS journals. Show "—", or capture in the page (localStorage). |
| Entry / exit times, Trade time chart | **gap** unless the journal stores fill times. |
| Progress tracker rules heatmap | **gap**: no source in AQE. Optional localStorage feature. |
