# AIC: the AI Committee (AQEv2)

Seven independent voices and one QA seat review every Daily Scan Main + Watch name, every Entry Scanner stock that clears the
Set-up layer (not a Momentum breakout that is still forming and has no other set-up), and every Leadership pass name (PM 17 Dec; about 310 names on the 16 Dec close). Code tallies. The Chair (the orchestrator) writes the CIO write-up from the tally and the voices'
own words. Shown on the desk under **AIC**: CIO write-up, Verdicts, Voices.
**On demand only (PM 2 Dec 2026):** it runs when the PM says "run the AIC" in chat. Nothing is scheduled. Nothing runs on the PM's laptop.
Readings and plain conditions only: AQE makes no decision and sets no size. Everything is v2: no `aegis/output`, no v1 file.

## The shape (rebuilt from the Aegis PMA, lean)
| Step | Who | What |
|---|---|---|
| 1 Packet | code (`packet.py`) | One data packet from v2 files only, plus one slice per voice with only the fields its method reads |
| 2 Blind vote | 7 voices, each its OWN agent, in parallel | O'Neil, Minervini, Livermore, Elder, Seow, Raschke, Wyckoff. Each reads only its method card (`voices/<voice>.md`) + `voices/_common.md` + its own slice, and answers EVERY name: ADVANCE / HOLD / SKIP, sureness 1-5, case for, case against, acts when, wrong if |
| 3 Check | code (`validate.py`) | Schema, every name answered once, no invented figure |
| 4 Challenge | QA seat (Steenbarger), never votes | Reads the voices' answers on the contested names; writes challenges (fatal / serious / note) |
| 5 Answers | only the voices whose camp was challenged | STANDS or CONCEDE, through their own method |
| 6 Tally | code (`tally.py`) | Rules below |
| 7 Write-up | the Chair | CIO write-up: verdict first, then why they agreed, the dissent, what would change the call. Code checks it against the packet and tally (every ADVANCE name covered, no invented figure) |
| 7b CIO view | code (`run.py facts`) then the Chair | `cio_facts.json` (payoff, overlap with the held book, the business, the record of earlier picks) and the Chair's own ranked view of the ADVANCE names. Shown first on the AIC page, above tonight's Execution List, in the Cockpit and on the Dashboard. An opinion: it changes no vote, list or alert |
| 8 Output | code (`run.py assemble`) | `dist/aic.json` + `aic.js` (`window.AQE_AIC`), archived in `archive/<session>.json` |

Agent count per run: 7 voices (+ up to 7 re-spawns for round 2) + 1 QA, in parallel, plus the Chair. Voices are spawned with the Agent tool
(a fresh context each, isolation by construction). Voices write their answers by hand in parts of about 25 names; a script or template that
generates answers is rejected by the Chair (a first trial run found voices templating 97 answers in a minute; the protocol now forces parts).

## Scope (PM 2 Dec; third source PM 17 Dec)
Daily Scan Main + Watch (`dist/scan.json` rows) UNION Entry Scanner rows with `layers.setup.ok` (`dist/entry_scanner.json`) UNION the
**Leadership pass** (`dist/entry_scanner.json` → `leadership_pass.rows`, built by `daily_scan/leadership.py`: the strong stocks of the sector
funds and theme baskets leading over the last 3 and 5 sessions, with fresh levels). De-duplicated; each name carries where it came from
(`from`, `in_lists.leadership`, and a `leadership_pass` block every voice sees). A missing or failed pass makes the packet PARTIAL with the
reason (LOUD), never FAILED. `scope.leadership_pass` counts its names, `scope.leadership_only` those on no other list.
Entry Scanner catalyst-only names (no set-up) are out of scope.

## Tally rules (`tally.py`, in code, never by the Chair)
1. Seven deciding voices; the QA seat never votes.
2. A voice's final stance is its stance after round 2 (stands or concedes).
3. At least 5 of 7 voices must have answered a name, else HOLD.
4. **ADVANCE** (PM, 2 Dec 2026: "3 out of seven") needs at least 3 of 7 on ADVANCE, more voices on ADVANCE than on SKIP, and every FATAL QA challenge on the name answered (STANDS with a figure-checked reply) by a voice still on ADVANCE.
5. **SKIP** needs at least 4 of 7 on SKIP. Everything else, ties included, is HOLD.
6. Strength: an advance with 6 or 7 of 7 = Strong, 5 = Majority, 3 or 4 = Narrow; a hold or skip with 6 or 7 = Strong, 4 or 5 = Majority, fewer = Split.
7. Contested (QA must look): 3 or more voices on ADVANCE, or 2+ on ADVANCE and 2+ on SKIP.
Bar set by the PM on 2 Dec 2026: ADVANCE 3 of 7 (first run used 4 of 7 and advanced nothing). SKIP stays at 4 of 7 and quorum at 5 of 7. The "more on advance than on skip" clause stops a 3-advance, 4-skip name from advancing; it is ours, not the PM's, and open to his view.

## Files
| Path | What |
|---|---|
| `packet.py` | Builds `runs/<date>/packet.json` and `slices/<voice>.json`. Indicators (Elder impulse, CMF, CCI, ADX, stochastics, narrow-range days, VWAP, spring/upthrust) are computed from the 100 chart bars the desk already holds |
| `voices/` | `_common.md` (rules for every voice) and one method card per voice, distilled from the Aegis cards as knowledge, v2 fields only |
| `contracts/` | JSON schemas: form (blind vote), challenge, rebuttal, chair |
| `validate.py` | Schema + coverage + figure check (a figure must appear in the voice's own slice, whole-number or one-decimal rounding allowed) |
| `tally.py` | The rules above |
| `run.py` | `packet / check / contest / asks / digest / facts / assemble` |
| `runs/` | Working files per run (gitignored) |
| `archive/` | One finished run per session, committed |
| `../../.claude/agents/aqev2-aic-*.md` | The eight voice agents + the section agent `aqev2-aic.md` |
| `../../.claude/skills/aic/SKILL.md` | The orchestrator: "run the AIC" |

## Missing data is LOUD
A missing input file makes the packet FAILED or PARTIAL (status + reason on the page). A name missing a source (weekly stage, sector row, bars) carries
`missing[]`, shown on its card; voices answer HOLD with low sureness and say what they cannot see. A voice whose form fails validation twice is not counted
and the page says so.

**Words (PM, 12 Dec 2026): "pass" is now "skip".** "Pass" also meant passing a check or a gate, so the committee's no-vote is SKIP everywhere (forms, tally, verdicts, page, Mission control, trigger book). Files written before 12 Dec say PASS; the tally, the validator, the trigger book and both pages read PASS as SKIP, so old runs and old live sittings still count.
