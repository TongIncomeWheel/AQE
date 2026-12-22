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
  COMMITTEE PICKS (PM, 21 Dec 2026: "Bring in committees advance picks"; PROCESS.md section 1): a name the committee (AIC) ADVANCED, in a
              run on this list's own session, is on the list as its own source, "Committee pick". It needs neither the money test nor one
              of his set-ups. Its levels are the "acts" levels the trigger book already carries for it (the committee's voices, and the
              desk modules the old arm took: Daily Scan, Entry Scanner, TrendScan): one not yet closed through is a break level; one the
              close is already through is a support for a take-back. Nothing is invented: a pick with no such level is listed with the
              reason and cannot GO. The line says how many voices advanced it and what the desk's own rules read for it, in words. A name
              on the list by his rules that the committee also advanced is ONE row: his set-up governs, the line adds the committee count.
              A run for another session adds nothing and the `committee` block says so (status + reason: LOUD).
Each name carries its levels written at the close (break: his set-up's buy point, the flag line, the base top, yesterday's high; support:
yesterday's low, the gap edge, the swing low, the 9- and 21-day lines) and, beside it as READS that never gate: the Weather, the committee,
the Daily Scan, TrendScan, the day's dollar volume and his $1 billion line. The list is never capped.
premarket_state() is the 08:00 ET read against each name's line. AQE makes no decision and sets no size.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import buy_range as BR  # (never import setups here: the live monitor loads this file on GitHub, where there is no numpy)

SOURCE = ("aqev2/PROCESS.md section 1; his Execution List (PB 22, 220), set-ups (Entry Scanner graders), no-buy list (PB 976-987); "
          "committee picks (PM, 21 Dec 2026)")
PAST_WINDOW = BR.MB_PAST_LOOKBACK   # desk default (ours, 10 sessions): his text gives no window for "triggered and still in the buy range"
PAST_BUY_PCT = BR.MB_PAST_BUY_PCT   # PB 979: more than 5% past the buy point is a no-buy
PREVIEW_RE = re.compile(r"daily ranges stretched above its 50-day|% past the buy point \d")   # checked at the entry (PB 979, 986)
WEATHER_RE = re.compile(r"(the )?market (reads )?risk[- ]off", re.I)                     # never a block (PM ruled 19 Dec)
STRETCH_CHECK = "Not stretched"   # his MB checklist's PB 979 line (read at the close on the 50-day: checked at the entry instead)
UNR_KINDS = ("the gap of", "the swing low of", "the 9-day line", "the 21-day line")   # his meaningful supports (PB 411, 519; the lines: PB 548, 585)
UNR_CITE = "PB 394, 411, 519-520, 569-586"
TACTIC_CITE = ("PB 431: \"Breakouts, VCPs and episodic pivots usually go in on the 5-minute opening range break. The undercut and rally "
               "usually goes in on the take-back\"")
HELD_WHY = "held: managed in the held book, not an entry"
HIS = "His rules"
PICK = "Committee pick"
RULING_PICKS = 'PM, 21 Dec 2026: "Bring in committees advance picks"'
PICK_TACTICS = ("break", "take-back")   # both can GO on a committee pick: the break of an "acts" level, the take-back of one already closed through
PICK_STD = "Desk standard levels"       # the old book's own fallback levels: the desk's, never the committee's or a module's, so never a pick's level
PICK_KINDS = ("close_above", "price_above")


def _day(session) -> str:
    """'2026-12-18' -> '18 Dec' (the words a line says a close in)."""
    try:
        from datetime import date
        return date.fromisoformat(str(session)[:10]).strftime("%-d %b")
    except (TypeError, ValueError):
        return str(session or "no session")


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
    if st == "READY" and close and close > buy * (1 + PAST_BUY_PCT / 100):
        return None   # "waiting" on a line the price left behind (22 Dec: LSCC, 190.08 on a 127.74 weekly line) is past the buy point, PB 979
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


def committee_read(aic: dict | None, session: str) -> dict:
    """The committee file (dist/aic.json) against this list's session. -> {status, reason, short, run_session, run_at, voters, advance[...]}.
    OK only for a run on the list's own session; any other run adds nothing and says why (LOUD: status + reason)."""
    base = {"run_session": (aic or {}).get("session"), "run_at": (aic or {}).get("run_at"), "voters": (aic or {}).get("voters"), "advance": [],
            "ruling": RULING_PICKS}
    if not aic:
        return {**base, "status": "MISSING", "short": "the committee file was not read",
                "reason": "the committee file (dist/aic.json) was not read, so no committee pick was added"}
    if aic.get("status") not in ("OK", "PARTIAL"):
        return {**base, "status": "MISSING", "short": f"the committee file reads {aic.get('status') or 'no status'}",
                "reason": f"the committee file reads {aic.get('status') or 'no status'} ({aic.get('reason') or 'no reason given'}), so no committee pick was added"}
    if aic.get("session") != session:
        return {**base, "status": "STALE", "short": f"the last run is for the {_day(aic.get('session'))} close",
                "reason": f"the last committee run is for the {_day(aic.get('session'))} close, not this list's {_day(session)} close, so no committee pick was added"}
    adv = []
    for n in aic.get("names") or []:
        if n.get("verdict") != "ADVANCE" or not n.get("ticker"):
            continue
        c = n.get("counts") or {}
        adv.append({"ticker": n["ticker"], "name": n.get("name"), "sector": n.get("sector"), "close": _f(n.get("close")),
                    "advance": int(c.get("ADVANCE") or 0), "hold": int(c.get("HOLD") or 0), "skip": int(c.get("SKIP") or 0),
                    "voters": int(n.get("voters") or aic.get("voters") or 7), "strength": n.get("strength")})
    return {**base, "status": "OK", "reason": None, "short": None, "advance": adv}


def pick_levels(acts: list | None, close) -> tuple[list, list]:
    """The levels of one committee pick, from the "acts" levels the trigger book carries for it (acts = [{level, kind, sources, texts}]).
    A level the close is not through is a break; one the close is already through is a support for a take-back (PM, 21 Dec). Each level is
    its own buy point for the chase test (it is the price its writer acts at). The desk's own standard levels are never a pick's level."""
    c = _f(close)
    by: dict = {}
    for a in acts or []:
        lv = _f(a.get("level"))
        src = [str(x) for x in a.get("sources") or []]
        if lv is None or a.get("kind") not in PICK_KINDS or not src or all(x.startswith(PICK_STD) for x in src):
            continue
        e = by.setdefault(round(lv, 2), {"sources": [], "texts": []})
        e["sources"] += [x for x in src if x not in e["sources"] and not x.startswith(PICK_STD)]
        e["texts"] += [str(x) for x in a.get("texts") or [] if str(x) not in e["texts"]]
    brk, sup = [], []
    for lv in sorted(by):
        e = by[lv]
        src = e["sources"]
        name = ("the committee's level" if any(x.startswith("AIC") for x in src) else
                "the Entry Scanner's buy point" if any(x.startswith("Entry Scanner") for x in src) else
                "the TrendScan line" if any(x.startswith("TrendScan") for x in src) else
                "the Daily Scan's check" if any(x.startswith("Daily Scan") for x in src) else f"the level from {src[0]}")
        through = c is not None and lv < c
        row = {"name": name, "level": lv, "buy": lv, "text": e["texts"][0] if e["texts"] else None,
               "cite": "written by " + ", ".join(src) + ("; the close is already through it, so it is a support for a take-back" if through else "")}
        (sup if through else brk).append(row)
    return brk, sup[::-1]   # supports nearest the close first


def desk_read(r: dict | None, m: dict, lead: bool, su: dict | None, nb: list) -> list:
    """What the desk's own rules read for a committee pick, in words, one line per rule it does not pass (the list line and the push say these).
    -> [{rule, short, text}]; [] = it passes them all (then it is on the list by his rules too)."""
    if r is None:
        return [{"rule": "read", "short": "not read by the Entry Scanner", "text": "the Entry Scanner did not read it, so the desk has no leader, set-up or no-buy read for it"}] + \
               ([] if m.get("ok") else [{"rule": "money", "short": "money is not in its group", "text": "money is not in its group" + (f" ({str(m.get('line') or '').replace('Money: ', '')})" if m.get("line") else "")}])
    out = []
    if not m.get("ok"):
        out.append({"rule": "money", "short": "money is not in its group",
                    "text": "money is not in its group" + (f" ({str(m.get('line') or '').replace('Money: ', '')})" if m.get("line") else "")})
    if not lead:
        why = ((r.get("layers") or {}).get("leader") or {}).get("why")
        out.append({"rule": "leader", "short": "not a leader", "text": "not a leader on his strength and trend checks" + (f" ({why})" if why else "")})
    if not su:
        out.append({"rule": "set-up", "short": "no set-up by his rules", "text": "no set-up by his rules (none of his set-ups reads complete and waiting)"})
    for b in nb:
        out.append({"rule": "no-buy", "short": re.sub(r"\s*\([^()]*\)$", "", str(b)), "text": f"on his no-buy list: {b}"})
    return out


def pick_text(p: dict) -> str:
    """'Committee pick, 3 of 7' (the words the list line and the push carry)."""
    return f"{PICK}, {p['advance']} of {p['voters']}"


def build(rows: list[dict], session: str, money_of, levels_of, reads_of=None, held=(), committee: dict | None = None, acts_of=None) -> dict:
    """rows: the Entry Scanner rows. money_of(row) -> {ok, line} (the money rule); levels_of(ticker, row, buy) -> {breaks, supports, range,
    ema50, ...} or None (no daily bars); reads_of(ticker) -> {weather, committee, daily_scan, trendscan}; held: the tickers held in the held
    book (on the list for the read, never an entry: `held` true, out of the count). committee: the committee file (dist/aic.json; None = not
    read, LOUD); acts_of(ticker) -> the "acts" levels the trigger book carries for a name [{level, kind, sources, texts}] (a committee pick's levels)."""
    held = set(held or ())
    cm = committee_read(committee, session)
    adv = {a["ticker"]: a for a in cm["advance"]}
    by_tk = {r["ticker"]: r for r in rows}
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
        pk = adv.get(tk)   # on the list by his rules AND a committee ADVANCE: one row, his set-up governs, the line adds the count
        out.append({"ticker": tk, "name": r.get("name"), "sector": r.get("sector"), "close": r.get("close"), "on_his_rules": True, "source": HIS,
                    "committee_pick": ({"text": pick_text(pk), "advance": pk["advance"], "hold": pk["hold"], "skip": pk["skip"], "voters": pk["voters"],
                                        "strength": pk.get("strength"), "run_session": cm["run_session"], "desk_read": [], "desk_short": []} if pk else None),
                    "held": tk in held, "held_why": HELD_WHY if tk in held else None,
                    "tactics": tac, "tactics_why": f"GO on {' and '.join({'break': 'a break', 'take-back': 'a take-back'}[x] for x in tac)} ({TACTIC_CITE.split(':')[0]})",
                    "why_on": "; ".join(x for x in (su.get("why"), (m.get("line") or "").replace("Money: ", "money: "),
                                                    (f"also a committee pick, {pk['advance']} of {pk['voters']} voices advanced it" if pk else None)) if x),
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
    # THE COMMITTEE PICKS (PM, 21 Dec): every ADVANCE name of a run on this list's session that is not already on it by his rules
    on_his = {x["ticker"] for x in out}
    for tk, a in adv.items():
        if tk in on_his:
            continue
        r = by_tk.get(tk)
        rr = r or {"ticker": tk, "name": a.get("name"), "sector": a.get("sector"), "close": a.get("close")}
        m = money_of(rr) or {}
        lead = bool((((r or {}).get("layers") or {}).get("leader") or {}).get("ok"))
        su0 = setup_read(r) if r else None
        nb = no_buys(r) if r else []
        dr = desk_read(r, m, lead, su0, nb)
        close = _f(rr.get("close")) if _f(rr.get("close")) is not None else a.get("close")
        lv = levels_of(tk, rr, None)
        brk, sup = pick_levels(acts_of(tk) if acts_of else None, close)
        why_no = None
        if not (brk or sup):
            why_no = ("the trigger book carries no level the desk can check for it (no voice or module wrote one with a price)" if acts_of
                      else "the trigger book's levels were not handed to the list builder")
        elif lv is None or not lv.get("range") or not lv.get("ema50"):
            why_no = "no daily bars for it in the price file, so there is no daily range or 50-day line to test a fill against"
        tac = [] if why_no else [t for t in PICK_TACTICS if (brk if t == "break" else sup)]
        txt = pick_text(a)
        dv = _f((r or {}).get("dollar_vol_m"))
        rd = (reads_of(tk) if reads_of else None) or {}
        desk_words = "; ".join(x["text"] for x in dr) or "it passes them, but it has no levels of his on this list"
        why = (f"{txt}: {a['advance']} of {a['voters']} committee voices advanced it on the {_day(session)} close ({a['hold']} hold, {a['skip']} skip). "
               f"By the desk's own rules: {desk_words}.")
        out.append({"ticker": tk, "name": rr.get("name"), "sector": rr.get("sector"), "close": close, "on_his_rules": False, "source": PICK,
                    "committee_pick": {"text": txt, "advance": a["advance"], "hold": a["hold"], "skip": a["skip"], "voters": a["voters"],
                                       "strength": a.get("strength"), "run_session": cm["run_session"],
                                       "desk_read": [x["text"] for x in dr], "desk_short": [x["short"] for x in dr]},
                    "held": tk in held, "held_why": HELD_WHY if tk in held else None,
                    "tactics": tac, "no_level": why_no,
                    "tactics_why": (f"cannot GO: {why_no}" if why_no else
                                    "GO on " + " or ".join({"break": "a break of a level not yet closed through", "take-back": "a take-back of a level already closed through"}[t] for t in tac)
                                    + " (PM 21 Dec)"),
                    "why_on": why,
                    "setup": {"name": PICK, "status": f"{a['advance']} of {a['voters']}", "buy": None, "why": why, "cite": RULING_PICKS},
                    "money": m.get("line"), "leader": lead, "no_buy": nb,
                    "buy": None,   # each of a pick's levels is its own buy point (the chase test reads the level's own `buy`)
                    "line": None if why_no else (brk[0]["level"] if brk else sup[0]["level"]),
                    "breaks": [] if why_no else brk, "supports": [] if why_no else sup,
                    "range": (lv or {}).get("range"), "ema50": (lv or {}).get("ema50"), "yc": (lv or {}).get("yc"), "avg_vol": (lv or {}).get("avg_vol"),
                    "stop_rule": "the day's low so far, no more than one daily range under the level (PB 477, 901, 985)",
                    "skip_floor": None,
                    "reads": {"weather": rd.get("weather"), "committee": rd.get("committee") or f"ADVANCE ({a['advance']} of {a['voters']} advance)",
                              "daily_scan": rd.get("daily_scan"), "trendscan": rd.get("trendscan"), "dollar_vol_m": dv,
                              "liquidity": (None if dv is None else "over his $1 billion a day" if dv >= 1000 else
                                            f"${dv:,.0f}M a day, under his $1 billion line (ideally more, PB 220: a flag)")}})
    near = [x for x in near if x["ticker"] not in adv]   # a committee pick is on the list: it is not "one rule short, not on the list"
    out.sort(key=lambda x: (x["held"], x["source"] == PICK, x["setup"]["name"] == "Undercut and rally", x["ticker"]))
    ent = [x for x in out if not x["held"]]
    his = [x for x in ent if x["source"] == HIS]
    picks = [x for x in ent if x["source"] == PICK]
    hold = [x["ticker"] for x in out if x["held"]]
    nu = sum(1 for x in his if x["setup"]["name"] == "Undercut and rally")
    both = [x["ticker"] for x in out if x["source"] == HIS and x.get("committee_pick")]
    nolv = [{"ticker": x["ticker"], "reason": x["no_level"]} for x in out if x.get("no_level")]
    if cm["status"] != "OK":
        cline = f"Committee picks: none added. {cm['reason'][0].upper()}{cm['reason'][1:]}."
    elif not adv:
        cline = f"Committee picks: none. The committee run on the {_day(session)} close advanced no name."
    else:
        bits = [f"{x['ticker']} ({x['committee_pick']['advance']} of {x['committee_pick']['voters']}" + (", no level: cannot GO" if x.get("no_level") else "") + ")" for x in picks]
        cline = (f"Committee picks: {len(picks)} on the list" + (f" ({', '.join(bits)})" if bits else "")
                 + (f"; {', '.join(both)} already on it by his rules" if both else "")
                 + (f"; {', '.join(t for t in adv if t in hold)} held, not an entry" if any(t in hold for t in adv) else "")
                 + f". From the committee run on the {_day(session)} close.")
    cblock = {**cm, "advance": sorted(adv), "on_list": [x["ticker"] for x in picks], "also_his": both, "held": [t for t in sorted(adv) if t in hold],
              "no_level": nolv, "line": cline}
    if cm["status"] == "OK" and nolv:
        cblock["status"] = "PARTIAL"
        cblock["reason"] = "; ".join(f"{x['ticker']} is listed but cannot GO: {x['reason']}" for x in nolv)
        cblock["short"] = f"{', '.join(x['ticker'] for x in nolv)} listed with no level"
    head = (f"{len(his)} name{'s' if len(his) != 1 else ''} on tonight's Execution List by his rules"
            + (f": {', '.join(x['ticker'] for x in his)}" if his else "")
            + (f" ({nu} of them an Undercut and rally waiting for the undercut)" if nu else "")
            + (f", plus {len(picks)} committee pick{'s' if len(picks) != 1 else ''} ({', '.join(x['ticker'] for x in picks)}: advanced by the committee, not on it by his rules)" if picks else "")
            + (f", plus {len(hold)} you hold ({', '.join(hold)}: managed in the held book, not entries)" if hold else "") + f" (the {session} close).")
    return {"status": "OK" if not nolevels else "PARTIAL", "reason": (f"no daily bars to write levels for {', '.join(nolevels)}" if nolevels else None),
            "session": session, "source": SOURCE, "headline": head, "count": len(ent), "his_count": len(his), "committee_count": len(picks),
            "held_on_list": hold, "unr_waiting_count": nu, "committee": cblock,
            "funnel": {"entry_scanner_rows": count["rows"], "with_a_set_up": count["setup"], "and_money": count["money"],
                       "and_no_no_buy": count["no_buy_clear"], "unr_waiting": count["unr_waiting"]},
            "near": near, "names": out}


def premarket_state(x: dict, q: float | None) -> tuple[str, str]:
    """One listed name against its premarket price. -> (state, line). States: confirmed (at or through the line, not more than 5% past it),
    not yet (under the line), gapped past 5% (more than 5% past the line: skip, PB 979), under the skip floor (more than one daily range under
    the line: a trigger-day low there puts the stop too far away, PB 985), not read (LOUD). A name that was more than 5% past at the last close
    did not gap: already past. An Undercut and rally has no line to break: its trigger is a dip under a support and back, so it is waiting."""
    sup = [b for b in x.get("supports") or [] if _f(b.get("level"))]
    if q is not None and x.get("tactics") == ["take-back"] and not x.get("buy") and sup:
        s = min(sup, key=lambda b: abs(b["level"] - q))
        return "waiting for the take-back", (f"{q:.2f} premarket; " + (f"needs a dip under {s['name']} {s['level']:.2f}, then a close back above it" if s["level"] <= q
                                             else f"already under {s['name']} {s['level']:.2f}: needs a close back above it"))
    trig, fl = x.get("line") or x.get("trigger"), x.get("skip_floor")
    lim = x.get("past_buy_limit") or (round(trig * (1 + PAST_BUY_PCT / 100), 2) if trig else None)
    if q is None or trig is None:
        return "not read", "no premarket price read: check by hand"
    if lim is not None and q > lim and (_f(x.get("close")) or 0) > lim:
        return "already past", f"{q:.2f} premarket, and already more than 5% past the line {trig:.2f} at the last close: skip (PB 979)"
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
    order = {"confirmed": 0, "not yet": 1, "waiting for the take-back": 2, "gapped past 5%": 3, "already past": 4, "under the skip floor": 5, "not read": 6}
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
        if x.get("no_level"):   # a committee pick with no level the desk can check: listed, never read against a line, cannot GO
            st, line = "no level", f"cannot GO: {x['no_level']}"
        else:
            st, line = premarket_state(x, (pm or {}).get("price")) if premarket is not None else ("not read", "the premarket is read from 08:00 ET")
        row = {"ticker": x["ticker"], "on_his_rules": x.get("on_his_rules"), "line": x.get("line"), "tactics": x.get("tactics"),
               "setup": (x.get("setup") or {}).get("name"), "stop_rule": x.get("stop_rule"), "skip_floor": x.get("skip_floor"),
               "reads": x.get("reads"), "premarket": {"at": (pm or {}).get("at"), "price": (pm or {}).get("price"), "state": st, "line": line}}
        if "source" in x:   # a list built since the committee picks came in (PM, 21 Dec): the source rides on every row
            row.update({"source": x.get("source"), "committee_pick": (x.get("committee_pick") or {}).get("text"), "no_level": x.get("no_level")})
        names.append(row)
    miss = [n["ticker"] for n in names if premarket is not None and n["premarket"]["state"] == "not read"]
    cm = exec_list.get("committee")
    out = {"status": "PARTIAL" if miss else "OK", "reason": (f"no premarket price for {', '.join(miss)}" if miss else None),
           "session_date": session_date, "list_session": exec_list.get("session"), "headline": exec_list.get("headline"),
           "count": len(names), "his_count": exec_list.get("his_count"), "held_on_list": exec_list.get("held_on_list") or [], "names": names}
    if cm is not None:   # the committee picks' own status and reason (LOUD when a run for another session added nothing)
        out["committee_count"] = exec_list.get("committee_count")
        out["committee"] = {k: cm.get(k) for k in ("status", "reason", "short", "run_session", "run_at", "advance", "on_list", "also_his", "held", "no_level", "line")}
    return out


def write(doc: dict, dist: Path) -> None:
    body = json.dumps(doc, separators=(",", ":"), default=str)
    (dist / "execution_list.json").write_text(body, encoding="utf-8")
    (dist / "execution_list.js").write_text("window.AQE_EXEC=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
