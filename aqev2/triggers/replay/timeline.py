"""Every push the PM would have been sent, from a replay's 5-minute status files (run_replay.py -> WORK/steps/*.json), in Singapore time.

One push per id, the first time the id appears. The ids:
  premarket-<session>                         triggers_status.premarket_confirm.push_id (the ONE premarket push; held.py)
  <held alert id>                             triggers_status.held_book.alerts[].id (giveback-<trade>, ma21-<trade>-<first session under>,
                                              stop-<trade>-<stop>; held.py), at = alerts[].at (ISO SGT, the check it first fired)
  stop-<trade id>-<stop>                      the same id from triggers_status.paper.marks[<trade>].stop_state HIT / HIT_CLOSE (paper.py) when the held
                                              book did not carry it; the monitor flags, never closes
  go-<ticker>-<session>                       triggers_status.names[<ticker>].changes[] -> to "go" at this check (tier.py), with names[<ticker>].funnel_read.line
  sig-<ticker>-<session>-<tactic>-<level>     triggers_status.signals.items[].id (tactics.py: his 5-minute tactics on the Execution List; a GO is pushed, a held one is in the hourly held digest)
The GO, stop and held-book ids above are the ones this replay uses to de-duplicate; the alerts session's dispatcher keys on the same fields.

    python3 aqev2/triggers/replay/timeline.py WORK SESSION TICKERS(comma) > TIMELINE.md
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


def pushes(steps: list) -> list:
    seen, out = set(), []
    for st in steps:
        at = st["checked_at_iso"]
        pc = st.get("premarket_confirm")
        if pc and pc.get("push_id") and pc["push_id"] not in seen:
            seen.add(pc["push_id"])
            out.append({"at": at, "id": pc["push_id"], "kind": "premarket", "field": "premarket_confirm.push_id",
                        "push_text": pc.get("push_text"),
                        "text": pc.get("headline") + " " + " | ".join(c["text"] for c in pc.get("cards") or [])
                        + ("" if not pc.get("not_carded") else " | NOT CARDED: " + "; ".join(f"{n['ticker']} ({n['reason']})" for n in pc["not_carded"]))})
        for a in (st.get("held_book") or {}).get("alerts") or []:
            if a["id"] not in seen:
                seen.add(a["id"])
                out.append({"at": a.get("at") or at, "id": a["id"], "kind": "held " + a["kind"], "field": "held_book.alerts[]", "text": a["text"]})
        for tid, m in ((st.get("paper") or {}).get("marks") or {}).items():
            if m.get("stop_state") in ("HIT", "HIT_CLOSE"):
                pid = f"stop-{tid}-{m['stop']:.2f}" if m.get("stop") is not None else f"stop-{tid}"
                if pid not in seen:
                    seen.add(pid)
                    h = m.get("stop_hit") or {}
                    out.append({"at": at, "id": pid, "kind": "stop " + m["stop_state"], "field": f"paper.marks[{tid}].stop_state",
                                "text": f"{m['ticker']} stop {m['stop']:.2f} {'hit' if m['stop_state'] == 'HIT' else 'hit on a close'}: traded {h.get('price')} "
                                        f"({h.get('on')}); price now {m.get('price')}. {m.get('sentence') or ''}"})
        for sg in (st.get("signals") or {}).get("items") or []:   # his 5-minute tactics on the Execution List: a GO is pushed (phase 4)
            if sg["id"] not in seen and sg.get("pushed", True):    # (held signals go in the hourly held digest, not here: PM 19 Dec "Same as alerts!")
                seen.add(sg["id"])
                out.append({"at": at, "id": sg["id"], "kind": "signal " + ("GO" if sg.get("go") else "held"), "field": "signals.items[]",
                            "text": sg["text"], "line": sg.get("line"), "bar_end": sg.get("bar_end_iso")})
        hd = (st.get("signals") or {}).get("held_digest") or {}
        if hd.get("items"):   # the hourly held digest: listed once per hour (whether it is pushed is the PM's call)
            pid = f"held-digest-{hd['hour']}"
            if pid not in seen:
                seen.add(pid)
                out.append({"at": at, "id": pid, "kind": "held digest (not pushed: the PM's call)", "field": "signals.held_digest", "text": hd["text"]})
            else:
                for o in out:
                    if o["id"] == pid:
                        o["text"] = hd["text"]   # the hour's digest as it stands at its last check
        for tk, n in (st.get("names") or {}).items():
            for c in (n or {}).get("changes") or []:
                if c.get("to") == "go" and c.get("at_iso") == at:
                    pid = f"go-{tk}-{st['session_date']}"
                    if pid not in seen:
                        seen.add(pid)
                        rv = ((st.get("review") or {}).get("names") or {}).get(tk) or {}
                        fr = (n.get("funnel_read") or {}).get("line") or c.get("reason")
                        out.append({"at": at, "id": pid, "kind": "GO", "field": f"names[{tk}].changes[] -> go; names[{tk}].funnel_read.line",
                                    "text": f"GO {tk} at {c.get('price')} (level {c.get('level')}): {fr}"
                                            + (f" Review: {rv.get('grade') or rv.get('status')}." if rv else "")})
    return out


def trace(steps: list, tk: str) -> list:
    rows, last = [], None
    for st in steps:
        n = (st.get("names") or {}).get(tk) or {}
        vol = (st.get("vol") or {}).get(tk) or {}
        hb = next((x for x in (st.get("held_book") or {}).get("names") or [] if x["ticker"] == tk), None)
        pm = next((m for m in ((st.get("paper") or {}).get("marks") or {}).values() if m.get("ticker") == tk and m.get("state") == "open"), None)
        px = (pm or {}).get("price") or vol.get("price") or (hb or {}).get("price")
        key = (n.get("tier"), n.get("word"), (n.get("funnel_read") or {}).get("stopped_at"), (hb or {}).get("state"), (pm or {}).get("stop_state"))
        if key != last:
            rows.append({"at": st["checked_at_iso"], "phase": st["phase"], "price": px, "tier": n.get("tier"), "word": n.get("word"),
                         "stopped_at": (n.get("funnel_read") or {}).get("stopped_at"), "held_state": (hb or {}).get("state"),
                         "stop_state": (pm or {}).get("stop_state"), "line": (n.get("funnel_read") or {}).get("line") or n.get("reason")
                         or (hb or {}).get("sentence")})
            last = key
    return rows


if __name__ == "__main__":
    work, session = Path(sys.argv[1]), sys.argv[2]
    tks = sys.argv[3].split(",") if len(sys.argv) > 3 else []
    steps = [json.loads(p.read_text()) for p in sorted((work / "steps").glob("*.json"))]
    ps = pushes(steps)
    json.dump({"pushes": ps, "traces": {tk: trace(steps, tk) for tk in tks}}, open(work / "timeline.json", "w"), indent=1)
    print(len(steps), "checks;", len(ps), "pushes")
    for p in ps:
        print(f"- {t_of(p['at'])} · `{p['id']}` · {p['kind']} · {p['field']}\n  {p['text']}" + (f"\n  push: {p['push_text']}" if p.get("push_text") else ""))
