"""The live Daily Scan's rank for every stock on each funnel night, from scan.py's own functions (indicators, setups, aqe_fields, readings, assign), in run()'s order.
python3 scan_nights.py RAW FN [only this date]   -> FN/scan/<night>.json {ticker: rank}. Reads only bars up to that night's close."""
import json, sys, warnings
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
import lists as LS
N = LS.N; import scan as SN  # noqa: E402
G = {}
def one(day):
    f = G["out"] / f"{day.date()}.json"
    if f.exists(): return
    P, cal = G["P"], G["cal"]; first = cal[max(0, cal.get_loc(day) - LS.KEEP)]; p = P[(P.date >= first) & (P.date <= day)]; last = p[p.date == day]; T = [t for t in last.ticker[last.ok] if t in G["uni"]]
    bars = p[p.ticker.isin(set(T))][["date", "ticker", "open", "high", "low", "close", "volume"]].copy(); spy = G["spy"]; spy = spy[spy.index <= day]
    ind = SN.indicators(bars, pd.DataFrame({"ticker": T, "industry": [G["uni"][t].get("industry") for t in T]})); ind = pd.concat([ind, SN.setups(ind)], axis=1); d = ind[ind.date == day].reset_index(drop=True)
    d = d.merge(SN.aqe_fields(bars, spy, d.loc[d.mover, "ticker"].tolist(), day), on="ticker", how="left")
    for k in ("rs_spy_score_v2", "accum_score_v2", "fip_quality_v2"): d[k + "_rank"] = pd.Series(np.where(d.mover, pd.to_numeric(d.get(k), errors="coerce"), np.nan)).rank(pct=True).to_numpy()
    c = d[d[["R1", "M0", "C0", "F1"]].any(axis=1)].copy(); c = c.merge(SN.readings(bars, c.ticker.tolist(), day), on="ticker", how="left"); r = {t: SN.assign(x)[0] for t, x in zip(c.ticker, c.to_dict("records"))}
    f.write_text(json.dumps({t: k for t, k in r.items() if k}))
if __name__ == "__main__":
    raw, FN = sys.argv[1], Path(sys.argv[2]); only = sys.argv[3] if len(sys.argv) > 3 else None; G["out"] = FN / ("scan_check" if only else "scan"); G["out"].mkdir(exist_ok=True)
    names = json.loads((Path(raw) / "rawnames.json").read_text()); L = json.loads((Path(raw) / "list.json").read_text()); U = json.loads((N.AQ / "data/universe.json").read_text())["tickers"]
    with Pool(4) as p: x = [d for d in p.map(LS.load, [(raw, t) for t in names], chunksize=32) if d is not None]
    G["P"] = pd.concat(x, ignore_index=True); del x; G["uni"] = {t: U[t] if t in U else (L.get(t) or {}) for t in names}
    s = pd.concat([pd.read_parquet(N.AQ / f"data/panel_{k}.parquet", filters=[("ticker", "==", "SPY")]) for k in ("deep", "daily")]); s["date"] = pd.to_datetime(s["date"]).astype("datetime64[ns]"); G["spy"] = s.drop_duplicates("date", keep="last").set_index("date").sort_index()["close"].astype(float)
    G["cal"] = G["spy"].index; nights = [pd.Timestamp(only)] if only else [pd.Timestamp(f.stem) for f in sorted((FN / "off").glob("*.json"))]
    with Pool(4, maxtasksperchild=8) as p: list(p.imap_unordered(one, nights))
    print("nights", len(list(G["out"].glob("*.json"))))
