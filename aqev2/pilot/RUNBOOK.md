# Pilot routine: one US session, end to end (PM, 10 Dec 2026)

The PM travels 10-23 Dec. Each weekday morning (SGT), after the US close, a fresh cloud session runs this file from top to
bottom: the daily update, the AIC, the pilot watch list, tonight's Execution List, the publish, the merge, the pilot log.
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
TZ=Asia/Singapore python3 aqev2/build.py      # the trigger book now has the AIC levels and the pilot names' levels; the Execution List gets the committee's ADVANCE names as committee picks
python3 aqev2/pilot/watch.py list              # same rule, on the final book
TZ=Asia/Singapore python3 aqev2/triggers/book.py
python3 aqev2/mission/build.py                 # Money flow + Signal engines tabs: tags the final book's levels
python3 aqev2/bundle.py
git checkout -- aqev2/archive/cs_weekly/ aqev2/dist/cs_view.json aqev2/dist/cs_view.js   # the CS Weekly is the PM's, never rebuilt here
```
Checks before publishing: `node --check` on every inline `<script>` of `aqev2/dist/index.html` and on every
`aqev2/dist/*.js`; open the page with Playwright (`python3 -m http.server` in `aqev2/dist`), no page errors, the
Dashboard and the AIC view render. Then `list_files` and `publish_files` to the desk artifact (retry once if refused).
No artifact tools in this session: skip the publish and say so; the follow-up task (section 10) publishes from main.

## 7. Build the list (aqev2/PROCESS.md, PM 19 Dec: one list, one check, one push)
The build (section 6) writes tonight's Execution List: `aqev2/dist/execution_list.json` (the Triggers step, `triggers/book.py`). Check it:
```bash
python3 aqev2/pilot/watch.py arm      # retired: arms nothing; prints tonight's list and its committee line; exits 1 when the list was not built, 2 when the committee picks are not OK
```
There is no arm step any more and nothing to push to `triggers-data`: the monitor watches the list names on its own. A list that was not built
is LOUD: say it in the notification with its `reason`; the monitor also pushes an alarm at its first check.

**Committee picks (PM, 21 Dec 2026: "Bring in committees advance picks").** Every name the committee advanced in section 5 must be on tonight's
list as a committee pick: the rebuild in section 6 (after the AIC) adds them, with the levels the committee's voices and the desk's modules
wrote. Read the second line `watch.py arm` prints:
- "Committee picks: 2 on the list (GD (3 of 7), GKOS (3 of 7))": done. Name them in the notification with their count.
- "Committee picks: none. The committee run on the ... close advanced no name.": nothing to add; say it.
- "Committee picks: none added. The last committee run is for the ... close ..." (exit 2): the AIC of this session did not run, or the
  build in section 6 ran before it. Run it, rebuild, and check again. If it cannot be fixed, say it in the notification, LOUD.
- A pick "no level: cannot GO" (exit 2): it is listed with the reason and will not be watched; say it in the notification.
The retired `arm-old` (reading only) adds the same ADVANCE names to its armed set and prints its own committee line.

## 8. Pilot log, commit, merge, notify
```bash
git fetch origin triggers-data && git show FETCH_HEAD:triggers_status.json > <scratch>/status.json
python3 aqev2/pilot/watch.py log <scratch>/status.json
```
This records the session the monitor last settled (the day before `D` on most mornings, `D` itself if the settle has run).
Commit the day's outputs (build outputs, house view, AIC run and archive, `aqev2/pilot/log/*.json`) on a branch, open a PR,
and merge it (PM standing rule: daily data PRs merge without asking). Update `aqev2/agents/triggers/MEMORY.md` with one line.

Push notification to the PM, a few sentences, answer first: the market call; the AIC count (advance / hold / pass and the
advance names); tonight's Execution List (`execution_list.json` -> `headline`: how many by his rules, with the names, and how many committee
picks; `committee.line`; LOUD if it was not built or if the committee picks were not added); what changed in the pilot list (added, dropped); the Leadership
pass (PM, 17 Dec: which sector funds and themes lead over 3 and 5 sessions, how many names, and the AIC verdicts on them;
`pilot_watch.json` -> `leadership_pass`, Daily Scan -> Leadership pass tab); **the held book** (PM, 18 Dec: below); anything that failed (LOUD).

**The held book in the notification (PM, 18 Dec 2026).** After the build, `python3 aqev2/triggers/held.py` prints the read on the close `D`; after the
step above, `python3 aqev2/triggers/held.py --status <scratch>/status.json` prints the monitor's latest. Put in the notification, in this order:
1. the held book's headline (how many held, and each state: stop hit, failing, near the stop, losing its trend, stalled, softening, working);
2. one sentence per held name, copied from `held_book.names[].sentence` (never rewritten, never a GO or READY word for a held name);
3. every alert in `held_book.alerts` (giveback, ma21) with its text, LOUD;
4. every stop the existing trail rule proposes (`trail.suggest`), as "your call";
5. that tonight's premarket confirm cards come with the monitor's first check after 08:00 New York (21:00 SGT in winter, 20:00 SGT in summer).
If `held_book` is MISSING or PARTIAL, say so with its `reason` (LOUD). A held name on the list is managed, never entered again (the check skips it).

## 8b. The GO list, acting on it, the held book (PM, 11 Dec: "how we get the GO list, how we act on it, what we do about the held book and its stops")
**How a GO is made (aqev2/PROCESS.md, PM 19 Dec: "Why are you creating so many layers for a relatively simple and straightforward
funnel process").** One list, one check, one push:
1. **The list** (at the close): money (a leading group and a leader), one of his set-ups complete and waiting (or triggered and still within 5%
   of the buy point) or his Undercut and rally waiting for the undercut (a support of his marked under the close, PB 583), nothing on his
   no-buy list but the Weather (never) and the stretch / chase (checked at the entry). The PM's shortlist is a read, not a source. The Weather, the Daily Scan, TrendScan, volume and liquidity are reads beside each name, never gates. A name the committee ADVANCED on this close is on the list as a committee pick, with the committee's own levels, whatever his rules read for it (PM, 21 Dec); a committee HOLD or SKIP takes nothing off.
2. **The check** (every 5 minutes, list names only): a 5-minute candle closes above a break level, or takes back a support (closes above it and
   above VWAP after undercutting it).
3. **The three tests at the level**: the stop (the day's low) at least a quarter of a daily range away and within one; under 4 daily ranges above the 50-day; no more than 5%
   past the buy point. All pass: GO, pushed at once (one level, one push; a level gives one GO a session, later re-crosses are on the
   desk, not pushed). Any fails: held with its one reason, not pushed.
The status file's ONE push feed is `pushes.items[]` (GO, held-book alerts, the premarket push, alarms); quote each `text` as is.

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

Every GO is scored after the close and at 5, 10 and 20 sessions (`triggers_status.json` -> `go_record.line`): put that line in the notification.
A GO is a level his rules would act on, never an entry: the PM chooses the entry.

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
Otherwise: shortlist sync (section 2; the shortlist is a desk read and does not change tonight's Execution List); `python3 aqev2/pilot/watch.py arm` (prints the
list), `python3 aqev2/mission/build.py`, `python3 aqev2/bundle.py`, the checks of section 6, and publish to the desk artifact
(`mission.js` is one of the desk's files). Push one line to the PM.
Mission control is no longer a separate artifact (PM 25 Dec: "Fold it into the desk as planned"): its views are the desk's
Money flow, Signal engines and Committee board tabs and the Dashboard's status strip. Do not publish to the old slug
`d183b804-e29d-4ba6-aed3-01170188fe99`; it is retired.
