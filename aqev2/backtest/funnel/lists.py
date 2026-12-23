"""Every planned night's Execution List and comparison names, from night.py (the desk's own code).   python3 lists.py RAW OUT off|on [first] [only N nights]
One JSON per night in OUT/off or OUT/on. Reads no return: only bars up to that night's close are handed over."""
import hashlib, json, os, sys, traceback, warnings
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
import night as N
sys.path.insert(0, str(N.AQ / "backtest/scan_edge"))
import run_test as RT, feed  # noqa: E402
CUT, KEEP = 24.2e6, 520      # B1's dollar-volume stand-in (scan_edge); sessions of history handed over
G = {}
def load(a):
    raw, t = a
    j = json.loads((Path(raw) / "prices" / f"{t.replace('/', '_')}.json").read_text())
    if not isinstance(j, list) or len(j) < 60: return None
    d = RT.frame(j, t); q = RT.sizes(raw, t, d); d["ok"] = RT.size_ok(q, CUT); d["ratio"] = (d["close"].astype(float) / q["px"]).to_numpy()
    for k in ("open", "high", "low", "close", "volume", "ratio"): d[k] = d[k].astype("float64")
    return d
def pick(L, key, n=20): return sorted(L, key=lambda x: hashlib.md5(f"fn|{key}|{x['ticker']}".encode()).hexdigest())[:n]
def one(day):
    out, on = G["out"], G["on"]; f = out / f"{day.date()}.json"
    if f.exists(): return
    try:
        so = os.dup(1); P = G["P"]; first = G["cal"][max(0, G["cal"].get_loc(day) - KEEP)]; p = P[(P.date >= first) & (P.date <= day)]
        last = p[p.date == day]; names = set(last.ticker[last.ok]); uni = {t: G["uni"][t] for t in names if t in G["uni"]}
        F = G["F"]; fund = F[(F.date >= first) & (F.date <= day)]; mem = {m for v in N._VB.load()["baskets"].values() for m in v["constituents"]} if on else set()
        panel = pd.concat([p[p.ticker.isin(set(uni) | mem)], fund])[["date", "ticker", "open", "high", "low", "close", "volume"]].sort_values(["ticker", "date"])
        doc, rows, money, lev = N.night(panel, uni, on); ratio = dict(zip(last.ticker, last.ratio)); EL = N.EL
        slim = lambda t, lv, su, tac, extra=None: {"ticker": t, "breaks": lv["breaks"], "supports": lv["supports"], "range": lv["range"], "ema50": lv["ema50"], "avg_vol": lv["avg_vol"], "buy": (su or {}).get("buy"),
                                                   "tactics": tac, "setup": (su or {}).get("name"), "ratio": ratio.get(t), **(extra or {})}
        lst = [slim(x["ticker"], x, {"buy": x["buy"], "name": x["setup"]["name"]}, x["tactics"], {"money": x["money"], "etf": uni[x["ticker"]]["gics_etf"]}) for x in doc["names"]]
        C = {"no_money": [], "no_leader": [], "no_setup": []}; cnt = {"list_stocks": len(uni), "graded": len(rows), "in_leading_group": 0, "leader_in_it": 0}
        for r in rows:
            m, ld, nb = bool(money(r).get("ok")), bool(r["layers"]["leader"]["ok"]), EL.no_buys(r); cnt["leader_in_it"] += m and ld
            k = "no_money" if (not m and ld and not nb) else "no_leader" if (m and not ld and not nb) else "no_setup" if (m and ld) else None
            if k: C[k].append(r)
        cnt["in_leading_group"] = sum(bool(money({"ticker": t}).get("ok")) for t in uni); on_list = {x["ticker"] for x in lst}; comp = {}
        for k, L in C.items():
            comp[k] = []
            for r in pick([r for r in L if r["ticker"] not in on_list], f"{k}|{day.date()}", 60):
                su = EL.setup_read(r); lv = lev(r["ticker"], r, (su or {}).get("buy"))
                if lv is None: continue
                if not su and k != "no_setup":
                    su = EL.unr_waiting(lv, r.get("close"))
                    if not su: continue
                comp[k].append(slim(r["ticker"], lv, su, EL.tactics_for(su, r) if su else ["take-back"]))
                if len(comp[k]) == 20: break
        byt = {t: g for t, g in panel[panel.ticker.isin({x["ticker"] for x in pick([{"ticker": t} for t in uni], f"floor|{day.date()}", 20)})].groupby("ticker")}; comp["floor"] = []
        for t, g in byt.items():
            y = [{"d": str(a)[:10], "o": b, "h": c, "l": d_, "c": e, "v": v} for a, b, c, d_, e, v in g.tail(260)[["date", "open", "high", "low", "close", "volume"]].itertuples(index=False)]
            lv = N.TC.levels_for(t, y, None, None)
            if lv: comp["floor"].append(slim(t, lv, None, ["take-back"]))
        f.write_text(json.dumps({"night": str(day.date()), "themes": on, "counts": {**cnt, **doc["funnel"], "execution_list": len(lst)}, "status": doc["status"], "list": lst, "compare": comp}, default=float))
    except Exception: (out / f"{day.date()}.err").write_text(traceback.format_exc())
if __name__ == "__main__":
    raw, out, on = sys.argv[1], Path(sys.argv[2]) / sys.argv[3], sys.argv[3] == "on"; out.mkdir(parents=True, exist_ok=True); L = json.loads((Path(raw) / "list.json").read_text()); names = json.loads((Path(raw) / "rawnames.json").read_text())
    with Pool(4) as p: x = [d for d in p.map(load, [(raw, t) for t in names], chunksize=32) if d is not None]
    G["P"] = pd.concat(x, ignore_index=True); del x
    pan = pd.concat([pd.read_parquet(N.AQ / f"data/panel_{k}.parquet") for k in ("deep", "daily")]); pan["date"] = pd.to_datetime(pan["date"]).astype("datetime64[ns]")
    G["F"] = pan[pan.ticker.isin([e for e, _ in N.BR.SECTORS] + ["SPY", "QQQ", "IWM"])].drop_duplicates(["ticker", "date"], keep="last").sort_values(["ticker", "date"])
    cal = pd.DatetimeIndex(sorted(G["F"][G["F"].ticker == "SPY"].date)); G["cal"] = cal[cal <= RT.END]; U = json.loads((N.AQ / "data/universe.json").read_text())["tickers"]
    def info(t):
        if t in U: return U[t]
        v = L.get(t) or {}; e, nm = feed.SECTOR_FUND.get(v.get("sector") or "", (None, v.get("sector"))); return {"name": v.get("companyName"), "sector": v.get("sector"), "industry": v.get("industry"), "gics_etf": e, "gics_sector_name": nm}
    G["uni"] = {t: info(t) for t in names}; G["out"], G["on"] = out, on; off = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    c = G["cal"]; nights = list(c[(c >= "2021-01-04")][off::5]); nights = [d for d in nights if c.get_loc(d) + 1 < len(c)]; nights = nights[:int(sys.argv[5])] if len(sys.argv) > 5 else nights; print(len(nights), "nights", flush=True)
    with Pool(4, maxtasksperchild=8) as p: list(p.imap_unordered(one, nights))
    print("done", len(list(out.glob("*.json"))), "failed", len(list(out.glob("*.err"))))
