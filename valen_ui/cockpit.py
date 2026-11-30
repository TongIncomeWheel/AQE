"""VALEN desk -- the cockpit: the strip shown on every tab.

Compares the latest session's snapshot with the weekly brief of the week it belongs to, and lists what turned
sharply since. Mechanical only: thresholds below, no model, no decision. The house view (headline, optional
"exec" bullets) is merged on the page from house_view.js, so a fresh house note shows without a rebuild.

    data["cockpit"] = cockpit.build(data["week"])
"""
from __future__ import annotations

from datetime import date

# What counts as a turn (since the weekly brief unless noted). "sharp" at the second number.
T_SPREAD_BP = (15, 25)      # junk-bond spread
T_VIX_PTS = (3, 6)          # VIX level
T_BREADTH_PTS = (8, 15)     # % of universe above its 50-day
T_DAY_PCT = (1.5, 2.5)      # S&P 500 one-session move
T_2Y_BP = (10, 20)          # 2-year yield
T_RELEASE_MISS = 0.10       # high-impact release off its estimate by 10%+ of the estimate


def _g(d, *ks):
    for k in ks:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def _spx(B):
    return next((r for r in _g(B, "scorecard", "rows") or [] if r.get("symbol") == "^GSPC"), {})


def _two_y(B):
    return next((r.get("now") for r in _g(B, "rates_credit", "curve", "rows") or [] if r.get("tenor") == "2Y"), None)


def _pair(B, p):
    return next((x for x in B.get("pairs") or [] if x.get("pair") == p), {})


def _sev(v, t):
    a = abs(v)
    return "sharp" if a >= t[1] else "notable" if a >= t[0] else None


def _dl(d):
    return (f"{d:%a} {d.day} {d:%b}", f"{d:%a} {d:%d} {d:%b}")


def _measures(B, V):
    spx, br, vx = _spx(B), B.get("breadth") or {}, _g(B, "sentiment", "vix") or {}
    c, w = B.get("confirmation") or {}, _g(V, "weather") or {}
    return {
        "spx": spx.get("close"), "breadth50": br.get("above_50"), "highs": br.get("highs_52w"),
        "lows": br.get("lows_52w"), "spread": _g(B, "rates_credit", "hy_spread", "bp"), "vix": vx.get("close"),
        "vix_gap": vx.get("vix_less_realised"), "two_y": _two_y(B),
        "rsp": _pair(B, "RSP - SPY").get("gap_3m"), "smh": _pair(B, "SMH - SPY").get("gap_3m"),
        "confirm": f"{c.get('word')} {c.get('passed')}/{c.get('known')}" if c.get("status") == "OK" else None,
        "confirm_word": c.get("word") if c.get("status") == "OK" else None,
        "stance": f"{w.get('stance')} {w.get('passed')}/{w.get('known')}" if w else None,
        "stance_word": w.get("stance") if w else None,
    }


ROWS = [  # key, label, decimals, unit
    ("spx", "S&P 500", 0, ""), ("breadth50", "Universe above 50-day", 1, "%"),
    ("highs", "52-week highs", 0, ""), ("lows", "52-week lows", 0, ""),
    ("spread", "Junk-bond spread", 0, "bp"), ("vix", "VIX", 2, ""), ("vix_gap", "VIX less realised", 1, ""),
    ("two_y", "2-year yield", 2, "%"), ("rsp", "RSP less SPY (3m, pts)", 1, ""),
    ("smh", "SMH less SPY (3m, pts)", 1, ""), ("confirm", "Cross-asset confirmation", None, ""),
    ("stance", "Weather stance", None, ""),
]


def _compare(b, n):
    out = []
    for k, label, d, unit in ROWS:
        bv, nv = b.get(k), n.get(k)
        row = {"key": k, "label": label, "brief": bv, "now": nv, "unit": unit, "dec": d}
        if d is not None and isinstance(bv, (int, float)) and isinstance(nv, (int, float)):
            ch = nv - bv
            if k == "spx":
                row["change"] = round(ch / bv * 100, 2)
                row["change_unit"] = "%"
            elif k == "two_y":
                row["change"] = round(ch * 100, 0)
                row["change_unit"] = "bp"
            else:
                row["change"] = round(ch, d if d else 0)
                row["change_unit"] = "pts" if unit == "%" else unit
        elif d is None:
            row["changed"] = (bv is not None and nv is not None and str(bv).split()[0] != str(nv).split()[0])
        out.append(row)
    return out


def _turns(bB, bV, nB, nV, session):
    b, n = _measures(bB, bV), _measures(nB, nV)
    out = []

    def add(sev, what, text):
        if sev:
            out.append({"sev": sev, "what": what, "text": text})

    spx = _spx(nB)
    close = spx.get("close")
    L = bB.get("lines") or {}
    if close and L.get("status") == "OK":
        for x in L.get("above") or []:
            if close > x["level"]:
                add("sharp" if x is (L["above"] or [None])[0] else "notable", "line",
                    f"S&P 500 closed above the {x['what']} ({x['level']:,.0f}), a line up set in the weekly brief: {close:,.0f}.")
        for x in L.get("below") or []:
            if close < x["level"]:
                add("sharp", "line", f"S&P 500 closed below {x['what']} ({x['level']:,.0f}), the weekly brief's line down: {close:,.0f}.")
    d1 = spx.get("chg_1d")
    if d1 is not None:
        add(_sev(d1, T_DAY_PCT), "day", f"S&P 500 {'+' if d1 > 0 else ''}{d1:.1f}% on the session, a large one-day move.")
    if b["confirm_word"] and n["confirm_word"] and b["confirm_word"] != n["confirm_word"]:
        add("sharp", "confirm", f"Cross-asset read turned {n['confirm_word']} (weekly brief: {b['confirm_word']}); now {n['confirm']}.")
    if b["stance_word"] and n["stance_word"] and b["stance_word"] != n["stance_word"]:
        add("sharp", "stance", f"Weather stance turned {n['stance_word']} (weekly brief: {b['stance_word']}).")
    if b["spread"] is not None and n["spread"] is not None:
        ch = n["spread"] - b["spread"]
        add(_sev(ch, T_SPREAD_BP), "credit", f"Junk-bond spread {'+' if ch > 0 else ''}{ch:.0f}bp since the weekly brief, to {n['spread']:.0f}bp "
            f"({'lenders pulling back' if ch > 0 else 'lenders joining in'}).")
    if b["vix"] is not None and n["vix"] is not None:
        ch = n["vix"] - b["vix"]
        add(_sev(ch, T_VIX_PTS), "vix", f"VIX {'+' if ch > 0 else ''}{ch:.1f} points since the weekly brief, to {n['vix']:.2f}.")
    if b["breadth50"] is not None and n["breadth50"] is not None:
        ch = n["breadth50"] - b["breadth50"]
        add(_sev(ch, T_BREADTH_PTS), "breadth", f"Stocks above their 50-day {'+' if ch > 0 else ''}{ch:.1f} points since the weekly brief, to {n['breadth50']:.1f}%.")
    if b["two_y"] is not None and n["two_y"] is not None:
        ch = (n["two_y"] - b["two_y"]) * 100
        add(_sev(ch, T_2Y_BP), "rates", f"2-year yield {'+' if ch > 0 else ''}{ch:.0f}bp since the weekly brief, to {n['two_y']:.2f}%.")
    if None not in (b["highs"], b["lows"], n["highs"], n["lows"]) and (b["highs"] > b["lows"]) != (n["highs"] > n["lows"]):
        add("sharp", "breadth", f"52-week {'lows now outnumber highs' if n['lows'] >= n['highs'] else 'highs now outnumber lows'}: "
            f"{n['highs']} highs, {n['lows']} lows (weekly brief: {b['highs']} / {b['lows']}).")
    for p, lab in (("RSP - SPY", "Average stock vs the index"), ("SMH - SPY", "Chips vs the index"),
                   ("HYG - LQD", "Junk vs investment-grade bonds"), ("IWM - SPY", "Small caps vs the index")):
        bb, nb = _pair(bB, p).get("band"), _pair(nB, p).get("band")
        if bb and nb and bb != nb:
            add("notable", "pair", f"{lab} ({p}) moved from {bb} to {nb} against its own five years.")
    bs = {r["name"]: r.get("assessment") for r in _g(bB, "sectors", "rows") or []}
    flips = []
    for r in _g(nB, "sectors", "rows") or []:
        was, now = bs.get(r["name"]), r.get("assessment")
        if was and now and was != now and ("STRONG" in (was, now) or "WEAK" in (was, now)):
            flips.append(f"{r['name']} {was.lower()} → {now.lower()}")
    if flips:
        add("sharp" if len(flips) >= 3 else "notable", "sectors", "Sector breadth turned: " + "; ".join(flips) + ".")
    try:
        tag = _dl(date.fromisoformat(session))
    except ValueError:
        tag = None
    for e in _g(nB, "calendar", "past") or []:
        a, est = e.get("actual"), e.get("estimate")
        if (tag and str(e.get("date", "")).startswith(tuple(tag)) and e.get("impact") == "High"
                and isinstance(a, (int, float)) and isinstance(est, (int, float)) and est
                and abs(a - est) / abs(est) >= T_RELEASE_MISS):
            u = e.get("unit") or ""
            add("notable", "release", f"{e['event']}: {a}{u} against {est}{u} expected ({'above' if a > est else 'below'}).")
    order = {"sharp": 0, "notable": 1}
    out.sort(key=lambda t: order[t["sev"]])
    return out, b, n


def _locate(W):
    """The latest snapshot, and the weekly brief of the week it sits in."""
    cur, prev = W.get("current") or {}, W.get("previous") or {}
    if cur.get("days"):
        return cur["days"][-1], cur, cur
    if prev.get("days"):
        return prev["days"][-1], prev, cur
    return None, None, cur


def build(W: dict) -> dict:
    if not isinstance(W, dict) or W.get("status") != "OK":
        return {"status": "UNAVAILABLE", "reason": "no week bundle"}
    snap, wk, cur = _locate(W)
    if not snap:
        return {"status": "UNAVAILABLE", "reason": "no session snapshot archived yet: press Build data & refresh after a US close"}
    base = (wk or {}).get("weekly")
    out = {"status": "OK", "session": snap["session"], "week_label": wk["label"], "week_monday": wk["monday"],
           "next_week": None if wk is cur else {"label": cur["label"], "monday": cur["monday"],
                                                "note": "This week's weekly brief is set; its first daily read arrives after Monday's close."},
           "backfilled": bool(snap["brief"].get("backfilled"))}
    nB, nV = snap["brief"], snap.get("valen") or {}
    if not base:
        out.update({"base_session": None, "compare": [], "turns": [],
                    "reason": "no weekly brief for this week, so nothing to compare against"})
        return out
    bB, bV = base["brief"], base.get("valen") or {}
    turns, b, n = _turns(bB, bV, nB, nV, snap["session"])
    spx = _spx(nB)
    L = bB.get("lines") or {}
    c = spx.get("close")
    lv = lambda x: dict(x, distance_pct=round((x["level"] / c - 1) * 100, 2)) if x and c else x
    up = lv((L.get("above") or [None])[0])
    dn = lv((L.get("below") or [None])[0])
    ahead = [e for e in _g(nB, "calendar", "ahead") or [] if e.get("impact") == "High"][:3]
    out.update({
        "base_session": base["session"], "base_backfilled": bool(bB.get("backfilled")),
        "compare": _compare(b, n), "turns": turns,
        "spx": {"close": spx.get("close"), "chg_1d": spx.get("chg_1d"), "since_brief_pct":
                round((spx["close"] / b["spx"] - 1) * 100, 2) if spx.get("close") and b["spx"] else None},
        "line_up": up, "line_down": dn,
        "confirm": n["confirm"], "confirm_brief": b["confirm"], "stance": n["stance"], "stance_brief": b["stance"],
        "next_events": [{"date": e.get("date"), "event": e.get("event")} for e in ahead],
    })
    out["exec_auto"] = _exec(out, nB, base["session"])
    return out


def _exec(o, nB, base_session):
    """The 30-second read, mechanical version (the house view's "exec" bullets replace it on the page)."""
    s, pts = o["spx"], []
    try:
        bd = _dl(date.fromisoformat(base_session))[0]
    except ValueError:
        bd = base_session
    if s.get("close"):
        ln = []
        if o.get("line_up"):
            ln.append(f"line up {o['line_up']['what']} {o['line_up']['level']:,.0f} ({o['line_up']['distance_pct']:+.1f}%)")
        if o.get("line_down"):
            ln.append(f"line down {o['line_down']['what']} {o['line_down']['level']:,.0f} ({o['line_down']['distance_pct']:+.1f}%)")
        pts.append(f"S&P 500 {s['close']:,.0f}: {s['since_brief_pct']:+.1f}% since the weekly brief ({bd}), "
                   f"{s['chg_1d']:+.1f}% on the session." + (" The brief's " + "; ".join(ln) + "." if ln else ""))
    pts.append(f"Cross-asset {o.get('confirm') or 'not read'} (brief: {o.get('confirm_brief') or 'not read'})"
               + (f" · Weather {o['stance']}" if o.get("stance") else "") + ".")
    fails = [k["label"] for k in _g(nB, "confirmation", "checks") or [] if k.get("pass") is False]
    if fails:
        pts.append("Not backing the tape: " + "; ".join(fails[:3]) + ".")
    sharp = [t for t in o["turns"] if t["sev"] == "sharp"]
    if o["turns"]:
        pts.append(f"{len(sharp)} sharp turn{'s' if len(sharp) != 1 else ''} and {len(o['turns']) - len(sharp)} notable since the brief; "
                   f"the first: {o['turns'][0]['text']}")
    else:
        pts.append("No sharp turns since the brief: the tape is doing what the weekly brief set up.")
    if o.get("next_events"):
        pts.append("Next: " + "; ".join(f"{e['event']} ({e['date']})" for e in o["next_events"]) + ".")
    return pts
