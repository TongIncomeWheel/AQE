# Market read — agent memory (`aqev2-market-read`)

Read `aqev2/agents/SHARED.md` first. Owns the tabs: **Summary, Weekly brief, Daily brief, Daily market action,
Adhoc insights** (left-rail group "Market read").

## What is built (as of 30 Nov 2026)
| Tab | Builder | Notes |
|---|---|---|
| Summary (`#summary`) | `aqev2/cockpit.py` + page `summary()` | The call (Outlook + headline + why), 30-second read, sharp turns since the weekly brief, Key indexes (S&P 500, QQQ, IWM; US100 cash says not on the FMP plan), technical + macro read, tiles: Weather, Adhoc insights, Where the money is, Next releases. Key index cards read "Below 20-day avg 7,402", one line per average (PM 30 Nov). |
| Weekly brief (`#weekly`) | `aqev2/brief.py` + `aqev2/week.py` | 30-second read, risks not priced, levels, week in numbers, scorecard, sentiment, breadth, technicals, multi-asset, week ahead. Week picker. Snapshots per session in `dist/archive/<date>.json`. |
| Daily brief (`#daily`) | `aqev2/weather_one.py` (fed by `build.build_weather()` checks + `brief._confirmation()` checks; wired in `build.py`) | ONE Weather reading, 16 checks (trend, breadth, participation & leadership, credit, rates, volatility, your own tape). 27 Nov close: 8 of 16 good = 50% = NEUTRAL. Only 8 of the 16 are native: the 3 trend checks (QQQ only), 4 of the 6 breadth checks and the tape check come from v1's frozen file via `build_weather()`. Word: RISK ON ≥ 65% good, RISK OFF ≤ 35%, NEUTRAL between (PM 30 Nov: the desk rule; the Valen stance rule is decommissioned). |
| Daily market action (`#action`) | `brief.py` | What moved, sectors best → worst, theme movers, leadership. |
| Adhoc insights (`#insights`) | `aqev2/insights.py` (validates `dist/insights.json` → `insights.js`) | Guru updates a peer forwards. Each card: verdict AGREES / ADDS / CHALLENGES vs our read, what they said, to consider, names, summary impact. Full-width cards (PM 30 Nov). Skill `.claude/skills/adhoc-insight/SKILL.md` turns a dropped PDF/text into an entry. First entry: Nicholas Crown, 30 Nov ("turned bullish near-term", CHALLENGES; credit is the shared unresolved risk; no change to our call). |
- Claude's written notes: `dist/house_view.json` (`weeks[monday]`, `days[session]`, `money[session]`), written by
  the `market-brief` skill (`.claude/skills/market-brief/SKILL.md`). Outlook: BULLISH / MILDLY BULLISH / NEUTRAL / MILDLY BEARISH / BEARISH.
- CS Weekly: `brief.cs_view()` reads the week's PDF if present; every good read is archived to
  `aqev2/archive/cs_weekly/<year>-W<nn>.json`; with no PDF the newest archive is used (never overwritten by "not found").
  Committed by PM decision. W49 archived.
- Letters archive: `aqev2/archive/letters/<date>_<source>.json` (Crown 30 Nov).
- Summary's "Where the macro read is" panel: the technical read (headline, reasons) and the SPY put/call walls come from v1's frozen `aegis/output/aqe_valen_dashboard.json` (via `build_weather()`), and the Crown macro read from frozen `aegis/output/aqe_crown_macro.json` (status DEGRADED in the 30 Nov build).
- House view keys: `days`/`money` are keyed by the price session (27 Nov), `weeks` by the Monday of the brief's week (30 Nov). `meta.session` (28 Nov) is v1's export date, not the price session.
- Breadth population: the AQEv2 feed's stocks over $2B (1,912 on 27 Nov).
- FRED (junk-bond spread, breakevens, real yields): plain User-Agent + one retry (fixed 30 Nov).

## PM decisions that bind this section
- Trend: show **all three indexes** (S&P 500, Nasdaq 100, Russell 2000) side by side; none leads; all count in Weather.
- The ONE word: desk rule (share of checks). Valen stance rule retired.
- Breadth: whole US market, stocks over $2B.
- Stage engine (Weinstein, v1 `src/stages`, built 10 Nov) carried over UNCHANGED: weekly close vs 30-week SMA; Stage 2 above with MA up > 0.5% over 4 weeks; Stage 4 below with MA down > 0.5%; else 3 after a rise / 1 after a fall; 2-week confirmation; 4+ distribution days in 25 sessions = top warning.
- Merge plan: `aqev2/docs/MERGE_PLAN.md` (signed off 30 Nov).

## Open items
1. **Trend and breadth checks still come from v1's frozen file** `aegis/output/aqe_valen_dashboard.json` (28 Nov), read in `build.build_weather()` (shared plumbing: agree the change with the conductor). The trend checks are **QQQ only** today, which breaks the PM rule that all three indexes count. Rebuild natively on the feed (S&P 500, Nasdaq 100, Russell 2000; whole-market breadth over $2B) — merge plan step 2. The same file also feeds the Summary's technical read and SPY put/call walls; those need a native source or a loud "not read".
2. Port the stage engine; add a Stage map tile on Summary (SPY/QQQ/IWM stage, weeks in stage, share of stocks in each stage now vs 4 weeks ago, 11 sectors strip) and the SPY/QQQ/IWM stage as Weather checks.
3. Bug (confirmed 30 Nov): S&P 500 200-day reads 7,354 on the Key index card (`brief` scorecard `ma_200` = 7,354.27) but 7,349 in the line under it (`cockpit.line_up` level = 7,348.58). Two calculations; make `cockpit.py` use the scorecard figure.
4. Crown macro, stage weather and scenario inputs in the brief still read frozen v1 files in `aegis/output/`.
5. "Your own tape" check reads the journal; the Journal tab is hidden (PM) but the check still counts (it fails on 27 Nov; without it the read is 8 of 15, still NEUTRAL). Ask the PM whether it stays in the Weather.

## Log
- 2026-11-30 — Section set up from the VALEN desk; renamed AQEv2; Adhoc insights tab added; index cards reworded; CS archive fallback; FRED fix.
- 2026-11-30 — Memory checked against the code (no code change): Weather is 8 native + 8 v1-frozen checks, trend on QQQ only; Summary technical read, put/call walls and Crown also read frozen v1 files; 200-day bug confirmed with both figures; house-view keying noted.
