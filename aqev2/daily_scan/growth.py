"""AQEv2 Entry Scanner: his two universe scans and his earnings read, on AQEv2 data (Valen conformance, 18 Dec 2026).

    Growth scan (PB 234-239): earnings this quarter up more than 25%, three-year earnings growth over 25%, sales this
        quarter up more than 25%, six-month strength over 80, within 15% of the 52-week high, average volume over
        100K shares, price over $10.
    Top-gainers scan (PB 243-250): average dollar volume over $50M a day, daily range over 3.5%, price over $3, and
        strength over 90 on the 1-, 3-, 6- or 9-month window (he runs it four times; "only the strength window
        changes", PB 250).
    Earnings read (PB 320-323): sales growth and earnings growth against the same quarter a year ago; "each quarter
        should be a bigger step than the last". A second way to earn the catalyst bonus.

Statements come from the TrendScan fundamentals cache (chart_scans/fundamentals.py, aqev2/data/fund_cache/, FMP
quarterly income statements, refreshed by the weekly TrendScan run). This module only READS that cache, point in
time (a quarter counts from its filing date). A stock with no cache is "not read", never a "no"; the status is LOUD.

Ours, where his text gives no number (each is labelled where it is shown):
    - the windows: dollar volume, daily range and share volume averaged over 20 sessions; strength windows of 21, 63,
      126 and 189 sessions; strength = the percentile of the return over the window across the stock list
    - "three-year earnings growth": trailing-four-quarter EPS now against three years earlier, as a yearly rate
    - growth on a negative or zero base is not read (no percentage exists)
    - "a bigger step than the last": the latest quarter's year-on-year growth above the quarter before's, for both
      sales and earnings, and both growing (a shrinking business that shrinks less is not "growth speeding up")
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

AQ = Path(__file__).resolve().parent.parent

# his numbers (PB 234-239, 246-250)
G_EPS_Q, G_EPS_3Y, G_SALES_Q = 25.0, 25.0, 25.0
G_RS_6M, G_NEAR_HIGH, G_VOL, G_PRICE = 80.0, 15.0, 100_000, 10.0
T_DV, T_ADR, T_PRICE, T_RS = 50e6, 3.5, 3.0, 90.0
# ours (his text gives none)
AVG_BARS = 20
RS_WINDOWS = {"1m": 21, "3m": 63, "6m": 126, "9m": 189}


def strength(C: pd.DataFrame) -> dict[str, pd.Series]:
    """{window: percentile 0-100 of the return over the window, on the last row}, across the columns of C."""
    out = {}
    for k, n in RS_WINDOWS.items():
        if len(C) > n:
            out[k] = ((C.iloc[-1] / C.iloc[-1 - n] - 1).rank(pct=True) * 100)
    return out


def top_gainers(C, H, L, V, rs: dict) -> dict[str, list[str]]:
    """{ticker: [windows over 90]} for the names his top-gainers scan keeps at the last close."""
    dv = (C * V).tail(AVG_BARS).mean()
    adr = ((H / L - 1) * 100).tail(AVG_BARS).mean()
    last = C.iloc[-1]
    base = (last > T_PRICE) & (dv > T_DV) & (adr > T_ADR)
    out = {}
    for t in base[base].index:
        w = [k for k, s in rs.items() if np.isfinite(s.get(t, np.nan)) and s[t] > T_RS]
        if w:
            out[t] = w
    return out


def _yoy(x: list, i: int):
    if i + 4 >= len(x) or x[i] is None or x[i + 4] is None or x[i + 4] <= 0:
        return None
    return (x[i] / x[i + 4] - 1) * 100


def earnings_read(rec: dict | None, session: date) -> dict | None:
    """Point-in-time growth readings from one cache record; None when there is no record or too few quarters."""
    if not rec:
        return None
    q = [r for r in rec.get("income") or [] if r.get("date") and (r.get("filingDate") or r["date"])[:10] <= session.isoformat()]
    q.sort(key=lambda r: r["date"], reverse=True)
    if len(q) < 6:
        return None
    eps = [r.get("eps") for r in q]
    rev = [r.get("revenue") for r in q]
    e0, e1, s0, s1 = _yoy(eps, 0), _yoy(eps, 1), _yoy(rev, 0), _yoy(rev, 1)
    e3 = None
    if len(eps) >= 16 and all(x is not None for x in eps[:16]):
        a, b = sum(eps[:4]), sum(eps[12:16])
        if a > 0 and b > 0:
            e3 = ((a / b) ** (1 / 3) - 1) * 100
    accel = None if None in (e0, e1, s0, s1) else bool(e0 > e1 and s0 > s1 and e0 > 0 and s0 > 0)
    return {"quarter": q[0]["date"], "eps_q": None if e0 is None else round(e0, 1), "eps_q_prev": None if e1 is None else round(e1, 1),
            "sales_q": None if s0 is None else round(s0, 1), "sales_q_prev": None if s1 is None else round(s1, 1),
            "eps_3y": None if e3 is None else round(e3, 1), "accelerating": accel}


def growth_scan(C, H, V, rs: dict, reads: dict) -> list[str]:
    """Names his growth scan keeps at the last close (needs an earnings read)."""
    last = C.iloc[-1]
    hi52 = H.tail(252).max()
    vol = V.tail(AVG_BARS).mean()
    r6 = rs.get("6m", pd.Series(dtype=float))
    out = []
    for t, g in reads.items():
        if not g or t not in last.index:
            continue
        ok = (g["eps_q"] is not None and g["eps_q"] > G_EPS_Q and g["eps_3y"] is not None and g["eps_3y"] > G_EPS_3Y
              and g["sales_q"] is not None and g["sales_q"] > G_SALES_Q and r6.get(t, 0) > G_RS_6M
              and last[t] >= hi52[t] * (1 - G_NEAR_HIGH / 100) and vol[t] > G_VOL and last[t] > G_PRICE)
        if ok:
            out.append(t)
    return sorted(out)


def load_reads(tickers, session: date) -> tuple[dict, dict]:
    """({ticker: earnings_read or None}, status) from the TrendScan cache, never pulling. LOUD when thin."""
    sys.path.insert(0, str(AQ / "chart_scans"))
    try:
        import fundamentals as F  # noqa: PLC0415
        recs, st = F.load(list(tickers), refresh=False, log=lambda *_: None)
    except Exception as e:  # noqa: BLE001
        return {}, {"status": "UNAVAILABLE", "reason": f"the fundamentals cache could not be read ({type(e).__name__}: {e}); "
                                                      "growth scan and earnings read unavailable"}
    reads = {t: earnings_read(recs.get(t), session) for t in tickers}
    n = sum(1 for v in reads.values() if v)
    ages = [r.get("fetched") for r in recs.values() if r.get("fetched")]
    st = {"status": "OK" if n >= 0.8 * len(tickers) else ("PARTIAL" if n else "UNAVAILABLE"), "read": n, "of": len(tickers),
          "oldest_pull": min(ages) if ages else None, "newest_pull": max(ages) if ages else None,
          "source": "TrendScan fundamentals cache (FMP quarterly income statements), refreshed by the weekly TrendScan run"}
    if st["status"] != "OK":
        st["reason"] = (f"earnings read for {n} of {len(tickers)} stocks: the growth scan and the earnings route to the catalyst "
                        "miss the rest (run the TrendScan to refresh the cache)")
    return reads, st


if __name__ == "__main__":
    print(json.dumps(earnings_read(json.loads((AQ / "data/fund_cache" / f"{sys.argv[1]}.json").read_text()), date.today()), indent=1))
