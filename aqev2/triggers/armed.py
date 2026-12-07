"""The armed set (PM, 7 Dec 2026: "a button ... ARM ALERTS which then converts things into a trigger format, and arms it ready for premarket and
daily alerts"). The page's ARM ALERTS button writes `armed.json` to the branch `triggers-data`:

    {version, armed_at, armed_at_iso, session, book_built_at, tickers: [...],
     names: {ticker: {stock: {...}, triggers: [compact candidate levels], from}}, none: {ticker: reason}, counts: {...}}

The 5-minute monitor reads it from its checkout of that branch and watches the armed names on those levels, on top of the book's own lanes.
The levels are the book's candidate levels (candidates.py), copied as they were when the PM pressed the button: nothing is invented here.
`expand` restores what the compact form leaves out, exactly as the page's trArmExpand does.
A missing, unreadable or stale armed set is LOUD in the status file (`armed.status` + `armed.reason`); a stale set is still watched (each level
keeps its own valid-until date) but the PM is told to arm again.
"""
from __future__ import annotations

import json
from pathlib import Path


def expand(tk: str, c: dict, stock: dict | None) -> dict:
    r = (stock or {}).get("ref") or {}
    return {**c, "ticker": tk, "scope": "stock", "plain": (c.get("texts") or [""])[0], "cand": True, "armed": True,
            "ref": {"prev_vol": r.get("prev_vol"), "last_vol": r.get("volume"), "close_date": r.get("close_date"), "avg30_vol": r.get("avg30_vol")}}


def load(path: Path) -> tuple[dict | None, str | None]:
    if not path.exists():
        return None, "Nothing has been armed yet: press ARM ALERTS on the Monitor, so the 5-minute checks watch the names you ticked."
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return None, f"The armed alerts could not be read ({type(exc).__name__}): press ARM ALERTS again."
    if not isinstance(d, dict) or not isinstance(d.get("names"), dict):
        return None, "The armed alerts are not in the expected shape: press ARM ALERTS again."
    return d, None


def apply(book: dict, armed: dict | None, why: str | None = None) -> dict:
    """Merge the armed names and levels into the book (in memory). -> the `armed` block for the status file (without the set itself)."""
    if armed is None:
        return {"status": "MISSING", "reason": why or "Nothing has been armed yet.", "names": 0, "levels": 0}
    ids = {t["id"]: t for t in book["triggers"]}
    stocks = {s["ticker"]: s for s in book["stocks"]}
    added = 0
    for tk, v in sorted(armed["names"].items()):
        s = stocks.get(tk)
        if s is None:
            s = {"blocked_by": [], "sources": [], **(v.get("stock") or {}), "ticker": tk}
            book["stocks"].append(s)
            stocks[tk] = s
        s.pop("no_levels", None)
        s["armed"] = True
        for c in v.get("triggers") or []:
            t = expand(tk, c, s)
            if t["id"] in ids:
                ids[t["id"]]["armed"] = True
                continue
            book["triggers"].append(t)
            ids[t["id"]] = t
            added += 1
    levels = sum(len(v.get("triggers") or []) for v in armed["names"].values())
    info = {"status": "OK", "reason": None, "armed_at": armed.get("armed_at"), "armed_at_iso": armed.get("armed_at_iso"), "session": armed.get("session"),
            "names": len(armed["names"]), "levels": levels, "added": added, "no_level": sorted((armed.get("none") or {}).keys())}
    now_ses = (book.get("candidates") or {}).get("session") or book.get("session")
    if armed.get("session") and now_ses and armed["session"] < now_ses:
        info["status"] = "STALE"
        info["reason"] = (f"The armed alerts use the levels of the {armed['session']} session, armed {armed.get('armed_at')}; the desk now has the {now_ses} levels. "
                          "They are still watched until each level's own date, but press ARM ALERTS again to watch today's levels.")
    return info
