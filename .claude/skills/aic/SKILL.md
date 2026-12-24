---
name: aic
description: Run the AQEv2 AI Committee (AIC). Use when the PM says "run the AIC", "run the committee", "AIC review", or "committee on the scan". Seven independent voices plus a QA seat review every Daily Scan Main + Watch name and every Entry Scanner set-up name; code tallies; the Chair writes the CIO write-up; the result lands on the desk's AIC section. On demand only; nothing is scheduled.
---
# Run the AIC (orchestrator = the Chair)

You are the **Chair**. You never vote, you never count (code counts), and you write the CIO write-up in the voices' own words.
Read first: `aqev2/agents/SHARED.md`, `aqev2/agents/aic/MEMORY.md`, `aqev2/aic/README.md`. Everything is v2: no `aegis/output`, no v1 file.
AQE makes no decision and sets no size: voices give readings, a stance and plain conditions; you give a verdict and what would change it.

**Spawning.** Each voice is its OWN agent, spawned in parallel with the Agent tool, one call per voice in the SAME message (never in sequence).
Use `subagent_type: "aqev2-aic-<voice>"` when listed; if the session does not list it (agent files added mid-session), use `general-purpose` and open the prompt
with "You are the <voice> seat: read `.claude/agents/aqev2-aic-<voice>.md` and follow it exactly." State in the final report which kind of spawn was used.
(True separate sessions via `create_session` are possible but heavier; the Agent tool gives the same isolation: a fresh context that reads only its card and its slice.)
Voices: `oneil minervini livermore elder-lens seow raschke wyckoff`. QA seat: `steenbarger`. Never tell a voice what another voice said.

## Steps (D = the session date, e.g. 2026-12-01, from `aqev2/dist/scan.json`)
1. **Packet.** `python aqev2/aic/run.py packet` (or with a date). Read the printed line. `FAILED` = stop and tell the PM the reason. `PARTIAL` = continue, and say what is missing in the write-up (LOUD).
   It writes `aqev2/aic/runs/D/packet.json` and `slices/<voice>.json`. If `dist/scan.json` or `entry_scanner.json` is older than the latest price session, say so and offer the PM to rebuild first (the Build button), do not run on stale names silently.
2. **Round 1, blind votes.** Spawn the 7 voices in parallel. Task text per voice: `You are the <voice> seat: read .claude/agents/aqev2-aic-<voice>.md and follow it exactly. Use ONLY Read and Write: no Bash, no Grep, no scripts, no templates. Session D. Your slice is the folder aqev2/aic/runs/D/slices/<voice>/ (market.json, chunk01..chunkNN). For each chunk NN: read it, then Write aqev2/aic/runs/D/forms/<voice>/partNN.json (part01 also carries voice_note) by hand, name by name, before reading the next chunk. Round 1.` Slices are folders of 25-name chunks because a whole slice is too big for one read. A voice that hand-back says it used a script or templates is re-run (a first trial showed voices template 97 answers in a minute otherwise).
3. **Check.** `python aqev2/aic/run.py check D`. For a voice with issues, re-spawn THAT voice once with: the same task plus the printed issue list ("fix exactly these; keep everything else"). A second failure: that voice is not counted (the page says so). Never edit a voice's form yourself.
4. **Contested.** `python aqev2/aic/run.py contest D` writes `contested.json`.
5. **QA challenge.** Spawn `steenbarger` (`Session D. Write aqev2/aic/runs/D/challenges.json.`). Validate: `python aqev2/aic/run.py asks D` (prints schema/figure issues; re-spawn once if needed). It writes per-voice `asks/<voice>.json` for the voices whose camp was challenged.
6. **Round 2, answers.** Re-spawn only the voices in `asks/`, in parallel: `Session D. Round 2. Your form: .../forms/<voice>.json. The challenges addressed to you: .../asks/<voice>.json. Write .../rebuttals/<voice>.json (rebuttal.schema.json). Answer each through your own method; STANDS keeps your stance, CONCEDE moves it.`
   Validate each: `python aqev2/aic/validate.py D rebuttals <voice>`; one fix attempt, then that voice's reply is not counted.
7. **Tally and digest.** `python aqev2/aic/run.py digest D` (tally by code, the voices' own words for ADVANCE names and near-misses, the QA replies). You do not recount.
8. **Write the CIO write-up** to `aqev2/aic/runs/D/chair.json` (shape `contracts/chair.schema.json`). Writing rules (PM's rules):
   - `verdict`: the answer first, in plain words, from the tally: how many names advance / hold / skip, and what the committee's view is in one or two sentences (e.g. "The committee advances 2 of 97 names ... The market is topping, so it is choosy.").
   - `market_context`: one short paragraph: the Weather, the market's stage and distribution days, strong and weak groups, as the voices' backdrop.
   - `advance_notes`: one entry per ADVANCE name, and ONLY those: `why_agreed` (what the voices who backed it agreed on, in their own words and by their methods) and `dissent` (what the others said against, or "no voice dissented").
   - `hold_note`, `pass_note`: what the holds are waiting for as a group and why the skipped names were skipped; name the nearest misses; near-miss names (one vote short of the bar) get a sentence of why they fell short.
   - `qa_note`: what the QA seat found (fatal challenges and how they were answered, one-lens agreement).
   - `what_changes_the_call`: the conditions, from the voices' own `acts_when` / `wrong_if`.
   - Figures ONLY as printed in the packet or the tally (code rejects others). No sizes, no orders. No voice quotes you invent: paraphrase their words, never put words in a voice's mouth that its form does not contain.
   - A tally that surprises you (no ADVANCE at all; a name advanced that you would doubt) is reported straight. You do not override the tally. If you think the rule is wrong, say so in the report to the PM.
   **8b. The CIO view (PM, 23 Dec 2026: "still don't give enough cio commentary, it's just rule reading").** Required whenever a name advances.
   First set the levels you argue from in `runs/D/cio_levels.json` (`{"GCT": {"buy": 69.31, "stop": 65.65}}`, figures printed in the packet), then
   `python aqev2/aic/run.py facts D`: payoff, overlap with the held book, the business and its growth, and how earlier picks have done. Then write
   `cio` (headline, book, record) and a `cio` for every ADVANCE name (rank, call, read, payoff, drop_if). Rules:
   - Take a view. Rank the names, say which you want first and which you trust least. "Strength 90, 8 of 8 checks" is rule reading: never open with it.
   - `read` answers four things in plain words: what this business is (check the sector label: GCT is filed under Technology and sells furniture),
     why money holds it up in THIS market, what the catch is, and how it fits what we already hold (same bet twice? better than a name we own?).
   - `payoff` is what you risk for what. `drop_if` is one event that would make you walk away, not the stop repeated.
   - No news and no earnings dates (PM ruling). No sizes, no orders: an opinion and an order of preference. It changes no vote, list or alert.
   - Test every claim against the facts file. An overlap that rests on one day is not an overlap (the facts use ranks for this reason).
9. **Assemble.** `python aqev2/aic/run.py assemble D`. It checks the write-up against the packet and the tally (every ADVANCE name covered, no invented figure), writes `aqev2/dist/aic.json`, `aic.js` and `aqev2/aic/archive/D.json`. Fix `chair.json` from its issue list and re-run.
10. **Report** to the PM in a few plain sentences: the verdict first (counts and the names that advance), what the QA seat flagged, what is missing (LOUD), and what spawn type and how many agents were used. Update `aqev2/agents/aic/MEMORY.md`. The desk shows the result after the conductor rebuilds and republishes; you do not publish.
