"""The checker: one trigger against one quote. Pure functions (no network), so the same code runs in the daily book
(against the last close) and in the 30-minute monitor (against live quotes), and the tests can feed it made-up quotes.

States: NOT_YET, NEAR (within 1.5% of the level), AWAITING_CLOSE (price is through a close-based level right now; only the
close decides), PARTIAL (price is through but volume is short), MET, EXPIRED, MANUAL, STATIC, NO_QUOTE.
What MET means depends on the role: an "acts" trigger met = actionable; a "wrong" trigger met = INVALIDATED;
a "block" met = the scan's do-not-chase line is active; a "target" met = reached.
"""
from __future__ import annotations

import hashlib
from collections import Counter

from common import NEAR_PCT

# Share of the day's volume normally traded by each minute after the 09:30 open (a typical U-shaped day).
# APPROXIMATE: used only to turn "volume so far" into "times normal pace"; the page says so.
_CURVE = [(0, 0.0), (30, 0.14), (60, 0.22), (90, 0.29), (120, 0.35), (150, 0.40), (180, 0.45), (210, 0.50),
          (240, 0.55), (270, 0.61), (300, 0.68), (330, 0.76), (360, 0.87), (390, 1.0)]


def volume_fraction(minutes_since_open: float) -> float:
    m = max(0.0, min(390.0, minutes_since_open))
    for (a, fa), (b, fb) in zip(_CURVE, _CURVE[1:]):
        if a <= m <= b:
            return fa + (fb - fa) * (m - a) / (b - a)
    return 1.0


def trigger_id(t: dict) -> str:
    key = f"{t['ticker']}|{t['role']}|{t['kind']}|{t.get('level')}|{(t.get('plain') or '')[:60] if t.get('level') is None else ''}"
    return hashlib.sha1(key.encode()).hexdigest()[:10]


def _label(role: str, state: str) -> str:
    if state == "MET":
        return {"acts": "MET", "wrong": "INVALIDATED", "block": "ACTIVE: do not chase", "target": "REACHED", "market": "MET"}.get(role, "MET")
    return {"NOT_YET": "Not yet", "NEAR": "Near", "AWAITING_CLOSE": "Through it now: the close decides", "PARTIAL": "Price through, volume short",
            "EXPIRED": "Expired", "MANUAL": "Manual check", "STATIC": "Noted", "NO_QUOTE": "No price: not checked", "SKIPPED": "Skip: it opened too high"}[state]


def evaluate(t: dict, q: dict | None, ctx: dict, prev: dict | None = None) -> dict:
    """t = trigger record; q = {price, high, low, volume} or None; ctx = {phase: open|closed, session_date, frac, checked_at}."""
    out = {"state": "NOT_YET", "last_checked": ctx["checked_at"], "price": None, "dist_pct": None, "vol_ratio": None}
    kind, role = t["kind"], t["role"]
    if kind == "manual":
        out["state"] = "MANUAL"
    elif kind == "static":
        out["state"] = "STATIC"
    elif t.get("valid_until") and t["valid_until"] < ctx["session_date"]:
        out["state"] = "EXPIRED"
    elif kind == "open_gap":
        # the Daily Scan's "Open rebounds" lane, checked ONCE at the open: enter only if the open is under the scan's line (2% above the prior close).
        # It is judged on the valid-until day only, from that day's open; once decided it stays decided for the day.
        if prev and prev.get("state") in ("MET", "SKIPPED") and prev.get("decided_on") == ctx["session_date"]:
            out.update({k: prev[k] for k in ("open", "gap_pct", "decided_on") if k in prev})
            out["state"] = prev["state"]
        else:
            op, pc = (q or {}).get("open"), (q or {}).get("prev_close")
            if ctx["session_date"] != t.get("valid_until") or (q or {}).get("date") != t.get("valid_until") or not op:   # only that day's own open counts, never a stale bar
                out["state"] = "NOT_YET"
            else:
                out.update({"open": round(float(op), 2), "decided_on": ctx["session_date"], "price": round(float(q["price"]), 2) if q.get("price") is not None else None})
                if pc:
                    out["gap_pct"] = round((float(op) / float(pc) - 1) * 100, 1)
                out["state"] = "MET" if float(op) < float(t["level"]) else "SKIPPED"
    elif kind == "relative_return":
        v = (q or {}).get("value")
        if v is None:
            out["state"] = "NO_QUOTE"
        else:
            out["value"] = round(v, 2)
            out["state"] = "MET" if v > float(t["level"]) else "NOT_YET"
    elif not q or q.get("price") is None:
        out["state"] = "NO_QUOTE"
    else:
        price, lvl = round(float(q["price"]), 2), float(t["level"])
        above, closing = kind.endswith("above"), kind.startswith("close_")
        hi, lo = float(q.get("high") or price), float(q.get("low") or price)
        if closing:
            thru = price > lvl if above else price < lvl
        else:
            thru = hi > lvl if above else lo < lvl  # strictly through: a stop set AT today's low has not been broken
        out["price"] = price
        # a level written after a given session applies from the NEXT session: that session's own bar cannot meet it
        qd = q.get("date")
        if t.get("active_from") and qd and qd < t["active_from"]:
            thru = False
            out["pending_from"] = t["active_from"]
        out["dist_pct"] = round(((lvl - price) if above else (price - lvl)) / price * 100, 2)
        vol_ok = True
        if t.get("vol_mult"):
            ref = (t.get("ref") or {}).get("prev_vol" if t.get("vol_ref") == "prev" else "avg20_vol")
            exp = ref * ctx["frac"] if ref else None
            if exp and q.get("volume") is not None:
                out["vol_ratio"] = round(q["volume"] / exp, 2)
                vol_ok = out["vol_ratio"] >= t["vol_mult"]
            else:
                vol_ok = False
        if thru and vol_ok and t.get("gate"):
            out["state"], out["gated"] = "PARTIAL", t["gate"]  # past the level, but the set-up's own trigger rule is not met: never actionable
        elif thru and vol_ok:
            out["state"] = "AWAITING_CLOSE" if (closing and ctx["phase"] == "open") else "MET"
        elif thru:
            out["state"] = "PARTIAL"
        elif 0 < out["dist_pct"] <= NEAR_PCT:
            out["state"] = "NEAR"
        # a level met earlier stays met: a close above is a fact once made; an intraday touch holds for that session
        if prev and prev.get("met_session") and out["state"] != "MET":
            if closing or prev["met_session"] == ctx["session_date"]:
                out["state"], out["first_met_at"], out["met_session"] = "MET", prev.get("first_met_at"), prev["met_session"]
                out["now_through"] = bool(thru and vol_ok)
        if out["state"] == "MET" and "first_met_at" not in out:
            when = f"the close of {q.get('date') or ctx['session_date']}" if (kind.startswith("close_") and ctx["phase"] == "closed") else ctx["checked_at"]
            out["first_met_at"] = (prev or {}).get("first_met_at") if (prev or {}).get("met_session") else when
            out["met_session"] = (prev or {}).get("met_session") or ctx["session_date"]
    out["label"] = _label(role, out["state"])
    if t.get("cls") == "macro" and out["state"] in ("MET", "NOT_YET", "NEAR", "AWAITING_CLOSE", "PARTIAL"):
        out["label"] = ("Confirms the view" if t.get("dir") == "confirms" else "Contradicts the view") if out["state"] == "MET" else "Unchanged"
    if out.get("gated") and out["state"] == "PARTIAL":
        out["label"] = "Price through; the scanner's own entry test is not met"
    if out.get("pending_from") and out["state"] in ("NOT_YET", "NEAR"):
        out["label"] = f"Applies from {out['pending_from']}"
    return out


def summarise(book: dict, status: dict) -> dict:
    """Counts and one roll-up per stock from the per-trigger states. Plain English headline first."""
    items = status["items"]
    stocks: dict[str, dict] = {}
    c = Counter()
    for t in book["triggers"]:
        s = items.get(t["id"], {})
        st = s.get("state", "NO_QUOTE")
        if t.get("scope") == "market":
            c[("macro", st)] += 1
            continue
        c[(t["role"], st)] += 1
        d = stocks.setdefault(t["ticker"], {"acts": 0, "acts_met": 0, "wrong_hit": 0, "near": 0, "block": 0, "manual": 0})
        if t["role"] == "acts":
            d["acts"] += 1
            d["acts_met"] += st == "MET"
            d["near"] += st in ("NEAR", "AWAITING_CLOSE", "PARTIAL")
        elif t["role"] == "wrong":
            d["wrong_hit"] += st == "MET"
        elif t["role"] == "block":
            d["block"] += st == "MET"
        d["manual"] += st == "MANUAL"
    for tk, d in stocks.items():
        if d["wrong_hit"]:
            d["state"], d["text"] = "INVALIDATED", f"{d['wrong_hit']} wrong-if level hit"
        elif d["acts_met"]:
            d["state"] = "MET"
            d["text"] = f"{d['acts_met']} of {d['acts']} acts-when levels met" + ("; the scan's do-not-chase line is active" if d["block"] else "")
        elif d["near"]:
            d["state"], d["text"] = "NEAR", "within reach of an acts-when level"
        else:
            d["state"], d["text"] = "NOT_YET", "no acts-when level met yet"
    acts = [(k, v) for k, v in c.items() if k[0] == "acts"]
    n_acts, met = sum(v for _, v in acts), sum(v for (r, s), v in acts if s == "MET")
    inv = sum(v for (r, s), v in c.items() if r == "wrong" and s == "MET")
    near = sum(v for (r, s), v in c.items() if r == "acts" and s in ("NEAR", "AWAITING_CLOSE", "PARTIAL"))
    man = sum(v for (r, s), v in c.items() if s == "MANUAL")
    n_stocks_met = sum(1 for v in stocks.values() if v["state"] == "MET")
    head = (f"{met} of {n_acts} acts-when triggers are met, on {n_stocks_met} of {len(stocks)} stocks; {inv} wrong-if level{'s are' if inv != 1 else ' is'} hit; "
            f"{near} more are within {NEAR_PCT}% or waiting on the close or on volume; {man} are manual checks.")
    return {"headline": head, "acts_total": n_acts, "acts_met": met, "wrong_hit": inv, "near": near, "manual": man,
            "stocks_met": n_stocks_met, "stocks_total": len(stocks), "stocks": stocks}
