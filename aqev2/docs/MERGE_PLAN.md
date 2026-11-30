# AQEv2 merge plan: Lifecycle Stages + Valen agent + desk UI

30 Nov 2026 · decisions signed off by the PM 30 Nov (see the end)

## The answer first

Your suspicion is right: the three overlap heavily. The same four questions are answered **two to four
times each**, sometimes with different answers. The plan below keeps **one engine per question** and
puts each answer in **one place** on the desk.

Stages are the one genuinely new piece: the old Valen code never computed a Weinstein stage anywhere.
Stages therefore duplicate nothing. They add a lens. As you proposed, they become a dashboard function
(the market's stage map) and an **overlay** on Industry rank and Theme leaders, not a separate tab.

## What the three pieces are

| Piece | What it is today | Where it lives |
|---|---|---|
| **Lifecycle Stages** | Weinstein Stage 1–4 on weekly bars vs the 30-week average, for SPY/QQQ, the 11 sectors, breadth across ~800 names, every stock and the held book. Plus Minervini's Trend Template and distribution days | v1 `src/stages/` (archive branch) |
| **Valen agent** | Trend, extension, whole-market breadth, risk-on/off stance, theme/group rotation, 5 setups + U&R, no-buy list, stop fit, held-book facts. ~6,000 lines, 24 files | v1 `src/valen/` (archive) + the PMA reading card `aegis/.../weather-valen` |
| **AQEv2 desk** | One page: ONE Weather reading (16 checks), weekly/daily brief, Industry rank, Theme leaders, Playbook, Model book, Journal | `aqev2/` (live) |

## Where they duplicate (and the one owner in v2)

| Question | Answered today by | Disagreement found | v2: one owner |
|---|---|---|---|
| **Is the market trending?** | Valen trend (SPY 10/20-day + weekly + 5-day) · Stage (SPY/QQQ vs 30-week) · desk Weather (trend checks on **QQQ**) | **Yes:** Valen's regime is set by SPY; the desk's Weather reads QQQ. They can say opposite things on the same day | One trend block showing **all three indexes side by side, none leading**: S&P 500, Nasdaq 100, Russell 2000. Each has its short-term trend (10/20-day, weekly, 5-day) and its stage (30-week), and all three count in the Weather |
| **Is participation broad?** | Valen whole-market breadth (~2,000 names: 4% movers, % above 40-day, net new highs) · Valen % above 20-day on the curated panel (same formula, different population) · Stage breadth (share of ~800 names in each stage) · desk Weather breadth checks | Two "% above average" numbers on two populations | One breadth block on one population. "Share in Stage 2" becomes one breadth check, not a separate table |
| **Risk on or off?** | Valen stance (RISK ON needs % above 40-day ≥ 50, 350+ monthly risers, 5-day ratio ≥ 1.0) · desk Weather (risk on at ≥ 65% of checks) | **Yes:** two different rules produce two words | ONE word from the desk's Weather (share of checks). Valen's stance rule is retired, not shown |
| **Which groups lead?** | Valen groups (1-week/1-month + off 52-week high) · Valen themes (bullish flag, RS percentile, thrust) · Valen top-5 lists · Stage (11 sector stages) | Three definitions of "leading", two of "in-theme" | One group engine (the themes engine already in `aqev2/engine/`). Near-highs / off-the-floor become a state column. **Stage overlays as columns** |
| **Is this stock in shape?** | Valen setups (5 setups + warnings) · U&R graded twice · Stage per stock + Trend Template · desk theme-leader dots | U&R computed in two places | Setups and U&R graded once, shown in the Model book. The stock's stage and Trend Template show as columns wherever the stock appears |
| **Held book** | Valen management facts (R multiple, distance to stop, net-highs switch) · Stage of each held name | none | One Held book module beside the Journal, with the stage column |

Shared building blocks that exist in several copies today and will exist **once**: ATR (4 versions
today), the equal-weight basket index (3 versions), the (close − 50-day)/ATR stretch (2), weekly bars
(built from the daily price file, no separate weekly panel).

## Target layout on the desk

```
MARKET READ
  Summary ............ the call + ONE Weather word
                       NEW tile: Stage map (SPY + QQQ stage, weeks in stage, change pending,
                                 share of stocks in each stage now vs 4 weeks ago, 11 sectors as a strip)
  Weekly / Daily brief  unchanged; the trend and breadth checks feed from the merged blocks
WHERE THE MONEY IS
  Sectors ............ + stage column per sector ETF
  Industry rank ...... + stage column per group ETF, + state (leading / fresh surge / cooling / off the floor)
  Theme leaders ...... + per theme: basket stage, share of members in Stage 2 and Stage 4
                       + per leader row: the stock's stage, weeks in stage, Trend Template pass
PLAYBOOK & MODEL BOOK
  Playbook ........... no-buy list (one yes means no) + stop-fit check
  Model book ......... the 5 setups + U&R + long-side warnings, graded once
HELD BOOK (new) ...... positions, stop distance, R multiple, stage, the net-highs management switch
JOURNAL .............. unchanged
```

**Dropped as duplicates:** the Crown re-display inside the Valen block (Crown is read once), the
curated-panel "% above 20-day" (whole-market breadth replaces it), the separate stance rule, two of the
three "leading" definitions, the second U&R grader, three of the four ATR versions.
**Deferred:** intraday live refresh, re-running the weather on truncated history (the desk's own daily
snapshots already show how the weather has changed).

## The Valen agent

Retired. The PM is deleting the agent; the v1 Valen code is decommissioned. AQEv2 keeps only the
measurements this plan lists, rebuilt as its own blocks. Nothing in v2 reads the Valen agent or its file.
The committee is stood down; any PMA-side change waits until the rebuild reaches it.

## Build order

0. **Data feed (blocks everything):** daily prices from FMP for the universe, the ETFs and the basket
   members, plus the whole-market breadth population. Weekly bars are derived from these.
1. **Shared blocks:** one ATR, one equal-weight index, one weekly resample, one RS percentile.
2. **Market read merge:** one trend block (all three indexes), one breadth block (whole US market over $2B), the ONE Weather word.
3. **Stage engine** ported from v1 (rules unchanged) + the Stage map tile + overlay columns on
   Sectors, Industry rank and Theme leaders.
4. **Setups:** one grader for the 5 setups + U&R, no-buy list, stop fit → Model book / Playbook.
5. **Held book** module.

Each step lands with tests, a page check, and the one-file desk refreshed in the app.

## Decisions (PM, 30 Nov 2026)

| # | Decision |
|---|---|
| 1 | **Trend: all three indexes**, side by side, none leading (S&P 500, Nasdaq 100, Russell 2000) |
| 2 | **The ONE word: the desk's rule** (Risk On at 65%+ of checks good, Risk Off at 35% or fewer, Neutral between). The old Valen stance rule is decommissioned |
| 3 | **Breadth: the whole US market, stocks over $2B market cap** |
| 4 | **The stage engine carries over unchanged** from AQE v1 (built 10 Nov 2026): weekly closes vs the 30-week average; Stage 2 = above it with the average up more than 0.5% over 4 weeks; Stage 4 = below it with the average down more than 0.5%; otherwise Stage 3 after a rise or Stage 1 after a fall; a change counts after 2 weeks in a row; 4+ distribution days in 25 sessions = market-top warning |
| 5 | **Committee side: not now.** It is stood down; revisit when the rebuild gets there |
