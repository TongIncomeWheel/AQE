"""Four yes/no readings on a stock's last close (PM 7 Dec 2026): ONE definition, used by the Daily Scan rows, the
Entry Scanner rows and the past-record measure.

1. Averages stacked       the 10-day average above the 20-day, and the 20-day above the 50-day (simple averages of the close).
2. Strength at a new high the stock's strength line (its close divided by the S&P 500 fund's close, SPY) closed at its
                          highest in 252 sessions (today included).
3. Strength leads price   the strength line is at that 252-session high while the close itself is NOT at its highest
                          close in 252 sessions: the stock is beating the market before its price breaks out.
4. Dollar volume          the 50-day average of close x volume, in $ millions; the tick is $500m or more a day.

These are filters on names a list already produces. They never change a list's rules, ranks or odds.
Readings only: no decisions. Every word here is ours.

The past record (`past_record`): over the last 2 years of the price file, for the stocks the scan calls eligible on each
date, the close 20 sessions later against the day's close, for stocks WITH each tick against those WITHOUT; again for the
eligible stocks that move 4%+ a day (the pool most scan names come from); and year by year (two 12-month blocks counted back
from the last measured day). The price file holds today's universe only, so stocks dropped since are missing from the record.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SHORT, MID, LONG = 10, 20, 50        # averages stacked: 10 > 20 > 50-day
TREND_LONG = 150                     # the 150-day average (the daily routine's trend gate: 50-day above the 150-day)
HIGH_N = 252                         # one trading year for the strength-line and price highs
DV_N = 50                            # dollar volume: 50-day average of close x volume
DV_MIN_M = 500.0                     # the dollar-volume tick, $ millions a day
FWD = 20                             # past record: sessions ahead
YEARS = 2                            # past record: look-back
MIN_YEAR_CASES = 200                 # a year counts in the "better in both years" clause with this many cases each side
SAME_PTS = 1.0                       # a year's gap under 1 point reads as "no different"

KEYS = ("stacked", "rs_new_high", "rs_leads", "dollar_vol_big")
LABELS = {"stacked": "Averages stacked (10 > 20 > 50-day)",
          "rs_new_high": "Strength at a new high",
          "rs_leads": "Strength leads price",
          "dollar_vol_big": "Dollar volume $500m+ a day"}
DEFS = {"stacked": "the 10-day average is above the 20-day, and the 20-day is above the 50-day: the short-term trend is lined up upward.",
        "rs_new_high": "the stock's strength line (its price divided by the S&P 500's) closed at its highest in a year (252 sessions).",
        "rs_leads": "the strength line is at a one-year high but the price is not at its one-year closing high: the stock is "
                    "beating the market before its price breaks out.",
        "dollar_vol_big": f"on average at least ${DV_MIN_M:,.0f} million of the stock traded each day over the last {DV_N} sessions "
                          "(close times volume): big funds can buy and sell it easily."}
POOLS = {"eligible": "every stock the scan calls eligible that day (price and daily swing inside the scan's limits)",
         "movers": "the eligible stocks that move 4% or more a day, the pool most scan names come from"}
LIMITS = ["The 20-session windows overlap from one day to the next, so the case counts overstate how many separate outcomes there were.",
          "The price file holds today's stocks only: stocks dropped since (delisted, shrank below $2B) are missing, which flatters "
          "every figure a little, with and without the tick alike.",
          "Higher 20 sessions later = the close 20 sessions after the day is above the day's close."]


def wide(bars: pd.DataFrame, spy: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
    """bars (ticker, date, close, volume) -> close and volume tables (dates x tickers) and SPY's close on the same dates."""
    C = bars.pivot_table(index="date", columns="ticker", values="close", aggfunc="last").sort_index().astype(float)
    V = bars.pivot_table(index="date", columns="ticker", values="volume", aggfunc="last").reindex(index=C.index, columns=C.columns).astype(float)
    S = spy.astype(float).reindex(C.index)
    return C, V, S


def frames(C: pd.DataFrame, V: pd.DataFrame, S: pd.Series) -> dict[str, pd.DataFrame]:
    """The four readings on every date and stock. Yes/no tables are floats: 1.0 yes, 0.0 no, NaN = not enough history
    (a missing reading is never a 'no')."""
    s10, s20, s50 = (C.rolling(n, min_periods=n).mean() for n in (SHORT, MID, LONG))
    stacked = ((s10 > s20) & (s20 > s50)).astype(float).where(s50.notna() & s20.notna() & s10.notna())
    rs = C.div(S, axis=0)
    rs_max = rs.rolling(HIGH_N, min_periods=HIGH_N).max()
    px_max = C.rolling(HIGH_N, min_periods=HIGH_N).max()
    known_hi = rs_max.notna() & rs.notna()
    rs_hi = (rs >= rs_max).astype(float).where(known_hi)
    px_hi = (C >= px_max).astype(float).where(px_max.notna() & C.notna())
    leads = ((rs >= rs_max) & ~(C >= px_max)).astype(float).where(known_hi & px_max.notna())
    dv = (C * V).rolling(DV_N, min_periods=DV_N).mean() / 1e6
    big = (dv >= DV_MIN_M).astype(float).where(dv.notna())
    return {"stacked": stacked, "rs_new_high": rs_hi, "rs_leads": leads, "dollar_vol_big": big, "dollar_vol_m": dv,
            "px_new_high": px_hi, "sma10": s10, "sma20": s20, "sma50": s50,
            "sma150": C.rolling(TREND_LONG, min_periods=TREND_LONG).mean()}


def _b(x):
    return None if x is None or not np.isfinite(x) else bool(x >= 0.5)


def on_day(F: dict, day) -> dict[str, dict]:
    """{ticker: {stacked, rs_new_high, rs_leads, dollar_vol_m, dollar_vol_big}} on one date (None = not enough history)."""
    day = pd.Timestamp(day)
    if day not in F["stacked"].index:
        return {}
    rows = {k: F[k].loc[day] for k in (*KEYS, "dollar_vol_m")}
    out = {}
    for t in F["stacked"].columns:
        dv = rows["dollar_vol_m"].get(t)
        out[t] = {"stacked": _b(rows["stacked"].get(t)), "rs_new_high": _b(rows["rs_new_high"].get(t)),
                  "rs_leads": _b(rows["rs_leads"].get(t)),
                  "dollar_vol_m": None if dv is None or not np.isfinite(dv) else round(float(dv), 1),
                  "dollar_vol_big": _b(rows["dollar_vol_big"].get(t))}
    return out


def latest(bars: pd.DataFrame, spy: pd.Series, day) -> dict[str, dict]:
    """The four readings on `day` for every stock in `bars`, from the last 252 sessions only (same result as frames())."""
    day = pd.Timestamp(day)
    C, V, S = wide(bars[bars["date"] <= day], spy)
    return on_day(frames(C.tail(HIGH_N), V.tail(HIGH_N), S.tail(HIGH_N)), day)


def _stats(fr: np.ndarray) -> dict:
    n = int(fr.size)
    if not n:
        return {"n": 0, "rose_pct": None, "avg_pct": None, "median_pct": None}
    return {"n": n, "rose_pct": round(float((fr > 0).mean() * 100), 1), "avg_pct": round(float(fr.mean() * 100), 2),
            "median_pct": round(float(np.median(fr) * 100), 2)}


def past_record(F: dict, C: pd.DataFrame, pool: dict[str, pd.DataFrame], end=None, fwd: int = FWD, years: int = YEARS) -> dict:
    """Each tick's record: the close `fwd` sessions later vs the close on the day, WITH the tick vs WITHOUT, for every
    stock-day in each pool (e.g. {'eligible': ..., 'movers': ...}, yes/no tables dates x tickers) over the last `years`,
    in total and per 12-month block. A stock-day counts only when the tick could be read and the forward close exists."""
    fr = C.shift(-fwd) / C - 1
    end = pd.Timestamp(end) if end is not None else C.index[-1]
    start = end - pd.DateOffset(years=years)
    dates = C.index[(C.index > start) & (C.index <= end)]
    fr = fr.loc[dates]
    have = fr.notna()
    if not have.to_numpy().any():
        raise ValueError(f"no {fwd}-session forward closes between {start.date()} and {end.date()}")
    measured = dates[have.any(axis=1).to_numpy()]
    # year by year = consecutive 12-month blocks counted back from the last measured day (calendar years would leave a stub)
    edges = [measured[-1] - pd.DateOffset(years=i) for i in range(years, -1, -1)]
    blocks = list(zip(edges[:-1], edges[1:]))
    out = {"from": str(measured[0].date()), "to": str(measured[-1].date()), "sessions": int(len(measured)), "fwd": fwd,
           "years": years, "periods": [{"from": str(max(a, measured[0]).date()), "to": str(b.date())} for a, b in blocks],
           "pools": {}}
    FR = fr.to_numpy()
    for pname, P in pool.items():
        P = P.reindex(index=dates, columns=C.columns).fillna(False).astype(bool) & have
        pr = {"all": _stats(FR[P.to_numpy()]), "ticks": {}}
        for k in KEYS:
            T = F[k].reindex(index=dates, columns=C.columns)
            ok = P & T.notna()
            w, wo = (ok & (T >= 0.5)).to_numpy(), (ok & (T < 0.5)).to_numpy()
            rec = {"with": _stats(FR[w]), "without": _stats(FR[wo]), "by_year": []}
            for a, b in blocks:
                m = np.asarray((dates > (a if a > measured[0] else a - pd.Timedelta(days=1))) & (dates <= b))[:, None]
                rec["by_year"].append({"with": _stats(FR[w & m]), "without": _stats(FR[wo & m])})
            pr["ticks"][k] = rec
        out["pools"][pname] = pr
    return out


def _pts(h: float) -> str:
    v = int(round(h))
    return "0 points" if v == 0 else f"{v:+d} point{'' if abs(v) == 1 else 's'}"


def _years(rec: dict) -> str:
    """'better in both years (+5 and +7 points)' / 'worse in both years (...)' / 'not steady year to year (...)'."""
    yrs = [v["with"]["rose_pct"] - v["without"]["rose_pct"] for v in rec["by_year"]
           if v["with"]["n"] >= MIN_YEAR_CASES and v["without"]["n"] >= MIN_YEAR_CASES]
    if len(yrs) < 2:
        return "too few cases to check year by year"
    pts = " and ".join(_pts(h) for h in yrs)
    yrs = [int(round(h)) for h in yrs]   # classify on the shown (rounded) points so the words match the numbers
    cls = ["better" if h >= SAME_PTS else "worse" if h <= -SAME_PTS else "no different" for h in yrs]
    if len(set(cls)) == 1:
        return f"{'no different in either year' if cls[0] == 'no different' else cls[0] + ' in both years'} ({pts})"
    if len(yrs) == 2:
        return f"{cls[0]} in the first year and {cls[1]} in the second ({pts})"
    return f"not steady year to year ({pts})"


def sentence(rec: dict, years: int = YEARS, fwd: int = FWD, who: str = "eligible stocks") -> str:
    """One plain sentence for one tick's record."""
    w, wo = rec["with"], rec["without"]
    if not w["n"] or not wo["n"]:
        return f"Not enough past cases to measure this tick ({w['n']:,} with it, {wo['n']:,} without)."
    return (f"Over the last {years} years, {who} with this tick were higher {fwd} sessions later {w['rose_pct']:.0f}% of the time "
            f"vs {wo['rose_pct']:.0f}% without (average {w['avg_pct']:+.1f}% vs {wo['avg_pct']:+.1f}%), {_years(rec)}.")


def short(rec: dict) -> str:
    """The same record as a clause: '61% vs 55% (average +4.8% vs +3.3%), better in both years (+4 and +7 points)'."""
    w, wo = rec["with"], rec["without"]
    if not w["n"] or not wo["n"]:
        return f"too few cases ({w['n']:,} with it)"
    return f"{w['rose_pct']:.0f}% vs {wo['rose_pct']:.0f}% (average {w['avg_pct']:+.1f}% vs {wo['avg_pct']:+.1f}%), {_years(rec)}"


def build(rows: list[dict], bars: pd.DataFrame, spy: pd.Series, day, pools: dict[str, pd.DataFrame]) -> dict:
    """Daily Scan: the four readings onto every scan row (edited in place) and the past record. Returns the summary for
    scan.json['leader_ticks']. LOUD: the past record carries its own status and reason; a row whose reading cannot be made
    carries None (shown as 'not enough history'), never a 'no'."""
    C, V, S = wide(bars[bars["date"] <= pd.Timestamp(day)], spy)
    if S.isna().all():
        raise ValueError("SPY is missing from the price file: the strength line cannot be drawn")
    F = frames(C, V, S)
    today = on_day(F, day)
    blank = {k: None for k in (*KEYS, "dollar_vol_m")}
    for r in rows:
        r.update(today.get(r["ticker"], blank))
    cnt = {k: sum(1 for r in rows if r.get(k)) for k in KEYS}
    cnt["not_read"] = {k: sum(1 for r in rows if r.get(k) is None) for k in KEYS}
    cnt["rows"] = len(rows)
    out = {"status": "OK", "reason": None, "labels": LABELS, "definitions": DEFS, "counts": cnt,
           "rules": {"averages": [SHORT, MID, LONG], "high_sessions": HIGH_N, "dollar_volume_days": DV_N,
                     "dollar_volume_min_m": DV_MIN_M, "benchmark": "SPY"}}
    try:
        pr = past_record(F, C, pools, end=day)
        T = {k: {p: pr["pools"][p]["ticks"][k] for p in pr["pools"]} for k in KEYS}
        pr["sentences"] = {k: sentence(T[k]["eligible"]) + (" Among stocks that move 4% or more a day (where most scan names "
                                                            "come from): " + short(T[k]["movers"]) + "." if "movers" in T[k] else "")
                           for k in KEYS}
        pr.update({"status": "OK", "reason": None, "pool_meaning": POOLS, "limits": LIMITS})
    except Exception as e:  # LOUD, never silent
        pr = {"status": "FAILED", "reason": f"The past record could not be measured: {type(e).__name__}: {e}"}
        out["status"], out["reason"] = "PARTIAL", pr["reason"]
    out["past_record"] = pr
    return out
