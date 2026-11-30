"""How the market backdrop changes each AQEv2 set-up's odds (desk research for Top picks).

    python aqev2/daily_scan/research/backdrop_odds.py      (repo root; ~10 minutes)

Uses the AQEv2 feed (aqev2/data/panel_daily.parquet) and the scan's own indicator and set-up code
(aqev2/daily_scan/scan.py). Same measure as the scan's ladder: from the next day's open, did the stock trade 15% higher /
10% lower at some point in the next 20 sessions. Plus the average 20-session result against SPY.

Market backdrop, read from breadth across the AQEv2 universe on the scan day (review evidence, 21-30 Nov 2026):
  washout       fewer than 30% of stocks above their 40-day line, or under 25% above their 50-day at any
                point in the last 10 sessions (the review's strongest market tell)
  constructive  SPY above its 200-day line AND at least 50% of stocks above their 50-day line
                (the review's market filter for the momentum-high system)
  mixed         anything else

Set-up groups are the scan's families without the AQE-field removals or the divergence grade, which need
per-day AQE fields; the page applies each group's backdrop SHIFT to the frozen ladder odds of a rank.
Writes aqev2/daily_scan/pack/backdrop_odds.json. Limits: about 3 years of signals (the feed starts late 2022 and
the set-ups need a year of history); today's stock list, so every row is flattered a little.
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
from picks import breadth_states  # noqa: E402

OUT = HERE / "pack" / "backdrop_odds.json"
GROUPS = {  # group -> ladder ranks it covers
    "Flush": [1, 2, 6], "Retrace Ready": [3, 4, 7], "Momentum high Money flow": [5], "Momentum high Ready": [8],
    "Coil": [9], "Retrace Building": [10], "Momentum high Watch and Building": [11, 12]}


def main():
    P = pd.read_parquet(scan.PANEL)
    P["date"] = pd.to_datetime(P["date"]).astype("datetime64[ns]")
    uni = json.loads(scan.UNIVERSE.read_text(encoding="utf-8"))["tickers"]
    spy = P[P["ticker"] == "SPY"].set_index("date")["close"].astype(float)
    bars = P[P["ticker"].isin(set(uni))].copy()
    prof = pd.DataFrame({"ticker": list(uni), "industry": [v.get("industry") for v in uni.values()]})
    ind = scan.indicators(bars, prof)
    ind = pd.concat([ind, scan.setups(ind)], axis=1)
    b = breadth_states(ind, spy)
    g = ind.groupby("ticker", sort=False)
    o1 = g["open"].shift(-1)
    fh = pd.concat([g["high"].shift(-k) for k in range(1, 21)], axis=1)
    fl = pd.concat([g["low"].shift(-k) for k in range(1, 21)], axis=1)
    ind["done"] = fh.notna().all(axis=1)
    ind["up"] = fh.max(axis=1) >= 1.15 * o1
    ind["dn"] = fl.min(axis=1) <= 0.90 * o1
    so, sc = ind["date"].map(spy.sort_index().shift(-1)), ind["date"].map(spy.sort_index().shift(-20))
    ind["ex"] = ((g["close"].shift(-20) / o1 - 1) - (sc / so - 1)) * 100
    ind = ind.merge(b[["state"]], left_on="date", right_index=True, how="inner")
    ind = ind[ind["done"]]
    fam = {"Flush": ind.F1, "Retrace Ready": ind.R2, "Momentum high Money flow": ind.M3,
           "Momentum high Ready": ind.M2 & ~ind.M3, "Coil": ind.C0, "Retrace Building": ind.R1 & ~ind.R2,
           "Momentum high Watch and Building": ind.M0 & ~ind.M2 & ~ind.M3, "Any stock that moves enough": ind.mover}
    groups = {}
    for k, m in fam.items():
        d = ind[m]
        allr = {"cases": int(len(d)), "rise15": round(d.up.mean() * 100), "drop10": round(d.dn.mean() * 100),
                "vs_spy": round(float(d.ex.mean()), 1)}
        st = {}
        for s, e in d.groupby("state"):
            yrs = e.groupby(e.date.dt.year).agg(n=("up", "size"), up=("up", "mean"), dn=("dn", "mean"))
            yrs = yrs[yrs.n >= 20]
            gap_all = d.up.mean() - d.dn.mean()
            same = int(((yrs.up - yrs.dn - gap_all) * np.sign((e.up.mean() - e.dn.mean()) - gap_all) > 0).sum())
            st[s] = {"cases": int(len(e)), "rise15": round(e.up.mean() * 100), "drop10": round(e.dn.mean() * 100),
                     "vs_spy": round(float(e.ex.mean()), 1), "years": int(len(yrs)), "years_same_way": same,
                     "rise_shift": round(e.up.mean() * 100) - allr["rise15"], "drop_shift": round(e.dn.mean() * 100) - allr["drop10"]}
        groups[k] = {"ranks": GROUPS.get(k, []), "all": allr, "by_backdrop": st}
    doc = {"built_at": datetime.now(ZoneInfo("Asia/Singapore")).strftime("%Y-%m-%d %H:%M SGT"),
           "window": f"{ind.date.min().date()} to {ind.date.max().date()}",
           "days": {k: int(v) for k, v in b.loc[b.index.isin(ind.date.unique()), "state"].value_counts().items()},
           "measure": "From the next open: traded 15% higher / 10% lower at some point within 20 sessions; vs_spy = average 20-session result minus SPY, in points.",
           "backdrop_rules": {"washout": "Fewer than 30% of stocks above their 40-day line, or under 25% above their 50-day at any point in the last 10 sessions",
                              "constructive": "SPY above its 200-day line and at least 50% of stocks above their 50-day line",
                              "mixed": "Anything else"},
           "groups": groups}
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    for k, v in groups.items():
        print(k, v["all"], {s: (x["rise15"], x["drop10"], x["vs_spy"], f'{x["years_same_way"]}/{x["years"]}', x["cases"]) for s, x in v["by_backdrop"].items()})


if __name__ == "__main__":
    main()
