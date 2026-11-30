# AQEv2 merge plan: Lifecycle Stages + Valen agent + desk UI

30 Nov 2026 · for PM sign-off before any build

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
| **Is the market trending?** | Valen trend (SPY 10/20-day + weekly + 5-day) · Stage (SPY/QQQ vs 30-week) · desk Weather (trend checks on **QQQ**) | **Yes:** Valen's regime is set by SPY; the desk's Weather reads QQQ. They can say opposite things on the same day | One trend block. SPY leads, QQQ shown beside it. The SPY stage joins it as one more check: short-term trend (10/20-day) plus the long-cycle stage (30-week) |
| **Is participation broad?** | Valen whole-market breadth (~2,000 names: 4% movers, % above 40-day, net new highs) · Valen % above 20-day on the curated panel (same formula, different population) · Stage breadth (share of ~800 names in each stage) · desk Weather breadth checks | Two "% above average" numbers on two populations | One breadth block on one population. "Share in Stage 2" becomes one breadth check, not a separate table |
| **Risk on or off?** | Valen stance (RISK ON needs % above 40-day ≥ 50, 350+ monthly risers, 5-day ratio ≥ 1.0) · desk Weather (risk on at ≥ 65% of checks) | **Yes:** two different rules produce two words | ONE word from the desk's Weather. Valen's flip rules show as "what would change it" |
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

## The Valen agent (PMA side)

Today the committee's reading card reads v1's `aqe_valen_dashboard.json`, which no longer updates. Once
v2 publishes its data, the card should read **the same file the desk reads**, so the committee and the
page can never disagree. That is a change inside `aegis/`, so I'll only make it when you give the word.

## Build order

0. **Data feed (blocks everything):** daily prices from FMP for the universe, the ETFs and the basket
   members, plus the whole-market breadth population. Weekly bars are derived from these.
1. **Shared blocks:** one ATR, one equal-weight index, one weekly resample, one RS percentile.
2. **Market read merge:** one trend block (SPY leads), one breadth block, the ONE Weather word.
3. **Stage engine** ported from v1 (rules unchanged) + the Stage map tile + overlay columns on
   Sectors, Industry rank and Theme leaders.
4. **Setups:** one grader for the 5 setups + U&R, no-buy list, stop fit → Model book / Playbook.
5. **Held book** module.
6. Point the PMA reading card at the v2 data (with your OK).

Each step lands with tests, a page check, and the one-file desk refreshed in the app.

## Decisions I need from you

| # | Decision | My recommendation |
|---|---|---|
| 1 | Trend index: SPY leads (Valen) or QQQ (desk today)? | **SPY leads**, QQQ shown beside it |
| 2 | The ONE word: desk rule (share of checks) or Valen's flip rules? | **Desk rule** for the word; Valen's flips listed as "what would change it" |
| 3 | Breadth population: whole market (~2,000 US names over $2B, more FMP calls) or curated panel (~800)? | **Whole market**: breadth is a whole-market question |
| 4 | Stage rules: carry v1's as-is (30-week average, ±0.5% flat band, 2-week confirmation, 4 distribution days in 25 sessions)? | **Yes, unchanged**: they were never fitted, and the committee canon matches |
| 5 | Remove the Valen name from the PMA reading card too, when it is repointed? | Your call; I'd rename it the **weather card** |
