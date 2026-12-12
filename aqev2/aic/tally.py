"""AIC tally, by code. The Chair never votes and never counts: this file does.

Rules (written down in README.md):
  * 7 deciding voices. Each answers every name: ADVANCE / HOLD / SKIP. The QA seat (steenbarger) never votes.
  * A voice's FINAL stance is its stance after round 2 (a CONCEDE moves it; STANDS keeps it).
  * Quorum: at least 5 of 7 valid answers on a name, else HOLD ("short of quorum").
  * ADVANCE: at least 4 of 7 on ADVANCE, and every FATAL challenge on the name answered by at least one voice that
    still stands on ADVANCE with a figure-checked reply. Otherwise HOLD.
  * SKIP: at least 4 of 7 on SKIP.
  * Everything else, ties included, is HOLD.
  * Strength words. ADVANCE: 6 or 7 of 7 = "Strong", 5 = "Majority", 3 or 4 = "Narrow". SKIP: 6 or 7 = "Strong", 4 or 5 =
    "Majority". HOLD: 6 or 7 = "Strong", 4 or 5 = "Majority", fewer = "Split".
"""
from __future__ import annotations

STANCES = ("ADVANCE", "HOLD", "SKIP")
NEED_ADVANCE = 3
NEED_SKIP = 4
LEGACY = {"PASS": "SKIP"}   # PM, 12 Dec 2026: "pass" became "skip" (pass has multiple meanings); older files still say PASS
QUORUM = 5


def stance(s):
    """A stance or verdict in today's words: an older file's PASS reads as SKIP."""
    return LEGACY.get(s, s)


def contested(round1):
    """Names QA must look at: 3+ voices on ADVANCE (a candidate under the PM's 3-of-7 bar), or a split with 2+ ADVANCE and 2+ SKIP."""
    out = []
    for t, v in round1.items():
        c = counts(v)
        if c["ADVANCE"] >= 3 or (c["ADVANCE"] >= 2 and c["SKIP"] >= 2):
            out.append(t)
    return out


def counts(stances):
    c = {s: 0 for s in STANCES}
    for s in stances.values():
        c[stance(s)] += 1
    return c


def tally(final, fatal_answered):
    """final: {ticker: {voice: stance}}; fatal_answered: {ticker: {"fatal": n_fatal, "answered": n_answered_fatal}}"""
    out = {}
    for t, v in final.items():
        c = counts(v)
        n = len(v)
        f = fatal_answered.get(t, {"fatal": 0, "answered": 0})
        note = None
        if n < QUORUM:
            verdict, note = "HOLD", f"short of quorum: only {n} of 7 voices answered"
        elif c["ADVANCE"] >= NEED_ADVANCE and c["ADVANCE"] > c["SKIP"]:
            if f["answered"] < f["fatal"]:
                verdict, note = "HOLD", f"{c['ADVANCE']} of 7 on ADVANCE, but {f['fatal'] - f['answered']} serious QA challenge(s) went unanswered"
            else:
                verdict = "ADVANCE"
        elif c["SKIP"] >= NEED_SKIP:
            verdict = "SKIP"
        else:
            verdict = "HOLD"
        top = c[verdict] if verdict in c else 0
        if verdict == "ADVANCE":
            strength = "Strong" if top >= 6 else "Majority" if top >= 5 else "Narrow"
        else:
            strength = "Strong" if top >= 6 else "Majority" if top >= 4 else "Split"
        if verdict == "HOLD" and note is None and c["ADVANCE"] >= NEED_ADVANCE:
            note = f"{c['ADVANCE']} of 7 on ADVANCE, but {c['SKIP']} on SKIP: not more for than against"
        out[t] = {"verdict": verdict, "counts": c, "voters": n, "strength": strength, "note": note,
                  "fatal_challenges": f["fatal"], "fatal_answered": f["answered"]}
    return out
