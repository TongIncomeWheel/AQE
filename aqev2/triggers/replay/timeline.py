"""Every push the PM would have been sent, from a replay's 5-minute status files (run_replay.py -> WORK/steps/*.json), in Singapore time.

The status file has ONE push feed (aqev2/PROCESS.md section 4; monitor.push_feed): `pushes.items[]`, each {id, kind, at, text}, kind one of
  go          a GO signal (tactics.read: id sig-<ticker>-<session>-<tactic>-<level>[-n])
  held_book   a held-book alert (held.py: stop-<trade>-<stop>, giveback-<trade>, ma21-<trade>-<first session under>)
  premarket   the ONE premarket push (premarket-<session>): the list for tonight, the held stops to confirm, one health clause
  alarm       something broke (alarm-list-, alarm-bars-, alarm-held-, alarm-late-)
A push is listed the first check its id appears (`pushes.new`). Held signals are not pushed: they are in signals.items[] with pushed false.

    python3 aqev2/triggers/replay/timeline.py WORK SESSION [TICKERS(comma)]      -> WORK/timeline.json and a printed list
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

SGT, NY = ZoneInfo("Asia/Singapore"), ZoneInfo("America/New_York")


def t_of(iso):
    d = datetime.fromisoformat(iso)
    return f"{d.astimezone(SGT):%a %d %b %H:%M} SGT ({d.astimezone(NY):%H:%M} ET)"


def pushes(steps: list, session: str) -> list:
    out, seen = [], set()
    for st in steps:
        if st.get("session_date") != session:
            continue
        for p in (st.get("pushes") or {}).get("items") or []:
            if p["id"] not in seen:
                seen.add(p["id"])
                out.append({**p, "check": st["checked_at_iso"]})
    return out


def trace(steps: list, tk: str, session: str) -> list:
    """Every signal of one name in the session, in order, with its tests and whether it was pushed."""
    st = next((s for s in reversed(steps) if s.get("session_date") == session), {})
    return [x for x in (st.get("signals") or {}).get("items") or [] if x["ticker"] == tk]


if __name__ == "__main__":
    work, session = Path(sys.argv[1]), sys.argv[2]
    tks = sys.argv[3].split(",") if len(sys.argv) > 3 else []
    steps = [json.loads(p.read_text()) for p in sorted((work / "steps").glob("*.json"))]
    ps = pushes(steps, session)
    json.dump({"pushes": ps, "traces": {tk: trace(steps, tk, session) for tk in tks}}, open(work / "timeline.json", "w"), indent=1)
    by = {}
    for p in ps:
        by[p["kind"]] = by.get(p["kind"], 0) + 1
    print(len(steps), "checks;", len(ps), "pushes", by)
    for p in ps:
        print(f"- {t_of(p['check'])} · `{p['id']}` · {p['kind']}\n  {p['text']}")
