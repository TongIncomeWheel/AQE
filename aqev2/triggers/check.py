"""The checker: one trigger against one quote. Pure functions (no network), so the same code runs in the daily book
(against the last close) and in the monitor (against live quotes), and the tests can feed it made-up quotes.

States: NOT_YET, NEAR (within 1.5% of the level), AWAITING_CLOSE (price is through a close-based level right now; only the
close decides), PARTIAL (price is through but volume is short), MET, EXPIRED, MANUAL, STATIC, NO_QUOTE.
What MET means depends on the role: an "acts" trigger met = actionable; a "wrong" trigger met = INVALIDATED;
a "block" met = the scan's do-not-chase line is active; a "target" met = reached.
"""
from __future__ import annotations

import hashlib
import math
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


def vol_pace(volume, avg30, frac) -> float | None:
    """Volume so far against the 30-day average stretched to this time of day (frac = share of a normal day's volume traded by now)."""
    if volume is None or not avg30 or not frac or avg30 * frac <= 0:
        return None
    return round(float(volume) / (float(avg30) * float(frac)), 2)


def _shares(a: float) -> str:
    return f"{a / 1e6:.2f}M" if a >= 1e6 else f"{a / 1e3:.0f}K"


def x1(v: float) -> str:
    """A multiple to one decimal, rounded half up (the page's trX1 does the same, so both sides print the same number)."""
    return f"{math.floor(v * 10 + 0.5) / 10:.1f}"


def xg(v) -> str:
    """A ratio or a source's multiple as written: 1.4, 0.43, 1 (never 1.0), the same as the page prints it."""
    return f"{float(v):g}"


def pace_text(v: dict | None) -> str | None:
    """One plain line about the name's volume, for every tile and drawer. v = {phase, volume, avg30, pace}. None = nothing to say yet."""
    if not v:
        return None
    a, ph = v.get("avg30"), v.get("phase")
    if not a:
        return "volume: no 30-day average in the desk's files"
    if ph == "premarket":
        return f"premarket: volume is read from the open, against its 30-day average of {_shares(a)} shares a day"
    if v.get("pace") is None:
        return "volume: not in the quote yet"
    if ph == "open":
        return f"volume {x1(v['pace'])}× its 30-day pace for this time of day"
    return f"market closed: the day's volume was {x1(v['pace'])}× its 30-day average"


def trigger_id(t: dict) -> str:
    key = f"{t['ticker']}|{t['role']}|{t['kind']}|{t.get('level')}|{(t.get('plain') or '')[:60] if t.get('level') is None else ''}"
    return hashlib.sha1(key.encode()).hexdigest()[:10]


def _label(role: str, state: str) -> str:
    if state == "MET":
        return {"acts": "MET", "wrong": "INVALIDATED", "block": "ACTIVE: do not chase", "target": "REACHED", "market": "MET"}.get(role, "MET")
    return {"NOT_YET": "Not yet", "NEAR": "Near", "AWAITING_CLOSE": "Through it now (intraday: a GO does not wait for the close)", "PARTIAL": "Price through; the scanner's own entry test is not met",
            "EXPIRED": "Expired", "MANUAL": "Manual check", "STATIC": "Noted", "NO_QUOTE": "No price: not checked", "SKIPPED": "Skip: it opened too high", "OPEN_OK": "Opened under the skip line: not skipped",
            "ALREADY_THROUGH": "Already above the buy point before today: not a fresh breakout", "UNDERCUT": "Undercut now: reclaim pending", "NEVER_UNDERCUT": "Never undercut: no set-up today"}[state]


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
        # the Daily Scan's "Open rebounds" lane: a SKIP FILTER ONLY, never a buy signal (PM, 4 Dec: "opening inside 2% was never ever a condition").
        # Judged once, on the valid-until day, from that day's own open: SKIPPED if it opens at or over the line; otherwise OPEN_OK, which changes nothing.
        # Once decided it stays decided for the day; the price is still read on every check (for the "now vs today's open" line).
        if prev and prev.get("state") in ("MET", "SKIPPED", "OPEN_OK") and prev.get("decided_on") == ctx["session_date"]:
            out.update({k: prev[k] for k in ("open", "gap_pct", "decided_on") if k in prev})
            out["state"] = "SKIPPED" if prev["state"] == "SKIPPED" else "OPEN_OK"   # (MET = the old word for OPEN_OK)
        else:
            op, pc = (q or {}).get("open"), (q or {}).get("prev_close")
            if ctx["session_date"] != t.get("valid_until") or (q or {}).get("date") != t.get("valid_until") or not op:   # only that day's own open counts, never a stale bar
                out["state"] = "NOT_YET"
            else:
                out.update({"open": round(float(op), 2), "decided_on": ctx["session_date"]})
                if pc:
                    out["gap_pct"] = round((float(op) / float(pc) - 1) * 100, 1)
                out["state"] = "OPEN_OK" if float(op) < float(t["level"]) else "SKIPPED"
        if out["state"] in ("OPEN_OK", "SKIPPED") and q and q.get("price") is not None and q.get("date") in (None, ctx["session_date"]):
            out["price"] = round(float(q["price"]), 2)
            if out.get("open"):
                out["vs_open_pct"] = round((out["price"] / out["open"] - 1) * 100, 2)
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
        pending = bool(t.get("active_from") and qd and qd < t["active_from"])
        if pending:
            thru = False
            out["pending_from"] = t["active_from"]
        out["dist_pct"] = round(((lvl - price) if above else (price - lvl)) / price * 100, 2)
        # a buy point the stock had already closed above when the book was built is not a fresh breakout (FUNNEL.md row 19: desk default, no PM ruling); it re-arms only after a close back under it
        tb = t.get("through_at_build") if role == "acts" and above else None
        if tb:
            if prev and prev.get("rearm_after"):
                out["rearm_after"] = prev["rearm_after"]
            if ctx["phase"] == "closed" and qd and qd > tb["date"] and price < lvl and not out.get("rearm_after"):
                out["rearm_after"] = qd
            if out.get("rearm_after") and ctx["session_date"] > out["rearm_after"]:
                tb = None
        unr = role == "acts" and kind == "close_above" and t.get("setup_family") == "unr"
        pull = role == "acts" and kind == "price_below"
        if pull and not pending:
            # THE PULLBACK LEVEL (FUNNEL.md row 33: the PM asked, 11 Dec, "clean up the stray GOs"; this rule is the desk's answer, no PM ruling on it): a trade under the level is not the entry; the BOUNCE is. Under it now = UNDERCUT
            # (Ready: waiting for the bounce); traded under it today (or closed under it yesterday) and back above it now = the entry, read live, the close
            # confirms. On 10 Dec the old rule (a touch is the entry) lit 22-30 GOs on a -2.9% day and none held at the close.
            pc = q.get("prev_close")
            out["low"], out["prev_close"] = round(lo, 2), (round(float(pc), 2) if pc is not None else None)
            if price <= lvl:
                out["state"] = "UNDERCUT"
            elif lo < lvl or (pc is not None and float(pc) < lvl):
                out["undercut"] = "today" if lo < lvl else "prev_close"
                out["state"] = "AWAITING_CLOSE" if ctx["phase"] == "open" else "MET"
            elif 0 < out["dist_pct"] <= NEAR_PCT:
                out["state"] = "NEAR"
        elif unr and not pending:
            # UNDERCUT AND RALLY (desk default, no PM ruling; read intraday per FUNNEL.md row 14, PM 18 Dec): triggered by a RECLAIM, which can happen inside one session. Undercut = yesterday's close or today's low under the
            # level; reclaim = the price back above it. Read live on every check (never a snapshot of the last close); GO is intraday (FUNNEL.md row 14); the close is not a condition.
            pc = q.get("prev_close")
            out["low"], out["prev_close"] = round(lo, 2), (round(float(pc), 2) if pc is not None else None)
            if price <= lvl:
                out["state"] = "UNDERCUT"
            elif lo < lvl or (pc is not None and float(pc) < lvl):
                out["undercut"] = "today" if lo < lvl else "prev_close"
                out["state"] = "AWAITING_CLOSE" if ctx["phase"] == "open" else "MET"
            else:
                out["state"] = "NEVER_UNDERCUT"
        elif tb and price > lvl:
            out["state"], out["through_at_build"] = "ALREADY_THROUGH", tb
        else:
            if tb:
                thru = False   # under the level now, but no close under it yet: not re-armed
            if above and not tb and q.get("open") and qd == ctx["session_date"] and float(q["open"]) > lvl:
                out["gap_open"] = {"open": round(float(q["open"]), 2), "gap_pct": round((float(q["open"]) / float(q["prev_close"]) - 1) * 100, 1) if q.get("prev_close") else None}
            # VOLUME NEVER HOLDS A CROSS (FUNNEL.md row 15: PM, 18 Dec 00:19, "Just report the volume"): where the source set a multiple, the pace is measured and shown (a light volume is a warning on the tile),
            # but it never stops a level from being met. Volume is always relative: volume so far / (30-day average x the share of a typical day gone by),
            # whatever the source's own wording ("the day before" for the Entry Scanner's VCP and High tight flag).
            if t.get("vol_mult"):
                r_ = t.get("ref") or {}
                ref = r_.get("avg30_vol") or r_.get("avg20_vol")   # the 30-day average; avg20 only in a book built before it
                exp = ref * ctx["frac"] if ref else None
                out["vol_need"] = t["vol_mult"]
                if exp and q.get("volume") is not None:
                    out["vol_ratio"] = round(q["volume"] / exp, 2)
                    out["vol_light"] = out["vol_ratio"] < t["vol_mult"]
                else:
                    out["vol_unknown"] = True   # a volume that cannot be read neither passes nor blocks: it is shown as "volume not readable"
            if thru and t.get("gate"):
                out["state"], out["gated"] = "PARTIAL", t["gate"]  # past the level, but the set-up's own trigger rule is not met: never actionable
            elif thru:
                out["state"] = "AWAITING_CLOSE" if (closing and ctx["phase"] == "open") else "MET"
            elif 0 < out["dist_pct"] <= NEAR_PCT:
                out["state"] = "NEAR"
            # a level met earlier stays met: a close above is a fact once made; an intraday touch holds for that session
            if prev and prev.get("met_session") and out["state"] != "MET" and not tb:
                if role == "wrong" and closing and not above and ctx["phase"] == "closed" and qd and qd > prev["met_session"] and price > lvl:
                    # RE-ARM ON RECLAIM (PM, 17 Dec): a wrong-if level broken on an earlier close is cleared by a LATER session's close back above it.
                    # The level is live again (a new close under it breaks it again); the name goes back on watch, said in words.
                    out["reclaimed_close"], out["broke_session"] = qd, prev["met_session"]
                elif closing or prev["met_session"] == ctx["session_date"]:
                    out["state"], out["first_met_at"], out["met_session"] = "MET", prev.get("first_met_at"), prev["met_session"]
                    out["now_through"] = bool(thru)
            if out["state"] == "MET" and "first_met_at" not in out:
                when = f"the close of {q.get('date') or ctx['session_date']}" if (kind.startswith("close_") and ctx["phase"] == "closed") else ctx["checked_at"]
                out["first_met_at"] = (prev or {}).get("first_met_at") if (prev or {}).get("met_session") else when
                out["met_session"] = (prev or {}).get("met_session") or ctx["session_date"]
        # a live trade through a close-based level is GO now (FUNNEL.md row 14: PM, 18 Dec 00:18); remember when it was first seen this session, so a fall back under reads "back under"
        if out["state"] == "AWAITING_CLOSE" or ((unr or pull) and out["state"] == "MET"):
            same = prev and prev.get("thru_session") == ctx["session_date"]
            out["thru_session"], out["first_thru_at"] = ctx["session_date"], prev["first_thru_at"] if same else ctx["checked_at"]
        elif prev and prev.get("thru_session") == ctx["session_date"] and out["state"] in ("NOT_YET", "NEAR"):
            out["thru_session"], out["first_thru_at"], out["was_thru"] = prev["thru_session"], prev.get("first_thru_at"), True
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
        if t["kind"] == "open_gap":   # a skip filter, not a level: it is never "met"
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
    head = (f"{met} of {n_acts} buy levels are confirmed by a close, on {n_stocks_met} of {len(stocks)} stocks; {inv} wrong-if level{'s are' if inv != 1 else ' is'} hit; "
            f"{near} more are within {NEAR_PCT}% of a level or through it now (intraday); {man} are manual checks.")
    return {"headline": head, "acts_total": n_acts, "acts_met": met, "wrong_hit": inv, "near": near, "manual": man,
            "stocks_met": n_stocks_met, "stocks_total": len(stocks), "stocks": stocks}
