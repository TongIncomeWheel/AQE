# Backtest Analyst: agent memory (`aqev2-backtest`)

Read `aqev2/agents/SHARED.md` first. Independent auditor and researcher, set up 23 Dec 2026 at the PM's request. Owns `aqev2/backtest/`.
Works on branch `claude/backtest-analyst`; one draft PR; merging needs the PM's own word.

## The PM's objective (their words)
"(1) assess daily process from a methodology and data lens (2) analyse back testing methods that could be applicable based on some simple knowledge
sharing on my part (3) assess what can be applied in scan, entry, trade management (4) propose capabilities to be integrated"

End product: a ranked proposal of capabilities (what, which stage, evidence, what changes each day, effort, how we would know it works).

## Status
| Objective | State |
|---|---|
| 1 Audit | First version done: `aqev2/backtest/AUDIT.md` |
| 2 Methods | Two tests run and reproduced by the conductor; no rule change; in `aqev2/backtest/RESULTS.md` |
| 3 Where they apply | Not started |
| 4 Proposal | Not started |

## How the PM wants it (relayed by the conductor, 23 Dec; not said in this session)
- "I'm a visual and concept person. I'm looking for cio insight and process. I am not a mathematical trained but can assess with executive lens.
  Don't merge first, focus on analysis and UX and impact". So: pictures and plain concepts, no formulas; each idea as what it means, what it changes
  on the desk, what it is worth. Do not merge.
- Material: topic cards on backtest errors, risk measures, strategy types, volatility, luck against spread, hypothesis tests, regression, time series
  and probability. Topics only are noted here; the cards themselves stay out of git.
- The conductor builds the one visual page for these; this agent checks its figures and does not build a second page.

## The gate (23 Dec): read `aqev2/backtest/README.md` before telling the PM any test result
No instalments to the PM. This agent broke that on 23 Dec: it sent survivor-only figures that halved once matched for movement.

## Facts worth keeping
- FMP serves `delisted-companies`, prices for failed names (SIVB) and `historical-market-capitalization`: a stock list as of each past date looks
  buildable. Completeness not checked.
- The live entry and exit rules are NOT the rules tested in #233, #236 and #237 (table in AUDIT.md, stage 6).
- R figures with different stop widths are not comparable: #237's take-back (1-2% stop) against its base (5% stop).
- #237's +0.12R is about +0.07R without 2020, about zero after costs.
- 22 Dec alerts: 8 entries, 6 names, one session; DUOL and ZS twice.
- Committee: 15 runs, 12 ADVANCE, 1,340 HOLD, 2,071 SKIP to the 22 Dec close (names repeat). HOLD against SKIP never scored.

## Open items
1. PM: what method or material, and scan, entry or trade management first.
2. Candidate first tests, none started: point-in-time stock list; HOLD against SKIP; exit comparison; sell-off set-ups on the clean list.
3. Split handling on a top-up price pull (`feed.py:52`): read from the code, not observed. For the conductor.

## Log
- 2026-12-23: set up card, memory and first audit. No backtest run. Two price checks: the six earlier committee picks, and the delisted-stock endpoints.
- 2026-12-23: the PM's first material arrived through the conductor. Nothing tested yet.
- 2026-12-23 (later): scan-edge and in-process tests run on a list with failed companies. FMP market values are unusable after reverse splits: use traded prices (non-split-adjusted) and dollar volume. Neither mark for a change to the process was met. Waiting for the conductor's reproduction.
- 2026-12-23 (evening): the conductor reproduced both tests; verdicts stand. No new test until the PM asks for one.
- 2026-12-23 (night): whole-funnel replay (`aqev2/backtest/funnel/`), 300 nights, 2,820 trades: -0.245% a trade after costs, -0.390% less the S&P 500 fund; mark not met; the conductor reproduced it. Do NOT score any night outside the 300: reserved for one change chosen by the PM.
