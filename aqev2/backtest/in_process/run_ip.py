"""The test in PLAN.md (as amended).   python3 run_ip.py sample A|B WORK [RAW]  |  pull WORK A|B N  |  score WORK A|B N
The check is the live code (triggers/tactics.py: levels_for, read). Only the exit walk, the samples and the comparisons are written here."""
import hashlib, json, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
AQ = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(AQ), str(AQ / "triggers"), str(AQ / "daily_scan"), str(AQ / "backtest/scan_edge")]
import tactics as TC  # noqa: E402
import run_test as RT  # noqa: E402
HOLD, COST = 20, 0.001
UNR = ("the gap of", "the swing low of", "the 9-day line", "the 21-day line")
GR = ("scanner", "list", "matched")
hx = lambda t, d: hashlib.md5(f"ip|{t}|{d}".encode()).hexdigest()

def prices(which, raw):
    pan = pd.read_parquet(AQ / "data/panel_daily.parquet"); dp = pd.read_parquet(AQ / "data/panel_deep.parquet")
    for x in (pan, dp): x["date"] = pd.to_datetime(x["date"]).astype("datetime64[ns]")
    dp = dp[dp["date"] < dp["ticker"].map(pan.groupby("ticker")["date"].min())]; pan = pd.concat([dp, pan]).drop_duplicates(["ticker", "date"], keep="last")
    U = json.loads((AQ / "data/universe.json").read_text())["tickers"]
    funds = pan[pan.ticker.isin(["SPY", "XLK", "XLF", "XLI", "XLV", "XLY", "XLRE", "XLE", "XLB", "XLP", "XLU", "XLC"])]
    if which == "A": return pan[pan.ticker.isin(U)], funds, {t: v["gics_etf"] for t, v in U.items()}
    import feed; raw = Path(raw); L = json.loads((raw / "list.json").read_text()); keep = json.loads((raw / "keep.json").read_text())
    with Pool(4) as p: fr = p.starmap(RT.frame, [(json.loads((raw / "prices" / f"{t.replace('/', '_')}.json").read_text()), t) for t in keep], chunksize=32)
    return pd.concat(fr), funds, {t: (feed.SECTOR_FUND.get(L[t]["sector"] or "") or (None,))[0] for t in keep}

def sample(which, work, raw=None):
    W = Path(work); d = pd.read_parquet(W / ("used_B1.parquet" if which == "B" else "rows_A.parquet"))
    P, FU, sec = prices(which, raw); P = P[P.date <= RT.END]
    C, H = (P.pivot(index="date", columns="ticker", values=k).sort_index().astype(float) for k in ("close", "high"))
    cal = FU[FU.ticker == "SPY"].date.sort_values(); cal = pd.DatetimeIndex(cal[cal <= RT.END]); C, H = C.reindex(cal), H.reindex(cal)
    ok = (C > C.rolling(50).mean()) & (C > C.rolling(150).mean()) & (C > C.ewm(span=50, adjust=False).mean()) & (C >= .85 * H.rolling(252, min_periods=200).max())
    for n in (21, 63, 126): ok &= (C / C.shift(n) - 1).rank(axis=1, pct=True) * 100 >= 80
    F5 = FU[FU.ticker != "SPY"].pivot(index="date", columns="ticker", values="close").reindex(cal).pct_change(5, fill_method=None).rank(axis=1, ascending=False)
    s = pd.Series({t: sec.get(t) for t in C.columns})
    top = pd.DataFrame({t: (F5[s[t]] <= 3) if s[t] in F5 else False for t in C.columns}, index=cal)
    last = cal[-1 - HOLD]; z = (ok & top); z = z[(z.index >= RT.START) & (z.index <= last)].stack(); z = z[z].reset_index(); z.columns = ["date", "ticker", "x"]
    if which == "B":
        cut = RT.cutoff(pd.read_parquet(W / "rows_B.parquet")); keep = []
        for t, g in z.groupby("ticker"):
            q = RT.sizes(raw, t, P[P.ticker == t].sort_values("date").reset_index(drop=True)); keep.append(g[g.date.isin(q.date[RT.size_ok(q, cut) & (q.px >= 5)])])
        z = pd.concat(keep)
    d = d[(d.date <= last) & d.entry.notna() & ~(d.bad & ~d.ended)].copy(); d["vb"] = np.digitize(d.atr / d.close * 100, [5, 7, 10])
    d["h"] = [hx(t, x.date()) for t, x in zip(d.ticker, d.date)]; z["h"] = [hx(t, x.date()) for t, x in zip(z.ticker, z.date)]
    A = d[d.R2 | d.M3].sort_values("h").head(5000).assign(group="scanner"); A["kind"] = np.where(A.R2, "R2", "M3"); B = z.sort_values("h").head(6500).assign(group="list")
    inlist = set(zip(z.ticker, z.date)); o = d[~(d.R2 | d.M3)]; o = o[[k not in inlist for k in zip(o.ticker, o.date)]].sort_values("h")
    pool = {k: list(g.ticker) for k, g in o[o.date.isin(A.date)].groupby(["date", "vb"])}; M = []
    for n, r in enumerate(A.itertuples()):
        q = pool.get((r.date, r.vb)); M.append((r.date, q.pop(0) if q else None, r.vb, n))
    M = pd.DataFrame(M, columns=["date", "ticker", "vb", "ord"]).dropna().assign(group="matched"); A["ord"], B["ord"] = range(len(A)), range(len(B))
    q = pd.concat([x[[c for c in ("date", "ticker", "vb", "ord", "group", "kind") if c in x]] for x in (A, B, M)], ignore_index=True)
    by = {t: g.sort_values("date").reset_index(drop=True) for t, g in P[P.ticker.isin(set(q.ticker))].groupby("ticker")}; out = []; px = {}
    for r in q.itertuples():
        g = by[r.ticker]; i = int(g.date.searchsorted(r.date)); k = int(cal.get_loc(r.date))
        if i >= len(g) or g.date[i] != r.date or i < 60: continue
        y = [{"d": str(a)[:10], "o": float(b), "h": float(c), "l": float(e), "c": float(f), "v": float(v or 0)} for a, b, c, e, f, v in g.loc[max(0, i - 259):i, ["date", "open", "high", "low", "close", "volume"]].itertuples(index=False)]
        lv = TC.levels_for(r.ticker, y, None, None)
        if lv is None or (r.group == "list" and not any(str(x["name"]).startswith(UNR) for x in lv["supports"])): continue
        if r.group != "list":
            for x in lv["breaks"] + lv["supports"]: x["buy"] = x["level"]   # as a committee pick: each level is its own buy point
        f = g.set_index("date")[["open", "high", "low", "close"]].astype(float); f["m"] = f.close.rolling(21).mean(); w = f.reindex(cal[k + 1:k + 1 + HOLD]).to_numpy()
        if not np.isfinite(w[0, 0]): continue
        out.append({"date": str(r.date.date()), "session": str(cal[k + 1].date()), "ticker": r.ticker, "group": r.group, "kind": getattr(r, "kind", None), "vb": None if pd.isna(r.vb) else int(r.vb), "ord": int(r.ord),
                    "lv": {a: lv[a] for a in ("breaks", "supports", "range", "ema50", "avg_vol")}, "path": np.where(np.isfinite(w), w, None).tolist()})
    (W / f"ip_{which}.json").write_text(json.dumps(out)); print({g: sum(x["group"] == g for x in out) for g in GR})

def take(work, which, n): return [x for x in json.loads((Path(work) / f"ip_{which}.json").read_text()) if x["ord"] < int(n)]

def pull(work, which, n):
    import requests
    CA = Path(work) / "m5"; CA.mkdir(exist_ok=True); s = requests.Session(); s.headers.update({"apikey": "proxy-injected", "User-Agent": "aqev2-research"}); lock, nx = threading.Lock(), [0.0]
    def one(x):
        f = CA / f"{x['ticker'].replace('/', '_')}_{x['session']}.json"
        for i in range(7):
            if f.exists(): return
            if 760 <= (lambda u: u.tm_hour * 60 + u.tm_min)(time.gmtime()) < 1275: raise SystemExit("FMP is reserved for the live alerts from 12:40 to 21:15 UTC: stopped, resume later")
            with lock: w = max(time.monotonic(), nx[0]); nx[0] = w + 1 / 4.2
            time.sleep(max(0, w - time.monotonic()))
            try:
                r = s.get("https://financialmodelingprep.com/stable/historical-chart/5min", params={"symbol": x["ticker"], "from": x["session"], "to": x["session"]}, timeout=40)
                if r.status_code == 200: f.write_text(json.dumps(r.json())); return
            except (requests.RequestException, ValueError): pass
            time.sleep(3 * (i + 1))
    with ThreadPoolExecutor(8) as ex: list(ex.map(one, take(work, which, n)))

def walk(after, P, e, stop):
    """after = the entry session's later 5-minute bars; P = 20 sessions of [o,h,l,c,21-day average], the entry session first. The live exit. -> % after cost."""
    risk, st, on, last = e - stop, stop, False, e
    for b in after:
        if b["l"] <= st: return (min(b["o"], st) / e - 1 - COST) * 100
    for t, (o, h, l, c, m) in enumerate(P):
        if c is None: continue
        if t and l <= st: return (min(o, st) / e - 1 - COST) * 100
        last = c
        if on and m is not None and c < m: break
        if c >= e + 2 * risk and risk > 0: on = True
        if c >= e + risk and risk > 0: st = max(st, e)
    return (last / e - 1 - COST) * 100

def one(a):
    x, CA = a
    try: j = json.loads((Path(CA) / f"{x['ticker'].replace('/', '_')}_{x['session']}.json").read_text())
    except FileNotFoundError: return None
    b = TC.bars_regular(j if isinstance(j, list) else [], x["session"]); P = x["path"]; lv = x["lv"]; rg = lv["range"]
    if len(b) < 40 or b[0]["t"].strftime("%H:%M") != "09:30" or abs(b[0]["o"] / P[0][0] - 1) > .02 or not rg: return {**x, "cover": False}
    en = {"ticker": x["ticker"], **lv, "buy": None, "tactics": ["take-back"] if x["group"] == "list" else ["break", "take-back"]}
    S = TC.read(en, b, x["session"]); end = lambda s: datetime.fromisoformat(s["bar_end_iso"])
    r = {k: x[k] for k in ("date", "session", "ticker", "group", "kind", "vb", "ord")} | {"cover": True, "range": rg, "signals": len(S)}
    r["held"] = next((next((t["test"] + (" room" if t.get("room") else "") for t in s["tests"] if not t["ok"]), "off") for s in S if not s["go"] and not s["repeat"]), None)
    def trade(s):
        e, st, T = s["price_bar"], s["stop"], end(s); aft = [y for y in b if y["t"] >= T]
        return {"tactic": s["tactic"], "t": T.strftime("%H:%M"), "e": e, "w": (e - st) / rg, "tight": walk(aft, P, e, st), "wide": walk(aft, P, e, e - 2 * rg), "risk": (e - st) / e * 100}
    g = [s for s in S if s["go"]]; r["go"] = trade(g[0]) if g and g[0]["price_bar"] > g[0]["stop"] else None
    g = [s for s in S if (s["go"] or s["repeat"]) and s["bar"] >= "10:00" and s["price_bar"] > s["stop"] and (s["price_bar"] - s["stop"]) / rg <= 1]; r["go10"] = trade(g[0]) if g else None
    e = P[0][0]; A = [y for y in b if True]; r["open_wide"] = walk(A, P, e, e - 2 * rg); r["_b"] = [(y["t"].strftime("%H:%M"), y["o"], y["l"], y["c"]) for y in b]; r["_P"] = P
    r["open_tight_at"] = {w: walk(A, P, e, e - w * rg) for w in (.25, .3, .35, .4, .45, .5, .55, .6, .65, .7, .75, .8)}
    return r

def rng(v, day, f=None):
    x = pd.DataFrame({"v": np.asarray(v, float), "q": pd.PeriodIndex(pd.to_datetime(day), freq="Q")}).dropna()
    if len(x) < 5: return None
    g = x.groupby("q")["v"].agg(["sum", "size"]).to_numpy(); i = np.random.default_rng(7).integers(0, len(g), (2000, len(g))); b = g[i, 0].sum(1) / g[i, 1].sum(1)
    return [round(float(x.v.mean()), 2), round(float(np.percentile(b, 5)), 2), round(float(np.percentile(b, 95)), 2), len(x)]

def diff(a, ad, b, bd):
    """mean(a) less mean(b); the same quarters are re-drawn for both."""
    A, B = (pd.DataFrame({"v": np.asarray(v, float), "q": pd.PeriodIndex(pd.to_datetime(d), freq="Q")}).dropna().groupby("q")["v"].agg(["sum", "size"]) for v, d in ((a, ad), (b, bd)))
    Q = A.index.union(B.index); A, B = A.reindex(Q).fillna(0).to_numpy(), B.reindex(Q).fillna(0).to_numpy(); i = np.random.default_rng(7).integers(0, len(Q), (2000, len(Q)))
    f = lambda X, j=None: X[:, 0].sum() / X[:, 1].sum() if j is None else X[j, 0].sum(1) / np.maximum(X[j, 1].sum(1), 1)
    z = f(A, i) - f(B, i); return [round(float(f(A) - f(B)), 2), round(float(np.percentile(z, 5)), 2), round(float(np.percentile(z, 95)), 2)]

def score(work, which, n):
    xs = take(work, which, n)
    with Pool(4) as p: R = [r for r in p.map(one, [(x, str(Path(work) / "m5")) for x in xs], chunksize=32) if r]
    out = {"list": which, "stock_days": {g: sum(r["group"] == g for r in R) for g in GR}, "covered": {g: sum(r["group"] == g and r["cover"] for r in R) for g in GR}}
    import csv
    with open(Path(work) / f"ip_trades_{which}.csv", "w", newline="") as fh:   # one line per stock-day, for the conductor's re-derivation; exit price = entry x (1 + result + cost)
        w = csv.writer(fh); w.writerow("group kind order signal_date session ticker range_band daily_range covered go tactic go_time_ny entry stop result_pct result_r exit_price result_2range_stop_pct go10_time go10_result_pct open open_2range_result_pct first_held".split())
        for r in sorted(R, key=lambda r: (r["group"], r["ord"])):
            g, h = r.get("go"), r.get("go10"); px = lambda e, x: round(e * (1 + x / 100 + COST), 4)
            w.writerow([r["group"], r.get("kind") or "", r["ord"], r["date"], r["session"], r["ticker"], "" if r["vb"] is None else r["vb"], r.get("range", ""), int(r["cover"]), int(bool(g))] +
                       ([g["tactic"], g["t"], g["e"], round(g["e"] * (1 - g["risk"] / 100), 4), round(g["tight"], 3), round(g["tight"] / g["risk"], 3), px(g["e"], g["tight"]), round(g["wide"], 3)] if g else [""] * 8) +
                       ([h["t"], round(h["tight"], 3)] if h else ["", ""]) + ([r["_P"][0][0], round(r["open_wide"], 3), r["held"] or ""] if r["cover"] else ["", "", ""]))
    R = [r for r in R if r["cover"]]; D = {g: [r for r in R if r["group"] == g] for g in GR}
    for key in ("go", "go10"):
        o = out[key] = {}
        for g in GR:
            T = [r for r in D[g] if r[key]]; v = [r[key]["tight"] for r in T]; dy = [r["date"] for r in T]
            o[g] = {"gos": len(T), "share": round(len(T) / max(1, len(D[g])) * 100), "pct_per_trade": rng(v, dy), "R_per_trade": rng([r[key]["tight"] / r[key]["risk"] for r in T], dy), "per_stock_day": rng([r[key]["tight"] if r[key] else 0 for r in D[g]], [r["date"] for r in D[g]]),
                    "win": round(float(np.mean(np.array(v) > 0) * 100)) if v else None, "median_risk_pct": round(float(np.median([r[key]["risk"] for r in T])), 2) if T else None, "wide_stop": rng([r[key]["wide"] for r in T], dy),
                    "tight_less_wide": rng([r[key]["tight"] - r[key]["wide"] for r in T], dy), "by_year": {y: round(float(np.mean([a for a, b in zip(v, dy) if b[:4] == y])), 2) for y in sorted({b[:4] for b in dy})},
                    "by_tactic": {t: rng([r[key]["tight"] for r in T if r[key]["tactic"] == t], [r["date"] for r in T if r[key]["tactic"] == t]) for t in ("break", "take-back")}}
        A = [r for r in D["scanner"] if r[key]]; V = lambda L: ([r[key]["tight"] for r in L], [r["date"] for r in L])
        for g in ("list", "matched"): o[f"Q1 scanner less {g}"] = diff(*V(A), *V([r for r in D[g] if r[key]]))
        for k in ("R2", "M3"): o[f"scanner {k}"] = rng(*V([r for r in A if r["kind"] == k]))
        al = D["scanner"]; ow = [r["open_wide"] for r in al]; ad = [r["date"] for r in al]
        o["open, 2-range stop, every stock-day"] = rng(ow, ad); o["Q2a per trade: GO policy less open policy"] = diff(*V(A), ow, ad); o["Q2a per stock-day"] = rng([(r[key]["tight"] if r[key] else 0) - r["open_wide"] for r in al], ad)
        o["Q2a per trade, GO entry with 2-range stop, less open"] = diff([r[key]["wide"] for r in A], [r["date"] for r in A], ow, ad)
        if A:
            m = float(np.median([r[key]["w"] for r in A])); w = min(al[0]["open_tight_at"], key=lambda q: abs(q - m)); o["open, tight stop"] = [w, rng([r["open_tight_at"][w] for r in al], ad)]
        used, pr = set(), []; dt = {id(r): pd.Timestamp(r["date"]).toordinal() for r in al}
        for r in sorted(A, key=lambda r: r["ord"]):
            T = r[key]["t"]; c = [q for q in al if id(q) not in used and q["vb"] == r["vb"] and q["ticker"] != r["ticker"] and abs(dt[id(q)] - dt[id(r)]) <= 28 and not (q[key] and q[key]["t"] <= T)]
            c.sort(key=lambda q: abs(dt[id(q)] - dt[id(r)]))
            for q in c:
                k = next((i for i, y in enumerate(q["_b"]) if y[0] >= T), None)
                if not k: continue
                e = q["_b"][k - 1][3]; aft = [{"o": y[1], "l": y[2]} for y in q["_b"][k:]]; used.add(id(q))
                pr.append((r["date"], r[key]["tight"] - walk(aft, q["_P"], e, e - r[key]["w"] * q["range"]), r[key]["wide"] - walk(aft, q["_P"], e, e - 2 * q["range"]))); break
        o["Q2b GO less a no-GO bought at the same time, tight"] = rng([p[1] for p in pr], [p[0] for p in pr]); o["Q2b with 2-range stops"] = rng([p[2] for p in pr], [p[0] for p in pr])
        o["knows the GO in advance: description only"] = rng([r[key]["tight"] - r["open_wide"] for r in A], [r["date"] for r in A])
    out["first held reason"] = {g: pd.Series([r["held"] for r in D[g] if not r["go"]]).fillna("no signal").value_counts().to_dict() for g in GR}
    Path(work, f"ip_result_{which}.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))

if __name__ == "__main__": globals()[sys.argv[1]](*sys.argv[2:])
