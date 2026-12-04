"""Daily Scan row tags (PM spec via the conductor, 4 Dec 2026): three filter chips and the trend template on every scan row.

Per row (written into scan.json rows, read by the Daily Scan page and by the Triggers module, which must not recompute them):
- strong_theme (bool) + strong_theme_name: the stock is in one of the 8 strongest theme baskets (1-month strength rank,
  the same ranking the Entry Scanner and Theme leaders use; ties broken by thrust).
- strong_group (bool) + strong_group_name: its industry is one of the 8 strongest industries (mean 6-month gain of the
  industry's stocks in the AQEv2 universe, the same measure as the scan's own industry rank; industries with 3+ stocks).
  strong_sector (bool) + strong_sector_name: its sector fund is one of the 8 strongest of the 11 (share of stocks above
  their 50-day, the Entry Scanner's sector ranking). The page switches the group chip between industries and sectors.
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

TOP_THEMES = 8
TOP_INDUSTRIES = 8
TOP_SECTORS = 8
MIN_INDUSTRY = 3
RS_LEADER = 80.0

DEFS = {
    "strong_theme": f"in one of the {TOP_THEMES} strongest theme baskets on 1-month strength (the Theme leaders ranking)",
    "strong_group": f"its industry is one of the {TOP_INDUSTRIES} strongest, by the mean 6-month gain of its stocks "
                    f"(industries with {MIN_INDUSTRY} or more stocks in the AQEv2 universe)",
    "strong_sector": f"its sector is one of the {TOP_SECTORS} strongest of the 11, by the share of its stocks above their 50-day",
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

    # themes: 8 strongest baskets by 1-month strength rank
    bs = sorted((data.get("themes") or {}).get("baskets") or [], key=lambda x: (-(x.get("rs_1m") or 0), -(x.get("thrust") or 0)))
    top_t = bs[:TOP_THEMES]
    if not bs:
        missing.append("themes: the theme baskets are missing from dist/data.json")
    theme_of = {}
    for i, x in enumerate(top_t):
        for t in x.get("members") or []:
            theme_of.setdefault(t, (i + 1, x.get("display_name") or x.get("name"), x.get("rs_1m")))

    # sectors: 8 strongest of the 11 by share above the 50-day
    srows = ((data.get("brief") or {}).get("sectors") or {}).get("rows") or []
    sec = sorted([r for r in srows if (r.get("breadth") or {}).get("above_50") is not None], key=lambda r: -r["breadth"]["above_50"])
    if not sec:
        missing.append("sectors: the sector breadth is missing from dist/data.json")
    sec_rank = {r["etf"]: (i + 1, r["name"], r["breadth"]["above_50"]) for i, r in enumerate(sec)}

    # industries: mean 6-month gain of the industry's stocks (the scan's industry measure), 3+ stocks
    gi = industry_table(b, uni)
    top_i = {name: (i + 1, round(float(v["mean"]) * 100, 1), int(v["count"])) for i, (name, v) in enumerate(gi.head(TOP_INDUSTRIES).iterrows())}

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
        r["strong_sector"] = bool(sr and sr[0] <= TOP_SECTORS)
        r["strong_sector_name"] = sr[1] if sr and sr[0] <= TOP_SECTORS else None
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
            "top_sectors": [{"rank": v[0], "name": v[1], "etf": e, "above_50": v[2]} for e, v in sec_rank.items() if v[0] <= TOP_SECTORS],
            "counts": {"rows": len(rows), "strong_theme": cnt("strong_theme"), "strong_group": cnt("strong_group"),
                       "strong_sector": cnt("strong_sector"), "rs_leader": cnt("rs_leader"), "tt_all": cnt("tt_all"),
                       "tt_6plus": sum(1 for r in rows if (r.get("tt_pass") or 0) >= 6)}}
