"""The test in PLAN.md.   python3 run_test.py build A|B WORK [RAW]   (rows per stock-day, cached)   |   python3 run_test.py report WORK A|B
Uses the live scan's own code (indicators, setups, assign, AQE fields, divergence, 30-week slope); nothing here re-implements a scan rule."""
import json, re, sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
AQ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(AQ), str(AQ / "daily_scan")]
import scan as SC, aqe_fields as F, scan_spec as SP  # noqa: E402
START, END, HOLD, COST = pd.Timestamp("2021-01-04"), pd.Timestamp("2026-12-22"), 20, 0.001
G = {}
BADNAME = re.compile(r"\b(warrants?|units?|rights?|preferred|notes?|debentures?)\b", re.I)

def frame(j, t):
    d = pd.DataFrame(j, columns=["date", "open", "high", "low", "close", "volume"]); d["date"] = pd.to_datetime(d["date"]).astype("datetime64[ns]")
    d = d[(d.date <= END) & (d.date.dt.dayofweek < 5)].dropna(subset=["close"]).drop_duplicates("date").sort_values("date").reset_index(drop=True); d.insert(0, "ticker", t)
    return d[(d[["open", "high", "low", "close"]] > 0).all(axis=1)].reset_index(drop=True)

def exits(P, m21, e, rg):
    """Three exits on a 2-range stop. P = o,h,l,c arrays (cases x 20). -> returns in % after cost."""
    o, h, l, c = P; out = {}
    for nm in ("stop", "cond", "live"):
        st = e - 2 * rg; risk = 2 * rg; live = np.isfinite(e); x = np.full(len(e), np.nan); on = np.zeros(len(e), bool); last = e.copy()
        for t in range(HOLD):
            have = live & np.isfinite(c[:, t]); hit = have & (l[:, t] <= st)
            x[hit] = np.minimum(o[:, t], st)[hit]; live &= ~hit; have &= ~hit
            under = c[:, t] < m21[:, t]
            if nm == "cond": g = have & under
            elif nm == "live": g = have & on & under
            else: g = np.zeros(len(e), bool)
            x[g] = c[g, t]; live &= ~g; have &= ~g; last[have] = c[have, t]
            if nm != "stop":
                st = np.where(have & (c[:, t] >= e + risk), np.maximum(st, e), st)
                on |= have & (c[:, t] >= e + 2 * risk)
        x[live] = last[live]; out[nm] = (x / e - 1 - COST) * 100
    return out

def one(t):
    d = G["get"](t)
    if d is None or len(d) < 260: return None
    cal, spy = G["cal"], G["spy"]
    try: p = SC.indicators(d.copy(), pd.DataFrame({"ticker": [t], "industry": ["NA"]}))   # industry rank feeds ranks 8 and 11 only
    except Exception as ex: return ("ERR", t, repr(ex)[:80])
    p = pd.concat([p, SC.setups(p)], axis=1).reset_index(drop=True)
    want = p["mover"] & (p["date"] >= START)
    cap = G["cap"](t)
    if cap is not None: p["cap"] = pd.merge_asof(p[["date"]], cap, on="date", tolerance=pd.Timedelta(days=7))["cap"].to_numpy(); want &= ~(p["cap"] < 2e9)
    else: p["cap"] = np.nan
    ix = np.flatnonzero(want)
    if not len(ix): return None
    c = p["close"].astype(float)
    r = p.loc[ix, ["ticker", "date", "atr", "close", "F1", "F2", "R2", "R3", "M3", "cap"]].copy()
    sig = (p["R2"] | p["M3"]).to_numpy(); r["fresh"] = (sig & ~np.r_[False, sig[:-1]])[ix]
    r["rs"] = F.rs_spy_score_v2(c, p["date"].map(spy).astype(float)).to_numpy()[ix]
    r["accum"] = F.accum_score_v2(p["high"].astype(float), p["low"].astype(float), c, p["volume"].astype(float)).to_numpy()[ix]
    r["fip"] = F.fip_quality_v2(c).to_numpy()[ix]
    r["div"] = np.nan; r["slope"] = np.nan
    for i in ix[(p.loc[ix, ["F1", "R2", "M3"]].any(axis=1)).to_numpy()]:
        v = F.div_bull_count(d.iloc[max(0, i - 399):i + 1]); r.loc[i, "div"] = np.nan if v is None else v
        if p.at[i, "M3"]:
            v = F.slope_30wk(d.iloc[:i + 1], p.at[i, "date"]); r.loc[i, "slope"] = np.nan if v is None else v
    # forward path on the market calendar: a stock that stops trading leaves gaps after its last bar
    q = p.set_index("date")[["open", "high", "low", "close"]].astype(float); q["m21"] = c.rolling(21).mean().to_numpy(); q = q.reindex(cal)
    a = q.to_numpy(); k = cal.get_indexer(r["date"]); pad = np.vstack([a, np.full((HOLD + 1, 5), np.nan)])
    idx = k[:, None] + np.arange(1, HOLD + 1); X = pad[idx]
    r["full"] = k + HOLD < len(cal); e = X[:, 0, 0]; r["entry"] = e
    cl = X[:, :, 3]; lastp = pd.DataFrame(cl).ffill(axis=1).to_numpy()[:, -1]; r["ret"] = (lastp / e - 1 - COST) * 100
    r["ended"] = p["date"].iloc[-1] < END - pd.Timedelta(days=10); r["ended"] &= np.isnan(cl[:, -1])
    prev = np.concatenate([a[k][:, 3:4], cl[:, :-1]], axis=1); gap = X[:, :, 0] / prev - 1
    r["bad"] = ((gap > 3) | (gap < -.9)).any(axis=1)
    r["under21"] = (r["close"].to_numpy() < pad[k][:, 4])
    sp = (e - 2 * r["atr"].to_numpy(float))[:, None]; far = np.full(len(r), 99)
    fst = lambda m: np.where(m.any(1), m.argmax(1), far)
    r["hit15"] = np.where(np.isfinite(e), (fst(X[:, :, 1] >= 1.15 * e[:, None]) < fst(X[:, :, 2] <= sp)) * 100.0, np.nan)
    for nm, v in exits([X[:, :, i] for i in range(4)], X[:, :, 4], e, r["atr"].to_numpy(float)).items(): r["x_" + nm] = v
    return r

def build(which, work, raw=None):
    pan = pd.read_parquet(AQ / "data/panel_daily.parquet"); pan["date"] = pd.to_datetime(pan["date"]).astype("datetime64[ns]")
    dp = pd.read_parquet(AQ / "data/panel_deep.parquet"); dp["date"] = pd.to_datetime(dp["date"]).astype("datetime64[ns]")
    dp = dp[dp["date"] < dp["ticker"].map(pan.groupby("ticker")["date"].min())]; pan = pd.concat([dp, pan])
    s = pan[pan.ticker == "SPY"].drop_duplicates("date").set_index("date")["close"].astype(float).sort_index(); s = s[s.index <= END]
    u = set(json.loads((AQ / "data/universe.json").read_text())["tickers"]); cw = pan[pan.ticker.isin(u)].drop_duplicates(["date", "ticker"], keep="last").pivot(index="date", columns="ticker", values="close").reindex(s.index)
    m50 = cw.rolling(50).mean(); br = (cw > m50).where(m50.notna()).mean(axis=1)
    ((s > s.rolling(200).mean()) & (br >= .5)).rename("healthy").rename_axis("date").reset_index().to_parquet(Path(work) / "healthy.parquet")
    G.update(cal=s.index, spy=s, cap=lambda t: None)
    if which == "A":
        uni = set(json.loads((AQ / "data/universe.json").read_text())["tickers"])
        by = {t: g[["date", "open", "high", "low", "close", "volume"]].to_numpy().tolist() for t, g in pan[pan.ticker.isin(uni)].groupby("ticker")}
        G["get"] = lambda t: frame(by[t], t); names = sorted(by)
    else:
        raw = Path(raw); names = json.loads((raw / "keep.json").read_text())
        rd = lambda k, t: json.loads((raw / k / f"{t.replace('/', '_')}.json").read_text())
        G["get"] = lambda t: frame(rd("prices", t), t)
        def cap(t):
            z = pd.DataFrame(rd("caps", t), columns=["date", "cap"]); z["date"] = pd.to_datetime(z["date"]).astype("datetime64[ns]"); z["cap"] = z["cap"].astype(float)
            return z.dropna().drop_duplicates("date").sort_values("date").reset_index(drop=True)
        G["cap"] = cap
    with Pool(4) as pool: res = pool.map(one, names, chunksize=8)
    err = [x for x in res if isinstance(x, tuple)]; df = pd.concat([x for x in res if isinstance(x, pd.DataFrame)], ignore_index=True)
    print(which, "names", len(names), "errors", len(err), err[:3], "stock-days", len(df)); df.to_parquet(Path(work) / f"rows_{which}.parquet")

def rank(d):
    g = d.groupby("date")
    d["rs_spy_score_v2_rank"], d["accum_score_v2_rank"], d["fip_quality_v2_rank"] = (g[k].rank(pct=True) for k in ("rs", "accum", "fip"))
    d["rank"] = 0; d["bull_div_count"], d["slope_30wk"] = d["div"], d["slope"]
    for k in ("M2", "C0", "R1", "M1", "M0"): d[k] = False
    k = d.index[d[["F1", "R2", "M3"]].any(axis=1)]
    d.loc[k, "rank"] = [SC.assign(x)[0] for x in d.loc[k].to_dict("records")]
    return d

def lead(d, sel, col, q=2000):
    x = d.loc[sel, ["date"]].assign(v=(d[col] - d["base_" + col])[sel]).dropna().groupby("date")["v"].agg(["mean", "size"])
    if len(x) < 5: return None
    Q = x.index.to_period("Q"); g = x.groupby(Q)["mean"].agg(["sum", "size"]).to_numpy(); y = x.groupby(x.index.year)["mean"].mean()
    p = np.random.default_rng(7).integers(0, len(g), (q, len(g))); b = g[p, 0].sum(1) / g[p, 1].sum(1)
    m = g[:, 0].sum() / g[:, 1].sum(); no = min((g[:, 0].sum() - g[i, 0]) / (g[:, 1].sum() - g[i, 1]) for i in range(len(g)))
    return dict(lead=round(m, 2), lo=round(np.percentile(b, 5), 2), hi=round(np.percentile(b, 95), 2), cases=int(x["size"].sum()), days=len(x), quarters=len(g), no_best_q=round(no, 2),
                years=" ".join(f"{k}:{v:+.1f}" for k, v in y.items()))

def report(work, which):
    d = pd.read_parquet(Path(work) / f"rows_{which}.parquet")
    print("stock-days", len(d), "| no market value", int(d["cap"].isna().sum()) if which == "B" else "n/a", "| scale fault", int((d.bad & ~d.ended).sum()), "| stopped trading in window", int((d.ended & d.full).sum()))
    if which == "B": d = d[d["cap"].notna()]
    d = rank(d.reset_index(drop=True)); d = d[d.full & d.entry.notna() & ~(d.bad & ~d.ended)].reset_index(drop=True)
    d["ret2"] = np.where(d.ended & (d.ret < -50), -100, d.ret)
    cols = ["ret", "ret2", "x_stop", "x_cond", "x_live", "hit15"]
    for c in cols: d["base_" + c] = d.groupby("date")[c].transform("mean")
    d["vb"] = np.digitize(d.atr / d.close * 100, [5, 7, 10]); gv = d.groupby(["date", "vb"]); nn = gv["ret"].transform("count")
    for c in cols:   # the average of the OTHER same-day movers in the same movement band
        d["m_" + c] = d[c]; d["base_m_" + c] = ((gv[c].transform("sum") - d[c]) / (nn - 1)).where(nn >= 4)
    full, simple = d["rank"].between(1, 7), d[["F1", "R2", "M3"]].any(axis=1)
    R = {"base mover, average %": {c: round(d.groupby("date")[c].mean().mean(), 2) for c in cols}}
    for nm, s in {"FULL Main": full, "simple Main": simple, "F1": d.F1, "R2": d.R2, "M3": d.M3, **{f"rank {i}": d["rank"] == i for i in range(1, 8)}}.items(): R[nm] = lead(d, s, "ret")
    R["FULL Main, big losers that ended = total loss"] = lead(d, full, "ret2")
    R["FULL Main 2021"] = lead(d, full & (d.date.dt.year == 2021), "ret"); R["simple 2021"] = lead(d, simple & (d.date.dt.year == 2021), "ret")
    for c in cols[2:5]: R[f"FULL Main, {c}"] = lead(d, full, c)
    for c in cols: R[f"FULL Main raw {c}"] = round(d[full].groupby("date")[c].mean().mean(), 2)
    R["under the 21-day line at entry %"] = {
        k: round(100 * float(d.under21[s].mean())) for k, s in {"sell-off": d["rank"].isin([1, 2, 6]), "retrace": d["rank"].isin([3, 4, 7]), "near high": d["rank"] == 5}.items()}
    d = d.merge(pd.read_parquet(Path(work) / "healthy.parquet"), on="date", how="left"); f1 = d.fresh; f2 = d.fresh & d["rank"].isin([3, 4, 5, 7])
    for nm, s in {"FRESH simple": f1, "FRESH full": f2, "FRESH pullback": f1 & d.R2, "FRESH near high": f1 & d.M3, "FRESH healthy market": f1 & d.healthy, "FRESH other market": f1 & ~d.healthy.astype(bool)}.items():
        R[nm + ", 2-range stop"] = lead(d, s, "x_stop"); z = d[s]
        R[nm + ", +15% before stop: signals / same-day movers"] = [round(z.hit15.mean(), 1), round(z.base_hit15.mean(), 1), len(z)]; R[nm + ", +15% lead"] = lead(d, s, "hit15")
    for nm, s in {"FULL Main": full, "simple Main": simple, "ranks 1,2,6 sell-off": d["rank"].isin([1, 2, 6]), "ranks 3,4,7 retrace": d["rank"].isin([3, 4, 7]), "rank 5 near high": d["rank"] == 5, "FRESH simple": f1, "FRESH pullback": f1 & d.R2, "FRESH near high": f1 & d.M3}.items():
        for c in ("ret", "x_stop", "x_live", "hit15"): R[f"SAME MOVEMENT {nm}, {c}"] = lead(d, s, "m_" + c)
    for g, s in {"sell-off": [1, 2, 6], "retrace": [3, 4, 7], "near high": [5]}.items():
        for c in cols[2:5]: R[f"{g}, {c}"] = lead(d, d["rank"].isin(s), c)
    Path(work, f"result_{which}.json").write_text(json.dumps(R, indent=1))
    for k, v in R.items(): print(f"{k:46s}", {a: (float(b) if isinstance(b, np.floating) else b) for a, b in v.items()} if isinstance(v, dict) else v)

if __name__ == "__main__":
    build(*sys.argv[2:]) if sys.argv[1] == "build" else report(*sys.argv[2:])
