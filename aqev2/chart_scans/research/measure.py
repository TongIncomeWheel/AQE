"""AQEv2 Chart scans -- measure every scan on our own price history -> aqev2/chart_scans/odds.json.

    python aqev2/chart_scans/research/measure.py        (repo root; ~15 minutes on 4 cores)

Replays the engine's scan functions at the last session of every week (point in time: nothing after that day is
read), then follows each hit from the NEXT open: did it reach +15% (a high at 1.15x the entry) and did it reach
-10% (a low at 0.90x) within 60 trading days (and within 20, for comparison with the Daily Scan ladder).
The base rate is every stock on the stock list on the same dates. Verdict per scan, on the 60-day numbers:
out of 100 picks, (hit +15% before -10%) minus (hit -10% first), against the same for a random stock, year by year (a year counts with 13+
measured weeks and 15+ cases):
  held  = better than the base in every year (and at least 2 years)
  none = within 2 points overall (checked first);   worse = worse in every year;   mixed = otherwise;   few = under 40 cases.
Run once a year (with the Daily Scan's re-measure); never re-run to chase a better number.
"""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
CS = HERE.parent
AQ = CS.parent
sys.path.insert(0, str(CS))
sys.path.insert(1, str(AQ))
import spec as S  # noqa: E402
import engine as EN  # noqa: E402

G = {}


def _init():
    import run as RN
    import fundamentals as FU
    uni, bars, spy = RN.load_panel()
    rs, q = EN.strength_panels(bars[["ticker", "date", "close"]])
    fund, _ = FU.load(sorted(uni), refresh=False, log=lambda *a: None)
    G.update(bars=bars, spy=spy, rs=rs, q=q, fund=fund, groups=dict(list(bars.groupby("ticker", sort=False))))


def _one(tk):
    import pandas as pd
    df = G["groups"][tk].dropna(subset=["close"]).reset_index(drop=True)
    if len(df) < 300:
        return tk, [], []
    d = df["date"]
    rs, q = G["rs"], G["q"]
    T = EN.Ctx(tk, df, G["spy"].reindex(d).to_numpy(float), rs[tk].reindex(d).to_numpy(float),
               q[tk].reindex(d).to_numpy(float), G["fund"].get(tk), live_last_partial=False)
    base, hits = [], []
    for w in range(len(T.wend)):
        t = int(T.wend[w])
        if t < 260 or t + 1 + S.HORIZON_SHORT >= T.n or T.c[t] < S.MIN_PRICE:
            continue
        e = T.o[t + 1]
        if not np.isfinite(e) or e <= 0:
            continue
        out = {}
        for H in (S.HORIZON_SHORT, S.HORIZON):
            if t + H >= T.n:
                out[H] = None
                continue
            hh, ll = T.h[t + 1:t + 1 + H], T.l[t + 1:t + 1 + H]
            up, dn = hh >= e * (1 + S.RISE), ll <= e * (1 - S.DROP)
            iu = int(np.argmax(up)) if up.any() else None
            idn = int(np.argmax(dn)) if dn.any() else None
            # which came first: the +15% target or the -10% stop (both on one day counts as the stop: conservative)
            first = 0 if iu is None and idn is None else (1 if idn is None or (iu is not None and iu < idn) else -1)
            out[H] = (bool(up.any()), bool(dn.any()), first)
        yr = pd.Timestamp(T.date[t]).year
        base.append((yr, out[S.HORIZON_SHORT], out[S.HORIZON]))
        for k, f in EN.FUNCS.items():
            if k in ("value_low", "revenue_accel") and T.q is None:
                continue
            try:
                h = f(T, t, w, need_estimate=False) if k == "value_low" else f(T, t, w)
            except Exception:  # noqa: BLE001
                continue
            ds = str(pd.Timestamp(T.date[t]).date())
            if h:
                hits.append((k, yr, out[S.HORIZON_SHORT], out[S.HORIZON], ds, tk))
                for sub in h.get("sub") or []:
                    hits.append((f"{k}:{sub}", yr, out[S.HORIZON_SHORT], out[S.HORIZON], ds, tk))
            for arg, val, lab in S.VARIANTS.get(k, []):  # alternative look-backs: measured, never used live
                try:
                    hv = f(T, t, w, **{arg: val})
                except Exception:  # noqa: BLE001
                    hv = None
                if hv:
                    hits.append((f"{k}@{lab}", yr, out[S.HORIZON_SHORT], out[S.HORIZON], ds, tk))
    return tk, base, hits


def _agg(rows):
    """rows: (yr, o20, o60). Returns overall and per-year chance of +15% / -10% (percent)."""
    def cell(rr):
        r20 = [x[1] for x in rr if x[1] is not None]
        r60 = [x[2] for x in rr if x[2] is not None]
        m = lambda L, i: round(100 * float(np.mean([z[i] for z in L])), 1) if L else None
        f = lambda L, v: round(100 * float(np.mean([z[2] == v for z in L])), 1) if L else None
        return {"n": len(rr), "n60": len(r60), "rise": m(r60, 0), "drop": m(r60, 1), "rise20": m(r20, 0), "drop20": m(r20, 1),
                "up_first": f(r60, 1), "down_first": f(r60, -1), "neither": f(r60, 0),
                "up_first20": f(r20, 1), "down_first20": f(r20, -1), "neither20": f(r20, 0)}
    by = defaultdict(list)
    for x in rows:
        by[x[0]].append(x)
    return cell(rows), {str(y): cell(v) for y, v in sorted(by.items())}


def verdict(o, oy, base, basey, full_years):
    if o["n60"] < 40 or o["rise"] is None:
        return "few", None
    g = lambda c: c["up_first"] - c["down_first"]
    edge = g(o) - g(base)
    ys = [(y, g(c) - g(basey[y])) for y, c in oy.items()
          if c["n60"] >= 15 and c["rise"] is not None and y in basey and basey[y]["rise"] is not None and y in full_years]
    if len(ys) < 2:
        return "few", round(edge, 1)
    if abs(edge) < 2:
        return "none", round(edge, 1)  # under 2 points either way is noise, whatever the years say
    if all(e > 0 for _, e in ys):
        return "held", round(edge, 1)
    if all(e < 0 for _, e in ys):
        return "worse", round(edge, 1)
    return "mixed", round(edge, 1)


def main():
    t0 = time.time()
    import run as RN
    uni, bars, _ = RN.load_panel()
    tickers = sorted(bars["ticker"].unique())
    base, hits = [], []
    with Pool(4, initializer=_init) as pool:
        for i, (tk, b, h) in enumerate(pool.imap_unordered(_one, tickers, chunksize=8)):
            base += b
            hits += h
            if (i + 1) % 250 == 0:
                print(f"  measured {i + 1} of {len(tickers)} stocks ({time.time() - t0:.0f}s)", flush=True)
    B, By = _agg(base)
    wk = defaultdict(set)
    for k, yr, o20, o60, d, tk in hits:
        wk[str(yr)].add(d)
    full_years = {y for y, ds in wk.items() if len(ds) >= 13}
    groups = defaultdict(list)
    for k, yr, o20, o60, d, tk in hits:
        groups[k].append((yr, o20, o60))
    scans = {}
    for k, rows in groups.items():
        o, oy = _agg(rows)
        v, edge = verdict(o, oy, B, By, full_years)
        scans[k] = {**o, "by_year": oy, "verdict": v, "edge_pts": edge}
    for k in EN.FUNCS:
        scans.setdefault(k, {"n": 0, "n60": 0, "verdict": "few", "edge_pts": None, "by_year": {}})
    dates = sorted({d for _, _, _, _, d, _ in hits})
    doc = {"measured_at": datetime.now().strftime("%Y-%m-%d"), "horizon": S.HORIZON, "horizon_short": S.HORIZON_SHORT,
           "rise": S.RISE, "drop": S.DROP, "window": f"{dates[0]} to {dates[-1]}" if dates else None,
           "dates": len(dates), "cases": len(base), "years_judged": sorted(full_years), "base": {**B, "by_year": By}, "scans": scans,
           "method": __doc__.strip().splitlines()[2:10], "seconds": round(time.time() - t0)}
    (CS / "odds.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"base: {B}")
    for k, v in sorted(scans.items()):
        print(f"  {k:28s} n={v['n']:6d}  +15%={v.get('rise')}  -10%={v.get('drop')}  edge={v['edge_pts']}  {v['verdict']}")
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
