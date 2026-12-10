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
advance names); how many names are armed and how many levels; what changed in the pilot list (added, dropped); anything
that failed (LOUD).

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
