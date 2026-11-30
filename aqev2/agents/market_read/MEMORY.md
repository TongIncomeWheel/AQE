# Market read — agent memory (`aqev2-market-read`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Summary, Weekly brief, Daily brief, Daily market action,
Adhoc insights** (left-rail group "Market read").

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Summary (`#summary`) | `aqev2/cockpit.py` + page `summary()` | The call (Outlook + headline + why), 30-second read, sharp turns since the weekly brief, Key indexes (S&P 500, QQQ, IWM; US100 cash says not on the FMP plan), technical + macro read, tiles: Weather, Adhoc insights, Where the money is, Next releases. Key index cards read "Below 20-day avg 7,402", one line per average (PM 30 Nov). |
| Weekly brief (`#weekly`) | `aqev2/brief.py` + `aqev2/week.py` | 30-second read, risks not priced, levels, week in numbers, scorecard, sentiment, breadth, technicals, multi-asset, week ahead. Week picker. Snapshots per session in `dist/archive/<date>.json`. |
| Daily brief (`#daily`) | `aqev2/weather_one.py` | ONE Weather reading, 16 checks (trend, breadth, participation & leadership, credit, rates, volatility, your own tape). Word: RISK ON ≥ 65% good, RISK OFF ≤ 35%, NEUTRAL between (PM 30 Nov: the desk rule; the Valen stance rule is decommissioned). |
| Daily market action (`#action`) | `brief.py` | What moved, sectors best → worst, theme movers, leadership. |
| Adhoc insights (`#insights`) | `aqev2/insights.py` (validates `dist/insights.json` → `insights.js`) | Guru updates a peer forwards. Each card: verdict AGREES / ADDS / CHALLENGES vs our read, what they said, to consider, names, summary impact. Full-width cards (PM 30 Nov). Skill `.claude/skills/adhoc-insight/SKILL.md` turns a dropped PDF/text into an entry. First entry: Nicholas Crown, 30 Nov ("turned bullish near-term", CHALLENGES; credit is the shared unresolved risk; no change to our call). |
- Claude's written notes: `dist/house_view.json` (`weeks[monday]`, `days[session]`, `money[session]`), written by
  the `market-brief` skill (`.claude/skills/market-brief/SKILL.md`). Outlook: BULLISH / MILDLY BULLISH / NEUTRAL / MILDLY BEARISH / BEARISH.
- CS Weekly: `brief.cs_view()` reads the week's PDF if present; every good read is archived to
  `aqev2/archive/cs_weekly/<year>-W<nn>.json`; with no PDF the newest archive is used (never overwritten by "not found").
  Committed by PM decision. W49 archived.
- Letters archive: `aqev2/archive/letters/<date>_<source>.json` (Crown 30 Nov).
- Breadth population: the AQEv2 feed's stocks over $2B (1,912 on 27 Nov).
- FRED (junk-bond spread, breakevens, real yields): plain User-Agent + one retry (fixed 30 Nov).

## PM decisions that bind this section
- Trend: show **all three indexes** (S&P 500, Nasdaq 100, Russell 2000) side by side; none leads; all count in Weather.
- The ONE word: desk rule (share of checks). Valen stance rule retired.
- Breadth: whole US market, stocks over $2B.
- Stage engine (Weinstein, v1 `src/stages`, built 10 Nov) carried over UNCHANGED: weekly close vs 30-week SMA; Stage 2 above with MA up > 0.5% over 4 weeks; Stage 4 below with MA down > 0.5%; else 3 after a rise / 1 after a fall; 2-week confirmation; 4+ distribution days in 25 sessions = top warning.
- Merge plan: `aqev2/docs/MERGE_PLAN.md` (signed off 30 Nov).

## Open items
1. **Trend and breadth checks still come from v1's frozen file** `aegis/output/aqe_valen_dashboard.json` (28 Nov). Rebuild them natively on the feed (all three indexes; whole-market breadth) — merge plan step 2.
2. Port the stage engine; add a Stage map tile on Summary (SPY/QQQ/IWM stage, weeks in stage, share of stocks in each stage now vs 4 weeks ago, 11 sectors strip) and the SPY/QQQ/IWM stage as Weather checks.
3. Bug: S&P 500 200-day reads 7,354 on the Key index card but 7,349 in the line under it (two calculations). Make one.
4. Crown macro, stage weather and scenario inputs in the brief still read frozen v1 files in `aegis/output/`.
5. "Your own tape" check reads the journal; the Journal tab is hidden (PM) but the check still counts.

## Log
- 2026-11-30 — Section set up from the VALEN desk; renamed AQEv2; Adhoc insights tab added; index cards reworded; CS archive fallback; FRED fix.
