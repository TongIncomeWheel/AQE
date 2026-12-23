"""Independent re-derivation of the figures on the PM's page "Where is our edge" (23 Dec 2026). A CHECK of published figures, not a test of a new rule.

    python3 aqev2/backtest/checks/edge_page_check.py --paper paper.json --status triggers_status.json --out FILE.json

Written from the page's own method note, not from its code. Needs panel_daily.parquet (feed.py) and panel_deep.parquet (deep_history.py).
Exits were named here before the first run; the page does not list its eight. Luck range = middle 90% of 2,000 re-draws of whole months.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np, pandas as pd

AQ = Path(__file__).resolve().parents[2]
ap = argparse.ArgumentParser()
for k in ("paper", "status", "out"): ap.add_argument("--" + k, required=True)
a = ap.parse_args()
END, COST, WIDTHS = pd.Timestamp("2026-12-22"), 0.001, (.1, .25, .5, .75, 1, 1.5, 2, 3)

p, d = (pd.read_parquet(AQ / "data" / f"panel_{k}.parquet") for k in ("daily", "deep"))
for x in (p, d): x["date"] = pd.to_datetime(x["date"]).astype("datetime64[ns]")
d = d[d["date"] < d["ticker"].map(p.groupby("ticker")["date"].min())]
p = pd.concat([d, p]).drop_duplicates(["ticker", "date"], keep="last")
p = p[p["date"] <= END]
uni = [t for t in json.loads((AQ / "data/universe.json").read_text())["tickers"]]
W = {k: p.pivot(index="date", columns="ticker", values=k).sort_index() for k in ("open", "high", "low", "close", "volume")}
cal = W["close"]["SPY"].dropna().index
W = {k: v.reindex(cal) for k, v in W.items()}
S = [t for t in uni if t in W["close"].columns]
O, H, L, C, V = (W[k][S] for k in ("open", "high", "low", "close", "volume"))
pc = C.shift()
tr = np.maximum(H - L, np.maximum((H - pc).abs(), (L - pc).abs()))
atr = tr.rolling(14, min_periods=14).mean()
ok = (C > 3) & ((C * V).rolling(20).mean() > 50e6) & (C > C.rolling(50).mean()) & (C > C.rolling(200).mean()) & (atr / C >= .035)
o, h, l, c, A = (x.to_numpy(float) for x in (O, H, L, C, atr))
sma21, ema21 = C.rolling(21).mean().to_numpy(), C.ewm(span=21, adjust=False).mean().to_numpy()
n = len(cal)
I, J = np.nonzero(ok.to_numpy() & (np.arange(n) >= 200)[:, None] & (np.arange(n) % 5 == 0)[:, None])

def paths(hz):
    k = I + hz < n
    i, j = I[k], J[k]
    idx = i[:, None] + np.arange(1, hz + 1)
    P = [m[idx, j[:, None]] for m in (o, h, l, c, sma21, ema21)]
    good = np.isfinite(np.stack(P[:4])).all((0, 2))
    return i[good], j[good], [x[good] for x in P]

def rng(x, mon, seed=7, f=np.mean):
    g = pd.DataFrame({"x": x, "m": mon}).groupby("m")["x"].agg(["sum", "size"]).to_numpy()
    q = np.random.default_rng(seed).integers(0, len(g), (2000, len(g)))
    r = g[q, 0].sum(1) / g[q, 1].sum(1)
    return [round(float(v), 3) for v in np.percentile(r, [5, 95])]

def run(e, rg, P, w=1.0, hold=20, target=None, be=None, trail=None, part=None):
    """Exit walk. Stop first on any bar. target R sells all; be = close at +R moves stop to entry; trail = (start R, line): out on a close under it;
    part = sell a third at +R, stop to entry, the rest trails on the line."""
    op, hi, lo, cl, s21, e21 = P
    N = len(e); risk = w * rg; st = e - risk; live = np.ones(N, bool); left = np.ones(N); r = np.zeros(N); on = np.zeros(N, bool)
    for t in range(hold):
        hit = live & (lo[:, t] <= st)
        px = np.minimum(op[:, t], st)
        r[hit] += (left * (px - e) / risk)[hit]; live &= ~hit
        if target:
            g = live & (hi[:, t] >= e + target * risk); r[g] += ((np.maximum(op[:, t], e + target * risk) - e) / risk)[g]; live &= ~g
        if part:
            g = live & (left == 1) & (hi[:, t] >= e + part[0] * risk); r[g] += part[0] / 3; left[g] = 2 / 3; st = np.where(g, e, st); on |= g
            g = live & on & (cl[:, t] < e21[:, t]); r[g] += (left * (cl[:, t] - e) / risk)[g]; live &= ~g
        if trail:
            g = live & on & (cl[:, t] < s21[:, t]); r[g] += ((cl[:, t] - e) / risk)[g]; live &= ~g
            on |= live & (cl[:, t] >= e + trail * risk)
        if be:
            st = np.where(live & (cl[:, t] >= e + be * risk), np.maximum(st, e), st)
    r[live] += (left * (cl[:, hold - 1] - e) / risk)[live]
    return r - COST * e / risk

out = {}
i, j, P = paths(20)
e, rg = c[i, j], A[i, j]
mon, yr = cal[i].to_period("M").astype(str), cal[i].year.to_numpy()
out["cases20"], out["stocks"], out["dates"] = len(e), int(len(set(j))), int(len(set(i)))
out["width"] = {}
for w in WIDTHS:
    first = np.where((P[2] <= (e - w * rg)[:, None]).any(1), (P[2] <= (e - w * rg)[:, None]).argmax(1), 99)
    r = run(e, rg, P, w)
    out["width"][w] = {"day1": round((first < 1).mean() * 100), "d5": round((first < 5).mean() * 100), "d20": round((first < 20).mean() * 100),
                       "avgR": round(r.mean(), 3), "range": rng(r, mon), "ex2020": round(r[yr != 2020].mean(), 3),
                       "pct_of_price": round(float((r * w * rg / e).mean() * 100), 2), "median_risk_pct": round(float(np.median(w * rg / e) * 100), 2)}
g = P[3][:, -1] / e - 1
s = np.sort(g)[::-1]; k = len(s) // 100
out["tail"] = {"mean%": round(g.mean() * 100, 2), "median%": round(float(np.median(g)) * 100, 2), "best1_share_of_net": round(s[:k].sum() / s.sum() * 100, 1),
               "worst1_share_of_net": round(s[-k:].sum() / s.sum() * 100, 1), "best1_share_of_all_gains": round(s[:k].sum() / s[s > 0].sum() * 100, 1),
               "ex2020_best1_share": (lambda z: round(z[:len(z) // 100].sum() / z.sum() * 100, 1))(np.sort(g[yr != 2020])[::-1]),
               "best1_stocks": int(len(set(j[np.argsort(-g)[:k]]))), "best1_by_year": pd.Series(yr[np.argsort(-g)[:k]]).value_counts().sort_index().to_dict(),
               "monthly_share_range": None}
by = pd.DataFrame({"g": g, "m": mon}); ms = [x["g"].to_numpy() for _, x in by.groupby("m")]; R = np.random.default_rng(7); sh = []
for _ in range(500):
    z = np.sort(np.concatenate([ms[q] for q in R.integers(0, len(ms), len(ms))]))[::-1]; sh.append(z[:len(z) // 100].sum() / z.sum() * 100 if z.sum() > 0 else np.nan)
out["tail"]["monthly_share_range"] = [round(float(v)) for v in np.nanpercentile(sh, [5, 95])]
i6, j6, P6 = paths(60)
e6, rg6 = c[i6, j6], A[i6, j6]; m6, y6 = cal[i6].to_period("M").astype(str), cal[i6].year.to_numpy()
EX = {"hold 20": {}, "hold 60": dict(hold=60), "hold 5": dict(hold=5), "all out at 2R (60)": dict(hold=60, target=2), "all out at 3R (60)": dict(hold=60, target=3),
      "LIVE: breakeven +1R, 21-day after +2R (60)": dict(hold=60, be=1, trail=2), "breakeven +1R only (60)": dict(hold=60, be=1),
      "third at 3R, rest under 21-day (60)": dict(hold=60, part=(3,))}
out["cases60"] = len(e6); out["exits"] = {}; base = None
for nm, kw in EX.items():
    r = run(e6, rg6, P6, **kw)
    base = r if base is None else base
    b = r - run(e6, rg6, P6, hold=60, target=2)
    sr = np.sort(r)[::-1]
    out["exits"][nm] = {"avgR": round(r.mean(), 3), "range": rng(r, m6), "ex2020": round(r[y6 != 2020].mean(), 3), "ex2020_range": rng(r[y6 != 2020], m6[y6 != 2020]),
                        "less_2R_exit": round(b.mean(), 3), "less_2R_range": rng(b, m6), "less_2R_ex2020": round(b[y6 != 2020].mean(), 3), "less_2R_ex2020_range": rng(b[y6 != 2020], m6[y6 != 2020]),
                        "win%": round((r > 0).mean() * 100), "best1pct_avg": round(sr[:len(sr) // 100].mean(), 1),
                        "by_year": {int(y): round(r[y6 == y].mean(), 2) for y in sorted(set(y6))}}
r20 = run(e, rg, P)
out["hold20_by_year_all_cases"] = {int(y): round(r20[yr == y].mean(), 2) for y in sorted(set(yr))}

T = [t for t in json.load(open(a.paper))["trades"] if t["status"] == "open"]
px = W["close"].loc[END]
val = {t["ticker"]: t["shares"] * px[t["ticker"]] for t in T}; gb = {t["ticker"]: round(t["shares"] * (px[t["ticker"]] - t["stop"])) for t in T}
ret = W["close"][list(val) + ["SPY"]].pct_change(fill_method=None).tail(250); w_ = pd.Series(val)
pnl = (ret[list(val)] * w_).sum(axis=1); bad = pnl.sort_values()
out["book"] = {"giveback": gb, "total": sum(gb.values()), "value": round(w_.sum()), "worst": [str(bad.index[0].date()), round(bad.iloc[0])],
               "avg_worst_5pct": round(bad.iloc[:max(1, round(.05 * len(bad)))].mean()), "sp1pct": round(np.cov(pnl, ret["SPY"])[0, 1] / ret["SPY"].var() * .01),
               "days_missing_a_name": int(ret[list(val)].isna().any(axis=1).sum()), "eff": {}}
for lb in (60, 120, 250):
    for meth in ("spearman", "pearson"):
        z = ret[list(val)].tail(lb); K = z.corr(meth).to_numpy()
        for nm, wt in (("size x volatility", w_ * z.std()), ("risk to stop", pd.Series(gb)[list(val)].astype(float)), ("equal", pd.Series(1., index=list(val)))):
            q = wt.to_numpy(); out["book"]["eff"][f"{lb} {meth} {nm}"] = round(float((q ** 2).sum() and q.sum() ** 2 / (q @ K @ q)), 2)
            if nm != "equal": out["book"]["eff"][f"{lb} {meth} {nm}, squared-sum form"] = round(float((q ** 2).sum() / (q @ K @ q)), 2)
s_ = W["close"]["SPY"].pct_change().abs(); big = np.flatnonzero(s_.to_numpy() >= .02)
out["vol_after_2pct_day"] = round(float(np.nanmean([s_.iloc[b + 1:b + 11].mean() for b in big if b + 10 < n]) / s_.mean()), 2)
st = json.load(open(a.status)); rgs = {x["ticker"]: x for x in st["signals"]["items"] if x["go"]}
out["go"] = [[x["id"], x.get("stop_ranges"), x["price"], x["stop"], x["price_bar"]] for x in st["signals"]["items"] if x["go"]]
Path(a.out).write_text(json.dumps(out, indent=1, default=str)); print(json.dumps(out, indent=1, default=str))
