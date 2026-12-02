"""Normal-luck ranges for the live track record, measured on our own history (PM 2 Dec: the verdict is a FLAG, NOT A GATE).

    python aqev2/daily_scan/research/track_ranges.py      (repo root; about a minute: replays the set-ups over history)

Why: resampling single scan days gave a 90% range that held the other half of history only 29% of the time, because
consecutive scan days share one market regime. So the range is built from RUNS of consecutive scan days: for each set-up
group and each run length (5 to 60 scan days), every run in history gives one pooled rate; its deviation from the group's
overall rate is recorded, and the middle 90% of those deviations is the normal swing for a live record of that length.
track.py adds the swing to the ladder's frozen percentage for the rank. Also checks the method (split history in two
halves: swing from one half, how often the other half's runs fall inside; target about 90%).
Writes aqev2/daily_scan/pack/track_ranges.json.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import scan  # noqa: E402

OUT = HERE / "pack" / "track_ranges.json"
LENGTHS = (5, 8, 10, 15, 20, 30, 40, 60)
GROUP_RANKS = {"Flush": [1, 2, 6], "Retrace Ready": [3, 4, 7], "Momentum high Money flow": [5], "Momentum high Ready": [8],
               "Coil": [9], "Retrace Building": [10], "Momentum high Watch and Building": [11, 12]}


def cases():
    P = pd.read_parquet(scan.PANEL)
    P["date"] = pd.to_datetime(P["date"]).astype("datetime64[ns]")
    uni = json.loads(scan.UNIVERSE.read_text(encoding="utf-8"))["tickers"]
    bars = P[P["ticker"].isin(set(uni))].copy()
    prof = pd.DataFrame({"ticker": list(uni), "industry": [v.get("industry") for v in uni.values()]})
    ind = scan.indicators(bars, prof)
    ind = pd.concat([ind, scan.setups(ind)], axis=1)
    g = ind.groupby("ticker", sort=False)
    o1 = g["open"].shift(-1)
    fh = pd.concat([g["high"].shift(-k) for k in range(1, 21)], axis=1)
    fl = pd.concat([g["low"].shift(-k) for k in range(1, 21)], axis=1)
    ok = fh.notna().all(axis=1)
    ind = ind[ok].copy()
    ind["up"] = (fh[ok].max(axis=1) >= 1.15 * o1[ok]).astype(int)
    ind["dn"] = (fl[ok].min(axis=1) <= 0.90 * o1[ok]).astype(int)
    fam = {"Flush": ind.F1, "Retrace Ready": ind.R2, "Momentum high Money flow": ind.M3,
           "Momentum high Ready": ind.M2 & ~ind.M3, "Coil": ind.C0, "Retrace Building": ind.R1 & ~ind.R2,
           "Momentum high Watch and Building": ind.M0 & ~ind.M2 & ~ind.M3}
    fam["All set-ups"] = np.logical_or.reduce([m.to_numpy() for m in fam.values()])
    return ind, fam


def run_rates(d: pd.DataFrame, col: str, k: int) -> np.ndarray:
    """Pooled rate (%) over every run of k consecutive scan days on which the group had cases."""
    by = d.groupby("date")[col].agg(["sum", "size"]).sort_index()
    s, n = by["sum"].to_numpy(float), by["size"].to_numpy(float)
    if len(s) < k:
        return np.array([])
    cs, cn = np.concatenate([[0], np.cumsum(s)]), np.concatenate([[0], np.cumsum(n)])
    return (cs[k:] - cs[:-k]) / (cn[k:] - cn[:-k]) * 100


def swing(d, col, k):
    r = run_rates(d, col, k)
    if len(r) < 20:
        return None
    base = d[col].mean() * 100
    lo, hi = np.quantile(r - base, [0.05, 0.95])
    return [round(float(lo), 1), round(float(hi), 1), int(len(r))]


def main():
    ind, fam = cases()
    groups = {}
    for name, m in fam.items():
        d = ind[np.asarray(m)]
        groups[name] = {"ranks": GROUP_RANKS.get(name, []), "cases": int(len(d)),
                        "rise15": round(d.up.mean() * 100, 1), "drop10": round(d.dn.mean() * 100, 1),
                        "swing": {col: {str(k): swing(d, col, k) for k in LENGTHS} for col in ("up", "dn")}}
    # check: swing from one half, the other half's runs inside about 90% of the time?
    dates = np.sort(ind["date"].unique())
    cut = dates[len(dates) // 2]
    inside = total = 0
    detail = []
    for name, m in fam.items():
        d = ind[np.asarray(m)]
        for col in ("up", "dn"):
            for A, B in ((d[d.date < cut], d[d.date >= cut]), (d[d.date >= cut], d[d.date < cut])):
                for k in (10, 20):
                    sw = swing(A, col, k)
                    rb = run_rates(B, col, k)
                    if sw is None or len(rb) < 20:
                        continue
                    lo, hi = A[col].mean() * 100 + sw[0], A[col].mean() * 100 + sw[1]
                    c = int(((rb >= lo) & (rb <= hi)).sum())
                    inside += c
                    total += len(rb)
                    detail.append([name, col, k, round(c / len(rb) * 100), len(rb)])
    doc = {"built_at": datetime.now(ZoneInfo("Asia/Singapore")).strftime("%Y-%m-%d %H:%M SGT"),
           "window": f"{pd.Timestamp(dates[0]).date()} to {pd.Timestamp(dates[-1]).date()}",
           "method": ("Middle 90% of the deviation of a run of k consecutive scan days' pooled rate from the group's overall "
                      "rate; replayed set-up groups (no AQE-field removals), same measure as the ladder."),
           "check": {"inside_pct": round(inside / total * 100, 1), "runs": total, "detail": detail,
                     "what": "Swing from one half of history; share of the other half's 10- and 20-day runs inside it."},
           "groups": groups}
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(f"wrote {OUT.name}: the other half's runs fell inside the range {doc['check']['inside_pct']}% of the time ({total} runs)")
    for r in detail:
        print("  ", r)


if __name__ == "__main__":
    main()
