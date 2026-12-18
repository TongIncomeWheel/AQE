"""The night-before Execution List for Valen's Momentum Breakout (PM, 18 Dec 2026: "Follow his"), built from the
Entry Scanner's own rows. NOT armed, NOT in the trigger book, NOT in the funnel; nothing schedules it. It waits for the
PM's word (the funnel is frozen until he signs a written spec).

His words: "The Execution List: a handful. The setup is complete and waiting for a trigger. Ideally these trade more
than $1 billion a day. I write the trigger and the stop the night before." (PB 220). Before the open: "The Execution
List: the names for today." (PB 22).

A name is on the list when his Momentum Breakout checklist reads READY on the last close (setups.grade_momentum_breakout).
Each line carries the trigger for the next session (the line across the base highs: PB 407, 478), the top of the base,
the two stops he names (the low of the trigger day, PB 477; or the swing low, PB 662), and the floor under which the
day's low would put the stop more than one daily range away, so the trade is skipped (PB 985, PB 388). His other
no-buy lines (PB 976-987) and the Entry Scanner's group and leader layers are shown beside each name, never hidden.

premarket_confirm() is the 08:00 ET read (PM: "premarket starter because he saw the shape and premarket price
confirmation, so orders-wise it's the same"): is the listed name trading at or through its trigger premarket? One logic
for the starter and the add. The premarket price is the last finished extended-hours 5-minute bar from FMP
(historical-chart/5min with extended=true; FMP serves them on this plan). The monitor reads it at its premarket checks and
writes the `execution_list` block of triggers_status.json (19 Dec).
"""
from __future__ import annotations

import json
from pathlib import Path

import setups as SU

REACH_ATR = 2.0   # ours (18 Dec): his text is silent on how far under the line a READY name may close. A long base can read
                  # READY with the close far under its line (OC on 17 Dec: 23% under); such a name cannot trigger in a normal
                  # session, so it is shown, labelled, and kept out of the clean count. A reading, not his rule.

SOURCE = ("Valen's Momentum Breakout checklist (his Model Book, MB 55-73) and Execution List (playbook PB 22, PB 220); "
          "stops PB 477, PB 662; skip rules PB 979, PB 985")


def build(rows: list[dict], session: str) -> dict:
    """rows: the Entry Scanner rows (entry_scanner.run), each with its `momentum_breakout` reading when graded."""
    out = []
    for r in rows:
        mb = r.get("momentum_breakout")
        if not mb or mb.get("status") != "READY":
            continue
        L = r.get("layers") or {}
        trig, atr = mb.get("pivot"), mb.get("atr")
        swing = mb.get("swing_stop")
        dv = r.get("dollar_vol_m")
        close = r.get("close")
        away = None if not (trig and atr and close) else round((trig - close) / atr, 2)
        out.append({
            "ticker": r["ticker"], "name": r.get("name"), "sector": r.get("sector"), "close": r.get("close"),
            "trigger": trig, "top_of_base": mb.get("top_of_base"), "base_sessions": mb.get("base_sessions"),
            "pole_pct": mb.get("pole_pct"),
            "stop_rule": "the low of the trigger day (PB 477); skip the trade if that low is under the floor (more than one daily range under the trigger, PB 985)",
            "skip_floor": mb.get("lod_floor"), "daily_range": atr,
            "swing_stop": swing,
            "swing_stop_ranges": None if not (trig and atr and swing) else round((trig - swing) / atr, 2),
            "line_ranges_above_close": away, "in_reach": None if away is None else away <= REACH_ATR,
            "past_buy_limit": None if not trig else round(trig * (1 + SU.MB_PAST_BUY_PCT / 100), 2),
            "dollar_vol_m": dv, "over_1bn": None if dv is None else dv >= SU.MB_EXEC_DOLLAR_VOL / 1e6,
            "groups_ok": (L.get("groups") or {}).get("ok"), "leader_ok": (L.get("leader") or {}).get("ok"),
            "no_buy": r.get("no_buy") or [], "warnings": r.get("warnings") or [],
            "checks": [{"rule": c["rule"], "value": c["value"], "result": c["result"]} for c in mb.get("checks") or []],
        })
    out.sort(key=lambda x: (x["in_reach"] is False, bool(x["no_buy"]), not (x["groups_ok"] and x["leader_ok"]), -(x["dollar_vol_m"] or 0)))
    for x in out:   # clean, and why not, in words (the status file's execution_list block reads these)
        why = list(x["no_buy"])
        if not x["groups_ok"]:
            why.append("not in a strong group")
        if not x["leader_ok"]:
            why.append("not a leader")
        if x["in_reach"] is False:
            why.append(f"closed {x['line_ranges_above_close']} daily ranges under the line (more than {REACH_ATR:g}: ours)")
        x["clean"], x["why_not_clean"] = not why, why
    clean = [x for x in out if x["clean"]]
    far = [x["ticker"] for x in out if x["in_reach"] is False]
    return {"status": "OK", "session": session, "source": SOURCE, "armed": False,
            "note": "Research list: not armed, not in the trigger book or the funnel. Waits for the PM.",
            "count": len(out), "clean": len(clean), "far_from_line": far,
            "headline": (f"{len(out)} names read READY on his Momentum Breakout checklist at the {session} close; "
                         f"{len(clean)} of them are in a strong group, a leader, clear of the no-buy list, and within "
                         f"{REACH_ATR:g} daily ranges of the line"
                         + (f"; {len(far)} closed more than {REACH_ATR:g} ranges under the line ({', '.join(far)})." if far else ".")),
            "names": out}


def premarket_state(x: dict, q: float | None) -> tuple[str, str]:
    """One listed name against its premarket price. -> (state, line). States: confirmed (at or through the line, not more than 5% past it),
    not yet (under the line), gapped past 5% (more than 5% past the line: skip, PB 979), under the skip floor (more than one daily range under
    the line: a trigger-day low there puts the stop too far away, PB 985), not read (LOUD)."""
    trig, fl, lim = x.get("trigger"), x.get("skip_floor"), x.get("past_buy_limit")
    if q is None or trig is None:
        return "not read", "no premarket price read: check by hand"
    if lim is not None and q > lim:
        return "gapped past 5%", f"{q:.2f} premarket, more than 5% past the line {trig:.2f}: skip (PB 979)"
    if q >= trig:
        return "confirmed", f"{q:.2f} premarket, at or through the line {trig:.2f}"
    if fl is not None and q < fl:
        return "under the skip floor", f"{q:.2f} premarket, under the skip floor {fl:.2f} (one daily range under the line {trig:.2f}, PB 985)"
    return "not yet", f"{q:.2f} premarket, {(trig / q - 1) * 100:.1f}% under the line {trig:.2f}"


def premarket_confirm(exec_list: dict, quotes: dict[str, float | None]) -> list[dict]:
    """The 08:00 ET read. quotes: premarket price per listed ticker (None = not read: LOUD). One logic for the starter and the add."""
    out = []
    for x in exec_list.get("names") or []:
        st, line = premarket_state(x, quotes.get(x["ticker"]))
        out.append({"ticker": x["ticker"], "state": st, "line": f"{x['ticker']}: {line}.", "premarket": quotes.get(x["ticker"])})
    order = {"confirmed": 0, "not yet": 1, "gapped past 5%": 2, "under the skip floor": 3, "not read": 4}
    return sorted(out, key=lambda y: (order[y["state"]], y["ticker"]))


def premarket_bar(rows, session: str, now_ts: float | None = None) -> dict | None:
    """The last FINISHED extended-hours 5-minute bar of `session` before the 09:30 open, from FMP historical-chart/5min?extended=true rows
    ({date 'YYYY-MM-DD HH:MM:SS' New York time, open, high, low, close, volume}). -> {at (New York time), price} or None."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    best = None
    for r in rows or []:
        try:
            t = datetime.strptime(str(r["date"]), "%Y-%m-%d %H:%M:%S").replace(tzinfo=ny)
        except (KeyError, ValueError):
            continue
        if t.date().isoformat() != session or (t.hour, t.minute) >= (9, 30) or r.get("close") is None:
            continue
        if now_ts is not None and (t + timedelta(minutes=5)).timestamp() > now_ts:
            continue
        if best is None or t > best[0]:
            best = (t, float(r["close"]))
    return None if best is None else {"at": (best[0] + timedelta(minutes=5)).isoformat(timespec="minutes"), "price": round(best[1], 2)}


def status_block(exec_list: dict | None, session_date: str, premarket: dict | None = None, why_missing: str | None = None) -> dict:
    """The `execution_list` block of triggers_status.json. premarket = {ticker: {at, price} | None} (None = not read: LOUD)."""
    if not exec_list or exec_list.get("status") not in ("OK", "PARTIAL"):
        return {"status": "MISSING", "reason": why_missing or (exec_list or {}).get("reason") or "dist/execution_list.json is not on the desk",
                "session_date": session_date, "names": []}
    names = []
    for x in exec_list.get("names") or []:
        pm = (premarket or {}).get(x["ticker"]) if premarket is not None else None
        st, line = premarket_state(x, (pm or {}).get("price")) if premarket is not None else ("not read", "the premarket is read from 08:00 ET")
        names.append({"ticker": x["ticker"], "line": x.get("trigger"), "top": x.get("top_of_base"), "stop": x.get("swing_stop"),
                      "stop_rule": x.get("stop_rule"), "skip_floor": x.get("skip_floor"), "ranges_under_line": x.get("line_ranges_above_close"),
                      "clean": x.get("clean"), "why_not_clean": x.get("why_not_clean") or [],
                      "premarket": {"at": (pm or {}).get("at"), "price": (pm or {}).get("price"), "state": st, "line": line}})
    miss = [n["ticker"] for n in names if premarket is not None and n["premarket"]["state"] == "not read"]
    return {"status": "PARTIAL" if miss else "OK", "reason": (f"no premarket price for {', '.join(miss)}" if miss else None),
            "session_date": session_date, "list_session": exec_list.get("session"), "headline": exec_list.get("headline"),
            "clean": sum(1 for n in names if n["clean"]), "count": len(names), "names": names}


def write(doc: dict, dist: Path) -> None:
    body = json.dumps(doc, separators=(",", ":"), default=str)
    (dist / "execution_list.json").write_text(body, encoding="utf-8")
    (dist / "execution_list.js").write_text("window.AQE_EXEC=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
