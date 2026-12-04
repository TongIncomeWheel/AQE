"""Weekly moving-average scans inside the Entry Scanner (PM via conductor, 3 Dec 2026).

Three mechanical tests on the Entry Scanner's own universe (every stock in the 5 strongest and 5 weakest sectors and themes):

1. UnR on a weekly line: for each undercut-and-rally set-up, is the undercut low (the set-up's own stop: the lowest low of the
   pullback) within 1% of the 10-week, 21-week or 30-week line, or did it dip under the line and close back above it?
2. Convergence: the 10/21/30-week lines within 3% of each other (spread = highest line / lowest line - 1), and, as a second
   view, the daily 10/20/50-day lines within 3%.
3. Crossings: the 10-week line crossing the 21-week or the 30-week line within the last 3 weekly bars, up and down listed apart.

Lines: 10-week and 30-week are simple averages of weekly closes; the 21-week is exponential (the common way each is drawn:
the 10- and 30-week as the classic simple lines, the 21-week as the exponential swing line). Weeks end on Friday; the current
week is still forming and is counted with its latest close (the page says so). Daily lines are simple averages.

Readings only: no odds, no decisions, no size.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NEAR_PCT = 1.0        # undercut low within 1% of a weekly line
CONV_PCT = 3.0        # lines within 3% of each other
CROSS_BARS = 3        # crossing within the last 3 weekly bars
WEEK_BARS = 40        # weekly bars drawn on a chart
DAY_BARS = 60         # daily bars drawn on a chart
LINES = {"10w": "10-week (simple)", "21w": "21-week (exponential)", "30w": "30-week (simple)"}
RULES = {"near_pct": NEAR_PCT, "conv_pct": CONV_PCT, "cross_bars": CROSS_BARS, "lines": LINES,
         "method": "10-week and 30-week lines are simple averages of weekly closes; the 21-week line is exponential. "
                   "Weeks end on Friday; the current week is still forming and counts with its latest close. "
                   "Daily lines (10, 20, 50-day) are simple averages."}


def weekly(df: pd.DataFrame) -> pd.DataFrame:
    """Daily bars -> weekly bars ending Friday (the last one may be a partial week), with the three weekly lines."""
    g = df.set_index("date")
    w = pd.DataFrame({"o": g["open"].resample("W-FRI").first(), "h": g["high"].resample("W-FRI").max(),
                      "l": g["low"].resample("W-FRI").min(), "c": g["close"].resample("W-FRI").last(),
                      "v": g["volume"].resample("W-FRI").sum(), "last": g.index.to_series().resample("W-FRI").last()}).dropna(subset=["c"])
    c = w["c"].astype(float)
    w["10w"] = c.rolling(10).mean()
    w["21w"] = c.ewm(span=21, adjust=False, min_periods=21).mean()
    w["30w"] = c.rolling(30).mean()
    return w


def _r2(s):
    return [None if x is None or (isinstance(x, float) and not np.isfinite(x)) or pd.isna(x) else round(float(x), 2) for x in s]


def week_chart(w: pd.DataFrame) -> dict:
    g = w.tail(WEEK_BARS)
    # compact (the page fills the dates in between and draws no volume): first and last date only
    return {"tf": "W", "d": [str(pd.Timestamp(g["last"].iloc[0]).date()), str(pd.Timestamp(g["last"].iloc[-1]).date())],
            "o": _r2(g["o"]), "h": _r2(g["h"]), "l": _r2(g["l"]), "c": _r2(g["c"]),
            "s20": _r2(g["10w"]), "s50": _r2(g["21w"]), "s200": _r2(g["30w"])}


def day_chart(df: pd.DataFrame) -> dict:
    g = df.tail(DAY_BARS)
    c = df["close"].astype(float)
    return {"tf": "D", "d": [str(pd.Timestamp(g["date"].iloc[0]).date()), str(pd.Timestamp(g["date"].iloc[-1]).date())],
            "o": _r2(g["open"]), "h": _r2(g["high"]), "l": _r2(g["low"]), "c": _r2(g["close"]),
            "s20": _r2(c.rolling(10).mean().tail(DAY_BARS)), "s50": _r2(c.rolling(20).mean().tail(DAY_BARS)),
            "s200": _r2(c.rolling(50).mean().tail(DAY_BARS))}


def _spread(vals):
    v = [float(x) for x in vals if x is not None and np.isfinite(x)]
    if len(v) < 3 or min(v) <= 0:
        return None
    return (max(v) / min(v) - 1) * 100


def one(tk: str, df: pd.DataFrame, row: dict | None) -> dict | None:
    """All three tests for one stock. df: its daily bars up to the session. Returns the hits (or None)."""
    if len(df) < 160:
        return None
    w = weekly(df)
    if len(w) < 32 or not np.isfinite(w["30w"].iloc[-1]):
        return None
    close = float(df["close"].iloc[-1])
    lw = {k: float(w[k].iloc[-1]) for k in LINES}
    out = {"ticker": tk, "close": round(close, 2), "lines": {k: round(v, 2) for k, v in lw.items()},
           "partial_week": pd.Timestamp(w.index[-1]).date() > pd.Timestamp(df["date"].iloc[-1]).date(),
           "week_to": str(pd.Timestamp(df["date"].iloc[-1]).date())}
    hit = False

    # 1 UnR on a weekly line
    if row and row.get("setup") and row["setup"].lower().startswith("undercut") and row.get("stop"):
        low = float(row["stop"])
        tail = df.tail(15)
        lows = tail["low"].to_numpy(float)
        at = np.where(np.abs(lows - low) < 0.006)[0]
        i = int(at[-1]) if len(at) else int(np.argmin(lows))
        ldate = pd.Timestamp(tail["date"].iloc[i])
        wk = w[w.index >= ldate].iloc[0] if (w.index >= ldate).any() else w.iloc[-1]
        best = None
        for k in LINES:
            ma = float(wk[k])
            if not np.isfinite(ma) or ma <= 0:
                continue
            pct = (low / ma - 1) * 100
            if abs(pct) <= NEAR_PCT:
                how = "near"
            elif low < ma and close > ma:
                how = "reclaimed"
            else:
                continue
            if best is None or abs(pct) < abs(best["pct"]):
                best = {"line": k, "ma": round(ma, 2), "pct": round(pct, 2), "how": how}
        if best:
            best.update({"low": round(low, 2), "low_date": str(ldate.date()), "status": row.get("setup_status"),
                         "setup": row["setup"], "pivot": row.get("pivot"), "above_now": close > best["ma"],
                         "all": {k: round((low / float(wk[k]) - 1) * 100, 2) for k in LINES if np.isfinite(wk[k])}})
            out["unr"] = best
            hit = True

    # 2 convergence (weekly trio, daily trio)
    sp = _spread(lw.values())
    if sp is not None and sp <= CONV_PCT:
        out["conv_w"] = {"spread": round(sp, 2), "side": "above" if close > max(lw.values()) else "below" if close < min(lw.values()) else "inside",
                         "top": round(max(lw.values()), 2), "bottom": round(min(lw.values()), 2)}
        hit = True
    c = df["close"].astype(float)
    ld = {"10d": float(c.tail(10).mean()), "20d": float(c.tail(20).mean()), "50d": float(c.tail(50).mean())}
    sp = _spread(ld.values())
    if sp is not None and sp <= CONV_PCT:
        out["conv_d"] = {"spread": round(sp, 2), "side": "above" if close > max(ld.values()) else "below" if close < min(ld.values()) else "inside",
                         "top": round(max(ld.values()), 2), "bottom": round(min(ld.values()), 2),
                         "lines": {k: round(v, 2) for k, v in ld.items()}}
        hit = True

    # 3 crossings: 10-week vs 21-week and vs 30-week, within the last CROSS_BARS weekly bars (the forming week included)
    crosses = []
    for other in ("21w", "30w"):
        diff = (w["10w"] - w[other]).to_numpy(float)
        for back in range(CROSS_BARS):
            j = len(diff) - 1 - back
            if j < 1 or not (np.isfinite(diff[j]) and np.isfinite(diff[j - 1])):
                continue
            if diff[j - 1] <= 0 < diff[j] or diff[j - 1] >= 0 > diff[j]:
                up = diff[j] > 0
                crosses.append({"with": other, "dir": "up" if up else "down", "bars_ago": back,
                                "week": str(pd.Timestamp(w["last"].iloc[j]).date()),
                                "holds": bool((diff[-1] > 0) == up), "gap_pct": round(diff[-1] / float(w[other].iloc[-1]) * 100, 2)})
                break
    if crosses:
        out["cross"] = crosses
        hit = True

    if not hit:
        return None
    out["wchart"] = week_chart(w)
    if "conv_d" in out:
        out["dchart"] = day_chart(df)
    return out


def summarise(hits: list[dict]) -> dict:
    unr = [h for h in hits if "unr" in h]
    cw = [h for h in hits if "conv_w" in h]
    cd = [h for h in hits if "conv_d" in h]
    cu = [h for h in hits if any(x["dir"] == "up" for x in h.get("cross", []))]
    cdn = [h for h in hits if any(x["dir"] == "down" for x in h.get("cross", []))]
    by_line = {k: sum(1 for h in unr if h["unr"]["line"] == k) for k in LINES}
    return {"unr": len(unr), "unr_by_line": by_line, "conv_w": len(cw), "conv_d": len(cd), "cross_up": len(cu), "cross_down": len(cdn),
            "both_conv": sum(1 for h in hits if "conv_w" in h and "conv_d" in h)}
