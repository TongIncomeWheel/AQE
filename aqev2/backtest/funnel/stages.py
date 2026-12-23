"""The readings in PLAN.md that describe and do not decide.   python3 stages.py RAW FN   (after score.py and "pull5.py FN compare"). Writes FN/stages.json.
Same GO, size, cost and exit code as score.py. Held-back signals: names with no GO that session, their first signal a test held, day's low under the price.
The scan's place uses every rank, from scan_nights.py (run it first)."""
import csv, json, sys
from collections import Counter
from datetime import datetime
from multiprocessing import Pool
import numpy as np, pandas as pd
import score as SC
from score import FN, RAW, TC
PULL, MOM = {3, 4, 7, 10}, {5, 8, 11, 12}   # retrace ranks; momentum-high ranks (scan.reason)

def alt(x):
    """(held-back trade or None, the GO taken one candle later or None)"""
    n, ses, v, want = x; f = FN / "m5" / f"{v['ticker'].replace('/', '_')}_{ses}.json"
    j = json.loads(f.read_text()); b = TC.bars_regular(j if isinstance(j, list) else [], ses); k, a, m = SC.daily(v["ticker"]); i = k.index(ses); S = TC.read(v, b, ses); q = v.get("ratio") or 1.0
    def go(e, stop, T, g):
        sh = int(min(SC.RISK * q / (e - stop), SC.CAP * q / e))
        if sh < 1: return None
        d, px, how = SC.manage(e, stop, [y for y in b if y["t"] >= T], k, a, m, i, sh / q); c = 2 * SC.SLIP + 2 * SC.fees(sh) / (sh * e / q); p = (px / e - 1 - c) * 100
        return {"night": n, "session": ses, "ticker": v["ticker"], "status": "GO", "go_time": T.strftime("%H:%M"), "order": v["order"], "exit_date": d, "how": how, "pct": p, "R": p / ((e - stop) / e * 100), "setup": v["setup"], "tactic": g["tactic"], "level": g["level_name"], "level_price": g["level"], "entry": e, "stop": stop, "exit": round(px, 4), "cost_pct": c * 100}
    if want == "held":
        s = next((s for s in S if not s["go"] and not s["off_setup"] and not s["repeat"] and s["stop"] < s["price_bar"]), None)
        g = go(s["price_bar"], s["stop"], datetime.fromisoformat(s["bar_end_iso"]), s) if s else None
        return {**g, "test": next(t["test"] for t in s["tests"] if not t["ok"])} if g else None
    s = next(s for s in S if s["go"]); T = datetime.fromisoformat(s["bar_end_iso"]); y = next((y for y in b if y["t"] >= T), None)
    if y is None or y["l"] < s["stop"] or y["c"] <= s["stop"]: return None
    return go(y["c"], s["stop"], y["t"] + pd.Timedelta(minutes=5), s)

def gap(A, B):
    """A less B, both re-drawn on the same quarters (added after the first run, so the groups can be compared directly)."""
    o = {}; q = lambda T: pd.PeriodIndex(pd.to_datetime([t["session"] for t in T]), freq="Q"); Q = sorted(set(q(A)) | set(q(B))); i = np.random.default_rng(7).integers(0, len(Q), (2000, len(Q)))
    for c in ("pct", "R"):
        z = [pd.DataFrame({"v": [t[c] for t in T], "q": q(T)}).groupby("q")["v"].agg(["sum", "size"]).reindex(Q).fillna(0).to_numpy() for T in (A, B)]
        with np.errstate(invalid="ignore", divide="ignore"): x = z[0][i, 0].sum(1) / z[0][i, 1].sum(1) - z[1][i, 0].sum(1) / z[1][i, 1].sum(1)
        o[c] = [round(float(z[0][:, 0].sum() / z[0][:, 1].sum() - z[1][:, 0].sum() / z[1][:, 1].sum()), 3)] + [round(float(v), 3) for v in np.nanpercentile(x, [5, 95])]
    return o

def main():
    P = SC.spy(); cal = list(P.index); nx = dict(zip(cal, cal[1:])); N = [json.loads(f.read_text()) for f in sorted((FN / "off").glob("*.json"))]
    def solo(R):
        R = sorted([r for r in R if r and r["status"] == "GO"], key=lambda r: (r["session"], r["go_time"], r["order"])); held, T = {}, []
        for r in R:
            if held.get(r["ticker"], "") >= r["session"]: continue
            held[r["ticker"]] = r["exit_date"]; T.append({**r, "ex": r["pct"] - (P.close[r["exit_date"]] / P.open[r["session"]] - 1) * 100})
        return T
    def row(T):
        if not T: return {"trades": 0}
        d = [t["session"] for t in T]; return {"trades": len(T), "pct": SC.rng([t["pct"] for t in T], d), "less_sp500": SC.rng([t["ex"] for t in T], d), "R": SC.rng([t["R"] for t in T], d), "win_pct": round(float(np.mean([t["pct"] > 0 for t in T]) * 100), 1)}
    o, rows = {}, []; K = {(t, f.stem): r for f in (FN / "scan").glob("*.json") for t, r in json.loads(f.read_text()).items()}; assert len(list((FN / "scan").glob("*.json"))) == len(N)
    def keep(group, R, T):
        c = {(t["ticker"], t["session"]) for t in T}
        for r in R:
            if r: rows.append({**r, "group": group, "counted": int(r["status"] == "GO" and (r["ticker"], r["session"]) in c), "scan_rank": K.get((r["ticker"], r["night"]), "") if group == "list" else "", "spy_pct": (P.close[r["exit_date"]] / P.open[r["session"]] - 1) * 100 if r["status"] == "GO" else ""})
    with Pool(4) as p:
        X = [(d["night"], nx[d["night"]], {**v, "order": i}) for d in N for i, v in enumerate(d["list"])]; R = p.map(SC.one, X, chunksize=32); L = solo(R); o["the funnel"] = row(L); keep("list", R, L)
        for g in ("no_money", "no_leader", "no_setup", "floor"):
            Y = p.map(SC.one, [(d["night"], nx[d["night"]], {**v, "order": i}) for d in N for i, v in enumerate(d["compare"][g])], chunksize=32); Z = solo(Y); keep(g, Y, Z); o[f"GAP funnel less {g}"] = gap(L, Z); o[g] = {**row(Z), "median_stop_pct": round(float(np.median([t["risk_pct"] for t in Z])), 2), "names": len(Y), "status": dict(Counter(r["status"] for r in Y))}
        HB = p.map(alt, [(*x, "held") for x, r in zip(X, R) if r["status"] == "no GO"], chunksize=32); H = solo(HB); keep("held_back", HB, H); o["held back by the tests"] = row(H)
        for t in sorted({h["test"] for h in H}): o[f"held back: {t}"] = row([h for h in H if h["test"] == t])
        LT = p.map(alt, [(*x, "late") for x, r in zip(X, R) if r["status"] == "GO"], chunksize=32); Z = solo(LT); keep("one_candle_later", LT, Z); o["one candle later"] = row(Z)
    o["from 10:00"] = row(solo([r for r in R if r["status"] == "GO" and r["go_time"] >= "10:00"])); o["before 10:00"] = row([t for t in L if t["go_time"] < "10:00"])
    for key in ("setup", "tactic"):
        for z in sorted({t[key] for t in L}): o[f"{key}: {z}"] = row([t for t in L if t[key] == z])
    W = pd.read_parquet(RAW.parent / "healthy.parquet"); W = dict(zip(W["date"].astype(str).str[:10], W["healthy"]))
    for z in (True, False): o[f"Weather price half {'healthy' if z else 'not healthy'}"] = row([t for t in L if bool(W.get(t["night"])) == z])
    k = [K.get((t["ticker"], t["night"])) for t in L]; o["scan: pullback type"] = row([t for t, c in zip(L, k) if c in PULL]); o["scan: momentum type"] = row([t for t, c in zip(L, k) if c in MOM])
    o["scan: either"] = row([t for t, c in zip(L, k) if c in PULL | MOM]); o["GAP scan either less not carried"] = gap([t for t, c in zip(L, k) if c in PULL | MOM], [t for t, c in zip(L, k) if c not in PULL | MOM]); o["GAP Weather healthy less not"] = gap([t for t in L if bool(W.get(t["night"]))], [t for t in L if not bool(W.get(t["night"]))]); o["scan by rank"] = {str(z): row([t for t, c in zip(L, k) if c == z]) for z in sorted({c for c in k if c})}; o["scan: not carried"] = row([t for t, c in zip(L, k) if c not in PULL | MOM])
    with open(FN / "stage_trades.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, "group night session ticker setup status why test tactic level level_price go_time entry stop exit_date exit how pct R spy_pct cost_pct counted scan_rank".split(), extrasaction="ignore"); w.writeheader(); [w.writerow({k: round(x, 4) if isinstance(x, float) else x for k, x in r.items()}) for r in rows]
    (FN / "stages.json").write_text(json.dumps(o, indent=1, default=float))
    for a, b in o.items(): print(a, json.dumps({x: y for x, y in b.items()}, default=float))
if __name__ == "__main__": main()
