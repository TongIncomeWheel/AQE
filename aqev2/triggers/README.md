# Triggers module (AQEv2)

Turns the desk's six sources into **levels to monitor** (PM, 3 Dec 2026: "translate all the information into actionable triggers ... run
30-minute jobs to monitor the market and check whether these triggers have been met, so it helps me with Trade Review before I execute").
Readings and levels only: AQE makes no decision and sets no size. The PM executes. Everything is v2: no `aegis/output`, no v1 alert machinery.

| Step | File | What |
|---|---|---|
| 1 Book (daily, inside the desk build) | `book.py` (+ `sources.py`, `common.py`) | Reads the six sources, writes `dist/triggers.json` + `triggers.js` (`window.AQE_TRIGGERS`) and checks every trigger once against each stock's last close ("at build"). |
| 2 Monitor (every 30 min) | `monitor.py` (+ `check.py`) | Fetches prices, marks every trigger, writes `triggers_status.json`. Plain Python, no AI. Run by `.github/workflows/triggers-monitor.yml`, which writes only to the branch `triggers-data`, never main. |
| 3 Desk | `aqev2/dist/index.html`, rail section **Triggers** | Trigger book (a card with chart + legend per stock), Market triggers, Log. Reads the status file live and says so when it cannot. |

## The six sources
| Source | Gives | Reads |
|---|---|---|
| Today's shortlist | priority and the "on my shortlist" mark | `dist/shortlist.json`, copied from the desk's artifact database (collection `shortlist`) by `shortlist_sync.py`. Missing = LOUD |
| Daily Scan | the scan's own check ("close above X within N sessions"), the skip-above line (do not chase), stop, +15% mark | `scan.json` `playbook.plans` (Main + Watch) |
| Entry Scanner | buy point (close above), stop (trades under), volume test, the no-buy flags and warnings (shown as "Blocked by") | `entry_scanner.json` rows with a set-up |
| TrendScan | drawn levels within 12% of the close, for book stocks only | `chart_scans.json` hits |
| Market read | the lines under "what would change the call": index closes (S&P 500) and manual checks for the credit spread, 2-year yield and breadth | `house_view.json` newest day + week `wrong_if` |
| AIC | each voice's "acts when" and "wrong if" sentences on ADVANCE and HOLD names; a level is read only from phrasings like "close above N" / "falls under N" | newest `aic/archive/<date>.json` |

## A trigger
`{id, ticker, scope stock|market, role, kind, level, vol_mult, vol_ref, sources[], texts[], valid_until, active_from, ref, manual_reason}`
- **role**: `acts` (what makes it actionable), `wrong` (invalidation: the stop), `block` (the scan's do-not-chase line), `target` (+15% mark), `market`.
- **kind**: `close_above`, `close_below` (a daily close), `price_above`, `price_below` (trades through), `manual`, `static` (a no-buy flag).
- Same level + same kind from several sources = ONE trigger listing every source and wording.
- A sentence with no level code can check ("a pullback to the 20-day average") is a **manual check** on ADVANCE and shortlisted names, with the reason; on HOLD names it is counted in the AIC source note, never silently ignored.
- `valid_until`: the source's own window ("within 5 sessions") or 10 sessions; `active_from`: a level written after a session applies from the next session, so that session's own bar cannot meet it.

## States (`check.py`)
Not yet / **Near** (within 1.5% of the level, PM 3 Dec) / Through it now: the close decides (close-based level, market open) / Price through, volume short / **MET** / Expired / Manual check / No price: not checked (LOUD).
MET means: acts = actionable, wrong = **INVALIDATED**, block = do not chase, target = reached. A level met stays MET with the time first met (a close-based level until it expires; an intraday touch for that session).
A stop is "broken" only when price trades strictly under it (a stop set at today's low has not been broken by today's low).
Volume tests compare the day's volume so far with a typical U-shaped day: approximate until the close, and the page says so.
**Every trigger is re-checked against the latest close/quote whatever the age of the source** (PM 3 Dec; the AIC run is dated 1 Dec but its levels are read against 2 Dec's close). The card shows both the time of the reading (the source's session) and the time of the check.

## Monitor
- Hours: US regular session 09:30-16:00 New York = **22:30-05:00 Singapore in winter** (21:30-04:00 in summer). Weekends and US holidays skipped (FMP holiday table; early closes honoured). One settling run in the 45 minutes after the close uses the official end-of-day bar, so close-based levels settle on the real close, not an after-hours print.
- Prices: FMP `/stable/quote?symbol=` (one call per symbol; **batch quote is not on the plan, 402**), end-of-day bar after the close. ~105 calls a run at 4 a second (about 35 s), well inside the shared 300 a minute. A name with no quote reads "No price: not checked" and the status says PARTIAL; over half missing = FAILED (job goes red).
- Run: `python aqev2/triggers/monitor.py` (acts only in market hours) or `--force` (dry run, labelled as last close).
- Schedule: GitHub Actions cron `3,33 13-21 * * 1-5` UTC (covers winter and summer hours; the script decides). Needs the repository secret `FMP_API_KEY`. GitHub may run a scheduled job minutes late; the page shows the age of the last check.
- Results: branch `triggers-data`, file `triggers_status.json` (raw URL read by the page). Board only; no push alert (PM 3 Dec).

## Shortlist
Ticks on the desk (Entry Scanner, Daily Scan, TrendScan) are saved in the browser (key `shortlist`) and mirrored to the artifact database collection `shortlist` (needs the page to declare `db` and `user`; if the database is unreachable the Today's shortlist tab says "Not saved to the cloud" in red).
The book is built from a cloud copy: a Claude session lists the collection with ArtifactData, saves the rows as JSON and runs `python aqev2/triggers/shortlist_sync.py rows.json` before the build. Shortlist names that are not in any other source have no levels yet and are shown as such. Names ticked after the last build are not monitored until the next build.

## Tests
`python -m pytest aqev2/triggers/tests -q` (no network): sentence reading, near/awaiting/partial/met/expired/manual states, stop-at-the-low, sticky MET, next-session activation, winter hours, holiday, early close, summary wording.

## Known limits
- The AIC archive is whatever the last run was; its voices' wording is read, never re-run. AIC-only names carry the chart from that run, which can be one session older than the scan's: the card says so and the monitor reads them live.
- TrendScan levels have no direction of their own: a drawn level under the close is a "wrong if close below", above it an "acts when it closes back above".
- No source for the credit spread, 2-year yield or breadth intraday: manual checks.


## Control, green rule, Macro watch (PM 3 Dec, later)
- **Rail:** Control (first), Trigger book, Macro watch, Log. Top of Control and Trigger book: the Macro band (blue/gold, never green), then the green strip ("12 to act on: ADPT above 31.34, stop 29.39" or a calm "Nothing to act on right now" with the time of the last check).
- **GREEN = actionable now, and only then.** An acts-when level is MET on a confirmed close or touch, the volume test passes, no wrong-if level is hit, the scan's do-not-chase line is not active, the stock is not on a no-buy list, the Entry Scanner's stop fits and its own trigger test is met, the level was crossed within 3% (not extended), a stop exists under the price and is no wider than 10%, the macro backdrop has no contradicting line met, someone firm named the level (Entry Scanner, Daily Scan or an ADVANCE voice, not only a holding voice) and a LIVE check exists. Anything less is amber with the one reason; near = soft amber; not yet = grey; invalidated = small red; muted = faded. Without a live check nothing can be green.
- **Switches** (Control tab): master on/off; coverage (Shortlist only / Shortlist + AIC advance and hold + Entry Scanner set-ups / Everything; automatic = the middle one when the shortlist is empty, said in words); per-source switches; per-level switches everywhere a level is listed; mute a stock; turn everything on / every level off. Muted levels stay visible, faded, with the reason ("Not being watched, and why").
- **Where the switches live:** browser + artifact database (collection `triggers_control`, doc `settings`). The GitHub monitor cannot read the artifact database, so it does NOT read the switches: it checks every trigger every time (about 107 calls) and the PAGE applies the switches to the status file, so "Being monitored today" is exactly what the page counts and shows. A red note appears if the database is unreachable (switches then live on that device only).
- **Macro watch** (class `macro`): the Market read's "what would change the call" levels plus every `consider` line of every Adhoc insight (`sources.insights`). Readable by code: index close levels (S&P 500), SPY vs RSP over 21 sessions (monitor fetches both histories). Everything else is a manual line with its reason (spread and 2-year yield come from a day-late table; group strength has no number). States: Confirms the view / Contradicts the view / Unchanged / Manual check, relative to the source's own call. "Macro: N of M checks changed since yesterday" uses `macro_yesterday` in the status file. A macro state never changes a stock trigger's status (it can only turn a would-be green amber when a contradicting line is MET).

## Weather source (PM 3 Dec: "we start with watching WEATHER today")
- `weather.py` turns the ONE Weather reading's **16 checks** (`weather_one` in `dist/data.json`; rules in `market_v2.py` / `brief.py`) into mechanical records: rule in plain words, threshold, value, Met / Not met / Manual check / No price. Three are **live** (QQQ daily trend, QQQ above a rising 5-day line, VIX under its 20-day average): the monitor reads QQQ and ^VIX price history plus a quote and recomputes them every 30 minutes with the same rules (`weather.evaluate_live`). The other 13 are close-of-day numbers (breadth, stage, relative gaps, credit spread, 2-year yield, the PM's own tape) read from the build, shown "once a day, as of <date>".
- The numbers are recomputed from the build's own values and compared with its pass/fail: a disagreement is shown as "The check differs" (test: `test_weather_numbers_agree_with_the_build_reading`).
- Weather sits at the top of the Trigger book and of Control, in the blue/gold band: **never green, never an order cue**. Intraday the live ones read "Met now (the close decides)". Without a live check the live ones show the build-time reading and say so.
- **Defaults (PM):** the Weather source is ON and every other source starts OFF, so today only the Weather is monitored; the green strip says so. "Turn everything on" switches every source on. Saved choices (browser + db) override the defaults.

## The market flag card (PM 4 Dec: "too heavy, hard to read")
ONE card at the top of the Trigger book and of Control replaces the Weather band and the Macro band (`flag.py`, `trFlagCard` in the page):
- **Big word** = the Market read's current call (`house_view` newest day `outlook`): Bullish / Mildly bullish / Neutral / Bearish. Blue bullish, gold neutral, red bearish; never green.
- **One flag line**: No change / Turned bullish / Turned bearish (the call changed within the last 10 sessions, with the date) / **U-turn** (a watched S&P 500 level broken then recovered, or the reverse, within 3 sessions, the recovery in the last 3 sessions).
- **Nearest change**: the closest not-yet-crossed level, in plain words and % away. Levels (only these, all from the Market read's wrong-if lines and the Weather checks; a tripwire test fails if the Market read stops carrying them): S&P 500 close vs 7,575 / 7,362 / 7,183 (with fewer than 45% of stocks above their 50-day) / 7,000 / 7,354 (with the junk spread narrowing); junk spread back above 360bp; 2-year yield +10bp or more on the week; stocks above their 50-day under 50% and under 45%; VIX above its 20-day average; QQQ weekly close vs its 30-week average (708).
- **Level hit: Market read to re-rate** when a watched level is crossed that was NOT already crossed when the current call was written (the baseline is kept in `triggers.json`/`triggers_status.json` and resets when the Market read writes a new call).
- **Show all checks** (one click) holds the 16 Weather checks and every Macro watch line.
- Computed twice with the same code: at the build (S&P history from FMP when reachable, daily numbers) and by the monitor every 30 minutes (live S&P quote, live VIX, same daily numbers); without a live status file the card says "No live check". A number that cannot be read is said (`sp_missing`, "not read"), never guessed.

## Two pages (PM 4 Dec, very clear)
Under Triggers in the rail there are exactly TWO pages:
- **Control**: controls ONLY. Monitoring on/off; "Watch my shortlist only" / "Watch everything" (picked automatically from whether the shortlist is empty until the PM chooses); one switch per source (Weather, Entry Scanner, Daily Scan, AIC, TrendScan, Market read, Adhoc insights); Turn everything on / Turn every level off / Unmute everything I muted. No cards, tables, status text or banners.
- **Monitor** (was Trigger book): the one-card market flag; the green "act now" strip (or "Nothing to act on" with the last check time); "Getting close" (the 5 nearest names that are not yet met, plus any shortlist name whose wrong-if was hit); ONE line of what is being watched ("Watching 16 Weather checks; 9 met; next check 22:33 SGT"); a single small stale-check / no-live-check line. Everything else (the 16 Weather checks, Macro and Adhoc lines, the full "Being monitored today" list and "Not being watched, and why", the Log, the source table, every stock with its chart, levels and per-level switches) sits behind ONE click, "Details".
The separate Macro watch and Log rail items are gone; their content lives in Details.

## Monitor's small control card, and the three-block Control page (PM 4 Dec, later)
- **Monitor**: under the market flag a small card: Monitoring on/off, "Shortlist only" / "Everything", "N of 7 sources on", a **Suggestion pending** chip when the Market read's suggestion differs from what is on, and "More control" to the Control page.
- **Control** has three clearly separate blocks. **1 Watching now**: counts, master switch, coverage, the 7 source switches, then (collapsed) the Weather checks and every watched stock with its levels and switches. **2 Default today**: what is watched if the PM touches nothing = the 16 Weather checks plus the shortlist names once there are any (the stock sources are on by default but coverage is "shortlist only"; the two macro sources are off); "Go back to the default" resets everything. **3 Suggested by the Market read**: extra watching the current call recommends, each a one-line reason and an **Add** button; **never auto-enabled**.
- **Suggestion table** (fixed code, `TR_SUGG` in the page, keyed on the call word, no judgment text): Bullish / Mildly bullish -> add every Entry Scanner set-up; add the committee's ADVANCE names near their level (within reach of an acts-when level). Neutral -> keep narrow: shortlist plus the committee's ADVANCE names only (also drops the other extras). Bearish -> watch only the wrong-if levels (stops) on shortlist and held names (held = the Journal's names in TrendScan's held book, when they are in the trigger book); switch off the buy-side extras. A "Level hit: Market read to re-rate" shows a note to re-check the shortlist's wrong-if levels now, with a link. Suggestions recompute whenever the Market read writes a new call (they read the flag's call at render).
- Settings (`triggers_control/settings` in the db and the browser): `extras` {es, aic_adv, aic_near, held, wrongOnly} were added to the earlier fields. Check: `node aqev2/triggers/tests/ui_suggestions.js <status.json>` (Playwright, mocks each call word).

## Plain words, modules, and the market card checklist (PM 4 Dec, after review)
- **Plain English only** on both pages: saving shows nothing when it works and "Your choices are saved on this device only." when it cannot; no "database", "baseline", "tripwire", "book", "build" or file names reach the PM. `tests/ui_suggestions.js` scans both pages for those words and fails if one appears.
- **Chip**: "Market read suggests N more watches: review" links to the suggestions block on Control (scrolls to it).
- **Control is organised per module**, one row each: Weather; Market read levels; Adhoc insights; Entry Scanner; Daily Scan; AIC; TrendScan. A row = a switch + a count + an expandable list of what it watches with a switch on every item. The Market read row lists its 11 levels (S&P 500 close 7,575 / 7,362 / 7,183 with fewer than 45% of stocks above their 50-day / 7,000 / 7,354 with the junk spread narrowing; junk spread above 360bp; 2-year yield +10bp on the week; stocks above their 50-day under 50% and under 45%; VIX above its 20-day average; QQQ weekly close vs its 30-week average) each with its own switch and its state. The Adhoc row lists the "food for consideration" lines. The stock modules list their stocks (collapsed) with a switch on each level and "Mute this stock". Defaults: Weather, Market read levels and the four stock modules on (stocks only for the shortlist); Adhoc insights off.
- **Monitor's market card** carries a compact two-column checklist of the levels that are on, each "Met" / "Not met" with its current value; "Nearest change" and "Level hit" are worked out from the same list, so switching a level off removes it from all three.

## Monitor is read-only (PM 4 Dec, correction)
The Monitor market card is the call word, the flag line and the nearest change (plus the "Level hit" notice when one is crossed). It does not list the levels. Monitor shows no list of what is watched beyond the single watching line, and no switches: the module rows, the 11 Market read levels with state and value, the Weather checks, the Adhoc lines and every per-stock level switch live only on Control. Monitor's Details holds the price check, the log, and every stock with its chart and read-only levels. `tests/ui_suggestions.js` asserts all of this.

## Control page: one open card per module (PM 4 Dec)
Control shows seven cards, always open, no dropdowns. Each card header has the module name, a count ("8 of 11 on") and one big switch for the whole module; the body lists every item with its own switch. Weather (16 checks) and Market read levels (11, with state and current value) sit in a two-column grid on desktop (one column on a phone). Adhoc insights scrolls inside a fixed height. The four stock cards (Entry Scanner, Daily Scan, AIC, TrendScan) span the full width, list stocks with a switch each, and say in words when the shortlist leaves none. Control carries no status banner.

## Monitor is a live board (PM 4 Dec, evening)
Monitor is one top strip (call word, flag, nearest change, "Price check HH:MM · next HH:MM" with a pulsing dot when the check is under 35 minutes old, grey otherwise), the small control card, one muted "Watching N names · M levels" line, and three tiers of tiles. GO = every green rule met (shows the level held, price now, stop, risk per share, shares for the PM's 1R $620 as arithmetic only, and the do-not-chase line when there is one). READY = within 1.5% of an acts-when level, or through it and waiting for the close or the volume. BROKEN = a wrong-if level hit on a watched name. Names that are met but held back (not a firm source, extended, blocked) are not READY: they are in Details > every stock. Tap a tile for a drawer with the chart, every level and who asked for it. The page re-reads the status file every 60 seconds without a reload and flips a tile whose tier changed. Open or closed is decided from the New York clock (`trPhaseNow`), never from the phase the last check wrote. Browser check: `tests/ui_board.js`.

### The market flag's moving lines are computed, not typed (4 Dec)
The S&P 500's 50-day and 200-day averages (levels `sp50d` and `sp200d`) are worked out by `flag.ma_levels` from the S&P 500 closes (`fmp_closes`, 330 calendar days) at every book build and every monitor check, so they move daily. If the closes cannot be read, the monitor uses the last build's numbers (`fallback_mas`); with fewer than 200 sessions the level reads "not read" and the card says why (`sp_missing`). The QQQ 30-week average in its wording comes from the Weather numbers. The other S&P numbers (7,183, 7,000, 7,354) are fixed numbers the Market read wrote; a test checks they are still in its wrong-if lines.

## The gate, the buy levels and the evidence (PM design, 4 Dec night; supersedes the four-source build)
`funnel.py` reads the published files; the page applies the PM's switches.
- **Gate** (not a source): a name is watched only if it is in a strong group (industry rank in the top 30%, or the Entry Scanner's groups layer says strong) OR a top-8 theme, AND it is an RS leader (RS rank in the top 20%; the scan's `rs_rank`, else the Entry Scanner's, else the sector table's, else the Entry Scanner's leader layer). Skipped by the committee's ADVANCE names and the Open rebounds lane. Switching a gate filter off removes that requirement; switching the Daily Scan card off removes the whole gate.
- **Buy levels come from one place:** the Entry Scanner's set-ups (buy point, stop) and the acts-when of the voices on ADVANCE for the committee's ADVANCE names. The scan's own check lines, the trend template, TrendScan's drawn lines and the HOLD voices' levels are no longer buy levels.
- **Open rebounds lane:** Daily Scan set-ups starting with Flush or Retrace. The trigger kind is `open_gap`: judged once, from that day's own open (`check.evaluate`: never a stale bar), MET if the open is under the scan's skip line (2% above the prior close), SKIPPED otherwise. Before the open the tile is READY ("open check"); inside the limit it goes through the green rules; a skip drops it. The monitor now keeps each quote's open and prior close.
- **Evidence ranks, never adds:** one dot for the scan's odds leaning up (rise15 > drop10), up to three for committee voices on ADVANCE or HOLD at conviction 4 or 5 (a PASS vote never counts), one for a TrendScan hit (AVWAP test, weekly triangle, Stage 2, broke up) in a top-8 theme. Tiles sort by ADVANCE first, then dots, then distance.
- **Flip badge:** always for a committee ADVANCE name ("drops to HOLD under X"); for a HOLD name one vote short only if it passes the gate.
- **GO rule:** the stop must be within 8% of the price (it was 10%).
- **Control:** four cards, each saying what it contributes (Daily Scan: gate + evidence + lane; TrendScan: evidence; Entry Scanner: buy levels; AIC: buy levels + evidence), with its switches, its validity rule and the names it touches.
Tests: `tests/test_triggers.py`, `tests/ui_suggestions.js`, `tests/ui_board.js`.

### Verdict badge, valid-until and expiry (PM, 4 Dec, late)
- A tile for an AIC name carries the verdict badge with the price state, e.g. "ADVANCE 4/7 · READY · 0.4% to 258.98", and ADVANCE names sort first inside each tier.
- Every tile says "valid until <date>" (the valid-until date of the level it shows). A level whose date has passed is not watched: its tile drops off the board, and the monitor writes one Log line per stock ("2 levels passed their valid-until date and dropped off the board: ..."). The Details panel (price check and Log) follows every 60-second re-read.
- Each section card on Control states its validity rule in one line.
- "Any voice at conviction 4 or 5" counts only voices on ADVANCE or HOLD, never a PASS vote.

## Refresh ticked, and when and why a name changed (PM, 4 Dec, before the open)
- **Tick and refresh.** Every tile has a tickbox; "Refresh ticked (n)" re-checks only the ticked names from the page, with the viewer's own FMP connector (`claude.use("mcp")`, tool `quote`, no token in the page). The connector takes one symbol per call (a comma batch returns nothing), so the page tries one batch and then falls back to a call per name. `trEvaluate` is a line-by-line JavaScript port of `check.evaluate`; `trStock` then gives the tier by the same rule. A refreshed tile says "checked 22:41 SGT by you" and the rest "by the monitor"; the monitor's next check replaces the reading. Nothing is written to GitHub. Without the connector (outside Claude) the button is greyed and says so; "Run the full check on GitHub" is always there. The page needs this capability declared when published: `mcp: {servers: [{server: "FMP", tools: ["quote"]}]}`.
- **Same rule in Python and JavaScript.** `tier.py` is the tile rule in Python (the monitor has no PM switches: every module on except Adhoc insights, every stock covered). `tests/ui_parity.js` (with `tests/parity_gen.py`) feeds both rules the same inputs: 28 made-up quotes for the checker, and every stock on the real status and on a status where every level is pushed through every state. They must agree on the word, level, stop, price and reason.
- **History.** The monitor writes `names[ticker] = {tier, word, since, changes: [{from, to, at, at_iso, session_date, price, level, reason, checks}]}` into triggers_status.json and carries it across runs (it reads the previous file from `triggers-data` first; 30 changes kept per name). `checks` = level, volume, extension, stop, market, live, clean, each `{ok, text}`. The page shows the last change on each tile, a "Changes today" strip (latest first, tap to open), and the full history with ticks and crosses in the drawer.
