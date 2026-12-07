"""The daily routine on the Entry Scanner's list (PM 7 Dec 2026; shown on the desk as its own tab under the Entry Scanner).

Input: exactly the stocks the Entry Scanner reads today (its rows: the strong and weak sectors and themes, with prices on the
day). Two gates, then three buckets, then the Entry Scanner's own set-up for each name (read from its rows, never recomputed):

  Gates (both):  the 50-day average above the 150-day; 50-day average dollar volume (close x volume) of $500m or more.
  Buckets, a name sits in the FIRST one it qualifies for:
    1 Strength leads price                 strength line (close / SPY) at a 252-session high, price NOT at its 252-session closing high
    2 In gear                              10 > 20 > 50-day averages stacked AND the strength line at a 252-session high
    3 Stacked, strength not yet at a high  10 > 20 > 50-day stacked only
  Names that pass both gates but fit no bucket are counted and listed apart.

The four readings come from leader_ticks.py (one definition with the Daily Scan). Strong sector / leading theme / strong
industry marks are READ from dist/data.json (brief.sectors.strong_etfs, the Theme leaders' leading flag,
stock_industries.strong), never recomputed. One snapshot per session in archive_weekend_scan/<date>.json; names in / out are
against the previous session's snapshot. Readings only: no decisions, no sizes.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import leader_ticks as LT  # noqa: E402

ARCH = HERE / "archive_weekend_scan"
CHART_BARS = 100
BUCKETS = [
    {"n": 1, "key": "leads", "name": "Strength leads price",
     "rule": "the strength line (price divided by the S&P 500's) is at a one-year high while the price is not at its one-year closing high"},
    {"n": 2, "key": "gear", "name": "In gear",
     "rule": "the 10, 20 and 50-day averages are stacked in that order and the strength line is at a one-year high"},
    {"n": 3, "key": "stacked", "name": "Stacked, strength not yet at a high",
     "rule": "the 10, 20 and 50-day averages are stacked in that order; the strength line is not at a one-year high"},
]
GATES = [f"the 50-day average is above the {LT.TREND_LONG}-day average (a rising trend)",
         f"on average ${LT.DV_MIN_M:,.0f} million or more traded a day over the last {LT.DV_N} sessions"]
SOURCE = "Valen's daily routine on our scan: his trend and liquidity filters, his three buckets, then the Entry Scanner's set-ups."


def _f(x, nd=2):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def bucket(trend_ok, liquid, stacked, rs_hi, leads) -> int | None:
    """0 = passes both gates but fits no bucket; None = fails a gate (or a gate cannot be read); else 1, 2 or 3."""
    if not (trend_ok and liquid):
        return None
    if leads:
        return 1
    if stacked and rs_hi:
        return 2
    if stacked:
        return 3
    return 0


def readings(bars: pd.DataFrame, spy: pd.Series, day, tickers) -> dict[str, dict]:
    """Gates, the four readings, distances to the 10/20/50-day and to the 52-week high, per ticker on `day`."""
    day = pd.Timestamp(day)
    b = bars[bars["ticker"].isin(set(tickers)) & (bars["date"] <= day)]
    C, V, S = LT.wide(b, spy)
    C, V, S = C.tail(LT.HIGH_N), V.tail(LT.HIGH_N), S.tail(LT.HIGH_N)
    F = LT.frames(C, V, S)
    hi52 = b.sort_values("date").groupby("ticker").tail(LT.HIGH_N).groupby("ticker")["high"].max()
    tk = LT.on_day(F, day)
    out = {}
    for t in tickers:
        if day not in C.index or t not in C.columns or not np.isfinite(C.at[day, t]):
            out[t] = {"error": "no price on the day"}
            continue
        c = float(C.at[day, t])
        sm = {k: float(F[k].at[day, t]) for k in ("sma10", "sma20", "sma50", "sma150")}
        r = dict(tk.get(t) or {})
        trend = None if not (np.isfinite(sm["sma50"]) and np.isfinite(sm["sma150"])) else sm["sma50"] > sm["sma150"]
        r.update({"close": _f(c), "trend_ok": trend, "liquid": r.get("dollar_vol_big"),
                  "d10_pct": _f((c / sm["sma10"] - 1) * 100, 1) if np.isfinite(sm["sma10"]) else None,
                  "d20_pct": _f((c / sm["sma20"] - 1) * 100, 1) if np.isfinite(sm["sma20"]) else None,
                  "d50_pct": _f((c / sm["sma50"] - 1) * 100, 1) if np.isfinite(sm["sma50"]) else None,
                  "from_52wk_high_pct": _f((c / float(hi52[t]) - 1) * 100, 1) if t in hi52.index and hi52[t] else None})
        r["bucket"] = bucket(trend, r["liquid"], r.get("stacked"), r.get("rs_new_high"), r.get("rs_leads"))
        out[t] = r
    return out


def _strong(data: dict) -> tuple[set, dict, set, list]:
    """Read the desk's strong sectors (fund tickers), leading themes (ticker -> theme names) and strong industries."""
    missing = []
    sec = (data.get("brief") or {}).get("sectors") or {}
    if "strong_etfs" not in sec:
        missing.append("strong sectors: brief.sectors.strong_etfs is missing from dist/data.json")
    baskets = (data.get("themes") or {}).get("baskets") or []
    if not baskets:
        missing.append("leading themes: the theme baskets are missing from dist/data.json")
    theme_of: dict[str, list] = {}
    for x in sorted([x for x in baskets if x.get("leading")], key=lambda x: -(x.get("rs_1m") or 0)):
        for t in x.get("members") or []:
            theme_of.setdefault(t, []).append(x.get("display_name") or x.get("name"))
    si = data.get("stock_industries") or {}
    if si.get("status") != "OK":
        missing.append("strong industries: stock_industries is missing from dist/data.json (" + (si.get("reason") or "rebuild the desk") + ")")
    return set(sec.get("strong_etfs") or []), theme_of, {r["name"] for r in si.get("rows") or [] if r.get("strong")}, missing


def _chart(df: pd.DataFrame) -> dict:
    full = df.sort_values("date")
    g = full.tail(CHART_BARS)
    cl = full["close"].astype(float)
    r2 = lambda s: [None if pd.isna(x) else round(float(x), 2) for x in s]
    av = lambda n: r2(cl.rolling(n).mean().tail(CHART_BARS))
    return {"d": [str(pd.Timestamp(x).date()) for x in g["date"]], "o": r2(g["open"]), "h": r2(g["high"]), "l": r2(g["low"]),
            "c": r2(g["close"]), "v": [None if pd.isna(x) else int(x) for x in g["volume"]],
            "s10": av(10), "s20": av(20), "s50": av(50), "s200": av(200)}


def _previous(day: str) -> dict | None:
    if not ARCH.exists():
        return None
    prev = sorted(p for p in ARCH.glob("*.json") if p.stem < day)
    return json.loads(prev[-1].read_text(encoding="utf-8")) if prev else None


def changes(now: list[dict], prev: dict | None) -> dict:
    """Names in / out / moved bucket against the previous session's snapshot."""
    if not prev:
        return {"status": "FIRST", "reason": "No earlier snapshot: names in and out start from the next session.", "since": None,
                "in": [], "out": [], "moved": []}
    a = {r["ticker"]: r for r in prev.get("rows") or []}
    b = {r["ticker"]: r for r in now}
    return {"status": "OK", "reason": None, "since": prev.get("session"),
            "in": [{"ticker": t, "bucket": b[t]["bucket"]} for t in b if t not in a],
            "out": [{"ticker": t, "bucket": a[t]["bucket"]} for t in a if t not in b],
            "moved": [{"ticker": t, "from": a[t]["bucket"], "to": b[t]["bucket"]} for t in b if t in a and a[t]["bucket"] != b[t]["bucket"]]}


def snapshot(rows: list[dict], session: str, note: str | None = None) -> dict:
    return {"session": session, "note": note, "rows": [{"ticker": r["ticker"], "bucket": r["bucket"], "setup": r.get("setup"),
                                                      "setup_status": r.get("setup_status")} for r in rows]}


def build(es_rows: list[dict], bars: pd.DataFrame, spy: pd.Series, day, uni: dict, data: dict, write: bool = True) -> dict:
    """es_rows: the Entry Scanner's rows for `day` (its input list, with each stock's set-up). Returns doc['weekend_scan']."""
    session = str(pd.Timestamp(day).date())
    if not es_rows:
        return {"status": "FAILED", "reason": "The Entry Scanner produced no rows, so there is no list to filter.", "session": session}
    by_t = {r["ticker"]: r for r in es_rows}
    rd = readings(bars, spy, day, list(by_t))
    strong_etfs, theme_of, strong_ind, missing = _strong(data)
    not_read = [t for t, r in rd.items() if r.get("error") or r.get("trend_ok") is None or r.get("liquid") is None]
    rows, nobucket = [], []
    for t, r in rd.items():
        if r.get("bucket") is None:
            continue
        e, info = by_t[t], uni.get(t) or {}
        marks = []
        if info.get("gics_etf") in strong_etfs:
            marks.append({"kind": "sector", "name": info.get("gics_sector_name")})
        for th in theme_of.get(t, []):
            marks.append({"kind": "theme", "name": th})
        if info.get("industry") in strong_ind:
            marks.append({"kind": "industry", "name": info.get("industry")})
        row = {"ticker": t, "name": e.get("name"), "sector": e.get("sector"), "industry": e.get("industry"), **r,
               "setup": e.get("setup"), "setup_status": e.get("setup_status"),
               "setups_all": e.get("setups_all") or [], "strong_marks": marks}
        row.pop("error", None)
        (rows if r["bucket"] else nobucket).append(row)
    key = lambda r: (r["bucket"], r.get("setup") is None, -(r.get("dollar_vol_m") or 0))
    rows.sort(key=key)
    nobucket.sort(key=key)
    ch = changes(rows, _previous(session))
    if write:
        ARCH.mkdir(parents=True, exist_ok=True)
        (ARCH / f"{session}.json").write_text(json.dumps(snapshot(rows, session), separators=(",", ":")), encoding="utf-8")
    want = {r["ticker"] for r in rows + nobucket}
    charts = {t: _chart(g) for t, g in bars[bars["ticker"].isin(want) & (bars["date"] <= pd.Timestamp(day))].groupby("ticker", sort=False)}
    counts = {"input": len(es_rows), "not_read": len(not_read),
              "trend_gate": sum(1 for r in rd.values() if r.get("trend_ok")),
              "both_gates": len(rows) + len(nobucket),
              "buckets": {b["key"]: sum(1 for r in rows if r["bucket"] == b["n"]) for b in BUCKETS},
              "no_bucket": len(nobucket), "listed": len(rows), "with_setup": sum(1 for r in rows if r.get("setup")),
              "strong_marked": sum(1 for r in rows if r["strong_marks"])}
    bn = counts["buckets"]
    head = (f"{counts['both_gates']} of the {len(es_rows):,} Entry Scanner stocks pass both gates: {bn['leads']} with strength leading "
            f"price, {bn['gear']} in gear, {bn['stacked']} stacked with strength not yet at a high"
            f"{f', and {len(nobucket)} in no bucket' if nobucket else ''}. {counts['with_setup']} of the {len(rows)} in a bucket "
            f"are forming an Entry Scanner set-up.")
    return {"status": "PARTIAL" if missing else "OK", "reason": "; ".join(missing) or None, "session": session,
            "source_note": SOURCE, "headline": head, "gates": GATES, "buckets": BUCKETS, "definitions": LT.DEFS,
            "labels": LT.LABELS, "counts": counts, "rows": rows, "no_bucket": nobucket, "not_read": sorted(not_read),
            "changes": ch, "charts": charts}


if __name__ == "__main__":   # backfill one past session from its Entry Scanner archive: python weekend_scan.py YYYY-MM-DD
    AQ = HERE.parent
    day = sys.argv[1]
    rec = json.loads((HERE / "archive_entry_scanner" / f"{day}.json").read_text(encoding="utf-8"))
    uni = json.loads((AQ / "data" / "universe.json").read_text(encoding="utf-8"))["tickers"]
    p = pd.read_parquet(AQ / "data" / "panel_daily.parquet")
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    p = p[p["date"] <= pd.Timestamp(day)]
    spy = p[p["ticker"] == "SPY"].set_index("date")["close"].astype(float)
    es_rows = [{**r, "name": (uni.get(r["ticker"]) or {}).get("name")} for r in rec["rows"]]
    doc = build(es_rows, p[p["ticker"].isin(set(uni))], spy, day, uni, {}, write=False)
    ARCH.mkdir(parents=True, exist_ok=True)
    (ARCH / f"{day}.json").write_text(json.dumps(snapshot(doc["rows"], day, "backfilled from that session's Entry Scanner archive "
                                                          "and prices"), separators=(",", ":")), encoding="utf-8")
    print(f"weekend-scan snapshot {day}: {doc['counts']}")
