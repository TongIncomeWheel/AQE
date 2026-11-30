"""AQEv2 -- the cockpit: the strip shown on every tab.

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


def _measures(B, WO):
    spx, br, vx = _spx(B), B.get("breadth") or {}, _g(B, "sentiment", "vix") or {}
    wo = WO or {}
    return {
        "spx": spx.get("close"), "breadth50": br.get("above_50"), "highs": br.get("highs_52w"),
        "lows": br.get("lows_52w"), "spread": _g(B, "rates_credit", "hy_spread", "bp"), "vix": vx.get("close"),
        "vix_gap": vx.get("vix_less_realised"), "two_y": _two_y(B),
        "rsp": _pair(B, "RSP - SPY").get("gap_3m"), "smh": _pair(B, "SMH - SPY").get("gap_3m"),
        "weather": (f"{wo['word'].title()}, {wo['passed']} of {wo['known']}" if wo.get("word") else None),
        "weather_word": wo.get("word"),
    }


ROWS = [  # key, label, decimals, unit
    ("spx", "S&P 500", 0, ""), ("breadth50", "Universe above 50-day", 1, "%"),
    ("highs", "52-week highs", 0, ""), ("lows", "52-week lows", 0, ""),
    ("spread", "Junk-bond spread", 0, "bp"), ("vix", "VIX", 2, ""), ("vix_gap", "VIX less actual swings (realised)", 1, ""),
    ("two_y", "2-year yield", 2, "%"), ("rsp", "RSP less SPY (3m, pts)", 1, ""),
    ("smh", "SMH less SPY (3m, pts)", 1, ""), ("weather", "Weather (checks holding)", None, ""),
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


def _common(bW, nW):
    """Checks holding on the checks both readings have (an older snapshot may have saved fewer)."""
    flat = lambda W: {c["label"]: c["pass"] for g in (W or {}).get("groups") or [] for c in g["checks"] if c["pass"] is not None}
    b, n = flat(bW), flat(nW)
    both = [k for k in b if k in n]
    return sum(1 for k in both if b[k]), sum(1 for k in both if n[k]), len(both)


def _turns(bB, bW, nB, nW, session):
    b, n = _measures(bB, bW), _measures(nB, nW)
    out = []

    def add(sev, what, text):
        if sev:
            out.append({"sev": sev, "what": what, "text": text})

    spx = _spx(nB)
    close = spx.get("close")
    # Next lines from THIS session: the averages move every day, so the weekly brief's lines (its base close)
    # read stale (30 Nov: 200-day 7,349 from 20 Nov beside the card's 7,354 from 27 Nov). Base only as fallback.
    L = (nB.get("lines") if (nB.get("lines") or {}).get("status") == "OK" else None) or bB.get("lines") or {}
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
    cb, cn, ck = _common(bW, nW)
    if b["weather_word"] and n["weather_word"] and b["weather_word"] != n["weather_word"]:
        add("sharp", "weather", f"Weather turned {n['weather_word'].title()} (at the brief: {b['weather_word'].title()}); "
            f"on the {ck} checks both readings share, {cb} held then and {cn} hold now.")
    elif ck and abs(cn - cb) >= 3:
        add("notable", "weather", f"Weather still {n['weather_word'].title()}, but {cn} of {ck} shared checks hold now against {cb} at the brief.")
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
    nB, nW = snap["brief"], snap.get("weather_one")
    if not base:
        out.update({"base_session": None, "compare": [], "turns": [],
                    "reason": "no weekly brief for this week, so nothing to compare against"})
        return out
    out.update(read(snap, base))
    return out


def attach(W: dict) -> None:
    """Give every daily read in the bundle its comparison with its week's weekly brief (Daily brief tab)."""
    if not isinstance(W, dict) or W.get("status") != "OK":
        return
    for wk in (W.get("current") or {}, W.get("previous") or {}):
        for d in wk.get("days") or []:
            d["vs_brief"] = read(d, wk.get("weekly")) if wk.get("weekly") else None


def read(snap: dict, base: dict) -> dict:
    """One session against a weekly brief: comparison table, sharp turns, the 30-second read."""
    nB, nW = snap["brief"], snap.get("weather_one")
    bB, bW = base["brief"], base.get("weather_one")
    turns, b, n = _turns(bB, bW, nB, nW, snap["session"])
    spx = _spx(nB)
    # Next lines from THIS session: the averages move every day, so the weekly brief's lines (its base close)
    # read stale (30 Nov: 200-day 7,349 from 20 Nov beside the card's 7,354 from 27 Nov). Base only as fallback.
    L = (nB.get("lines") if (nB.get("lines") or {}).get("status") == "OK" else None) or bB.get("lines") or {}
    c = spx.get("close")
    lv = lambda x: dict(x, distance_pct=round((x["level"] / c - 1) * 100, 2)) if x and c else x
    up = lv((L.get("above") or [None])[0])
    dn = lv((L.get("below") or [None])[0])
    ahead = [e for e in _g(nB, "calendar", "ahead") or [] if e.get("impact") == "High"][:3]
    out = {
        "base_session": base["session"], "base_backfilled": bool(bB.get("backfilled")),
        "compare": _compare(b, n), "turns": turns,
        "spx": {"close": spx.get("close"), "chg_1d": spx.get("chg_1d"), "since_brief_pct":
                round((spx["close"] / b["spx"] - 1) * 100, 2) if spx.get("close") and b["spx"] else None},
        "line_up": up, "line_down": dn,
        "weather": nW, "weather_brief": {k: (bW or {}).get(k) for k in ("word", "passed", "known", "status")},
        "weather_common": dict(zip(("brief", "now", "of"), _common(bW, nW))),
        "next_events": [{"date": e.get("date"), "event": e.get("event")} for e in ahead],
    }
    out["exec_auto"] = _exec(out, nB, base["session"])
    return out


def _evidence(B, W=None):
    """Each of the 8 cross-asset checks as a plain sentence of what is actually happening, split into
    (joining the move, not joining). Built from the numbers, never from the check's label."""
    hy = _g(B, "rates_credit", "hy_spread") or {}
    vx = _g(B, "sentiment", "vix") or {}
    br = B.get("breadth") or {}
    yes, no = [], []
    for k in _g(B, "confirmation", "checks") or []:
        lab, ok = k.get("label", ""), k.get("pass")
        if ok is None:
            continue
        if "spread not widening" in lab:
            t = (f"the junk-bond spread is {hy.get('bp', 0):.0f}bp, {hy.get('chg_1w_bp', 0):+.0f}bp on the week"
                 + (", the widest in a year" if hy.get("is_1y_high") else ""))
            (yes if ok else no).append(t)
        elif "investment grade" in lab:
            g = _pair(B, "HYG - LQD").get("gap_3m")
            if g is not None:
                (yes if ok else no).append(f"junk bonds {'keep pace with' if g >= 0 else 'trail'} investment-grade bonds "
                                           f"({abs(g):.1f} points over 3 months)")
        elif "2-year" in lab:
            ch = next((r.get("chg_1w_bp") for r in _g(B, "rates_credit", "curve", "rows") or [] if r.get("tenor") == "2Y"), None)
            if ch is not None:
                (yes if ok else no).append(f"the 2-year yield {'is steady' if ok else 'jumped'} ({ch:+.0f}bp on the week)")
        elif "VIX under" in lab:
            (yes if ok else no).append(f"VIX {vx.get('close', 0):.1f} is {'at or under' if ok else 'above'} its 20-day average ({vx.get('ma_20', 0):.1f})")
        elif "Average stock" in lab:
            g = _pair(B, "RSP - SPY").get("gap_3m")
            if g is not None:
                (yes if ok else no).append(f"the average stock {'leads' if g >= 0 else 'trails'} the index by {abs(g):.1f} points over 3 months")
        elif "Chips" in lab:
            g = _pair(B, "SMH - SPY").get("gap_3m")
            if g is not None:
                (yes if ok else no).append(f"chips {'lead' if g >= 0 else 'trail'} the index by {abs(g):.1f} points over 3 months")
        elif "50-day" in lab and br.get("above_50") is not None:
            (yes if ok else no).append(f"{br['above_50']:.1f}% of stocks are above their 50-day average")
        elif "52-week" in lab and br.get("highs_52w") is not None:
            (yes if ok else no).append(f"{br['highs_52w']} stocks at 52-week highs against {br['lows_52w']} at lows")
    tr = next((g for g in (W or {}).get("groups") or [] if g["name"] == "Trend"), None)
    if tr:
        off = [c["label"].lower() for c in tr["checks"] if c["pass"] is False]
        on = [c["label"].lower() for c in tr["checks"] if c["pass"]]
        if off:
            no.append("QQQ trend: no " + " or ".join(x.replace("daily buy signal", "daily").replace("weekly buy signal", "weekly")
                                                    for x in off if "buy signal" in x) + " buy signal"
                      if any("buy signal" in x for x in off) else "QQQ trend: " + "; ".join(off) + " not met")
        if on:
            yes.append("QQQ " + "; ".join(on).replace("above a rising 5-day line", "is above a rising 5-day line"))
    # strongest evidence first: participation and breadth, then credit, then the rest
    rank = lambda t: 0 if ("QQQ" in t or "average stock" in t or "50-day" in t or "52-week" in t) else 1 if ("junk" in t) else 2
    return sorted(yes, key=rank), sorted(no, key=rank)


def _cap(t):
    return t[:1].upper() + t[1:] if t else t


def _exec(o, nB, base_session):
    """The 30-second read, mechanical version (the house view's "exec" bullets replace it on the page).
    Plain English, answer first: where the index is, who is joining, who is not, how that changed, what is next."""
    s, pts = o["spx"], []
    try:
        bd = _dl(date.fromisoformat(base_session))[0]
    except ValueError:
        bd = base_session
    if s.get("close"):
        t = (f"S&P 500 at {s['close']:,.0f}: {'up' if s['since_brief_pct'] >= 0 else 'down'} {abs(s['since_brief_pct']):.1f}% "
             f"since the weekly brief ({bd} close), {s['chg_1d']:+.1f}% on the day.")
        up, dn = o.get("line_up"), o.get("line_down")
        if up:
            t += f" Next line above: the {up['what']} at {up['level']:,.0f}, {abs(up['distance_pct']):.1f}% away."
        if dn:
            t += f" Line below: {dn['what']} at {dn['level']:,.0f}, {abs(dn['distance_pct']):.1f}% away."
        pts.append(t)
    W, wb, cm = o.get("weather") or {}, o.get("weather_brief") or {}, o.get("weather_common") or {}
    if W.get("word"):
        t = (W.get("headline") or f"Weather: {W['word'].title()}.") + f" {W['passed']} of {W['known']} signals are good."
        if wb.get("word"):
            if wb.get("known") == W.get("known"):
                t += f" At the brief: {wb['word'].title()}, {wb['passed']} of {wb['known']} good."
            elif cm.get("of"):
                t += f" At the brief it was {wb['word'].title()}: of the {cm['of']} signals saved then, {cm['brief']} were good; {cm['now']} are good now."
        pts.append(t)
    yes, no = _evidence(nB, W)
    word = "rally" if (s.get("since_brief_pct") or 0) >= 0 else "fall"
    if yes:
        pts.append(f"Backing the {word}: " + "; ".join(yes[:3]) + ".")
    if no:
        pts.append(f"Not backing it: " + "; ".join(no[:4]) + ".")
    if o.get("next_events"):
        pts.append("Next test: " + "; ".join(f"{e['event']}, {e['date']}" for e in o["next_events"]) + ".")
    return [_cap(p) for p in pts]
