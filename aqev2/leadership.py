"""AQEv2 -- short-term leadership: where money has gone over the last 1, 3 and 5 sessions, beside the desk's longer
sector rank, and a plain-English line when the two disagree (PM, 17 Dec 2026).

    python aqev2/leadership.py      (repo root; run by build.py right after data.json is written)

Why: on 17 Dec the desk still ranked Health Care first (its strong-sector test reads the 50-day and a 4-week
strength line, a slow read) while money had moved into technology, chips and cyber security for three days. The desk
had no way to say "the leadership is rotating". This file is that read. Readings only: no decision, no size.

Inputs (all v2):
  * aqev2/data/panel_daily.parquet  closes of the 11 SPDR sector funds and every theme basket member (capped at the
                                    last completed US session, like every builder)
  * aqev2/dist/data.json            brief.sectors (the desk's ONE strong-sector test, market_v2.sector_funnel) for the
                                    longer rank; themes.baskets for each theme's "leading" flag (the ONE strong-theme rule)
  * aqev2/data/theme_baskets.json   the 96 theme baskets, measured with the Theme leaders tab's own equal-weight index

What each number means (dist/leadership.json; other sections read exactly these names):
  chg_1d / chg_3d / chg_5d   % change over the last 1, 3 and 5 sessions (close to close)
  rank_3d / rank_5d          1 = the biggest gain over 3 / 5 sessions among the 11 sectors (themes: among the baskets)
  rank_long                  the desk's longer sector rank (rank_long_basis says which): sectors that pass the first
                             two steps of the strong-sector test come first, in the test's own order (share of stocks
                             above the 50-day); the rest follow by share of stocks above the 50-day
  rotation (per sector)      "rising" = top 3 on the 5-day read but outside the top 3 on the longer rank;
                             "fading" = top 3 on the longer rank but outside the top 5 on the 5-day read; else null
  rotation.flag              on when the sector FIRST on the longer rank is fading: the desk's top sector has dropped
                             out of the 5-day top 5. (A fading #2 or #3 is named in the text but does not raise the flag:
                             on a rough check over 120 sessions, "any of the top 3 fading" was on 3 days in 4.)
  leaders_short              the 3 sector names ranked top on the 5-day read

A missing source is LOUD: status OK / PARTIAL / UNAVAILABLE + reason, never an empty table.
Writes dist/leadership.json + dist/leadership.js (window.AQE_LEAD).
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

DIST = HERE / "dist"
PANEL = HERE / "data" / "panel_daily.parquet"
DATA_JSON = DIST / "data.json"
OUT_JSON = DIST / "leadership.json"
OUT_JS = DIST / "leadership.js"
SGT = ZoneInfo("Asia/Singapore")

# The 11 SPDR sector funds, named as on the Sectors tab (brief.SECTORS is the one list; copied so this file imports
# nothing heavy). A test checks the two stay the same.
SECTORS = [("XLK", "Technology"), ("XLV", "Health Care"), ("XLF", "Financials"), ("XLE", "Energy"),
           ("XLI", "Industrials"), ("XLY", "Discretionary"), ("XLP", "Staples"), ("XLU", "Utilities"),
           ("XLRE", "Real Estate"), ("XLC", "Communication"), ("XLB", "Materials")]
WINDOWS = (("chg_1d", 1), ("chg_3d", 3), ("chg_5d", 5))
SHORT_TOP = 3      # leaders_short, and "rising" = in the 5-day top 3 ...
LONG_TOP = 3       # ... but outside the longer rank's top 3; "fading" = in the longer rank's top 3 ...
FADE_OUTSIDE = 5   # ... but outside the 5-day top 5
LONG_BASIS = ("The desk's strong-sector test: sectors that pass its first two steps (at least half their stocks above the "
              "50-day average, and the fund in a rising trend with its strength against the S&P 500 rising) come first, "
              "in the test's own order (share of stocks above the 50-day); the rest follow by share of stocks above the 50-day.")
ROTATION_RULE = ("Moving up (rising) = in the top 3 over the last 5 sessions but outside the top 3 on the longer rank. Fading = in the "
                 "top 3 on the longer rank but outside the top 5 over the last 5 sessions. Money is called rotating when "
                 "the sector first on the longer rank is fading.")


# ---------------------------------------------------------------- pure helpers (tested)
def _num(x, nd=2):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


def changes(closes) -> dict:
    """closes: a list (oldest first) -> {chg_1d, chg_3d, chg_5d} in %, None where there is too little history."""
    c = [float(v) for v in closes if v is not None and not (isinstance(v, float) and math.isnan(v))]
    out = {}
    for key, n in WINDOWS:
        out[key] = _num((c[-1] / c[-1 - n] - 1) * 100) if len(c) > n and c[-1 - n] else None
    return out


def rank_desc(values: dict) -> dict:
    """{key: number|None} -> {key: 1..n} with 1 = the largest. None stays None. Ties keep the given order."""
    order = [k for k in values if values[k] is not None]
    order.sort(key=lambda k: -values[k])  # stable: ties keep insertion order
    out = {k: None for k in values}
    for i, k in enumerate(order, 1):
        out[k] = i
    return out


def long_rank(rows: list[dict]) -> dict:
    """rows: data.json brief.sectors.rows -> {etf: 1..n}, the order LONG_BASIS describes. A sector whose breadth
    could not be read goes last."""
    def key(r):
        s = r.get("strength") or {}
        a50 = (r.get("breadth") or {}).get("above_50")
        passes = bool(s.get("breadth") and s.get("trend") and s.get("leadership"))
        return (not passes, a50 is None, -(a50 if a50 is not None else 0), (s.get("rank") or 99), r.get("etf") or "")
    return {r["etf"]: i for i, r in enumerate(sorted(rows, key=key), 1) if r.get("etf")}


def rotation_tag(rank_5d, rank_long):
    if rank_5d is None or rank_long is None:
        return None
    if rank_5d <= SHORT_TOP and rank_long > LONG_TOP:
        return "rising"
    if rank_long <= LONG_TOP and rank_5d > FADE_OUTSIDE:
        return "fading"
    return None


def ordinal(n: int) -> str:
    if n is None:
        return "–"
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


_WORDS = {1: "first", 2: "second", 3: "third"}


def _pct(v):
    return "n/a" if v is None else f"{'+' if v > 0 else ''}{v:.1f}%"


def _and(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def rotation(sectors: list[dict], long_ok: bool = True, why_not: str | None = None) -> dict:
    """sectors: rows with name, chg_5d, rank_5d, rank_long, rotation -> {flag, text, rising, fading, rule}.
    The flag is on when the sector FIRST on the longer rank is fading (outside the 5-day top 5)."""
    base = {"rule": ROTATION_RULE, "rising": [], "fading": []}
    if not long_ok:
        return {**base, "flag": False, "text": f"Rotation not read: {why_not or 'the longer sector rank is missing'}."}
    by5 = sorted([s for s in sectors if s.get("rank_5d") is not None], key=lambda s: s["rank_5d"])
    if not by5:
        return {**base, "flag": False, "text": "Rotation not read: no sector has 5 sessions of prices."}
    rising = [s for s in by5 if s.get("rotation") == "rising"]
    fading = sorted([s for s in sectors if s.get("rotation") == "fading"], key=lambda s: s["rank_long"])
    base.update(rising=[s["name"] for s in rising], fading=[s["name"] for s in fading])
    first = next((s for s in sectors if s.get("rank_long") == 1), None)
    if first is None or first.get("rank_5d") is None:
        return {**base, "flag": False, "text": "Rotation not read: the sector first on the longer rank has no 5-day reading."}
    fade_line = lambda f: (f"{f['name']}, {_WORDS.get(f['rank_long'], ordinal(f['rank_long']))} on the longer rank, "  # noqa: E731
                           f"is {ordinal(f['rank_5d'])} ({_pct(f.get('chg_5d'))})")
    all_down = (by5[0].get("chg_5d") or 0) < 0
    tail = " Every sector is down over the 5 days, so this is who is falling least." if all_down else ""
    if first.get("rotation") == "fading":
        r0 = by5[0]
        lead = f"{r0['name']} leads the last 5 days ({_pct(r0.get('chg_5d'))})"
        ups = [f"{s['name']} ({ordinal(s['rank_5d'])}, {_pct(s.get('chg_5d'))})" for s in rising if s is not r0]
        if ups:
            lead += f", {_and(ups)} {'has' if len(ups) == 1 else 'have'} moved into the top {SHORT_TOP}"
        return {**base, "flag": True, "text": f"Money is rotating: {lead}, while {'; and '.join(fade_line(f) for f in fading)}.{tail}"}
    text = (f"No rotation at the top: {first['name']}, first on the longer rank, is {ordinal(first['rank_5d'])} over "
            f"the last 5 days ({_pct(first.get('chg_5d'))}).")
    others = [f for f in fading if f is not first]
    if others:
        text += f" Lower down, {'; '.join(fade_line(f) for f in others)}."
    if rising:
        ups = [s["name"] + " (" + ordinal(s["rank_5d"]) + ")" for s in rising]
        text += f" Moving up on the 5-day read: {_and(ups)}."
    return {**base, "flag": False, "text": text + tail}


# ---------------------------------------------------------------- build
def _closes(panel, tickers):
    import pandas as pd
    p = panel[panel["ticker"].isin(set(tickers))][["date", "ticker", "close"]].copy()
    p["date"] = pd.to_datetime(p["date"])
    return p.pivot_table(index="date", columns="ticker", values="close").sort_index()


def build_sectors(panel, data: dict | None, as_of: str):
    """-> (rows, problems, long_ok, why_not)."""
    piv = _closes(panel, [e for e, _ in SECTORS])
    rows, problems = [], []
    for etf, name in SECTORS:
        s = piv[etf].dropna() if etf in piv.columns else None
        if s is None or len(s) < 6:
            problems.append(f"{name} ({etf}) has under 6 sessions of prices")
            ch = {k: None for k, _ in WINDOWS}
        else:
            ch = changes(s.tolist())
        rows.append({"etf": etf, "name": name, **ch})
    r3 = rank_desc({r["etf"]: r["chg_3d"] for r in rows})
    r5 = rank_desc({r["etf"]: r["chg_5d"] for r in rows})
    r1 = rank_desc({r["etf"]: r["chg_1d"] for r in rows})
    # the desk's longer rank: data.json brief.sectors (built by this same build, just before)
    long_ok, why_not, lr, extra = False, None, {}, {}
    B = (data or {}).get("brief") or {}
    S = B.get("sectors") or {}
    sess = ((data or {}).get("meta") or {}).get("session")
    if data is None:
        why_not = "data.json is not there (press Build data & refresh)"
    elif B.get("status") != "OK" or not S.get("rows"):
        why_not = f"the Sectors tab's ranking is not in this build ({B.get('reason') or S.get('reason') or 'no sector rows'})"
    elif sess and sess != as_of:
        why_not = f"the longer rank is from the {sess} close but prices run to {as_of} (press Build data & refresh)"
    else:
        long_ok = True
        lr = long_rank(S["rows"])
        for r in S["rows"]:
            st = r.get("strength") or {}
            extra[r["etf"]] = {"strong": bool(st.get("strong")), "above_50": (r.get("breadth") or {}).get("above_50"),
                               "assessment": r.get("assessment")}
    for r in rows:
        e = r["etf"]
        r.update(rank_1d=r1[e], rank_3d=r3[e], rank_5d=r5[e], rank_long=lr.get(e) if long_ok else None,
                 rank_long_basis=LONG_BASIS if long_ok else f"not read: {why_not}", **(extra.get(e) or {}))
        r["rotation"] = rotation_tag(r["rank_5d"], r["rank_long"])
    rows.sort(key=lambda r: (r["rank_5d"] is None, r["rank_5d"] or 0))
    return rows, problems, long_ok, why_not


def build_themes(panel, data: dict | None):
    """-> (rows, status, reason). Each basket measured with the Theme leaders tab's own equal-weight index."""
    from engine import baskets as VB
    from engine import themes as T
    active = VB.load()
    if active.get("status") == "UNAVAILABLE":
        return [], "UNAVAILABLE", f"theme baskets not loaded: {active.get('reason')}"
    tickers = {t for b in active["baskets"].values() for t in b["constituents"]}
    piv = _closes(panel, tickers)
    lead = {}
    TB = (data or {}).get("themes") or {}
    if TB.get("status") == "OK":
        lead = {b["name"]: bool(b.get("leading")) for b in TB.get("baskets") or []}
    rows, skipped = [], []
    for name, info in active["baskets"].items():
        s = T._index(piv, info.get("constituents") or [])
        if s.empty:
            skipped.append(name)
            continue
        rows.append({"name": name, **changes(s.tolist()), "n_names": int(sum(1 for t in info["constituents"] if t in piv.columns)),
                     "leading": lead.get(name) if lead else None})
    if not rows:
        return [], "UNAVAILABLE", "no theme basket has enough priced members"
    r1 = rank_desc({r["name"]: r["chg_1d"] for r in rows})
    r3 = rank_desc({r["name"]: r["chg_3d"] for r in rows})
    r5 = rank_desc({r["name"]: r["chg_5d"] for r in rows})
    for r in rows:
        r.update(rank_1d=r1[r["name"]], rank_3d=r3[r["name"]], rank_5d=r5[r["name"]])
    rows.sort(key=lambda r: (r["rank_5d"] is None, r["rank_5d"] or 0))
    reasons = []
    if skipped:
        reasons.append(f"{len(skipped)} basket(s) without enough priced members: {', '.join(skipped)}")
    if not lead:
        reasons.append("the leading-theme flag is not in data.json")
    return rows, ("PARTIAL" if reasons else "OK"), ("; ".join(reasons) or None)


def build(panel, data: dict | None) -> dict:
    built = datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT")
    if panel is None or panel.empty:
        return {"status": "UNAVAILABLE", "reason": f"{PANEL.name} missing: press Build data & refresh", "as_of": None,
                "built_at": built, "sectors": [], "themes": [], "leaders_short": [],
                "rotation": {"flag": False, "text": "Rotation not read: no price file.", "rule": ROTATION_RULE, "rising": [], "fading": []}}
    as_of = str(panel["date"].max())[:10]
    sectors, problems, long_ok, why_not = build_sectors(panel, data, as_of)
    try:
        themes, t_status, t_reason = build_themes(panel, data)
    except Exception as exc:  # noqa: BLE001
        themes, t_status, t_reason = [], "UNAVAILABLE", f"theme read failed: {type(exc).__name__}: {exc}"
    priced = [s for s in sectors if s["chg_5d"] is not None]
    reasons = list(problems)
    if not long_ok:
        reasons.append(f"longer rank not read: {why_not}")
    if t_status != "OK":
        reasons.append(f"themes {t_status.lower()}: {t_reason}")
    status = "UNAVAILABLE" if not priced else ("PARTIAL" if reasons else "OK")
    return {
        "status": status, "reason": "; ".join(reasons) or None, "as_of": as_of, "built_at": built,
        "sectors": sectors, "themes": themes, "themes_status": t_status, "themes_reason": t_reason,
        "leaders_short": [s["name"] for s in priced[:SHORT_TOP]],
        "leaders_short_themes": [t["name"] for t in themes if t.get("rank_5d") is not None][:5],
        "rotation": rotation(sectors, long_ok, why_not),
        "definitions": {"chg": "% change close to close over the last 1, 3 and 5 sessions",
                        "rank_3d": "1 = biggest gain over the last 3 sessions", "rank_5d": "1 = biggest gain over the last 5 sessions",
                        "rank_long": LONG_BASIS, "rotation": ROTATION_RULE,
                        "theme_index": "each theme is the Theme leaders tab's equal-weight basket of its members"},
    }


def write(doc: dict) -> None:
    DIST.mkdir(parents=True, exist_ok=True)
    body = json.dumps(doc, separators=(",", ":"), default=str)
    OUT_JSON.write_text(json.dumps(doc, indent=1, default=str), encoding="utf-8")
    OUT_JS.write_text("window.AQE_LEAD=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")


def main() -> int:
    import pandas as pd
    panel = None
    try:
        if PANEL.exists():
            from sessions import cap
            panel = cap(pd.read_parquet(PANEL))
    except Exception as exc:  # noqa: BLE001
        doc = build(None, None)
        doc["reason"] = f"price file unreadable: {type(exc).__name__}: {exc}"
        write(doc)
        print(f"UNAVAILABLE {doc['reason']}")
        return 1
    data = None
    if DATA_JSON.exists():
        try:
            data = json.loads(DATA_JSON.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            data = None
    doc = build(panel, data)
    write(doc)
    rot = doc["rotation"]
    print(f"{doc['status']} {doc['as_of']} · 5-day leaders {', '.join(doc['leaders_short']) or 'none'} · "
          f"rotation {'ON' if rot['flag'] else 'off'} · {doc['reason'] or ''}".rstrip(" ·"))
    return 0 if doc["status"] != "UNAVAILABLE" else 1


if __name__ == "__main__":
    sys.exit(main())
