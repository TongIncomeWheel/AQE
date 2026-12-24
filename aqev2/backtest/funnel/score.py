"""Score the funnel test in PLAN.md (as amended).   python3 score.py RAW FN deciding
The check is tactics.read; the stop rule is paper.trail itself, called at every close, with every suggestion taken. Everything else here is arithmetic."""
import csv, json, sys
from collections import Counter
from datetime import datetime
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
AQ = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(AQ), str(AQ / "triggers")]
import tactics as TC, paper as PB  # noqa: E402
RAW, FN = Path(sys.argv[1]), Path(sys.argv[2])
SLIP, RISK, ACCT = 0.0005, 310.0, 66699.0; CAP = ACCT / 8
END = "2026-12-22"

def spy():
    p = pd.concat([pd.read_parquet(AQ / f"data/panel_{k}.parquet", filters=[("ticker", "==", "SPY")]) for k in ("deep", "daily")]); p["d"] = p["date"].astype(str).str[:10]
    return p[p.d <= END].drop_duplicates("d", keep="last").set_index("d").sort_index()
def daily(t):
    j = json.loads((RAW / "prices" / f"{t.replace('/', '_')}.json").read_text()); d = {x[0]: x[1:5] for x in j if x[0] <= END and all(v and v > 0 for v in x[1:5]) and datetime.fromisoformat(x[0]).weekday() < 5}
    k = sorted(d); a = np.array([d[x] for x in k], float); m = pd.Series(a[:, 3]).rolling(21).mean().to_numpy(); return k, a, m
def fees(sh): return max(PB.FEE_MIN, PB.FEE_PER_SHARE * sh)

def manage(e, stop, later, k, a, m, i, sh):
    """From the entry candle on. later = the session's later 5-minute bars; i = the session's place in the daily bars; sh = shares at the adjusted price's scale.
    -> (exit date, exit price, how). The stop acts on a trade, or on a close once paper.trail has set it on the 21-day average."""
    t = {"shares": sh, "entry": e, "stop": stop, "initial_stop": stop}; on, closes = "trade", []
    for b in later:
        if b["l"] < t["stop"]: return k[i], min(b["o"], t["stop"]), "stop, entry day"
    for j in range(i, len(k)):
        o, h, l, c = a[j]
        if j > i and on == "trade" and l < t["stop"]: return k[j], min(o, t["stop"]), "breakeven stop" if t["stop"] > stop else "first stop"
        if on == "close" and c < t["stop"]: return k[j], c, "21-day line"
        closes.append(c); r = PB.trail(t, {}, closes, None if np.isnan(m[j]) else float(m[j]))
        if r.get("suggest") is not None and r["suggest"] > t["stop"]: t["stop"], on = r["suggest"], r["acts_on"]
    return k[-1], a[-1][3], "still open" if k[-1] == END else "stopped trading"

def one(x):
    """Every signal of one name on one session. -> the first GO as a trade (or why not)."""
    n, ses, v = x; r = {"night": n, "session": ses, "ticker": v["ticker"], "setup": v["setup"], "etf": v.get("etf"), "order": v["order"]}
    f = FN / "m5" / f"{v['ticker'].replace('/', '_')}_{ses}.json"
    if not f.exists(): return {**r, "status": "not pulled"}
    j = json.loads(f.read_text()); b = TC.bars_regular(j if isinstance(j, list) else [], ses)
    try: k, a, m = daily(v["ticker"]); i = k.index(ses)
    except ValueError: return {**r, "status": "did not trade that session"}
    if len(b) < 40 or b[0]["t"].strftime("%H:%M") != "09:30" or abs(b[0]["o"] / a[i][0] - 1) > .02: return {**r, "status": "no usable 5-minute bars"}
    S = TC.read(v, b, ses); g = next((s for s in S if s["go"]), None)
    if g is None:
        h = next((s for s in S if not s["off_setup"] and not s["repeat"]), None); return {**r, "status": "no GO", "why": next((t["test"] for t in h["tests"] if not t["ok"]), "") if h else "no signal"}
    e, stop, T = g["price_bar"], g["stop"], datetime.fromisoformat(g["bar_end_iso"]); ratio = v.get("ratio") or 1.0
    if e <= stop: return {**r, "status": "no GO", "why": "stop not under the entry"}
    true_e, true_risk = e / ratio, (e - stop) / ratio; sh = int(min(RISK / true_risk, CAP / true_e))
    if sh < 1: return {**r, "status": "no GO", "why": "one share is over the size"}
    d, px, how = manage(e, stop, [y for y in b if y["t"] >= T], k, a, m, i, sh / ratio)
    cost = 2 * SLIP + 2 * fees(sh) / (sh * true_e); pct = (px / e - 1 - cost) * 100
    return {**r, "status": "GO", "tactic": g["tactic"], "level": g["level_name"], "level_price": g["level"], "go_time": T.strftime("%H:%M"), "entry": e, "stop": stop, "exit_date": d, "exit": round(px, 4), "how": how, "pct": pct, "R": pct / ((e - stop) / e * 100), "risk_pct": (e - stop) / e * 100,
            "cost_pct": cost * 100, "shares": sh, "traded_entry": true_e, "days": k.index(d) - i, "path": [round(float(z), 4) for z in a[i:k.index(d) + 1, 3]]}

def rng(v, day):
    x = pd.DataFrame({"v": np.asarray(v, float), "q": pd.PeriodIndex(pd.to_datetime(list(day)), freq="Q")}).groupby("q")["v"].agg(["sum", "size"]).to_numpy(); i = np.random.default_rng(7).integers(0, len(x), (2000, len(x)))
    return [round(float(np.mean(v)), 3)] + [round(float(z), 3) for z in np.percentile(x[i, 0].sum(1) / x[i, 1].sum(1), [5, 95])]

def account(T, cal, risk=RISK, cap=CAP, half=False, order=None):
    """No borrowing. Exits free cash from the next session. -> profit, trades, skipped, worst fall, most held."""
    cash, held, eq, skip, n, most = ACCT, [], [], 0, 0, 0; by = {}
    for x in (order or T): by.setdefault(x["session"], []).append(x)
    for d in cal:
        for h in [h for h in held if h["x"]["exit_date"] < d]: cash += h["sh"] * h["x"]["traded_entry"] * (h["x"]["exit"] / h["x"]["entry"]) * (1 - SLIP) - fees(h["sh"]); held.remove(h)
        for x in by.get(d, []):
            p = x["traded_entry"]; want = int(min(risk / (p * x["risk_pct"] / 100), cap / p if cap else 1e9)); sh = min(want, int((cash - 5) / (p * (1 + SLIP))))
            if sh < 1 or sh < want / 2: skip += 1; continue
            cash -= sh * p * (1 + SLIP) + fees(sh); held.append({"x": x, "sh": sh, "i": cal.index(d)}); n += 1
        most = max(most, len(held)); w = 0
        for h in held:
            pth = h["x"]["path"]; z = cal.index(d) - h["i"]; w += h["sh"] * h["x"]["traded_entry"] * ((h["x"]["exit"] if h["x"]["exit_date"] <= d else pth[min(z, len(pth) - 1)]) / h["x"]["entry"])
        eq.append(cash + w)
    eq = np.array(eq); return {"profit_usd": round(eq[-1] - ACCT), "profit_pct": round((eq[-1] / ACCT - 1) * 100, 1), "trades": n, "skipped_no_cash": skip, "worst_fall_pct": round(float((eq / np.maximum.accumulate(eq) - 1).min() * 100), 1), "most_held": most}

def deciding():
    P = spy(); cal = list(P.index); nx = dict(zip(cal, cal[1:])); N = [json.loads(f.read_text()) for f in sorted((FN / "off").glob("*.json"))]
    X = [(d["night"], nx[d["night"]], {**v, "order": o}) for d in N for o, v in enumerate(d["list"])]
    with Pool(4) as p: R = p.map(one, X, chunksize=32)
    R.sort(key=lambda r: (r["session"], r.get("go_time") or "", r["order"])); held, T = {}, []
    for r in R:
        if r["status"] != "GO": continue
        if held.get(r["ticker"], "") >= r["session"]: r["status"] = "GO, already held"; continue
        held[r["ticker"]] = r["exit_date"]; r["spy_pct"] = (P.close[r["exit_date"]] / P.open[r["session"]] - 1) * 100; T.append(r)
    v = np.array([t["pct"] for t in T]); q = v - np.array([t["spy_pct"] for t in T]); dy = [t["session"] for t in T]; yr = np.array([d[:4] for d in dy]); closed = np.array([t["how"] != "still open" for t in T]); top = max(1, len(v) // 100)
    by = {y: [int((yr == y).sum()), round(float(v[yr == y].mean()), 2)] for y in sorted(set(yr))}
    o = {"nights": len(N), "stages": {k: int(sum(d["counts"].get(k, 0) for d in N)) for k in ("list_stocks", "in_leading_group", "leader_in_it", "execution_list")}, "list_names": len(R), "status": dict(Counter(r["status"] for r in R)), "no_go_why": dict(Counter(r.get("why") for r in R if r["status"] == "no GO")),
         "trades": len(T), "closed": int(closed.sum()), "a_pct": rng(v, dy), "b_less_sp500": rng(q, dy), "sp500_same_days": round(float(np.mean([t["spy_pct"] for t in T])), 3), "c_by_year": by, "d_without_best_1pct": round(float(np.sort(v)[:-top].mean()), 3), "avg_R": rng([t["R"] for t in T], dy), "closed_only_pct": rng(v[closed], np.array(dy)[closed]),
         "win_pct": round(float((v > 0).mean() * 100), 1), "median_pct": round(float(np.median(v)), 2), "median_days": float(np.median([t["days"] for t in T])), "median_stop_pct": round(float(np.median([t["risk_pct"] for t in T])), 2), "avg_cost_pct": round(float(np.mean([t["cost_pct"] for t in T])), 3), "how": dict(Counter(t["how"] for t in T)), "best_5": [[t["ticker"], t["session"], round(t["pct"])] for t in sorted(T, key=lambda t: -t["pct"])[:5]]}
    yes = {"a": o["a_pct"][1] > 0, "b": o["b_less_sp500"][1] > 0, "c": sum(x[1] > 0 for x in by.values()) >= 4, "d": o["d_without_best_1pct"] > 0, "R": o["avg_R"][0] > 0}; o["marks"] = yes; o["verdict"] = "too few to say" if closed.sum() < 200 else "met" if all(yes.values()) else "not shown"
    c = [d for d in cal if d >= "2021-01-04"]; o["account_310_one_eighth"] = account(T, c); o["account_620_cash_only"] = account(T, c, 620.0, None); o["sp500_held_pct"] = round((P.close[c[-1]] / P.open[c[0]] - 1) * 100, 1); G = np.random.default_rng(7); sh = []
    for _ in range(200):
        u = G.random(len(T)); sh.append(account(T, c, order=[T[i] for i in np.lexsort((u, dy))])["profit_usd"])
    o["account_310_shuffled_profit_usd"] = {k: int(np.percentile(sh, z)) for k, z in (("low 5%", 5), ("middle", 50), ("high 95%", 95))}
    with open(FN / "funnel_trades.csv", "w", newline="") as fh:
        K = "night session ticker order setup etf status why tactic level go_time entry stop risk_pct exit_date exit how days pct R spy_pct cost_pct shares traded_entry".split(); w = csv.DictWriter(fh, K, extrasaction="ignore"); w.writeheader(); [w.writerow({k: round(x, 4) if isinstance(x, float) else x for k, x in r.items()}) for r in R]
    (FN / "deciding.json").write_text(json.dumps(o, indent=1, default=float)); print(json.dumps(o, indent=1, default=float))
if __name__ == "__main__": globals()[sys.argv[3]]()
