"""Daily Scan row tags (PM spec via the conductor, 4 Dec 2026): three filter chips and the trend template on every scan row.

Per row (written into scan.json rows, read by the Daily Scan page and by the Triggers module, which must not recompute them):
- strong_theme (bool) + strong_theme_name: the stock is in a LEADING theme basket (the Theme leaders tab's own flag,
  PM 6 Dec: one definition set upstream; strongest first by 1-month strength, ties by thrust).
- strong_group (bool) + strong_group_name: its industry passes the desk's ONE strong-industry test (market_v2.industry_funnel,
  PM 6 Dec: half its stocks above the 50-day and an average 6-month gain in the top 30%; industries with 3+ stocks),
  read from data.json stock_industries.strong.
  strong_sector (bool) + strong_sector_name: its sector passes the desk's ONE strong-sector test (market_v2.sector_funnel,
  PM 5 Dec: half its stocks above the 50-day; fund in a rising trend with strength vs the S&P rising; top 5 of those). The page switches the group chip between industries and sectors.
- rs_leader (bool) + rs_pct: 12-month weighted strength in the top 20% of the universe (rs_pct >= 80), the same strength
  percentile the Sector drill-down and the trend template use.
- tt_pass (0-8): how many of the 8 trend-template checks pass (sector_query.trend_checks, the same rule as the Sector
  drill-down and TrendScan), tt_all (all 8), tt_missing (the checks it misses).
- tt_levels {ma50, ma150, ma200, hi52, lo52}: the lines and the 52-week range those checks read.
Readings only: no decisions.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
AQ = HERE.parent
sys.path.insert(0, str(AQ / "chart_scans"))   # chart_scans/engine.py, not the aqev2/engine package
sys.path.insert(1, str(AQ))
import engine as EN  # noqa: E402  (strength percentiles)
assert hasattr(EN, "strength_panels"), "tags.py imported the wrong engine module"
from sector_query import trend_checks, TT_RULES  # noqa: E402

TOP_THEMES = None   # retired 6 Dec: strong theme = the Theme leaders' leading flag
TOP_INDUSTRIES = None   # retired 6 Dec: strong industry = the desk's strong-industry test (stock_industries)
TOP_SECTORS = None   # retired 5 Dec: sectors use the desk's one strong-sector test (brief.sectors.strong_etfs)
MIN_INDUSTRY = 3
RS_LEADER = 80.0

DEFS = {
"strong_theme": "in a leading theme (the Theme leaders tab's own test: the basket is trending up and in the top 20% on 1-month strength)",
    "strong_group": "its industry passes the desk's strong-industry test: at least half its stocks above their 50-day and an "
                    f"average 6-month gain in the top 30% of industries ({MIN_INDUSTRY} or more stocks on the list)",
    "strong_sector": "its sector passes the desk's strong-sector test: at least half its stocks above their 50-day, the sector "
                     "fund in a rising trend with strength against the S&P 500 rising, and in the top 5 of those on breadth",
    "rs_leader": "12-month strength in the top 20% of the AQEv2 universe (strength percentile 80 or more)",
    "tt": "the 8 trend-template checks: " + "; ".join(TT_RULES),
}


def _r(x, nd=2):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def industry_table(bars: pd.DataFrame, uni: dict) -> pd.DataFrame:
    """Industries ranked by the mean 6-month gain of their stocks in the AQEv2 universe (3+ stocks), strongest first.
    Columns: mean (fraction), count, pct (percentile among industries, 100 = strongest)."""
    piv = bars.pivot(index="date", columns="ticker", values="close").sort_index()
    g126 = (piv.iloc[-1] / piv.shift(126).iloc[-1] - 1).dropna()
    ind = pd.Series({t: (uni.get(t) or {}).get("industry") for t in g126.index}).dropna()
    gi = g126.reindex(ind.index).groupby(ind).agg(["mean", "count"])
    gi = gi[gi["count"] >= MIN_INDUSTRY].sort_values("mean", ascending=False)
    gi["pct"] = gi["mean"].rank(pct=True) * 100
    return gi


def build(rows: list[dict], bars: pd.DataFrame, D: pd.Timestamp, uni: dict, data: dict | None = None) -> dict:
    """rows: scan rows (edited in place). bars: universe daily bars (ticker, date, open, high, low, close, volume) up to D.
    Returns the summary written to scan.json['tags']."""
    if data is None:
        try:
            data = json.loads((AQ / "dist" / "data.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            data = {}
    missing = []
    b = bars[bars["date"] <= D]

    # themes: every LEADING basket (the Theme leaders tab's own flag: trending up and rs_1m >= 80; PM 6 Dec, one definition)
    bs = sorted((data.get("themes") or {}).get("baskets") or [], key=lambda x: (-(x.get("rs_1m") or 0), -(x.get("thrust") or 0)))
    top_t = [x for x in bs if x.get("leading")]
    if not bs:
        missing.append("themes: the theme baskets are missing from dist/data.json")
    theme_of = {}
    for i, x in enumerate(top_t):
        for t in x.get("members") or []:
            theme_of.setdefault(t, (i + 1, x.get("display_name") or x.get("name"), x.get("rs_1m")))

    # sectors: share above the 50-day (rank shown); strong = the desk's strong-sector test (strong_etfs)
    srows = ((data.get("brief") or {}).get("sectors") or {}).get("rows") or []
    sec = sorted([r for r in srows if (r.get("breadth") or {}).get("above_50") is not None], key=lambda r: -r["breadth"]["above_50"])
    if not sec:
        missing.append("sectors: the sector breadth is missing from dist/data.json")
    sec_rank = {r["etf"]: (i + 1, r["name"], r["breadth"]["above_50"]) for i, r in enumerate(sec)}
    strong_etfs = list(((data.get("brief") or {}).get("sectors") or {}).get("strong_etfs") or [])
    if sec and "strong_etfs" not in ((data.get("brief") or {}).get("sectors") or {}):
        missing.append("sectors: the strong-sector test is missing from dist/data.json (rebuild the brief)")

    # industries: mean 6-month gain of the industry's stocks (the scan's industry measure), 3+ stocks
    si = data.get("stock_industries") or {}
    if si.get("status") != "OK":
        missing.append("industries: the strong-industry test is missing from dist/data.json (" + (si.get("reason") or "rebuild the desk") + ")")
    top_i = {r["name"]: (i + 1, r["gain_6m_pct"], r["n"]) for i, r in enumerate([r for r in (si.get("rows") or []) if r.get("strong")])}

    # 12-month strength percentile (same as the Sector drill-down) on D
    rs, _ = EN.strength_panels(b[["ticker", "date", "close"]])
    rs_now = rs.iloc[-1] if len(rs) else pd.Series(dtype=float)

    by_t = {t: df for t, df in b[b["ticker"].isin({r["ticker"] for r in rows})].groupby("ticker", sort=False)}
    for r in rows:
        t = r["ticker"]
        th = theme_of.get(t)
        r["strong_theme"] = th is not None
        r["strong_theme_name"] = th[1] if th else None
        ig = top_i.get(r.get("industry"))
        r["strong_group"] = ig is not None
        r["strong_group_name"] = r.get("industry") if ig else None
        sr = sec_rank.get(r.get("sector_etf"))
        r["strong_sector"] = bool(sr and r.get("sector_etf") in strong_etfs)
        r["strong_sector_name"] = sr[1] if r["strong_sector"] else None
        rsv = rs_now.get(t)
        rsv = float(rsv) if rsv is not None and np.isfinite(rsv) else None
        r["rs_pct"] = None if rsv is None else int(round(rsv))
        r["rs_leader"] = rsv is not None and rsv >= RS_LEADER
        df = by_t.get(t)
        if df is None or not len(df):
            r.update({"tt_pass": None, "tt_all": False, "tt_missing": ["no prices"], "tt_levels": None})
            continue
        df = df.sort_values("date")
        c, lo, hi = (df[k].to_numpy(float) for k in ("close", "low", "high"))
        n_ok, all_ok, miss = trend_checks(c, lo, hi, rsv)
        r["tt_pass"], r["tt_all"], r["tt_missing"] = n_ok, bool(all_ok), miss
        m = lambda k: float(np.mean(c[-k:])) if len(c) >= k else None
        r["tt_levels"] = {"ma50": _r(m(50)), "ma150": _r(m(150)), "ma200": _r(m(200)),
                          "hi52": _r(float(np.nanmax(hi[-252:]))), "lo52": _r(float(np.nanmin(lo[-252:])))}

    cnt = lambda k: sum(1 for r in rows if r.get(k))
    return {"status": "PARTIAL" if missing else "OK", "reason": "; ".join(missing) or None, "definitions": DEFS,
            "top_themes": [{"rank": i + 1, "name": x.get("display_name") or x.get("name"), "rs_1m": x.get("rs_1m")} for i, x in enumerate(top_t)],
            "top_industries": [{"rank": v[0], "name": k, "gain_6m_pct": v[1], "n": v[2]} for k, v in top_i.items()],
            "top_sectors": [{"rank": i + 1, "name": sec_rank[e][1], "etf": e, "above_50": sec_rank[e][2]} for i, e in enumerate(strong_etfs) if e in sec_rank],
            "counts": {"rows": len(rows), "strong_theme": cnt("strong_theme"), "strong_group": cnt("strong_group"),
                       "strong_sector": cnt("strong_sector"), "rs_leader": cnt("rs_leader"), "tt_all": cnt("tt_all"),
                       "tt_6plus": sum(1 for r in rows if (r.get("tt_pass") or 0) >= 6)}}
