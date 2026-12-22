"""Cases for the Cockpit browser check (ui_cockpit.js): what the PYTHON engine answers for each, so the page's JavaScript mirrors
(tcSize, tcRow, tcTotals, tcReminders, tcClosedR, tcRiskMode, tcReviewEntry, tcSesNow, the paper moves) must give the same.

  python3 cockpit_gen.py <out_dir>

    cases.json    {size, fee, breakeven, kind, typed, row, totals, reminders, closed_r, risk_mode, review, session, paper}: each a list of
                  {args..., expect}
    status.json   a triggers_status.json with a `cockpit` block built by block.build from fixed inputs (a mid-session check)
    paper.json    the paper book that status was built from
    expect.json   what the ticket must show for the first name (engine.size on the block's own numbers)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parents[1] / "triggers"))
import paper as P  # noqa: E402
from aqev2.trade_cockpit import block as B  # noqa: E402
from aqev2.trade_cockpit import engine as E  # noqa: E402
from aqev2.trade_cockpit import paperbook as PB  # noqa: E402

from aqev2.trade_cockpit import weather_table as WT  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_weather_table as T  # noqa: E402

CFG = E.load_config()
GUIDE, PAPER = E.schedule(CFG, "guide_example"), E.schedule(CFG)
NOW = datetime(2026, 12, 18, 11, 31, tzinfo=E.NY)
AT, WORDS = "2026-12-19T00:33:00+08:00", "Sat 19 Dec 00:33 SGT"


def size_cases():
    out = []
    for a in [("long", 100, 97, None, 50_000, 0.5, 0.04, GUIDE, None), ("short", 40, 41.20, None, 50_000, 0.5, 0.02, GUIDE, None),
              ("long", 10, 9.80, None, 25_000, 0.25, 0.01, GUIDE, None), ("long", 500, 470, None, 10_000, 0.25, 0.10, GUIDE, None),
              ("long", 34.68, 33.10, 620, 66_699, None, 0.01, PAPER, None), ("long", 13.17, 12.9, 310, 66_699, None, 0.01, PAPER, None),
              ("long", 10, 10.5, 310, None, None, 0, PAPER, None), ("short", 10, 9.5, 310, None, None, 0, PAPER, None), ("sideways", 10, 9, 310, None, None, 0, PAPER, None),
              ("long", 0, 9, 310, None, None, 0, PAPER, None), ("long", 10, None, 310, None, None, 0, PAPER, None), ("long", "abc", 9, 310, None, None, 0, PAPER, None),
              ("long", "1,250.50", "1,240", 310, None, None, 0, PAPER, None), ("long", 10, 9, 310, None, None, -0.01, PAPER, None), ("long", 10, 9, 310, None, None, "0.01", PAPER, None),
              ("long", 10, 9, 0, None, None, 0, PAPER, None), ("long", 10, 9, 700, None, None, 0, PAPER, 620), ("long", 10, 9, None, None, None, 0, PAPER, None),
              ("long", 10, -9, 310, None, None, 0, PAPER, None), ("long", 10, 9, 310, None, None, None, PAPER, None), ("long", 10, " ", 310, None, None, 0, PAPER, None)]:
        side, entry, stop, budget, account, pct, spread, sched, mx = a
        out.append({"args": list(a), "expect": E.size(side, entry, stop, budget=budget, account=account, risk_pct=pct, spread=spread, sched=sched, max_budget=mx)})
    for side in ("long", "short"):
        for entry in (3.17, 11.79, 102.51, 1890.4):
            for pct in (0.2, 2.5, 14.0):
                for budget in (310.0, 620.0):
                    for sched in (GUIDE, PAPER):
                        stop = round(entry * (1 - pct / 100) if side == "long" else entry * (1 + pct / 100), 2)
                        a = [side, entry, stop, budget, 66_699, None, 0.01, sched, None]
                        out.append({"args": a, "expect": E.size(side, entry, stop, budget=budget, account=66_699, spread=0.01, sched=sched)})
    return out


def lot(tk="BB", **k):
    return {"id": f"{tk}-1", "ticker": tk, "shares": 100, "entry": 13.17, "stop": 12.67, "entered_at_iso": "2026-12-18T23:10:00+08:00", "status": "open", **k}


def row_cases():
    ctx = {"account": 66_699, "one_r": 620, "sched": PAPER, "spread": 0.0, "price_at_iso": AT, "prev_close": 12.9, "sessions_held": 3}
    sets = [("plain", [lot()], 13.9), ("no price", [lot()], None), ("no stop", [lot(stop=None)], 13.9), ("raised stop", [lot(stop=13.3, initial_stop=12.67)], 14.2),
            ("an add", [lot(), lot(id="BB-2", shares=50, entry=13.6, stop=13.2, initial_stop=13.2, add_to="BB-1")], 14.0),
            ("trimmed", [lot(shares=67, initial_shares=100, stop_shares=67)], 14.0), ("stop too small", [lot(stop_shares=60)], 14.0),
            ("short", [lot(side="short", stop=13.67)], 12.5), ("unknown original stop", [lot(stop=None, initial_stop=None)], 14.0),
            ("stop above entry on file", [lot(stop=13.5, initial_stop=13.4)], 14.0), ("no account", [lot()], 13.9)]
    out = []
    for name, lots, px in sets:
        c = dict(ctx, account=None) if name == "no account" else ctx
        out.append({"name": name, "ticker": lots[0]["ticker"], "lots": lots, "px": px, "ctx": c, "expect": E.position_row(lots[0]["ticker"], lots, px, c)})
    return out


def closed(tk, r, i, **k):
    return {"id": f"{tk}-{i}", "ticker": tk, "shares": 10, "entry": 100.0, "stop": 90.0, "status": "closed", "exit": 100.0 + 10.0 * r,
            "exit_at_iso": f"2026-12-{i + 1:02d}T03:00:00+08:00", "entered_at_iso": f"2026-11-{i + 1:02d}T23:00:00+08:00", **k}


def paper_cases():
    """Sequences of moves on one book: each step's whole paper.json, or the refusal's one sentence."""
    t = {"id": "BB-20261219-0033", "review_id": "rv1", "ticker": "BB", "shares": 100, "entry": 13.17, "stop": 12.67, "stop_source": "Day's low: the low of today's regular session",
         "shares_seen": 100, "at_iso": AT, "at_words": WORDS, "kind": "market", "price_at_iso": AT, "buy_point": 11.79, "size_note": "a note"}
    old = {"version": 1, "trades": [{"id": "DIS-1", "ticker": "DIS", "shares": 17, "entry": 133.21, "stop": 115.11, "status": "open", "stop_on": "close"}]}
    seqs = [
        [("enter", [t]), ("enter", [t]), ("enter", [dict(t, id="BB-20261219-0040", review_id="rv2", shares=50, shares_seen=50, entry=13.6, stop=13.2, thread=CASE)]),
         ("trim", ["BB", 25, 14.0, AT, WORDS]), ("trim", ["BB", 33, 14.1, AT, WORDS]), ("trim", ["BB", 50, 14.2, AT, WORDS]), ("trim", ["BB", 40, 14.2, AT, WORDS]),
         ("breakeven", ["BB", 14.2, AT]), ("breakeven", ["BB", 14.2, AT]), ("move", ["BB", "13.80", 14.2, AT]), ("move", ["BB", 14.5, 14.2, AT]), ("move", ["BB", "x", 14.2, AT]),
         ("trim", ["BB", 10, None, AT, WORDS]), ("close", ["BB", 14.3, AT, WORDS]), ("close", ["BB", 14.3, AT, WORDS])],
        [("trim", ["DIS", 50, 130.0, AT, WORDS]), ("move", ["DIS", 120, 130.0, AT]), ("breakeven", ["DIS", 140.0, AT]), ("trim", ["DIS", 10, 141.0, AT, WORDS]),
         ("enter", [dict(t, ticker="DIS", id="DIS-2", review_id="rv9", shares=3, shares_seen=2, entry=140.0, stop=135.0)]),
         ("enter", [dict(t, ticker="DIS", id="DIS-2", review_id="rv9", shares=2, shares_seen=2, entry=140.0, stop=141.0)]),
         ("enter", [dict(t, ticker="DIS", id="DIS-1", review_id="rv9", shares=2, shares_seen=2, entry=140.0, stop=135.0)]), ("close", ["DIS", None, AT, WORDS]),
         ("close", ["DIS", 141.0, AT, WORDS]), ("trim", ["DIS", 25, 141.0, AT, WORDS])]]
    fn = {"enter": lambda d, a: PB.enter(d, *a), "trim": lambda d, a: PB.trim(d, *a, CFG["manage"]["trim_pcts"]), "move": lambda d, a: PB.move_stop(d, *a),
          "breakeven": lambda d, a: PB.to_breakeven(d, a[0], a[1], PAPER, a[2]), "close": lambda d, a: PB.close_all(d, *a)}
    out = []
    for start, seq in zip(({"version": 1, "trades": []}, old), seqs):
        doc = start
        for op, args in seq:
            c = {"op": op, "args": args, "doc": doc}
            try:
                doc = fn[op](doc, args)
                c["expect"] = doc
            except E.Refuse as exc:
                c["refuse"] = str(exc)
            out.append(c)
    return out


def session_cases():
    out = []
    for day, times in [("2026-12-18", ["03:59", "04:00", "09:29", "09:30", "15:59", "16:00", "19:59", "20:00"]), ("2026-12-24", ["12:59", "13:00", "13:01", "16:30"]),
                       ("2026-12-25", ["10:00"]), ("2026-12-19", ["10:00"]), ("2027-03-15", ["09:29", "09:30"]), ("2027-11-08", ["09:30", "15:59"])]:
        y, m, d = (int(x) for x in day.split("-"))
        check = datetime(y, m, d, 8, 5, tzinfo=E.NY)
        blk = E.session_at(check)
        for hm in times:
            now = datetime(y, m, d, int(hm[:2]), int(hm[3:]), tzinfo=E.NY)
            e = E.session_at(now)
            out.append({"block": blk, "now_ms": int(now.timestamp() * 1000), "expect": {"session": e["session"], "orders": e["orders"], "label": e["label"]}, "name": f"{day} {hm}"})
    blk = E.session_at(datetime(2026, 12, 18, 15, 0, tzinfo=E.NY))                         # the last check on file is Friday's
    mon = datetime(2026, 12, 21, 10, 0, tzinfo=E.NY)
    out.append({"block": blk, "now_ms": int(mon.timestamp() * 1000), "expect": {"session": "closed", "orders": [], "label": "closed"}, "name": "a check from another day never opens today"})
    return out


def cases():
    c = {"size": size_cases(), "row": row_cases(), "paper": paper_cases(), "session": session_cases()}
    c["fee"] = [{"args": [s, q, px, sell], "expect": E.fee(s, q, px, sell)} for s in (GUIDE, PAPER) for q in (0, 1, 81, 5000) for px in (0.8, 97.0) for sell in (False, True)]
    c["breakeven"] = [{"args": [side, en, sh, s, sp], "expect": E.breakeven(side, en, sh, s, sp)} for side in ("long", "short") for en, sh in ((13.17, 100), (133.21, 17), (3.1, 2000))
                      for s in (GUIDE, PAPER) for sp in (0.0, 0.02)]
    sessions = [E.session_at(datetime(2026, 12, 18, h, 0, tzinfo=E.NY)) for h in (5, 11, 17, 22)] + [E.session_at(datetime(2028, 1, 3, 11, 0, tzinfo=E.NY))]
    c["kind"] = [{"args": [s, k], "expect": E.entry_kind_allowed(s, k)} for s in sessions for k in ("market", "limit", "stop")]
    c["typed"] = [{"args": [k, typed, 100.0, CFG["entry"]], "expect": E.typed_price_ok(k, typed, 100.0, CFG)} for k in ("limit", "stop") for typed in (100.0, 104.9, 105.1, 94.0, 116.0, 84.9)]
    rows = [x["expect"] for x in c["row"]]
    c["totals"] = [{"args": [rs, acct, 620], "expect": E.totals(rs, acct, 620)} for rs in (rows[:1], rows[:2], rows[:3], [rows[0], rows[3], rows[5]], []) for acct in (66_699, None)]
    trades = [lot(), lot("AA", entered_at_iso="2026-12-18T23:40:00+08:00"), lot("CC", entered_at_iso="2026-12-18T05:30:00+08:00"), lot("DD", add_to="AA-1"),
              lot("EE", trim_of="AA-1", status="closed"), lot("FF", entered_at_iso="2026-12-19T05:10:00+08:00"), lot("GG", entered_at_iso=None)]
    c["reminders"] = [{"args": [trades, rs, "2026-12-18", lim], "expect": E.reminders(trades, rs, "2026-12-18", P.entry_session, lim)}
                      for rs in (rows[:1], rows, []) for lim in ({"max_trades_per_day": 3, "max_at_risk": 3}, {"max_trades_per_day": 2, "max_at_risk": 1}, {})]
    book = [closed("A", -1.0, 1), closed("B", 2.5, 2), closed("C", 0.4, 3, stop=None), closed("D", 1.0, 4, initial_stop=95.0, stop=101.0), closed("S", 1.5, 5, side="short", stop=110.0, exit=85.0),
            closed("T", 1.0, 6, shares=5), {**closed("T", 3.0, 7), "id": "T-6-t1", "trim_of": "T-6", "shares": 5}, closed("U", 0.2, 8, exit="n/a"), lot("OPEN"), closed("V", -0.5, 0)]
    c["closed_r"] = [{"args": [book], "expect": E.closed_r(book)}, {"args": [[]], "expect": E.closed_r([])}]
    series = [[], [-1.0, -1.0, -1.0, -1.34], [1.0] * 10, [1, 1, 1, 1, 1, 1, 1, 1, -1, -3.5], [-1, 2, None, 0.5, 1, -1, 3, -1, -1, 2, 2, 1.25], [0.0] * 10]
    c["risk_mode"] = [{"args": [rs, r1, CFG["risk"], lock], "expect": E.risk_mode(rs, r1, CFG["risk"], lock)} for rs in series for r1 in (620, None) for lock in (None, "normal", "reduced")]
    seen = {"ticker": "BB", "side": "long", "entry": 13.17, "stop": 12.67, "shares": 100, "session": "regular", "at": 1000.0}
    ok = {"orders_on": True, "entry": 13.17, "stop": 12.67, "shares": 100, "session": "regular", "now": 1010.0, "price_at": 900.0, "max_price_age": 720, "kind_reason": None, "block": None}
    var = [{}, {"orders_on": False}, {"block": "You clicked BB a moment ago."}, {"now": 1015.5}, {"now": 1015.0}, {"session": "after"}, {"kind_reason": "In after-hours only a limit order may go."},
           {"price_at": 200.0}, {"price_at": None}, {"max_price_age": None}, {"stop": 12.66}, {"stop": 12.674}, {"stop": None}, {"entry": 13.30}, {"entry": 13.295}, {"entry": 13.04},
           {"shares": 0, "size_reason": "Even one share would lose too much."}, {"shares": 0}, {"shares": 140}, {"shares": 60}, {"orders_on": False, "block": "x", "now": 2000.0}]
    c["review"] = [{"args": [seen, {**ok, **v}, CFG["entry"]], "expect": E.review_entry(seen, {**ok, **v}, CFG)} for v in var]
    c["review"].append({"args": [{**seen, "at": None}, ok, CFG["entry"]], "expect": E.review_entry({**seen, "at": None}, ok, CFG)})
    return c


def bars(lo, px, n=24):
    t0 = datetime(2026, 12, 18, 9, 30, tzinfo=E.NY)
    return [{"t": t0 + timedelta(minutes=5 * i), "o": px, "h": px * 1.004, "l": lo if i == 3 else px * 0.995, "c": px, "v": 1000.0 + i} for i in range(n)]


MONEY = {"money": {"status": "OK", "reason": None, "as_of": "2026-12-17", "lead_themes": ["Space"], "rotation": {"flag": False, "text": None}, "etfs": {
    "XLK": {"name": "Technology", "short_lead": True, "long_ok": False, "strong": False, "fading": False, "rank_1d": 4, "rank_5d": 1, "rotation": "rising", "text": "4th of 11 on the day, 1st over 5 days"},
    "XLV": {"name": "Health Care", "short_lead": False, "long_ok": False, "strong": False, "fading": False, "rank_1d": 6, "rank_5d": 9, "rotation": "fading", "text": "6th of 11 on the day, 9th over 5 days"}}},
    "sector_of": {"BB": {"etf": "XLK", "sector": "Technology"}, "ALKS": {"etf": "XLV", "sector": "Health Care"}, "DIS": {"etf": "XLV", "sector": "Health Care"}, "NVDA": {"etf": "XLK", "sector": "Technology"}},
    "themes_of": {"AHR": ["Space"]}}
CASE = {"session": "2026-12-10", "money": {"side": "with", "line": "Money: Health Care 1st of 11 on the day, 2nd over 5 days: one of the 3 sectors leading"}, "setup": "Momentum high",
        "vote": {"verdict": "Advance", "advance": 3, "voters": 7}, "trigger": "the close at 53.50 was above the 53.20 check"}
FACTS = {"ALKS": {"sector": "Healthcare", "name": "Alkermes", "vote": {"verdict": "Hold", "advance": 2, "voters": 7}}}


def status():
    """A mid-session check (Fri 18 Dec 2026, 11:31 New York) with one list name that has a GO, one list name with no price, two paper
    positions (one bought before the Cockpit, one with a raised stop), a closed trade, the index funds and a tracking name."""
    doc = {"version": 1, "updated_at": "Fri 18 Dec 10:00 SGT", "updated_at_iso": "2026-12-18T10:00:00+08:00", "trades": [
        {"id": "ALKS-20261211-2318", "ticker": "ALKS", "shares": 90, "entry": 53.5, "stop": 53.55, "initial_stop": 50.06, "entered_at_iso": "2026-12-11T23:18:00+08:00", "status": "open", "stop_on": "trade", "thread": CASE},
        {"id": "DIS-20261208-2300", "ticker": "DIS", "shares": 17, "entry": 133.21, "stop": 115.11, "entered_at_iso": "2026-12-08T23:00:00+08:00", "status": "open", "stop_on": "close"},
        {"id": "MORN-1", "ticker": "MORN", "shares": 10, "entry": 300.0, "stop": 270.0, "status": "closed", "exit": 270.0, "exit_at_iso": "2026-12-12T03:49:00+08:00", "entered_at_iso": "2026-12-08T23:00:00+08:00"}]}
    el = {"session": "2026-12-17", "names": [
        {"ticker": "BB", "name": "BlackBerry Limited", "sector": "Technology", "setup": {"name": "Momentum breakout", "status": "READY"}, "tactics": ["break"], "buy": 11.79, "yc": 11.71, "close": 11.71,
         "breaks": [{"name": "the flag line", "level": 11.79}], "supports": [{"name": "yesterday's low", "level": 11.31}]},
        {"ticker": "AHR", "name": "American Healthcare REIT", "setup": {"name": "Undercut and rally", "status": "WAITING FOR THE UNDERCUT"}, "yc": 63.39, "close": 63.39},
        {"ticker": "NOPX", "name": "No Price Corp", "setup": {"name": "Undercut and rally", "status": "WAITING FOR THE UNDERCUT"}}]}
    sig = {"session_date": "2026-12-18", "items": [{"id": "sig-BB", "ticker": "BB", "go": True, "tactic": "break", "level": 11.79, "level_name": "the flag line", "price": 11.79, "stop": 11.25,
                                                    "at": "2026-12-18T22:36+08:00", "text": "BB through the flag line 11.79 (09:35 ET). GO at 11.79, stop 11.25."}]}
    at = "2026-12-19T00:31+08:00"
    quotes = {"ALKS": {"price": 68.44, "prev_close": 69.01, "at_iso": at, "from": "the quote at this check"}, "DIS": {"price": 129.78, "prev_close": 126.37, "at_iso": at, "from": "the quote at this check"}}
    daily = [{"d": f"2026-11-{i + 1:02d}", "h": 61.8, "l": 59.4, "c": 60.0} for i in range(25)]
    bars_of = {"BB": bars(12.9, 13.17), "AHR": bars(63.11, 63.9), "ALKS": bars(68.17, 68.44), "DIS": bars(127.0, 129.78), "SPY": bars(714.69, 726.12), "QQQ": bars(668.0, 673.81),
               "IWM": bars(265.0, 267.48), "RSP": bars(214.0, 216.07)}
    adr = {"BB": {"pct": 5.86, "as_of": "2026-12-17", "prev_close": 11.71}, "AHR": {"pct": 2.22, "as_of": "2026-12-17", "prev_close": 63.39}, "SPY": {"pct": 1.84, "as_of": "2026-12-17", "prev_close": 719.14}}
    ph = {"phase": "open", "session_date": "2026-12-18"}
    blk = B.build(NOW, ph, el, None, doc, {"status": "OK"}, {"names": []}, quotes, {"ALKS": daily, "DIS": daily}, bars_of, {}, sig,
                  {"items": [{"at": "2026-12-18T22:36+08:00", "kind": "go", "text": "BB through the flag line 11.79 (09:35 ET)."}]}, {"items": [{"t": "NVDA", "name": "Nvidia"}]}, [], None, adr, facts=FACTS, weather=WT.build(T.BOOK, T.ITEMS, T.LMB, {"word": "neutral", "live": True}, "open", "Sat 19 Dec 00:31 SGT", "2026-12-18", None, T.LEAD), money=MONEY)
    st = {"version": 1, "status": "OK", "checked_at": blk["at"], "checked_at_iso": NOW.astimezone(timezone.utc).isoformat(), "session_date": "2026-12-18", "phase": "open", "items": {},
          "execution_list": {"names": [{"ticker": n["ticker"]} for n in el["names"]]},
          "pushes": {"session_date": "2026-12-18", "items": [{"id": "sig-BB", "kind": "go", "at": "2026-12-18T22:36+08:00", "text": "BB through the flag line 11.79 (09:35 ET).", "ticker": "BB", "new": True}], "new": [], "by_kind": {}}, "signals": sig, "cockpit": blk}
    bb = blk["focus"]["groups"][0]["names"][0]
    day = [s for s in bb["stops"] if s["key"] == "day"][0]
    exp = {"ticker": "BB", "price": bb["price"], "day_low": day["price"], "budget": blk["risk"]["budget"],
           "size": E.size("long", bb["price"], day["price"], budget=blk["risk"]["budget"], account=blk["fund"]["account"], spread=CFG["spread"]["default_usd"], sched=PAPER),
           "size_full": E.size("long", bb["price"], day["price"], budget=blk["fund"]["one_r"], account=blk["fund"]["account"], spread=CFG["spread"]["default_usd"], sched=PAPER),
           "totals": blk["totals"], "reminders": blk["reminders"], "risk": blk["risk"], "positions": blk["positions"], "now_ms": int((NOW + timedelta(minutes=2)).timestamp() * 1000)}
    return st, doc, exp


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    st, doc, exp = status()
    for name, obj in (("cases.json", cases()), ("status.json", st), ("paper.json", doc), ("expect.json", exp)):
        (out / name).write_text(json.dumps(obj, default=str), encoding="utf-8")
    print("cases:", {k: len(v) for k, v in cases().items()})
