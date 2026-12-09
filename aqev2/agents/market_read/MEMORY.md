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
- House view keys: `days`/`money` by the price session (e.g. 27 Nov), `weeks` by the Monday of the week the brief is for (30 Nov).
- Letters archive: `aqev2/archive/letters/<date>_<source>.json` (Crown 30 Nov).
- Breadth population: the AQEv2 feed's stocks over $2B (1,912 on 27 Nov).
- FRED (junk-bond spread, breakevens, real yields): plain User-Agent + one retry (fixed 30 Nov).

## PM decisions that bind this section
- Trend: show **all three indexes** (S&P 500, Nasdaq 100, Russell 2000) side by side; none leads; all count in Weather.
- The ONE word: desk rule (share of checks). Valen stance rule retired.
- Breadth: whole US market, stocks over $2B.
- Stage engine (Weinstein, v1 `src/stages`, built 10 Nov) carried over UNCHANGED: weekly close vs 30-week SMA; Stage 2 above with MA up > 0.5% over 4 weeks; Stage 4 below with MA down > 0.5%; else 3 after a rise / 1 after a fall; 2-week confirmation; 4+ distribution days in 25 sessions = top warning.
- Merge plan: `aqev2/docs/MERGE_PLAN.md` (signed off 30 Nov).

## Writing rule (PM, 30 Nov) — binding for every daily and weekly note
Full text in `.claude/skills/market-brief/SKILL.md` ("Writing rule"). Model note: the 30 Nov weekly in `dist/house_view.json`.
Bottom line first (3-4 bullets, call in bold) · plain headers saying what the section is for · comparisons as tables ·
after every number say what it means · no trading shorthand (heavy-volume down days, under its 30-week average,
options cheap vs actual moves, chips vs the S&P, a dollar squeeze) · disagreements as what each side is waiting for ·
end with what would change the call. Letters are inputs to one call ("Our read against the <letter>" table);
leave out letter ideas our data has not confirmed (refiners stay out until our data shows them).
Page support (30 Nov): weekly `sections` [{h, sub, text, bullets, table{cols,rows}, after}], `unpriced[].title`,
`**bold**` in house text; house_view.py validates.

## 30 Nov weekly (rewritten in the new style, Crown folded in)
Neutral. Test zone 7,000-7,349 (7,000 = floor, Crown's line; 7,183 = bearish line; 7,349 = 200-day, bullish line
with the junk spread narrowing). Risks: AI funding stress (Oracle default insurance record 367.5bp, CoreWeave bonds
74c), the Fed raising rates into flat spending (core PCE 3.3% rising, short yields +14-20bp a month, spending +0.3%
after +0.6%), cheap protection, a dollar squeeze. Week ahead adds Jensen Huang's Senate testimony Thu 3 Dec.

## Open items
1. Stage map tile on Summary: share of all stocks in each stage now vs 4 weeks ago, and an 11-sector stage strip (engine: `market_v2.stage()`).
2. Plain-English pass on the mechanical text the writing rule bans (scorecard notes, technicals table headers like "MACD hist (norm)").
3. "Your own tape" check reads the Aegis journal; the Journal tab is hidden (PM) but the check still counts.
4. Options data for put/call walls: no v2 source; left out until one exists (never v1).

## Log
- 2026-11-30 — Section set up from the VALEN desk; renamed AQEv2; Adhoc insights tab added; index cards reworded; CS archive fallback; FRED fix.
- 2026-11-30 — PM writing rule adopted; 30 Nov weekly rewritten with Crown folded in; page renders sections/tables; intraday-snapshot bug found and restored.
- 2026-11-30 — Conductor (PM: everything v2): v1 inputs cut. Weather trend + breadth checks now from `aqev2/market_v2.py` (QQQ daily trend up = close above 20- and 50-day with the 20-day rising; weekly trend up = weekly close above a rising 30-week average; breadth from 4% movers, net new highs, share above the 40-day). Stage engine ported (weekly close vs 30-week average, 0.5%/4-week slope, 2-week confirmation): SPY/QQQ/IWM topping on 27 Nov. Removed: Crown macro engine panels, scenarios, option walls, Crown key levels and positioning. Bug (a) FIXED: brief.py cuts every downloaded series at the price file's last completed session, so a build during US hours never overwrites a closed session. Bug (b) settled: one 200-day, 7,354 (v1's 7,349 is gone); notes updated. Weather now 10 of 16 (Neutral).
- 2026-11-30 — Bug fixes from this section (a555800) folded into main by the conductor at 8341be2: shared `aqev2/sessions.py` (last completed US session = latest weekday past 18:00 New York) caps feed, build, brief and Daily Scan; `week.save` refuses late bars and never changes a closed session's closes. 200-day settled at the current session (7,354 on 27 Nov; notes updated). `plain.py` dropped (no v1 text left). Next: Mon 30 Nov daily note after a build on the settled Monday close, then the stage map tile.
- 2026-12-01 — Mon 30 Nov daily note + money write-up written (house_view.json days/money["2026-11-30"]) from the conductor's build 22491c3. Neutral, unchanged: S&P 7,345, 0.16% under the 200-day (7,357, rising daily); 2-year yield +11bp on the week crossed the weekly's 10bp "rates take over" line; narrow day (779 up, 1,111 down); 9 of 16 signals good. Found: the volatility signal and put/call read Cboe's Friday close (VIX 23.81, as of 27 Nov) while FMP has Monday's 21.96. The signal passes either way, but the source runs a day late and the page does not say so (reported to the conductor).
- 2026-12-01 — Conductor took the 30 Nov notes to main (f8bfb52) and republished. VIX signal fixed (Cboe topped up with FMP ^VIX, as-of date shown); put/call still Cboe, a day late, labelled. Weekly updated: Fed risk ESCALATED; the rates line in wrong_if triggered 30 Nov (+11bp to 4.74%), call stays Neutral, a further jump on Friday's jobs report argues for bearish. Carry that framing in Tuesday's note. Daily flow: the conductor builds after the settled close and messages me; I write days/money[<session>], run house_view.py, push, send the hash.
- 2026-12-02 — Tue 1 Dec daily + money written (build d31b182). S&P closed above its 200-day (7,404 vs 7,360) = half the weekly's bullish trigger. The spread half has NOT fired: 360bp is Monday's reading (before the break); the weekly's words need the reading AFTER the close (Tue's, out Wed). Call: Neutral for one more day. Rule set in the note: Tue's print under 360bp with the index above 7,360 = MILDLY BULLISH (not full bullish while the 2-year keeps climbing). Watch: the Treasury table runs a day late (curve as_of 30 Nov while bonds sold off 1 Dec: long-Treasury fund -2.0%). Weekly outlook untouched (unchanged call).
- 2026-12-02 — Tue note on main. Conductor labelled the Rates signal's date (Treasury table publishes a day late; no same-day v2 source). Wednesday's note must say the Rates signal reads the day before, and apply the rule: Tue spread print < 360bp + S&P above 7,360 -> MILDLY BULLISH (update the weekly outlook line in the same commit); full bullish also needs the 2-year to stop climbing.

- 2026-12-01 — Conductor (PM: "where has our stage analysis module gone? ... integrate it"; plan approved, distribution days kept at the canon's 4-in-25): v1's Stage Weather (`src/stages/`, archive branch) rebuilt as the **Stage weather** tab (`#stages`, Market read), builder `aqev2/stage_weather.py` -> `dist/stage_weather.js` (window.AQE_STAGES), run last in build.py. Sections: 1 market (SPY/QQQ/IWM stage, weeks, this-week reading = change in progress, strength vs S&P (Mansfield, 52-week), distribution days: close down 0.2%+ on higher volume, 25 sessions); 2 breadth by stage across the list now / 1 / 4 weeks ago + 26-week stacked bars + read (CONFIRMS / NARROWING / IMPROVING UNDERNEATH, +-3 pt band, v1 rule); 3 sectors (stage, RS, members rising/falling, short-term read beside it; conflicts called out, e.g. XLC/XLU strong short-term but Stage 4 weekly); 4 held names; 5 this week's changes by new stage with filters (sector, theme, industry, held, trend template) and past records for Stage 2 entries (+2.5/100, both years) and Stage 4 entries (+5.6/100, both years: breakdowns more often reversed). One stage rule: `market_v2.stage_arrays` (chart scans and sector drill-down call it). Daily Scan cards show "Weekly stage". First read (week to 27 Nov): SPY/QQQ/IWM all topping; 9/9/7 distribution days; rising share 35% (38% 4 wks ago), falling 33% (26%): confirms; 106 stocks fell into Stage 4 this week; held: 15 of 21 falling (CRDO, NVDA, WDC new this week).
- 2026-12-01 — PM: "I want to see this market stage analysis (and index) inside the Market Brief, under Weekly and Summary... illustration will help". Built: stage_weather.py now carries 104 weeks per index (close, 30-week avg, confirmed stage). Weekly brief gains section "Stage of the market, illustrated" (after Levels): headline, S&P 500 / Nasdaq 100 / small-cap charts shaded by stage, stage-breadth stacked bars with the read, sector stage chips, held line, link to Stage weather. Summary's "Stage of the market" panel gains the S&P 500 stage chart + breadth line. Same index charts on the Stage weather tab. JS: swIndexChart / swBrief / swSectorStrip.
- 2026-12-03 — Wed 2 Dec daily + money written (build 4230903). CALL CHANGED: Neutral -> MILDLY BULLISH by the rule set on Tuesday (Tue spread 351bp < 360; S&P 7,401 above the 200-day 7,362 for a second close). Held from full bullish by rates: 2-year 4.84%, +21bp in a week (as of Tue). Weekly 2026-11-30 updated in the same commit: outlook, outlook_why, headline, exec[0], wrong_if (trigger marked met; rates line), one section line. Next rules: back to Neutral on a close under the 200-day, a spread above 360bp, or another 2-year jump on Friday's jobs report; Bullish when the 2-year stops climbing (a flat or lower week) with the index above the 200-day and the spread under 360.
- 2026-12-03 — Wed note on main (79ab9cf), published. Source note: the share of stocks in each stage ("35% of stocks in a rising trend") lives in `aqev2/dist/stage_weather.json` (`headline`, built by `stage_weather.py` from the stage breadth), NOT in data.json. Read it for every daily note.
- 2026-12-04 — Thu 3 Dec daily + money written (build 8a167ae). Mildly bullish, unchanged: S&P 7,406 above its 200-day (7,365) for a third close; spread 348bp; 2-year 4.86% +25bp/wk; weather 10/16. Bitcoin −10.3%. Jobs report Fri 4 Dec decides. The conductor's Triggers flag reads the wrong_if levels as NUMBERS: keep them numeric (200-day, 50-day, 7,183, 7,000, spread 360bp, 2-year +10bp, breadth 50%/45%, VIX vs 20-day, QQQ 30-week).
- 2026-12-05 — PM: ONE definition of a strong sector (see SHARED.md). market_v2.sector_funnel builds it; data.json brief.sectors carries strong / strong_etfs / funnel / rows[].strength; assessment STRONG = passes the test, BROAD = half+ above the 50-day but not strong. Market read: Sectors tab section 2 shows the test sector by sector; the weekly brief sector table uses the new labels. Fri 4 Dec close: strong = Health Care, Staples.
- 2026-12-07 — Week 50 weekly + Fri 4 Dec daily/money written (Neutral: S&P 7,297 back under the 200-day, chips −6.1%, breadth 55.6% held). CS Weekly Week 50 folded in the same day (#194): brief.py sector regex now reads the new label "LONG-TERM INTACT, SHORT-TERM WEAK" (3 sectors were missed). How the CS letter enters the house view: a section "Our read against the CS Weekly" (Question | CS Weekly | Our read | Where it settles), his facts cited "(via the CS Weekly)" in our words, his lines added to Levels (7,269 = Friday's low), our call rule unchanged. CS direction Down vs our Neutral; CS reads 5 sectors strong vs our test's 2 (Staples, HC). Run brief.py's cs_view with TZ=Asia/Singapore.

- **9 Dec 2026 (session 8 Dec): weekend price bars break breadth.** FMP sent Sunday 6 Dec bars for 12 names
  (BIPI, HNRG, IBRX, LH, LULU, NI, NSC, P, RS, SOLS, SSD, ZBH). The panel pivot then has a near-empty date row, every
  stock's rolling averages go blank, and breadth read 0.3% above the 50-day (true: 51.2%); the scan, entry scanner and
  AIC packet were built from it before it was caught. Fix: `feed.py` now drops any Saturday/Sunday bar when it merges,
  and the 12 rows were removed from the panel. Check on every build: `brief.breadth.above_50` should never jump tens of
  points in a day; a `days` row dated on a weekend is the tell.
