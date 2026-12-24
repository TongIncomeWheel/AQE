"""PLAN.md item 4: what waiting until 10:00 New York costs or saves.   python3 ten_oclock.py WORK A|B CACHE
Sample fixed by hash before any result: 1,500 full-Main cases, and for each the same-day mover (not on Main) with the next hash. One 5-minute pull per case.
Move = 10:00 bar's open over the 09:30 bar's open, less 1, in %. Lead given up by waiting = Main's move less its same-day partner's."""
import hashlib, json, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pandas as pd, requests
import run_test as RT
W, which, CA = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]); CA.mkdir(parents=True, exist_ok=True)
d = pd.read_parquet(W / ("used_B1.parquet" if which == "B" else "rows_A.parquet"))
d = RT.rank(d.reset_index(drop=True)); d = d[d.full & d.entry.notna() & ~d.bad].reset_index(drop=True)
d["hx"] = [hashlib.md5(f"{t}|{x.date()}".encode()).hexdigest() for t, x in zip(d.ticker, d.date)]
m = d[d["rank"].between(1, 7)].sort_values("hx").head(1500); o = d[d["rank"] == 0].sort_values("hx").groupby("date").head(40)
used, pairs = {}, []
for r in m.itertuples():
    z = o[o.date == r.date]; k = used.get(r.date, 0)
    if len(z) > k: pairs.append((r, z.iloc[k])); used[r.date] = k + 1
cal = pd.DatetimeIndex(sorted(d.date.unique())); full = pd.read_parquet(RT.AQ / "data/panel_daily.parquet", columns=["ticker", "date"]); deep = pd.read_parquet(RT.AQ / "data/panel_deep.parquet", columns=["ticker", "date"])
cal = pd.DatetimeIndex(sorted(set(pd.to_datetime(full[full.ticker == "SPY"].date)) | set(pd.to_datetime(deep[deep.ticker == "SPY"].date))))
nxt = lambda x: str(cal[cal.get_loc(x) + 1].date())
s = requests.Session(); s.headers.update({"apikey": "proxy-injected", "User-Agent": "aqev2-research"}); lock, n = threading.Lock(), [0.0]
def bars(t, day):
    f = CA / f"{t}_{day}.json"
    for i in range(6):
        if f.exists(): return json.loads(f.read_text())
        if 760 <= (lambda u: u.tm_hour * 60 + u.tm_min)(time.gmtime()) < 1275: raise SystemExit("FMP is reserved for the live alerts from 12:40 to 21:15 UTC: stopped, resume later")
        with lock: w = max(time.monotonic(), n[0]); n[0] = w + 1 / 4.2
        time.sleep(max(0, w - time.monotonic()))
        try:
            r = s.get("https://financialmodelingprep.com/stable/historical-chart/5min", params={"symbol": t, "from": day, "to": day}, timeout=40)
            if r.status_code == 200: f.write_text(json.dumps([[b["date"][11:16], b["open"]] for b in r.json() if b["date"][:10] == day])); continue
        except (requests.RequestException, ValueError, KeyError): pass
        time.sleep(3 * (i + 1))
    return []
def mv(t, x, e):
    b = dict(bars(t, nxt(x))); a, z = b.get("09:30"), b.get("10:00")
    return (z / a - 1) * 100 if a and z and abs(a / e - 1) < .03 else np.nan
with ThreadPoolExecutor(8) as ex: R = list(ex.map(lambda p: (p[0].date, p[0].rank, mv(p[0].ticker, p[0].date, p[0].entry), mv(p[1].ticker, p[1].date, p[1].entry)), pairs))
q = pd.DataFrame(R, columns=["date", "rank", "main", "base"]); got = q.dropna()
def rng(g):
    x = (g.main - g.base).groupby(g.date.dt.to_period("Q")).agg(["sum", "size"]).to_numpy(); i = np.random.default_rng(7).integers(0, len(x), (2000, len(x)))
    return [round(float(v), 2) for v in np.percentile(x[i, 0].sum(1) / x[i, 1].sum(1), [5, 95])]
out = {"pairs": len(q), "covered": len(got), "main_move": round(got.main.mean(), 2), "base_move": round(got.base.mean(), 2), "lead_given_up": round((got.main - got.base).mean(), 2), "range": rng(got)}
for k, v in {"sell-off": [1, 2, 6], "retrace": [3, 4, 7], "near high": [5]}.items():
    g = got[got["rank"].isin(v)]; out[k] = [len(g), round((g.main - g.base).mean(), 2), rng(g)]
(W / f"ten_{which}.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1))
