"""AQEv2 market reads computed from the AQEv2 price file (aqev2/data/panel_daily.parquet) only.

Replaces every v1 input (PM 30 Nov 2026: "drop anything v1, everything should be v2"):
  * trend checks on SPY / QQQ / IWM ............ was v1's weather file (daily/weekly "buy signals")
  * whole-market breadth (4% movers, new highs, share above the 20/40/50/200-day)
  * stage of a chart (weekly close against the 30-week average) ... was v1's stage weather file
  * how far SPY and QQQ sit from their 50-day average, in daily ranges

Definitions, in plain words (the page shows the same words):
  Daily trend up   close above its 20-day and 50-day averages, and the 20-day average rising over 5 sessions
  Weekly trend up  last completed week closed above its 30-week average, and that average rising over 4 weeks
  Above a rising 5-day line   close above its 5-day average, and the 5-day average higher than the session before
  Stage            weekly close vs its 30-week average (completed Friday weeks): rising trend = above it with the
                   average up more than 0.5% in 4 weeks; falling trend = below it with the average down more than
                   0.5%; otherwise topping (after a rising trend) or basing (after a falling trend). A change needs two
                   weeks in a row.
A reading, never a size. A check that cannot be read is None (skipped), never counted as failed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

STAGE_NAME = {1: "Basing", 2: "Rising trend", 3: "Topping", 4: "Falling trend"}
STAGE_PLAIN = {1: "basing after a fall: flat, under or around a flat 30-week average",
               2: "in a rising trend: above a rising 30-week average",
               3: "topping: the 30-week average has gone flat after a rise and price is chopping around it",
               4: "in a falling trend: below a falling 30-week average"}


def _series(panel: pd.DataFrame, sym: str) -> pd.DataFrame:
    d = panel[panel["ticker"] == sym].copy()
    d["date"] = pd.to_datetime(d["date"])
    return d.set_index("date").sort_index()[["open", "high", "low", "close", "volume"]].astype(float)


def _weekly(df: pd.DataFrame) -> pd.Series:
    """Completed Friday weeks only (the current week counts once its last session is a Friday or the data ends
    on the week's last trading day we hold, i.e. never a partial week mid-week)."""
    w = df["close"].resample("W-FRI").last().dropna()
    last = df.index.max()
    if len(w) and w.index[-1] > last and last.weekday() != 4:
        w = w.iloc[:-1]  # the running week is not finished
    return w


def stage_arrays(wc):
    """THE stage rule for all of AQEv2 (one copy; chart scans, sector drill-down and Stage weather call this).
    wc: completed weekly closes. Returns (reading, confirmed), numpy float arrays, NaN until 30 weeks + 4 exist.
    reading   = what that week alone says (rising / falling, or flat = topping after a rise, basing after a fall)
    confirmed = the stage: a new reading becomes the stage only after two weeks in a row."""
    wc = np.asarray(wc, float)
    ma = pd.Series(wc).rolling(30).mean().to_numpy()
    slope = ma / np.r_[[np.nan] * 4, ma[:-4]] - 1
    reading, conf = np.full(len(wc), np.nan), np.full(len(wc), np.nan)
    prev_trend = cand = cur = None
    n = 0
    for i, (c, m, sl) in enumerate(zip(wc, ma, slope)):
        if np.isnan(m) or np.isnan(sl):
            continue
        r = 2 if (c > m and sl > 0.005) else 4 if (c < m and sl < -0.005) else 0
        if r == 0:  # flat: topping or basing, decided by what came before
            r = 3 if prev_trend in (2, 3) else 1 if prev_trend in (4, 1) else 3
        reading[i] = r
        if cur is None:
            cur = r
        elif r != cur:
            if r == cand:
                n += 1
            else:
                cand, n = r, 1
            if n >= 2:
                cur, cand, n = r, None, 0
        else:
            cand, n = None, 0
        prev_trend = cur
        conf[i] = cur
    return reading, conf


def stage(df: pd.DataFrame) -> dict:
    w = _weekly(df)
    if len(w) < 35:
        return {"status": "UNAVAILABLE", "reason": f"needs 35 completed weeks, has {len(w)}"}
    ma = w.rolling(30).mean()
    slope = ma / ma.shift(4) - 1
    reading, conf = stage_arrays(w.to_numpy(float))
    s = pd.Series(conf, index=w.index).dropna()
    cur = int(s.iloc[-1])
    weeks = int((s[::-1] == cur).cumprod().sum())
    rd = int(reading[-1])
    return {"status": "OK", "stage": cur, "stage_name": STAGE_NAME[cur], "weeks_in_stage": weeks,
            "reading": rd, "change_in_progress": rd != cur,
            "week_close": round(float(w.iloc[-1]), 2), "ma30": round(float(ma.iloc[-1]), 2),
            "vs_ma30_pct": round(float(w.iloc[-1] / ma.iloc[-1] - 1) * 100, 2),
            "ma30_4wk_pct": round(float(slope.iloc[-1]) * 100, 2), "week_of": str(w.index[-1].date()),
            "plain": STAGE_PLAIN[cur]}


def trend(df: pd.DataFrame) -> dict:
    c = df["close"]
    s5, s20, s50 = c.rolling(5).mean(), c.rolling(20).mean(), c.rolling(50).mean()
    w = _weekly(df)
    m30 = w.rolling(30).mean()
    ok = lambda x: None if pd.isna(x) else bool(x)
    return {"last_price": round(float(c.iloc[-1]), 2), "as_of": str(c.index[-1].date()),
            "daily_trend_up": ok((c.iloc[-1] > s20.iloc[-1]) and (c.iloc[-1] > s50.iloc[-1]) and (s20.iloc[-1] > s20.iloc[-6])) if len(c) > 55 else None,
            "weekly_trend_up": ok((w.iloc[-1] > m30.iloc[-1]) and (m30.iloc[-1] > m30.iloc[-5])) if len(w) > 35 else None,
            "above_rising_5d": ok((c.iloc[-1] > s5.iloc[-1]) and (s5.iloc[-1] > s5.iloc[-2])) if len(c) > 6 else None}


def atrs_from_50d(df: pd.DataFrame):
    c, h, l = df["close"], df["high"], df["low"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean().iloc[-1]
    return round(float((c.iloc[-1] - c.rolling(50).mean().iloc[-1]) / atr), 2)


def breadth(panel: pd.DataFrame, tickers: set) -> dict:
    """Whole-market breadth across the AQEv2 stock list. Each value is per session, newest last."""
    p = panel[panel["ticker"].isin(tickers)][["ticker", "date", "high", "low", "close"]].copy()
    p["date"] = pd.to_datetime(p["date"])
    p = p.sort_values(["ticker", "date"])
    g = p.groupby("ticker", sort=False)["close"]
    p["ret"] = g.pct_change()
    for k in (20, 40, 50, 200):
        p[f"a{k}"] = (p["close"] > g.transform(lambda x, k=k: x.rolling(k).mean())).astype(float)
        p.loc[g.transform(lambda x, k=k: x.rolling(k).mean()).isna(), f"a{k}"] = np.nan
    hi = p.groupby("ticker", sort=False)["high"].transform(lambda x: x.rolling(252, min_periods=200).max())
    lo = p.groupby("ticker", sort=False)["low"].transform(lambda x: x.rolling(252, min_periods=200).min())
    p["nh"], p["nl"] = (p["high"] >= hi).astype(int), (p["low"] <= lo).astype(int)
    p["r63"] = g.pct_change(63)
    d = p.groupby("date").agg(up4=("ret", lambda x: int((x >= 0.04).sum())), dn4=("ret", lambda x: int((x <= -0.04).sum())),
                              a20=("a20", "mean"), a40=("a40", "mean"), a50=("a50", "mean"), a200=("a200", "mean"),
                              nh=("nh", "sum"), nl=("nl", "sum"), big_q=("r63", lambda x: int((x >= 0.25).sum())), n=("close", "size"))
    d = d[d["n"] >= 500]
    d[["a20", "a40", "a50", "a200"]] *= 100
    net = d["nh"] - d["nl"]
    r5 = d["up4"].rolling(5).sum() / d["dn4"].rolling(5).sum().replace(0, np.nan)
    r10 = d["up4"].rolling(10).sum() / d["dn4"].rolling(10).sum().replace(0, np.nan)
    last = d.index[-1]
    nh8, nh20 = net.rolling(8).mean().iloc[-1], net.rolling(20).mean().iloc[-1]
    f = lambda x, nd=1: None if pd.isna(x) else round(float(x), nd)
    rows = [
        {"label": "More stocks up 4% than down 4% today", "kind": "bool", "value": bool(d["up4"].iloc[-1] > d["dn4"].iloc[-1]),
         "display": f"{int(d['up4'].iloc[-1])} up, {int(d['dn4'].iloc[-1])} down"},
        {"label": "5-day count of 4% risers against 4% fallers (1.00+ is good)", "kind": "ratio", "value": f(r5.iloc[-1], 2)},
        {"label": "10-day count of 4% risers against 4% fallers", "kind": "ratio", "value": f(r10.iloc[-1], 2)},
        {"label": "Net new highs rising (8-day average over 20-day)", "kind": "bool", "value": bool(nh8 > nh20),
         "display": f"{f(nh8)} vs {f(nh20)}"},
        {"label": "Stocks up 25% or more in 3 months", "kind": "count", "value": int(d["big_q"].iloc[-1])},
        {"label": "Stocks above their 20-day line (%)", "kind": "pct_0_100", "value": f(d["a20"].iloc[-1])},
        {"label": "Stocks above their 40-day line (%)", "kind": "pct_0_100", "value": f(d["a40"].iloc[-1])},
        {"label": "Stocks above their 50-day line (%)", "kind": "pct_0_100", "value": f(d["a50"].iloc[-1])},
        {"label": "Stocks above their 200-day line (%)", "kind": "pct_0_100", "value": f(d["a200"].iloc[-1])},
    ]
    at = lambda s, k: None if len(s) <= k else f(s.iloc[-1 - k])
    hist = [{"label": "Stocks above their 40-day line (%)", "kind": "number", "now": at(d["a40"], 0), "5d_ago": at(d["a40"], 5), "1mo_ago": at(d["a40"], 21)},
            {"label": "Stocks above their 50-day line (%)", "kind": "number", "now": at(d["a50"], 0), "5d_ago": at(d["a50"], 5), "1mo_ago": at(d["a50"], 21)},
            {"label": "5-day 4% risers against fallers", "kind": "number", "now": at(r5, 0), "5d_ago": at(r5, 5), "1mo_ago": at(r5, 21)}]
    return {"as_of": str(last.date()), "n": int(d["n"].iloc[-1]), "rows": rows, "history": hist,
            "today_green": bool(d["up4"].iloc[-1] > d["dn4"].iloc[-1]), "ratio5": f(r5.iloc[-1], 2),
            "net_highs_rising": bool(nh8 > nh20), "a40": f(d["a40"].iloc[-1]), "a50": f(d["a50"].iloc[-1])}


def weather(panel: pd.DataFrame, tickers: set, journal: dict) -> dict:
    """The trend and breadth half of the ONE Weather reading (weather_one.py adds the cross-asset checks)."""
    if panel is None:
        return {"status": "UNAVAILABLE", "reason": "aqev2/data/panel_daily.parquet missing: press Build data & refresh"}
    tr = {}
    for s in ("SPY", "QQQ", "IWM"):
        try:
            df = _series(panel, s)
            tr[s] = {"symbol": s, **trend(df), "stage": stage(df), "atrs_from_50d": atrs_from_50d(df)}
        except Exception as exc:  # noqa: BLE001
            tr[s] = {"symbol": s, "status": "UNAVAILABLE", "reason": f"{type(exc).__name__}: {exc}"}
    br = breadth(panel, tickers)
    q = tr.get("QQQ") or {}
    last5 = journal.get("last5_net") if isinstance(journal, dict) else None
    checks = [
        {"group": "Trend", "label": "QQQ daily trend up", "pass": q.get("daily_trend_up"),
         "detail": "close above its 20-day and 50-day averages, 20-day rising"},
        {"group": "Trend", "label": "QQQ weekly trend up", "pass": q.get("weekly_trend_up"),
         "detail": "weekly close above a rising 30-week average"},
        {"group": "Trend", "label": "QQQ above a rising 5-day line", "pass": q.get("above_rising_5d"), "detail": ""},
        {"group": "Breadth", "label": "More stocks up 4% than down 4% today", "pass": br["today_green"], "detail": "whole market"},
        {"group": "Breadth", "label": "5-day 4% risers against fallers 1.00 or more", "pass": None if br["ratio5"] is None else br["ratio5"] >= 1, "detail": "whole market"},
        {"group": "Breadth", "label": "Net new highs rising (8-day over 20-day)", "pass": br["net_highs_rising"], "detail": "whole market"},
        {"group": "Breadth", "label": "Over half of stocks above their 40-day line", "pass": None if br["a40"] is None else br["a40"] > 50, "detail": "whole market"},
        {"group": "Your own tape", "label": "Last 5 closed trades net positive", "pass": None if last5 is None else last5 > 0, "detail": "Aegis journal"},
    ]
    watch = []
    if br["a40"] is not None:
        watch.append(f"Over half of stocks above their 40-day line (now {br['a40']:.0f}%)" if br["a40"] <= 50
                     else f"Stocks above their 40-day line falling back under half (now {br['a40']:.0f}%)")
    for s in ("QQQ", "SPY"):
        t = tr.get(s) or {}
        if t.get("daily_trend_up") is False:
            watch.append(f"{s} closing back above its 20-day and 50-day averages with the 20-day rising")
    return {"status": "OK", "date": br["as_of"], "source": "AQEv2 price file", "checks": checks,
            "trend": [tr[s] for s in ("SPY", "QQQ", "IWM")], "breadth": br["rows"], "history": br["history"],
            "extension": [{"label": f"{s} distance from its 50-day average, in daily ranges", "value": (tr.get(s) or {}).get("atrs_from_50d"),
                           "flag": abs((tr.get(s) or {}).get("atrs_from_50d") or 0) >= 3} for s in ("SPY", "QQQ")],
            "watch_for": watch, "caveats": [], "population": f"{br['n']} AQEv2 stocks over $2B"}


def stages(panel: pd.DataFrame, symbols) -> dict:
    out = {}
    for s in symbols:
        try:
            out[s] = stage(_series(panel, s))
        except Exception as exc:  # noqa: BLE001
            out[s] = {"status": "UNAVAILABLE", "reason": f"{type(exc).__name__}: {exc}"}
    return out


def mansfield(stock_w: pd.Series, spy_w: pd.Series):
    """Strength against the S&P 500: the price ratio vs its own 52-week average, in %; and whether it rose over 4 weeks.
    Weekly closes in, (value, rising) out; (None, None) with under 56 weeks of history."""
    ratio = (stock_w / spy_w).dropna()
    if len(ratio) < 56:
        return None, None
    rs = (ratio / ratio.rolling(52).mean() - 1) * 100
    v = float(rs.iloc[-1])
    return (round(v, 1) if np.isfinite(v) else None), bool(rs.iloc[-1] > rs.iloc[-5])


# ---- THE desk's one definition of a strong sector (PM, 5 Dec 2026) --------------------------------------------------
# "All of 1, 2 and 3 are the funnel to find strong. That is the funnel top, so that is the definition of strong to be
# used in downstream assessments." Every section that calls a sector strong reads this funnel's result (brief.sectors
# rows -> strength.strong); none ranks sectors on its own.
STRONG_BREADTH_MIN = 50.0   # step 1: at least half the sector's stocks above their 50-day average
STRONG_TOP_N = 5            # step 3: of those that pass steps 1 and 2, the 5 with the broadest participation
STRONG_RULE = ("A strong sector passes all three steps: (1) at least half its stocks are above their 50-day average; "
               "(2) its sector fund is in a rising trend (weekly close above a rising 30-week average) and its strength "
               "against the S&P 500 is rising (4-week change); (3) it ranks in the top 5 on the share of stocks above the "
               "50-day among the sectors that pass 1 and 2.")


def sector_funnel(rows: list[dict]) -> dict:
    """rows: [{etf, name, above_50, stage (1-4 or None), rs, rs_rising}] -> {rule, steps, strong [etf...], by_etf}.
    A sector with a reading missing fails the step that needs it, and says so (never silently strong)."""
    by = {}
    for r in rows:
        a50, stg, rsu = r.get("above_50"), r.get("stage"), r.get("rs_rising")
        s1 = a50 is not None and a50 >= STRONG_BREADTH_MIN
        trend, lead = stg == 2, rsu is True
        s2 = s1 and trend and lead
        if a50 is None:
            fail = "breadth not read"
        elif not s1:
            fail = f"only {a50:.0f}% of its stocks are above their 50-day (needs half)"
        elif stg is None:
            fail = "the fund's stage could not be read"
        elif not trend:
            fail = f"the fund is {({1: 'basing', 3: 'topping', 4: 'in a falling trend'}).get(stg, 'not in a rising trend')}, not in a rising trend"
        elif rsu is None:
            fail = "strength against the S&P 500 could not be read"
        elif not lead:
            fail = "its strength against the S&P 500 is falling"
        else:
            fail = None
        by[r["etf"]] = {"etf": r["etf"], "name": r.get("name"), "breadth": s1, "trend": trend, "leadership": lead,
                        "above_50": a50, "rs": r.get("rs"), "rs_rising": rsu, "stage": stg, "rank": None, "strong": False,
                        "why": fail}
    passed = sorted([v for v in by.values() if v["why"] is None], key=lambda v: -v["above_50"])
    for i, v in enumerate(passed, 1):
        v["rank"] = i
        if i <= STRONG_TOP_N:
            v["strong"] = True
            v["why"] = (f"strong: {v['above_50']:.0f}% of its stocks above their 50-day, the fund in a rising trend, "
                        f"strength against the S&P 500 rising; {i} of {len(passed)} that pass")
        else:
            v["why"] = f"passes steps 1 and 2 but ranks {i}, outside the top {STRONG_TOP_N}"
    n1 = sum(1 for v in by.values() if v["breadth"])
    strong = [v["etf"] for v in passed[:STRONG_TOP_N]]
    return {"rule": STRONG_RULE, "strong": strong, "by_etf": by,
            "steps": [{"label": "At least half its stocks above their 50-day", "count": n1, "of": len(by)},
                      {"label": "...and the fund in a rising trend with strength against the S&P 500 rising", "count": len(passed)},
                      {"label": f"...and in the top {STRONG_TOP_N} of those on breadth: strong", "count": len(strong)}]}


def stage_read(st: dict) -> dict:
    """Plain read of the market's stage from SPY / QQQ / IWM (for the briefs)."""
    s = st.get("SPY") or {}
    if s.get("status") != "OK":
        return {"status": "UNAVAILABLE", "reason": s.get("reason", "SPY stage not read")}
    others = [f"{k} {(st.get(k) or {}).get('stage_name', 'not read').lower()}" for k in ("QQQ", "IWM")]
    head = (f"The S&P 500 is {s['plain'].split(':')[0]}, {s['weeks_in_stage']} week{'s' if s['weeks_in_stage'] != 1 else ''} in. "
            f"Its last weekly close was {abs(s['vs_ma30_pct']):.1f}% {'above' if s['vs_ma30_pct'] >= 0 else 'below'} the 30-week average.")
    because = [f"The 30-week average moved {s['ma30_4wk_pct']:+.2f}% in four weeks ({'rising' if s['ma30_4wk_pct'] > 0.5 else 'falling' if s['ma30_4wk_pct'] < -0.5 else 'flat'}).",
               "The Nasdaq 100 and small caps: " + ", ".join(others) + "."]
    return {"status": "OK", "stage": s["stage"], "stage_name": s["stage_name"], "weeks_in_stage": s["weeks_in_stage"],
            "headline": head, "because": because}
