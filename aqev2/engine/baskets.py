"""The ACTIVE basket set for the theme layer (PM 2026-11-17: "I'm kind of ok following the reference baskets. Ours was not particularly well thought through").

`aqev2/data/theme_baskets.json` carries the 96 reference theme baskets (name, five-way sector, constituents) and the 116 group ETFs (ticker, name, universe). `load()` returns the
active set as {name: {"constituents": [...], "parent_gics_etf", "sector"}}.

A MISSING FILE IS NEVER SILENT: a missing or invalid file returns status "UNAVAILABLE" with the reason and no baskets (v2 has no fallback set).
An invalid file is one with fewer than MIN_BASKETS baskets, a basket under MIN_NAMES tickers, a duplicate name, or no tickers at all.
"""

from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

BASKETS_FILE = DATA_DIR / "theme_baskets.json"
MIN_BASKETS, MIN_NAMES = 90, 3
SECTORS = ("Growth", "Commodities", "Defensive", "Interest Sensitive", "Healthcare", "Index")


def _clean(tks) -> list[str]:
    out, seen = [], set()
    for t in tks or []:
        t = str(t).strip().upper()
        if t and t not in seen and " " not in t:
            seen.add(t)
            out.append(t)
    return out


def validate(doc) -> tuple[bool, str | None]:
    """(ok, reason). Pure: no file access."""
    if not isinstance(doc, dict) or not isinstance(doc.get("baskets"), dict):
        return False, "no 'baskets' object in the file"
    bs = doc["baskets"]
    if len(bs) < MIN_BASKETS:
        return False, f"only {len(bs)} baskets (need at least {MIN_BASKETS})"
    low = [n for n, b in bs.items() if len(_clean((b or {}).get("constituents"))) < MIN_NAMES]
    if low:
        return False, f"{len(low)} basket(s) under {MIN_NAMES} tickers: {low[:5]}"
    return True, None


def load(path: Path | None = None) -> dict:
    """-> {status: 'reference'|'UNAVAILABLE', reason, as_of, source, baskets: {...}, groups: [...]}. Never raises."""
    p = path or BASKETS_FILE
    fb = lambda why: {"status": "UNAVAILABLE", "reason": why, "as_of": None, "source": None, "baskets": {}, "groups": []}   # noqa: E731
    try:
        if not p.exists():
            return fb(f"{p.name} is not in data/ yet")
        doc = json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return fb(f"{p.name} unreadable: {type(exc).__name__}: {exc}")
    ok, why = validate(doc)
    if not ok:
        return fb(f"{p.name} refused: {why}")
    baskets = {}
    for name, b in doc["baskets"].items():
        baskets[name] = {"constituents": _clean(b.get("constituents")), "sector": b.get("sector"), "parent_gics_etf": b.get("parent_gics_etf")}
    groups = [{"ticker": str(g.get("ticker")).strip().upper(), "name": g.get("name"), "universe": g.get("universe")}
              for g in (doc.get("groups") or []) if g.get("ticker")]
    return {"status": "reference", "reason": None, "as_of": doc.get("as_of"), "source": doc.get("source") or "reference theme baskets", "baskets": baskets, "groups": groups}


def constituents(active: dict | None = None) -> set[str]:
    a = active or load()
    return {t for b in a["baskets"].values() for t in b["constituents"]}


def context_only(active: dict | None = None) -> set[str]:
    """Every ticker the theme layer pulls onto the panel as CONTEXT: its basket constituents and its group ETFs. They are graded, NEVER scored, screened or listed (the panel_builder promise).
    Run 150 (2026-11-18) scored them because the scoring exclusion only knew AQE's old 35 baskets: 639 non-universe rows (499 constituents + 142 ETFs) reached the universe rows and 33 reached the
    daily list. Every scoring path must exclude this set (minus the held book) and the scan universe stays the only thing scored."""
    a = active or load()
    return constituents(a) | set(group_etfs(a))


def group_etfs(active: dict | None = None) -> list[str]:
    a = active or load()
    return [g["ticker"] for g in a.get("groups") or []]
