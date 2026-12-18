# Pilot routine: one US session, end to end (PM, 10 Dec 2026)

The PM travels 10-23 Dec. Each weekday morning (SGT), after the US close, a fresh cloud session runs this file from top to
bottom: the daily update, the AIC, the pilot watch list, the trigger arm, the publish, the merge, the pilot log.
The PM watches the desk and the Monitor and trades (paper or real) on their own. **AQE makes no decision, sets no size,
and places no order. Never touch Tiger or IBKR in this routine.**

Read first: `CLAUDE.md`, `aqev2/agents/SHARED.md`, `aqev2/pilot/watch.py` (the list rule), `.claude/skills/aic/SKILL.md`.
Plain English, answer first, LOUD on anything missing. Singapore time. `git add` only the files you touched.

## 0. Is there a session to run?
- `D` = the newest US session that has closed (New York date). Weekends and US holidays (`aqev2/triggers/common.py`
  holidays): if there is no new session since the last pilot log in `aqev2/pilot/log/`, push a one-line notification
  ("No US session since <date>; nothing run") and stop.
- After the session of `end` in `aqev2/pilot/config.json` (23 Dec), run the **final review** (section 9) instead.

## 1. Data (a fresh clone has no price file: the first feed pulls ~3 years, about 11-15 minutes on a fresh clone)
```bash
TZ=Asia/Singapore python3 aqev2/feed.py
```
Run it in the background with a long timeout. It must print OK and the newest session must be `D`. FAILED or an older
session: stop, push a notification with the reason, and write the pilot log with `daily_system.failed`.

## 2. Shortlist sync (the PM's ticks on the desk)
`db_list` on artifact `d2abf11c-46a0-4cd4-9bb0-299abeef5cb2`, collection `shortlist`, `as_file:true`, `limit:1000`;
write the rows as `[{id, data}]` to a scratch file; `python3 aqev2/triggers/shortlist_sync.py <file>`.
If the artifact tools are not available in this session (scheduled sessions may run without them), keep the committed
`aqev2/dist/shortlist.json` and say so: the follow-up task (section 10) syncs the shortlist and re-arms later in the morning.

## 3. Build, pilot list
```bash
TZ=Asia/Singapore python3 aqev2/build.py
python3 aqev2/pilot/watch.py list
```
`build.py` ends with the trigger book; the pilot list is written after it (it needs the day's sectors and candidates).

## 4. House view
Follow `.claude/skills/market-brief/SKILL.md` for session `D`: `days[D]` and `money[D]` in `aqev2/dist/house_view.json`.
On a Friday session also the weekly view. Then `python3 aqev2/house_view.py`.

## 5. AIC
Follow `.claude/skills/aic/SKILL.md` exactly for session `D` (7 voices in parallel, check, contest, QA seat, asks,
round 2, digest, chair, assemble). Lessons in `aqev2/agents/aic/MEMORY.md` (tell the QA seat the merged forms are FILES
`forms/<voice>.json`; respect the character limits).

## 6. Rebuild with the AIC and the pilot list, publish
```bash
TZ=Asia/Singapore python3 aqev2/build.py      # the trigger book now has the AIC levels and the pilot names' levels
python3 aqev2/pilot/watch.py list              # same rule, on the final book
TZ=Asia/Singapore python3 aqev2/triggers/book.py
python3 aqev2/bundle.py
git checkout -- aqev2/archive/cs_weekly/ aqev2/dist/cs_view.json aqev2/dist/cs_view.js   # the CS Weekly is the PM's, never rebuilt here
```
Checks before publishing: `node --check` on every inline `<script>` of `aqev2/dist/index.html` and on every
`aqev2/dist/*.js`; open the page with Playwright (`python3 -m http.server` in `aqev2/dist`), no page errors, the
Dashboard and the AIC view render. Then `list_files` and `publish_files` to the desk artifact (retry once if refused).
No artifact tools in this session: skip the publish and say so; the follow-up task (section 10) publishes from main.

## 7. Arm the triggers
```bash
python3 aqev2/pilot/watch.py arm <scratch>/armed.json
```
Push it to branch `triggers-data` as `armed.json`: fetch `triggers-data`, `git worktree add --detach <scratch>/td FETCH_HEAD`,
copy, commit (author Claude <noreply@anthropic.com>), `git push origin HEAD:triggers-data` with a fetch-rebase-retry loop
(the monitor writes that branch every 5 minutes), remove the worktree. The page's own ARM ALERTS writes the same file;
the pilot arm is the PM's shortlist plus the pilot list.

## 8. Pilot log, commit, merge, notify
```bash
git fetch origin triggers-data && git show FETCH_HEAD:triggers_status.json > <scratch>/status.json
python3 aqev2/pilot/watch.py log <scratch>/status.json
```
This records the session the monitor last settled (the day before `D` on most mornings, `D` itself if the settle has run).
Commit the day's outputs (build outputs, house view, AIC run and archive, `aqev2/pilot/log/*.json`) on a branch, open a PR,
and merge it (PM standing rule: daily data PRs merge without asking). Update `aqev2/agents/triggers/MEMORY.md` with one line.

Push notification to the PM, a few sentences, answer first: the market call; the AIC count (advance / hold / pass and the
advance names); how many names are armed and how many levels, and of those how many can GO (pass the funnel: `watch.py arm` prints
"ARMED (able to GO)", "watch only" with the stage each failed, and STALE names with their date; LOUD if any are stale); what changed in the pilot list (added, dropped); the Leadership
pass (PM, 17 Dec: which sector funds and themes lead over 3 and 5 sessions, how many names, and the AIC verdicts on them;
`pilot_watch.json` -> `leadership_pass`, Daily Scan -> Leadership pass tab); **the held book** (PM, 18 Dec: below); anything that failed (LOUD).

**The held book in the notification (PM, 18 Dec 2026).** After the build, `python3 aqev2/triggers/held.py` prints the read on the close `D`; after the
step above, `python3 aqev2/triggers/held.py --status <scratch>/status.json` prints the monitor's latest. Put in the notification, in this order:
1. the held book's headline (how many held, and each state: stop hit, failing, near the stop, losing its trend, stalled, softening, working);
2. one sentence per held name, copied from `held_book.names[].sentence` (never rewritten, never a GO or READY word for a held name);
3. every alert in `held_book.alerts` (giveback, ma21) with its text, LOUD;
4. every stop the existing trail rule proposes (`trail.suggest`), as "your call";
5. that tonight's premarket confirm cards come with the monitor's first check after 08:00 New York (21:00 SGT in winter, 20:00 SGT in summer).
If `held_book` is MISSING or PARTIAL, say so with its `reason` (LOUD). A held name is never counted as able to GO (`watch.py arm` lists it as held).

## 8b. The GO list, acting on it, the held book (PM, 11 Dec: "how we get the GO list, how we act on it, what we do about the held book and its stops")
**How the GO list is made (PM, 18 Dec 2026: "No setup, no funnel process from weather to money to triggers, stale data. All wtf. Fix it!").**
Every name passes ONE funnel, in order (`aqev2/triggers/stages.py`, README "The funnel"):
1. **Weather** (live while the market is open): context only. The PM ruled 19 Dec: "Drop weather as block, that's always been the original
   ask". It is said on every line and push and holds nothing (the Entry Scanner's "the market reads risk off" no-buy is gone).
2. **Money**: the name's sector or theme leads on the short-term read (`dist/leadership.json`), or passes the long strong-sector test while not
   fading in a rotation. Live: bottom 3 of 11 today and 1 point behind the S&P fails; top 3 today and ahead of the S&P counts. (On 17 Dec Health
   Care was 10th of 11 and fading: it fails.)
3. **Set-up**: a named set-up with its own stop: Daily Scan Main, Daily Scan Watch only with odds that do not lean down, an Entry Scanner set-up,
   or a TrendScan triangle or wedge. The desk's standard levels and a committee voice's level alone are context only, never GO.
4. **Committee**: no AIC skip majority (ADVANCE / HOLD said plainly).
5. **Trigger** (intraday, as it happens; PM, 18 Dec: no close confirmation): the set-up's own buy point crossed, not past its do-not-chase line,
   its stop and the stop's distance reported, never a gate (FUNNEL.md row 16). Volume is reported on every GO, never a gate (PM: "Just report the volume").
   Each name carries ONE funnel line (`names[tk].funnel_read.line`, answer first: "GO: every stage passes." or "Stopped at Money."); quote it as is.
- A name whose last close on file is older than the book's session is STALE: never armed, listed with its date.

A cross that fails a stage is **WATCH** (no set-up, committee skip, stale) or **TESTING** (a named set-up held by the live money read or a live
check), with the failed stage in words. Neither is GO or pushed. Pullback buys still wait while the Market read calls the market bearish, and the
earlier holds (extended more than 3% past the level, RS gate, a blocking level) still apply; they read TESTING.

**Acting on it is the PM's.** AQE makes no decision and sets no size. The tile gives the level, the stop and the stop distance. The only size
figure is arithmetic on 1R ($620), or on half of it where the PM's half-R rule applies (volume not confirmed). A paper trade goes in with
"Add paper trade", which writes `paper.json`. The monitor marks it on every check and never closes it.

**The held book, every morning (in the routine, readings only).** From the `held_book` block (section 8; README "The held book") and the `paper`
block of the latest `triggers_status.json`, plus the journal's real positions, report each open trade in the notification and the pilot log:
- the stop, how far it is, and P&L in R and dollars;
- any trade within 2% of its stop (LOUD);
- any wrong-if level from its own modules hit at the close;
- any trade at +1R or more at the close;
- distance to the first overhead or target, and the days held;
- the held-book sentence and flags: giveback (a trade that reached +0.5R on its own risk is back at its entry), a close under the 21-day average,
  a stalled breakout (5 sessions, best close never +0.5R on its own risk: that +0.5R is a desk default, no PM ruling), the stop within 1.5%.

**Premarket confirm (PM, 18 Dec 22:41 SGT).** Each trading day the monitor's checks between 08:00 and 09:30 New York write `premarket_confirm` into
`triggers_status.json`: one card per open trade (last close, stop, the stop the existing trail rule proposes and why, the flags, "Confirm stop X
for TICKER?"), `push_id` = `premarket-<session>` for one push. The alerts session sends it; nothing changes until the PM answers. On his confirm,
the conductor or the alerts session checks his words against the card `id` and writes the stop to `paper.json` (stop, `initial_stop` kept,
`stop_set_at_iso`). The routine and the monitor never write a stop.

Every GO the routine or an alert mentions carries the monitor's GO review (`triggers_status.json` -> `review`, README "GO review"):
ACTION-READY or FOR REVIEW with the failing checks in words, the market line, the book line, and how often the name was GO in the
last 3 sessions. A GO is a trigger for review, never an entry.

Stop moves are raise-only, and the PM decides them. **The trail rule (PM, 11 Dec 2026: agreed):** once a trade CLOSES at +1R or better
(R = the trade's own risk a share: entry minus its first stop), the stop goes to breakeven with the fees of both sides; from a close at +2R
it trails under the 21-day average, acting on a close under it (never below breakeven). Each row and the summary line carry the rule's
suggested stop ("Suggested stop X (now Y); your call"). The morning notification lists every suggestion. The routine never moves a stop
in `paper.json`: when the PM accepts one, write the new `stop` (and its `stop_on`) and keep the first stop as `initial_stop`, so R stays the
trade's own. Fees are an estimate (about 1.45 cents a share a side, $1.99 minimum, from Tiger's own BB fills on 9 Dec).

## 9. Final review (after the 23 Dec session)
Read every `aqev2/pilot/log/*.json`, the AIC archives `aqev2/aic/archive/*.json` from 10 Dec, `aqev2/dist/track.json`,
and `paper.json` on `triggers-data`. Write `aqev2/pilot/REVIEW.md`, answer first:
- **Daily system consistency**: sessions run on time vs missed, failures and their reasons, monitor quotes coverage.
- **Signal accuracy**: of the names the AIC advanced or held, and of the armed names whose buy level was confirmed by a
  close, how did they do after 1, 5 and 10 sessions vs the S&P 500; which modules' levels worked best.
- **Entry and trade-management triggers**: GO / confirmed / wrong-if events, how many followed through, how often a
  stop or wrong-if level was hit first; the paper book's R.
Commit, PR, merge, notify the PM with the headline. Then disable this scheduled task.

## 10. Follow-up in the conductor's session (11:07 SGT, scheduled task "AQEv2 pilot publish and shortlist re-arm")
Runs where the artifact tools are. `git fetch origin main` and work on a clean checkout of it. If the pilot log for the newest
closed session `D` is not on main yet, the routine is still running or failed: say which, and check once more an hour later.
Otherwise: shortlist sync (section 2), `python3 aqev2/pilot/watch.py arm`, push `armed.json` (section 7) only if the
set changed, `python3 aqev2/bundle.py`, the checks of section 6, and publish to the desk artifact. Push one line to the PM.
Then refresh Mission control (separate artifact, slug `d183b804-e29d-4ba6-aed3-01170188fe99`): `python3 aqev2/mission/build.py`,
`node --check` its script, and `publish_files` (`index.html` and `data.json` from `aqev2/dist/mission/`) onto that slug.
Its live view reads `triggers_status.json` and `money_status.json` from branch `triggers-data` by itself; the rebuild carries
the new session's sectors, levels and AIC.
