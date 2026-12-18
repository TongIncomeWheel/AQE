"""THE EXECUTION LIST: the only list (aqev2/PROCESS.md section 1; PM 19 Dec: "Why are you creating so many layers for a relatively simple
and straightforward funnel process"; "We need a good design functioning daily process").

His words: "The Execution List: a handful. The setup is complete and waiting for a trigger. Ideally these trade more than $1 billion a
day. I write the trigger and the stop the night before." (PB 220). Before the open: "The Execution List: the names for today." (PB 22).

ONE builder (build), ONE output (dist/execution_list.json + .js), written at the close by the Triggers step (triggers/book.py, which has
every input). A name is on the list when, at the close:
  1 Money     it is in a leading group (the desk's merged money rule, triggers/stages.money_for: one of the 3 sectors leading over the last
              5 sessions, or a leading theme, or strong on the long test and not fading) AND it is a leader (the Entry Scanner's leader
              layer: above its 50- and 150-day lines and its 50-day EMA, strength 80+ on 1, 3 and 6 months, near its high)
  2 Set-up    one of his set-ups reads complete and waiting on the Entry Scanner's graders (READY; his Momentum Breakout READY, or READY
              but for the stretch at the close, which is checked at the entry), OR it triggered within the grader's own window (the
              Momentum Breakout PAST_PIVOT window, 10 sessions: desk default, setups.MB_PAST_LOOKBACK; any set-up TRIGGERED at the close)
              and the close is still inside his buy range (no more than 5% past the buy point, PB 979)
  3 No-buy    nothing on his no-buy list (PB 976-987) as the Entry Scanner reads it, except the Weather (never: PM ruled 19 Dec) and the
              stretch and past-the-buy-point lines (checked at the entry, the three tests: PB 979, 986)
  Undercut and rally, waiting: a leader in a leading group with no other set-up of his, clear of the no-buy list, with one of his supports
              under the close (a gap, the previous swing low, the 9- or 21-day line: PB 411, 519). His text marks that level the night
              BEFORE the undercut and waits for the take-back (PB 394, 520, 583-584; INTC 11-14 Sep 2026, PB 569-586), so the state is
              read at the close, not after the reclaim (the Entry Scanner's grader reads it only after a daily undercut: late by design).
The PM's own shortlist is a desk read, not a list source (PROCESS.md section 1, 19 Dec).
Each name carries its levels written at the close (break: his set-up's buy point, the flag line, the base top, yesterday's high; support:
yesterday's low, the gap edge, the swing low, the 9- and 21-day lines) and, beside it as READS that never gate: the Weather, the committee,
the Daily Scan, TrendScan, the day's dollar volume and his $1 billion line. The list is never capped.
premarket_state() is the 08:00 ET read against each name's line. AQE makes no decision and sets no size.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import setups as SU

SOURCE = "aqev2/PROCESS.md section 1; his Execution List (PB 22, 220), set-ups (Entry Scanner graders), no-buy list (PB 976-987)"
PAST_WINDOW = SU.MB_PAST_LOOKBACK   # desk default (ours, 10 sessions): his text gives no window for "triggered and still in the buy range"
PAST_BUY_PCT = SU.MB_PAST_BUY_PCT   # PB 979: more than 5% past the buy point is a no-buy
PREVIEW_RE = re.compile(r"daily ranges stretched above its 50-day|% past the buy point \d")   # checked at the entry (PB 979, 986)
WEATHER_RE = re.compile(r"(the )?market (reads )?risk[- ]off", re.I)                     # never a block (PM ruled 19 Dec)
STRETCH_CHECK = "Not stretched"   # his MB checklist's PB 979 line (read at the close on the 50-day: checked at the entry instead)
UNR_KINDS = ("the gap of", "the swing low of", "the 9-day line", "the 21-day line")   # his meaningful supports (PB 411, 519; the lines: PB 548, 585)
UNR_CITE = "PB 394, 411, 519-520, 569-586"
TACTIC_CITE = ("PB 431: \"Breakouts, VCPs and episodic pivots usually go in on the 5-minute opening range break. The undercut and rally "
               "usually goes in on the take-back\"")
HELD_WHY = "held: managed in the held book, not an entry"


def tactic_of(setup_name: str | None) -> str:
    """The entry tactic his set-up goes in on (PB 431): the take-back for an Undercut and rally, the break for every breakout set-up."""
    n = str(setup_name or "")
    return "take-back" if n.startswith(("Undercut and rally", "UnR")) else "break"


def tactics_for(su: dict, r: dict) -> list:
    """The tactics a list name GOes on: its set-up's (PB 431), plus the other's when a second set-up of his on the same row reads READY or
    TRIGGERED on its grader (a name with both keeps both)."""
    t = {tactic_of(su.get("name"))}
    for g in r.get("setups_all") or []:
        if g.get("status") in ("READY", "TRIGGERED") and g.get("setup") != su.get("name"):
            t.add(tactic_of(g.get("setup")))
    return [x for x in ("break", "take-back") if x in t]


def _f(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def setup_read(r: dict) -> dict | None:
    """His set-up for one Entry Scanner row, if it is complete and waiting or triggered inside the buy range. -> {name, status, buy, stop,
    why} or None."""
    mb = r.get("momentum_breakout") or {}
    close = _f(r.get("close"))
    opn = [c for c in mb.get("checks") or [] if c.get("result") in ("FAIL", "NOT_YET")]
    if mb.get("status") == "READY" and _f(mb.get("pivot")):
        return {"name": "Momentum breakout", "status": "READY", "buy": round(float(mb["pivot"]), 2), "why": "his Momentum Breakout checklist reads READY"}
    if mb.get("status") == "WATCH" and opn and all(str(c.get("rule", "")).startswith(STRETCH_CHECK) for c in opn) and _f(mb.get("pivot")):
        return {"name": "Momentum breakout", "status": "READY", "buy": round(float(mb["pivot"]), 2),
                "why": "his Momentum Breakout checklist reads READY but for the stretch at the close, which is checked at the entry (PB 986)"}
    if mb.get("status") == "PAST_PIVOT" and _f(mb.get("pivot")) and close and close <= float(mb["pivot"]) * (1 + PAST_BUY_PCT / 100):
        return {"name": "Momentum breakout", "status": "TRIGGERED", "buy": round(float(mb["pivot"]), 2),
                "why": f"broke out within the last {PAST_WINDOW} sessions (desk default) and the close is still within {PAST_BUY_PCT:g}% of the line (PB 979)"}
    st, buy = r.get("setup_status"), _f(r.get("pivot"))
    if not r.get("setup") or not buy:
        return None
    if st == "READY":
        return {"name": r["setup"], "status": "READY", "buy": round(buy, 2), "why": f"{r['setup']} reads complete and waiting on its grader"}
    if st == "TRIGGERED" and close and close <= buy * (1 + PAST_BUY_PCT / 100):
        return {"name": r["setup"], "status": "TRIGGERED", "buy": round(buy, 2),
                "why": f"{r['setup']} triggered at the close and is still within {PAST_BUY_PCT:g}% of its buy point (PB 979)"}
    return None


def unr_waiting(lv: dict | None, close) -> dict | None:
    """His Undercut and rally the night before the undercut (PB 583: "Mark it the night before"; PB 570: "That line is the level I am
    watching"; PB 520: "confirmation, never anticipation: I wait for the take-back"). -> {name, status, buy None, why, levels} when one of his
    supports is under the close; None otherwise. No distance to the level: his text gives none (INTC closed 6.5% over its 21-day line the
    night before its 14 Sep undercut, PB 569, 578)."""
    c = _f(close)
    sup = [x for x in (lv or {}).get("supports") or [] if str(x.get("name", "")).startswith(UNR_KINDS) and c and x["level"] < c]
    if not sup:
        return None
    return {"name": "Undercut and rally", "status": "WAITING FOR THE UNDERCUT", "buy": None, "cite": UNR_CITE,
            "levels": [x["level"] for x in sup],
            "why": "his Undercut and rally, waiting: a leader in a leading group with his supports marked under the close ("
                   + "; ".join(f"{x['name']} {x['level']:.2f}" for x in sup[:4]) + "); the take-back of one is the trigger (PB 520, 583)"}


def no_buys(r: dict) -> list:
    """His no-buy lines the Entry Scanner wrote for the row, less the Weather (never) and the stretch / past-the-buy-point (at the entry)."""
    return [b for b in r.get("no_buy") or [] if not WEATHER_RE.search(str(b)) and not PREVIEW_RE.search(str(b))]


def build(rows: list[dict], session: str, money_of, levels_of, reads_of=None, held=()) -> dict:
    """rows: the Entry Scanner rows. money_of(row) -> {ok, line} (the money rule); levels_of(ticker, row, buy) -> {breaks, supports, range,
    ema50, ...} or None (no daily bars); reads_of(ticker) -> {weather, committee, daily_scan, trendscan}; held: the tickers held in the held
    book (on the list for the read, never an entry: `held` true, out of the count)."""
    held = set(held or ())
    out, near, nolevels = [], [], []
    count = {"rows": len(rows), "setup": 0, "money": 0, "no_buy_clear": 0, "unr_waiting": 0}
    for r in rows:
        tk = r["ticker"]
        if r.get("close") is None:
            continue
        su = setup_read(r)
        m = money_of(r)
        lead = bool(((r.get("layers") or {}).get("leader") or {}).get("ok"))
        nb = no_buys(r)
        lv = None
        if su:
            count["setup"] += 1
            if m.get("ok") and lead:
                count["money"] += 1
                if not nb:
                    count["no_buy_clear"] += 1
        elif m.get("ok") and lead and not nb:
            lv = levels_of(tk, r, None)
            su = unr_waiting(lv, r.get("close"))
            if su:
                count["unr_waiting"] += 1
        fails = ([] if su else ["no set-up of his complete and waiting"]) + ([] if m.get("ok") else ["not in a leading group"]) + \
                ([] if lead else ["not a leader"]) + nb
        if fails:
            if su and len(fails) == 1:
                near.append({"ticker": tk, "setup": su["name"], "why_not": fails[0]})
            continue
        lv = levels_of(tk, r, su.get("buy")) if su.get("buy") is not None or lv is None else lv
        if lv is None:
            nolevels.append(tk)
            continue
        dv = _f(r.get("dollar_vol_m"))
        rd = (reads_of(tk) if reads_of else None) or {}
        tac = tactics_for(su, r)
        out.append({"ticker": tk, "name": r.get("name"), "sector": r.get("sector"), "close": r.get("close"), "on_his_rules": True,
                    "held": tk in held, "held_why": HELD_WHY if tk in held else None,
                    "tactics": tac, "tactics_why": f"GO on {' and '.join({'break': 'a break', 'take-back': 'a take-back'}[x] for x in tac)} ({TACTIC_CITE.split(':')[0]})",
                    "why_on": "; ".join(x for x in (su.get("why"), (m.get("line") or "").replace("Money: ", "money: ")) if x),
                    "setup": su, "money": m.get("line"), "leader": lead, "no_buy": nb,
                    "buy": su.get("buy"),   # his buy point (the chase test, PB 979); None for an Undercut and rally waiting (its level is the support)
                    "line": su.get("buy") or next((b["level"] for b in lv["breaks"]), None),   # the premarket read's line
                    "breaks": lv["breaks"], "supports": lv["supports"], "range": lv.get("range"), "ema50": lv.get("ema50"),
                    "yc": lv.get("yc"), "avg_vol": lv.get("avg_vol"),
                    "stop_rule": "the day's low so far, no more than one daily range under the level (PB 477, 901, 985)",
                    "skip_floor": round(su["buy"] - lv["range"], 2) if (su.get("buy") and lv.get("range")) else None,
                    "reads": {"weather": rd.get("weather"), "committee": rd.get("committee"), "daily_scan": rd.get("daily_scan"),
                              "trendscan": rd.get("trendscan"), "dollar_vol_m": dv,
                              "liquidity": (None if dv is None else "over his $1 billion a day" if dv >= 1000 else
                                            f"${dv:,.0f}M a day, under his $1 billion line (ideally more, PB 220: a flag)")}})
    out.sort(key=lambda x: (x["held"], x["setup"]["name"] == "Undercut and rally", x["ticker"]))
    ent = [x for x in out if not x["held"]]
    hold = [x["ticker"] for x in out if x["held"]]
    nu = sum(1 for x in ent if x["setup"]["name"] == "Undercut and rally")
    head = (f"{len(ent)} name{'s' if len(ent) != 1 else ''} on tonight's Execution List by his rules"
            + (f": {', '.join(x['ticker'] for x in ent)}" if ent else "")
            + (f" ({nu} of them an Undercut and rally waiting for the undercut)" if nu else "")
            + (f", plus {len(hold)} you hold ({', '.join(hold)}: managed in the held book, not entries)" if hold else "") + f" (the {session} close).")
    return {"status": "OK" if not nolevels else "PARTIAL", "reason": (f"no daily bars to write levels for {', '.join(nolevels)}" if nolevels else None),
            "session": session, "source": SOURCE, "headline": head, "count": len(ent), "his_count": len(ent), "held_on_list": hold, "unr_waiting_count": nu,
            "funnel": {"entry_scanner_rows": count["rows"], "with_a_set_up": count["setup"], "and_money": count["money"],
                       "and_no_no_buy": count["no_buy_clear"], "unr_waiting": count["unr_waiting"]},
            "near": near, "names": out}


def premarket_state(x: dict, q: float | None) -> tuple[str, str]:
    """One listed name against its premarket price. -> (state, line). States: confirmed (at or through the line, not more than 5% past it),
    not yet (under the line), gapped past 5% (more than 5% past the line: skip, PB 979), under the skip floor (more than one daily range under
    the line: a trigger-day low there puts the stop too far away, PB 985), not read (LOUD)."""
    trig, fl = x.get("line") or x.get("trigger"), x.get("skip_floor")
    lim = x.get("past_buy_limit") or (round(trig * (1 + PAST_BUY_PCT / 100), 2) if trig else None)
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
    """The `execution_list` block of triggers_status.json: the list with its premarket read. premarket = {ticker: {at, price} | None}
    (None = not read: LOUD). A list that is missing or not from the night before is LOUD (status + reason), never an empty list."""
    if not exec_list or exec_list.get("status") not in ("OK", "PARTIAL"):
        return {"status": "MISSING", "reason": why_missing or (exec_list or {}).get("reason") or "dist/execution_list.json is not on the desk",
                "session_date": session_date, "names": []}
    names = []
    for x in exec_list.get("names") or []:
        if x.get("held"):
            continue   # a held name is managed in the held book (its stop is confirmed there), never an entry: no premarket line read
        pm = (premarket or {}).get(x["ticker"]) if premarket is not None else None
        st, line = premarket_state(x, (pm or {}).get("price")) if premarket is not None else ("not read", "the premarket is read from 08:00 ET")
        names.append({"ticker": x["ticker"], "on_his_rules": x.get("on_his_rules"), "line": x.get("line"), "tactics": x.get("tactics"),
                      "setup": (x.get("setup") or {}).get("name"), "stop_rule": x.get("stop_rule"), "skip_floor": x.get("skip_floor"),
                      "reads": x.get("reads"), "premarket": {"at": (pm or {}).get("at"), "price": (pm or {}).get("price"), "state": st, "line": line}})
    miss = [n["ticker"] for n in names if premarket is not None and n["premarket"]["state"] == "not read"]
    return {"status": "PARTIAL" if miss else "OK", "reason": (f"no premarket price for {', '.join(miss)}" if miss else None),
            "session_date": session_date, "list_session": exec_list.get("session"), "headline": exec_list.get("headline"),
            "count": len(names), "his_count": exec_list.get("his_count"), "held_on_list": exec_list.get("held_on_list") or [], "names": names}


def write(doc: dict, dist: Path) -> None:
    body = json.dumps(doc, separators=(",", ":"), default=str)
    (dist / "execution_list.json").write_text(body, encoding="utf-8")
    (dist / "execution_list.js").write_text("window.AQE_EXEC=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
