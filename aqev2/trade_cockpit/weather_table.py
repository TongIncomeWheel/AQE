"""THE MARKET WEATHER TABLE on the Cockpit (PM, 22 Dec 2026: "a table for market weather watch, based on last COB signal vs current live
market signals"). One row per check of the desk's ONE Weather rule: what it read at the last close, what it reads now, and whether it
turned; then the 11 sector funds, their place on the day at the last close against their place now.

No new rule and no new data call: the close side is the trigger book's own Weather checks (triggers.json) and dist/leadership.json, the
live side is what the 5-minute monitor has already read for its Weather line (monitor.weather_now). Context only: it never blocks.
A check that cannot be read live says why; it is never shown as if it were live.
"""
from __future__ import annotations

GOOD = {"MET": True, "NOT_MET": False}


def _word(w) -> str | None:
    return str(w).replace("_", " ").strip().capitalize() if w else None


def _join(xs: list) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def rows(checks: list, items: dict | None) -> list:
    """One row per Weather check. good = True / False / None (not read). change = better / worse / same / None (no live reading)."""
    out = []
    for c in checks or []:
        it = (items or {}).get(c.get("id")) or {}
        close_good = c.get("build_ok")
        val = c.get("value")
        if c.get("cadence") == "live" and (not val or str(val).startswith("read at")):
            val = it.get("close_value")
        live = bool(it.get("live")) and it.get("state") in GOOD
        now_good = GOOD[it["state"]] if live else None
        change = None
        if live and close_good is not None:
            change = "same" if now_good == close_good else "better" if now_good else "worse"
        why = None if live else (it.get("not_refreshed") or (it.get("note") if it else None) or "not read at this check")
        out.append({"id": c.get("id"), "key": c.get("key"), "group": c.get("group"), "label": c.get("label"), "rule": c.get("rule"),
                    "close": {"good": close_good, "value": val, "as_of": c.get("as_of")},
                    "live": {"read": live, "good": now_good, "value": it.get("value") if live else None, "at": it.get("read_at") if live else None, "why_not": why},
                    "change": change})
    return out


def sector_rows(lmb: dict | None, leadership: dict | None) -> dict:
    """The 11 sector funds: place on the day and over 5 days at the last close (leadership.json), move and place now (the live read)."""
    ls = (lmb or {}).get("sectors") or {}
    live = {r["etf"]: r for r in ls.get("rows") or [] if r.get("etf")}
    close = {r["etf"]: r for r in (leadership or {}).get("sectors") or [] if r.get("etf")}
    out = []
    for etf in dict.fromkeys([*live, *close]):
        a, b = close.get(etf) or {}, live.get(etf) or {}
        out.append({"etf": etf, "name": b.get("name") or a.get("name"), "close_rank": a.get("rank_1d"), "close_chg_pct": a.get("chg_1d"),
                    "close_rank_5d": a.get("rank_5d"), "rank": b.get("rank"), "chg_pct": b.get("chg_pct"), "vs_spy_pts": b.get("vs_spy_pts"),
                    "moved": a["rank_1d"] - b["rank"] if a.get("rank_1d") and b.get("rank") else None})
    out.sort(key=lambda r: (r["rank"] is None, r["rank"] or r["close_rank_5d"] or 99))
    why = []
    if not close:
        why.append("the sector ranking of the last close is not on the desk")
    if not live:
        why.append((ls.get("reason") or (lmb or {}).get("reason") or "the sector funds were not read at this check"))
    return {"status": "OK" if not why else "PARTIAL" if out else "MISSING", "reason": "; ".join(why) or None, "as_of": (leadership or {}).get("as_of"), "rows": out}


def build(book: dict | None, items: dict | None, lmb: dict | None, word: dict | None, phase: str, at: str, session_date: str | None,
          expected_close: str | None = None, leadership: dict | None = None) -> dict:
    """book = triggers.json; items = the monitor's live Weather items (None when the market is not open); word = status.weather_now;
    expected_close = the session before this one: a book from another close is said, loudly."""
    wx = (book or {}).get("weather") or {}
    checks = wx.get("checks") or []
    if not checks:
        return {"status": "MISSING", "reason": "the last close's Weather checks are not in the trigger book", "rows": [], "sectors": sector_rows(lmb, leadership)}
    close_day = book.get("session")
    rs = rows(checks, items)
    n_live = sum(1 for r in rs if r["live"]["read"])
    known = [r for r in rs if (r["live"]["good"] if r["live"]["read"] else r["close"]["good"]) is not None]
    met = sum(1 for r in known if (r["live"]["good"] if r["live"]["read"] else r["close"]["good"]))
    better, worse = ([r["label"] for r in rs if r["change"] == k] for k in ("better", "worse"))
    cw, cm, ck = _word(wx.get("word")), wx.get("passed"), wx.get("known")
    d = str(close_day or "")
    day = f"{int(d[8:10])} {'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(d[5:7]) - 1]}" if len(d) == 10 else "last"
    reasons = []
    if expected_close and close_day and close_day != expected_close:
        reasons.append(f"the close side is the {close_day} close, not the last session's ({expected_close}): the nightly build has not run")
    now = None
    if n_live:
        if (word or {}).get("live") and word.get("word"):
            w = _word(word["word"])
        else:   # the settle read: the same thresholds on the same checks (weather_one)
            import weather_one as WX1
            sh = met / len(known)
            w = "Risk on" if sh >= WX1.ON else "Risk off" if sh <= WX1.OFF else "Neutral"
        now = {"word": w, "met": met, "of": len(known), "read_live": n_live}
        when = "now" if phase == "open" else "after this session's close"
        head = f"Weather is {w.lower()} {when}, {met} of {len(known)} signals good. It was {str(cw).lower()} at the {day} close, {cm} of {ck}."
        parts = ([f"Turned good: {_join(better)}."] if better else []) + ([f"Turned bad: {_join(worse)}."] if worse else [])
        head += " " + (" ".join(parts) if parts else "No signal has turned since the close.")
    else:
        head = f"Weather was {str(cw).lower()} at the {day} close, {cm} of {ck} signals good."
        if phase == "open":
            reasons.append("no Weather signal could be read live at this check: the table shows the last close only")
        else:
            head += " The live side fills in once the US market opens."
    sec = sector_rows(lmb, leadership)
    if n_live and sec["reason"]:
        reasons.append(sec["reason"])
    if n_live and phase == "open":
        failed = [r["label"] for r in rs if not r["live"]["read"] and str(r["live"]["why_not"]).startswith("the live read failed")]
        if failed:
            reasons.append(f"{len(failed)} signals could not be read live at this check: {_join(failed)}")
    return {"status": "PARTIAL" if reasons else "OK", "reason": "; ".join(reasons) or None, "headline": head, "phase": phase, "at": at,
            "session_date": session_date, "close_session": close_day, "close": {"word": cw, "met": cm, "of": ck}, "now": now,
            "better": len(better), "worse": len(worse), "rows": rs, "sectors": sec, "rule": "Context only: the Weather never blocks a GO."}
