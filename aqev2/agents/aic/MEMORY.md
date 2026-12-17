# AIC: agent memory (`aqev2-aic`)

Read `aqev2/agents/SHARED.md` first. Owns the **AIC** section (left rail): CIO write-up, Verdicts, Voices. Details: `aqev2/aic/README.md`.

## PM decisions (2 Dec 2026, via the conductor)
- Scope: Daily Scan Main + Watch plus Entry Scanner stocks clearing the Set-up layer (about 97 names), every name gets a verdict, each tagged with its source.
- Cadence: on demand only ("run the AIC"); nothing scheduled. Nothing runs from the PM's laptop.
- Shape: each voice its own agent, blind votes, a QA challenge round, one orchestrator that never votes, tally by code, CIO write-up in the voices' words.
  Voices: oneil, minervini, livermore, elder-lens, seow, raschke, wyckoff (deciders); steenbarger (QA, never votes). Lean build, not the 39-spawn Aegis machinery.

## What is built
`aqev2/aic/` (packet, cards, contracts, validate, tally, run, README), `.claude/agents/aqev2-aic-*.md`, `.claude/skills/aic/SKILL.md`, desk tabs in `dist/index.html`
(`aicWrite`, `aicVerdicts`, `aicVoicesTab`), `aic.js` in `bundle.py`.

## Lessons
- Trial run 1 (2 Dec): general-purpose voice agents have Bash and wrote all 97 answers from templates in about a minute. Fixed: forms are written in parts of ~25 by hand;
  the prompt forbids scripts; the Chair rejects templated forms. Custom agent types added mid-session are not registered until the next session, so a first run uses general-purpose.
- Slices are 100-270 KB; voices read them in chunks.

## Log
- 2 Dec 2026 (later): PM bar change to 3 of 7; 1 Dec run re-tallied by code, Chair rewrote chair.json, new strength word "Narrow" for 3 or 4 of 7 on an advance; voices not re-run.
- 2 Dec 2026: built on branch `claude/aic`. First live run, session 2026-12-01 (97 names: 53 scan + 45 entry set-up, 1 on both): ADVANCE 0 / HOLD 60 / PASS 37.
  Closest: ADPT and GEO at 3 of 7. QA challenged NAVN (earnings in 5 sessions, fatal; O'Neil and Seow conceded), FLYW, WWW. 7 voices + 1 QA, Agent tool (general-purpose spawns with Read/Write only), 2 rounds.
  Zero advance is a real outcome of the 4-of-7 rule in a topping market; PM may want to review the bar.
  Voice files moved to slices as folders of 25-name chunks (a whole slice is too big for one Read); forms are written in parts, merged by run.py.

- 3 Dec 2026 (run 2): session 2026-12-03, 78 names (50 scan + 29 entry set-up, 1 both), bar 3 of 7. Result: ADVANCE 1 (SN, 4 of 7, Narrow) / HOLD 52 / PASS 25. QA: 6 contested, 3 fatal (NTSK, PANW, ZTS: no-buy stretch / below 200-day), all three fell back to hold after concessions. Near-misses at 2 of 7: ADPT, CAKE, CHT, CRWD, GEO, LFST, TGTX. Voices now registered as agent types (aqev2-aic-*, Read/Write only) so no scripting. Conductor asked for numbers in acts_when/wrong_if (added to _common.md). run_charts() now falls back to the scan/entry-scanner chart bars when the price file is not on disk (cloud).

- 7 Dec 2026 (run 3): session 2026-12-04 (the Fri 4 Dec close). 211 names (57 scan + 157 entry set-up, 3 both): the set grew from 78 because the desk-wide strong tests put 157 names through the Entry Scanner set-up layer (PM/conductor: run all, do not cap). Result at the 3-of-7 bar: ADVANCE 0 / HOLD 95 / PASS 116. Nearest misses at 2 of 7: ADPT, EWTX, TGTX (Minervini + Raschke), KMB (Elder + Wyckoff). QA contested 4 names (ETON, PANW, RMD, SSD, each 2 advance / 2 pass), all 4 challenges fatal, all fell back. 14 voice agents (2 per voice, chunks 1-5 and 6-9) + 1 QA + round 2 (same agents resumed via SendMessage). A first attempt was aborted when the Entry Scanner file turned out to carry charts for only 91 of 157 set-up names (66 names with no price bars); the conductor fixed entry_scanner.py (e00366e) and the whole run restarted for one coherent packet. contest now writes slices/steenbarger/contested_names.json because a 211-name QA slice is too big to read; run_charts falls back to the scan-file bars.

- 8 Dec 2026 (run 4): session 2026-12-07 (the Mon 7 Dec close), PM "/aic then /armtrigger". 234 names (46 scan + 190 entry set-up, 2 both). Result at the 3-of-7 bar: ADVANCE 0 / HOLD 78 / PASS 156. Round 1 had ATEN, MGNI and PANW at 3 of 7; QA filed 8 challenges (3 fatal: parabolic warning on ATEN and PANW, two failed scanner checks on AON). O'Neil conceded all six of his; Livermore and Seow conceded ATEN; Minervini conceded PANW; Elder and Raschke stood on AON. Nearest misses at 2 of 7: MGNI, ARDT, LFST, GMAB, TNL, HAS, MORN, ALKS, AON. 7 voice agents (aqev2-aic-* types, one per voice, all 10 chunks each) + 1 QA + 6 fresh round-2 spawns. Fixes by SendMessage: 4 voices over the length limits (voice_note 700, case_for 300, acts_when 240), then 2 figure errors (Livermore ATEN 1.64 and Wyckoff BNS 3.75, both computed by the voice) that only showed after the schema passed: the validator reports schema issues first and figure issues only once the schema is clean, so a voice can need two fix rounds. Then the conductor rebuilt the trigger book and armed the 56-name shortlist (157 levels) on triggers-data.
- Note: tally.py docstring still says "ADVANCE: at least 4 of 7"; the code (NEED_ADVANCE = 3) is the rule in force.

## Open
- Voices sometimes write a figure the validator rejects or a field over the length limit: fix by SendMessage to the same voice agent (cheaper than a re-spawn).
- Round-1 note: voices see only their slice; the QA seat is the only one reading all forms.
- Tally bar: PM set ADVANCE at 3 of 7 on 2 Dec 2026 (run 1 used 4 of 7 and advanced nothing). Our own clause: advance also needs more voices on advance than on pass. PASS stays 4 of 7, quorum 5.
- Conductor: merge, rebuild, republish (aic.js added to the artifact file list).
- 2026-12-05 — PM: ONE definition of a strong sector (see SHARED.md). market_v2.sector_funnel builds it; data.json brief.sectors carries strong / strong_etfs / funnel / rows[].strength; assessment STRONG = passes the test, BROAD = half+ above the 50-day but not strong. AIC: packet strong_sectors reads Entry Scanner sectors side strong, so it follows the test with no code change.

- **Run 5, session 2026-12-08 (conductor, 9 Dec).** 248 names (45 scan, 207 Entry Scanner set-ups, 4 both): 0 ADVANCE,
  85 HOLD, 163 PASS; 7 of 7 voices counted, all forms passed `check` first time. Contested: ATEN and PANW (3 ADVANCE /
  4 HOLD each). QA filed 1 fatal (ATEN parabolic) + 6 serious + 2 notes; O'Neil, Livermore, Seow conceded ATEN; O'Neil,
  Minervini conceded PANW; Seow stood on PANW (buy stop above 474.29). Near-misses at 2 of 7: ADPT, BOX (Minervini +
  Raschke), LFST (Elder + Raschke), HAS (Elder + Wyckoff), TNL, XNCR (Raschke + Wyckoff).
  Lessons: (1) the first packet was built on a build broken by weekend price bars (breadth 0.3%); the voices were stopped
  and the packet rebuilt; check `brief.breadth.above_50` before `run.py packet`. (2) The QA seat looks for
  `forms/elder.json`; the file is `forms/elder-lens.json`, so it wrongly reported Elder's form missing: tell it the
  path in the task text. (3) QA read the identical scan odds on two names as a join fault: the odds belong to the
  set-up family, not the stock; say so in the QA task text next time. (4) O'Neil's first rebuttal quoted figures from the
  challenge text that were not in its own slice (29.79, 28.55, 29.53); one SendMessage fixed it.

## Run 6 — 2026-12-09 close (Fed day), run 10 Dec SGT
- Result: 0 advance, 66 hold, 185 pass of 251 (40 scan, 214 Entry Scanner set-ups, 3 both). Spawn: 7 voices + QA + 6 round-2 seats, all `aqev2-aic-<voice>` agent types (14 agents, plus 4 one-line fix resumes via SendMessage).
- Round 1: MBX 3 (O'Neil, Livermore, Seow), PANW 4 (O'Neil, Seow, Minervini, Raschke). QA: 2 fatal (MBX stop 2.91 daily ranges vs 1.5 limit; UPS failed strength check), 4 serious, 2 notes. MBX: all three conceded. PANW: Minervini and Raschke conceded, O'Neil and Seow stood -> 2. UPS: Seow conceded, Wyckoff and Raschke stood -> 2.
- Ten names finished one vote short: PANW, PRCH, MGNI, RYTM, GEO, VAC, RLAY, MOH, LEVI, UPS.
- Check fixes: Minervini (voice_note > 700, two case_for > 300), Elder (voice_note > 700), Raschke (figure 300000 not in packet), Wyckoff (3.75 not in packet). Fixed by resuming the same agent with SendMessage and the exact issue list: quicker than a re-spawn, same isolation.
- Lessons: (1) Tell the QA seat the merged forms are `forms/<voice>.json` FILES (I wrongly said elder-lens was a folder; it then could not find seow.json and inferred Seow's votes; a second pass fixed it). (2) Seven names have deal-pinned prices (BWIN, INSM, LIND, LNTH, OGN, PAYO, PEN: under 1% range for 8+ sessions): real prices, not a data fault; O'Neil advanced LIND on it. Worth a packet flag ("price pinned, likely pending deal") so no seat reads a pinned price as a base. (3) INSM prints stop = trigger (170.26).

## Run 7 — 2026-12-10 close (S&P -2.9%), pilot routine 11 Dec SGT
- Result: 0 advance, 106 hold, 194 pass of 300 (35 scan, 266 Entry Scanner set-ups, 1 both). Run in the fresh 06:37 routine session (14 round-1 general-purpose seats, two per voice; 1 QA; 6 round-2). That session could not push; the conductor recovered aic.json and the archive from the published desk's aic.js (archive == aic.json).
- Round 1: MBX 5, RYTM 4, CPB 2. QA: 3 fatal (MBX on the no-buy list in Risk Off; CPB under its buy line; RYTM themes trending down). After round 2: MBX 2, RYTM 1, CPB 1. One short at 2 of 7: MBX, KHC, PAYO (deal-pinned), VIK.
- Run 8, 2026-12-11 close (12 Dec 07:40 SGT): 262 names (32 scan, 230 entry set-up): 0 advance, 66 hold, 196 pass. Contested RLAY, ALKS, RYTM (all Health Care); QA 9 challenges (3 fatal). Round 2: every ADVANCE voice on ALKS conceded; RYTM kept only Seow; RLAY kept Elder + Wyckoff. Near misses at 2 of 7: GMAB, RLAY, NBIX, SNY, HDB, VIK, ULCC. Lesson: voices often mark STANDS on a challenge while the name moves on another challenge; validate.py rejects that (STANDS must keep the round-1 stance), so tell round-2 voices up front: once one reply on a name concedes, mark every reply on that name CONCEDE and say in the text which point moved it. Raschke needed 2 fixes in round 1 (missing RJF, invented volume floors). Spawn: dedicated aqev2-aic-* subagent types, 7 + 1 QA + 6 round-2 (3 fix resumes).
- 12 Dec 2026 (PM: "change the status pass to skip ... pass has multiple meanings"): the stance and verdict PASS is now SKIP everywhere: contracts, voice cards, agent files, tally (TL.stance() maps old PASS), validate.upgrade() (old forms, replies, challenges), run.py, chair wording ("pass_note" key kept), page and Mission control (both read old PASS as Skip), trigger book (sources/candidates/tier/review read both; voice sources now "(skip)"). Live committee sittings (aic_live.json) should write SKIP; PASS still reads.
- Run 9, 2026-12-14 close (15 Dec 07:10-08:30 SGT, S&P closed 6,988 under 7,000): 238 names (39 scan, 199 entry set-up): 0 advance, 64 hold, 174 skip. Contested GKOS (4 adv), ALKS, BIIB, SNY (3), VRTX (2 adv / 2 skip), all Health Care; QA 9 challenges (3 fatal: themes trending down on BIIB, SNY, VRTX). After round 2 each finished at 2 or fewer. Near misses at 2 of 7: ACHC, ADPT, CDNA, KNSA, RLAY, BIIB, GKOS, TOP, SNY. Fixes: Wyckoff rounded volumes ("7.76 million") fail the figure check: tell Wyckoff to write exact printed volumes; O'Neil quoted 310.84 from the challenge text (not its packet) in round 2; QA quoted Wyckoff's 521.17 (in a form, not the packet). The worker restarted mid-rebuild; runs/ is gitignored on purpose: never `git add -f` it. Spawn: aqev2-aic-* types, 7 + QA + 5 round-2 (3 fix resumes).
- Run 10, 2026-12-15 close (16 Dec 07:10-09:00 SGT, S&P 6,893, Risk Off 2 of 15): 202 names (45 scan, 157 entry set-up): 0 advance, 46 hold, 156 skip. Contested RLAY only (3 adv: Minervini, Livermore, Seow / 4 hold); QA 4 challenges, 0 fatal; Minervini and Livermore conceded on the unbroken 23.12 high, Seow stood. Near misses at 2 of 7: KNSA (Raschke, Wyckoff), GKOS (Elder, Raschke). Fix: O'Neil quoted 129.4 for PANW's printed 129.35 (round 1). Round-2 prompt line that worked: 'quote only figures in your own form or slice; a figure only in the challenge text is rejected: write it in words' (no round-2 figure failures). Spawn: aqev2-aic-* types, 7 + QA + 3 round-2 (1 fix resume).
- Run 11, 2026-12-16 close (17 Dec 07:10-09:40 SGT, S&P 6,974, Risk Off 4 of 15): 247 names (49 scan, 200 entry set-up, 2 both): 1 ADVANCE (TMO, narrow: Elder, Raschke, Wyckoff; all stood on 3 challenges incl. the fatal volume check), 71 hold, 175 skip. Contested ACHC, ALKS, PVLA, RLAY, TMO; QA 12 challenges, 4 fatal. ALKS and ACHC lost their camps; PVLA and RLAY kept Livermore + Seow. Near misses at 2 of 7: PVLA, RLAY, RGEN, KNSA, CRL, DHR, SNY. Lessons: (1) 5 voices overran field limits (voice_note 700, case 300): put the limits in the round-1 prompt; (2) rewrites with Write alone DROP names (Raschke lost SDRL in a fix; Wyckoff never wrote TGTX): after any fix, `check` again for missing answers; (3) the QA seat looked for forms/elder.json and inferred Elder's votes: tell it the voice is elder-lens; (4) the packet is built before the house view is written, so voices cite YESTERDAY's house view: write the house view before `packet`. Spawn: aqev2-aic-* types, 7 + QA + 6 round-2 (5 length fixes, 2 missing-name fixes).
