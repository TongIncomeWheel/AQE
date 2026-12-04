# Triggers: agent memory (`aqev2-triggers`)

Read `aqev2/agents/SHARED.md` first. Owns the **Triggers** section (left rail): Trigger book, Market triggers, Log. Details: `aqev2/triggers/README.md`.

## PM decisions (3 Dec 2026, via the conductor)
- Brief: translate Daily Scan, Entry Scanner, today's shortlist, TrendScan, Market read, AIC verdicts and write-ups into levels to monitor; 30-minute jobs check them so the PM can Trade Review before he executes. Readings and levels only.
- Shortlist: through the artifact `db` (collection `shortlist`); localStorage stays the fallback and the page is LOUD if the db is unreachable.
- Monitor: GitHub Actions cron every 30 min, Python only, results to the branch `triggers-data`, never main; FMP_API_KEY repo secret (the PM adds it). Board only, no push alert.
- Near = within 1.5% of price. Always re-check every trigger against the latest close and show both the reading time and the check time (ADPT/GEO: AIC dated 1 Dec, 2 Dec close already above 31.34).

## Built (branch `claude/triggers`)
`aqev2/triggers/` (common, sources, book, check, monitor, shortlist_sync, tests, README), `.github/workflows/triggers-monitor.yml`, `dist/triggers.json|js`, page code before `const VIEWS=` in `dist/index.html` (triggersTab, trMarket, trLog, slPush/slPull), rail section Triggers, `triggers.js` in bundle.py, a build.py step (last, before the bundle).

## Later PM requirements (3 Dec, via the conductor), built
Control tab with switches and "Being monitored today"; green-only board (quiet rows, green strip); Macro watch as a 7th source (Adhoc insights `consider` lines + Market read levels). The GitHub monitor cannot read the artifact db, so switches are applied by the PAGE (stated in the README and on the page). Green rule list is in the README: tighten or loosen it with the PM.

## Weather first (3 Dec, PM: "deploy the ALERT module; we start with watching WEATHER today")
Branch `claude/triggers-weather`: `weather.py` (16 checks), monitor reads QQQ/^VIX for the 3 live ones, Weather panel at the top of Trigger book + Control, source defaults Weather ON / others OFF. Never green.

## Market flag card (4 Dec, PM: Alert module too heavy)
Branch `claude/triggers-flag`: `flag.py`, one card (call word, flag line, nearest change, Level hit) replaces the Weather and Macro bands; everything else behind 'Show all checks'. Objective restated by the PM: a pre-trade check on shortlisted names; Weather/Macro is ONE flag.

## Facts worth keeping
- FMP: `/quote?symbol=` and `/historical-price-eod/full` and `/historical-chart/30min|5min` work; **batch-quote, batch-quote-short, batch-index-quotes are 402**. `^GSPC` quote works (URL-encode the caret).
- Winter (EST) US session = 22:30-05:00 SGT; the brief's 21:30-04:00 is summer.
- Scheduled-task tool minimum is normally hourly; NOT tested for 30 minutes. GitHub Actions is the route.
- An after-hours quote can differ from the close (CACI 630 vs close 679 in a first test was a stale chart, not the quote); the settle run uses the end-of-day bar.
- Entry Scanner reads TGT as "not triggered" while the last close (176.26) is above its pivot (171.91): the book prints both and flags it (delayed episodic pivot rule). Ask the Daily Scan agent.
- AIC-only names carry the AIC run's chart (one session older than the scan's); the card says so.

## Open
- Unverified: can the PUBLISHED page fetch raw.githubusercontent.com (artifact CSP)? Test after the first publish; fallback = status through the db or the conductor republishing `triggers_status.js`.
- Unverified: 30-minute scheduled-task interval (not needed if GitHub Actions is used).
- The page must declare `db` and `user` (and keep `comments:{composer_only:true}`) before the shortlist mirror works.
- The shortlist copy into `dist/shortlist.json` needs a Claude session (ArtifactData list + shortlist_sync.py) before each build; until the first copy the source reads MISSING (loud).
- Dry-run result for the 2 Dec session is in the PR description.

## Log
- 3 Dec 2026 (later): Control tab, green rule, Macro watch, scanner gate (a crossed buy point whose set-up rule is not met stays amber), '-100' indicator readings no longer read as prices, acts levels must be upward breaks.
- 3 Dec 2026: design approved; package, monitor, workflow, desk section and tests built; dry run on the 2 Dec session (104 stocks, 569 triggers).
- 3 Dec 2026 (evening): Weather source built (16 checks, 3 live, 13 daily); defaults Weather only. PR from `claude/triggers-weather`.
- 4 Dec 2026: market flag card built (flag.py, 6 tests incl. a tripwire that the levels still come from the Market read / Weather checks).
- 4 Dec 2026 (later): PM correction: exactly two pages, Control (controls only) and Monitor (everything you read; the rest behind one 'Details' click); Macro watch and Log rail items removed; coverage is now 'Watch my shortlist only' / 'Watch everything'.
- 4 Dec 2026 (later still): Monitor gets a small control card (on/off, shortlist/everything, N of 7 sources, Suggestion pending chip); Control becomes three blocks (Watching now / Default today / Suggested by the Market read) with a fixed suggestion table keyed on the call word; defaults now Weather + shortlist names (stock sources on, coverage shortlist only, macro sources off). UI check: tests/ui_suggestions.js.
- 4 Dec 2026 (PM angry, 3 faults): plain wording audit (ui_suggestions.js scans for jargon), the pending chip became 'Market read suggests N more watches: review', Control became one row per module with per-item switches (Market read row lists its 11 levels), Monitor's market card got the levels checklist. Defaults now include the Market read levels.
- 4 Dec 2026: PM correction: MONITOR IS READ-ONLY. The market card lost its 11-level checklist (call word, flag line, nearest change only); Details lost the weather/macro/being-monitored lists, the source table and all switches. What is watched lives only on Control.
- 4 Dec 2026: PM UI feedback on Control: the dropdown module rows became always-open cards (header: name, count, big switch; body: every item with a switch; 2-column grid on desktop, 1 on phone; stock cards full width and listing covered stocks with a switch each). Removed the 'saved on this device only' line from Control (save logic unchanged). Browser check: 269 ok.
- 4 Dec 2026 (evening): Monitor rebuilt as a live board for the PM's 22:30 SGT live test: top strip, GO / READY / BROKEN tiles, drawer, 60-second quiet re-read. Fixed the 'market is open' bug (the test used the phase written in the last check; now `trPhaseNow` reads the New York clock). 'Met, not clean' names are deliberately not READY. With an empty shortlist the board says so in words (choose Everything). Tests: `tests/ui_board.js` (1 GO, 3 READY, 1 BROKEN mock; 44 ok) and `ui_suggestions.js` (269 ok).
- 4 Dec 2026 (evening): the flag's S&P 50-day and 200-day levels were hard-coded from the 2 Dec Market read (7,575 / 7,362) while the lines move daily; they are now computed from the S&P closes each build and check (3 Dec: 7,569 / 7,365, matching the Market read). Ids renamed sp7575/sp7362 -> sp50d/sp200d. Still fixed by the Market read's own wording: 7,183, 7,000, 7,354 (tripwire test).
- 4 Dec 2026 (late evening): PM spec: four sections (Daily Scan, TrendScan, Entry Scanner, AIC) bring names in through filters (`funnel.py`); each is a Control card with a section switch, filter switches and its names, and feeds the Monitor tiles with a DS/TS/ES/AIC tag; AIC tiles carry a verdict-flip badge. Default mode is now 'Sections'. On the 3 Dec data: Daily Scan 42 names, TrendScan 18, Entry Scanner 14, AIC 78, 93 distinct names, 570 levels. Not in any published file: the 150-day average and the 52-week-low line (so the trend template carries 50-day, 200-day and the 75%-of-52-week-high line). Industries are ranked among those with a name on the scan (the only place industry rank is published).
- 4 Dec 2026 (night): verdict badge + ADVANCE-first sort, valid-until on every tile, expired levels dropped with a per-stock Log line (monitor.expired_log), validity rule per section card on Control; conviction filter no longer counts PASS votes (book 111 -> 80 names). The four-section build is PAUSED pending the PM's tighter design: do not extend funnel.py until the conductor relays it.
- 4 Dec 2026 (night): the PM said YES to the tighter design: the four-source build is replaced by a GATE (strong group or top-8 theme, and RS leader; ADVANCE names and the Open rebounds lane skip it), buy levels from ONE place (Entry Scanner set-ups + the ADVANCE voices' acts-when), the Open rebounds lane (`open_gap` kind, judged once from that day's own open), and EVIDENCE that only ranks (dots on tiles, sort by dots). GO stop cap 8%. On the 3 Dec data: 40 names with buy levels, 13 watched in Sections mode (2 Entry Scanner set-ups pass the gate, 10 lane names, SN), READY 12. Open question for the conductor: the scan's `rs_rank` is coarse (0.25 steps) and disagrees with the sector table's RS for some names (IOVA 0.25 vs 97). Entry Scanner MA set-ups arrive automatically if they carry pivot and stop.
- 4 Dec 2026 (night): tick + Refresh ticked (page-side, FMP connector `quote`, one call per symbol because the comma batch returns nothing; JS `trEvaluate` ported from `check.evaluate`), `tier.py` (the tile rule in Python) so the monitor records `names[].changes` (when, why, GO checks) in the status file, the Changes today strip, last-change line on tiles and the drawer history. Parity tests `tests/ui_parity.js` + `parity_gen.py` keep JS and Python identical. Branch `claude/triggers-monitor-v2` (off `claude/triggers-gate`, which holds the gate design). The page declares `mcp: {servers:[{server:"FMP",tools:["quote"]}]}`. Filters done the same night: read-only chips with counts (status, source, committee verdict, strong group, ticked, changed today) and a search box, remembered in localStorage + db doc `triggers_control/view`; strong group uses `entry_scanner.json strong_group.tickers` when published, else the gate flag.
- 4 Dec 2026 (night): one cadence (5-minute monitor; page constants TR_CADENCE_MIN=5, TR_LATE_MIN=15; next-check calc, late line, dot and every wording follow it); dates on every time on screen; RS leader / strong group chain now: #174 fields (`rs_leader`, `rs_pct`, `strong_group`, `entry_scanner.json strong_group.tickers`) when present, else the desk-wide sector table, else Entry Scanner RS rank, else the scan's coarse `rs_rank`. Watched count stays 13 on the 3 Dec data (only 3 of 29 Entry Scanner set-ups are RS leaders on the desk-wide measure), so it is not a coarse-rank artefact. When #174 lands: merge main (sources.py conflict: keep main's `allowed` check and #174's moving-average gate) and re-run the book.
