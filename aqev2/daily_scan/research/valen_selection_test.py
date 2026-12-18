"""Valen's selection and his undercut-and-reclaim entry on 5-minute bars (research only; no gate, no page).

    python aqev2/daily_scan/research/valen_selection_test.py --cache DIR --out FILE.json
        [--panel P] [--deep D] [--universe U] [--fetch-only]

The rows, definitions and outcomes are pre-registered in valen_selection_2026-12-18.md (committed before any result).
Row 3 (earnings acceleration) was dropped by PM ruling before any result: no earnings or catalyst input anywhere.

  Row 1  #236's I1 trades (valen_mb_intraday: break of his line 09:35-11:30, stop the low so far) restricted to a top-5
         theme (5- or 21-session basket return, the night before) AND strength 90+ on 1, 3 and 6 months.
  Row 2  Row 1 plus worst-days strength (ours: of SPY's 3 worst days in the last 10 sessions, the stock's low held
         above its prior day's low on at least 2).
  Row 4  The reclaim entry on every name in his universe: the prior day's low or the 21-day EMA (support only if the
         prior close was above it) is traded under by a bar starting 09:30-09:55; then the first bar from the undercut
         on, starting by 11:25, closes above the level and the session VWAP; fill at that close; stop the day's low so
         far; skip if the stop is more than one 20-day average daily range away.
  Row 5  Row 4 restricted to the row-2 selection.
  Row 6  Row 4 on Risk-on Weather nights (#236's rebuild).
  Row 7  The row-2 selection with no entry pattern: next open, stop one daily range under it.
  Base   every name in his universe on the same nights, next open, stop one daily range under; nights weighted by
         the row's trades.

Outcomes as #236: +15% / -10% touched within 20 sessions from the entry day, R over 20 sessions, his management
(3R a third off, stop to entry, rest out on a daily close under the 21-day EMA, max 60 sessions), 0.1% round-trip
cost, luck range = middle 90% of 2,000 calendar-month re-draws. Raw 5-minute bars stay in --cache (never committed).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
AQ = HERE.parents[2]
ROOT = HERE.parents[3]
sys.path.insert(0, str(AQ))
sys.path.insert(0, str(AQ / "daily_scan"))
sys.path.insert(0, str(HERE.parent))
import valen_mb_intraday as VI  # noqa: E402
import valen_mb_measure as VM  # noqa: E402

FWD, HOLD_MAX, COST = VI.FWD, VI.HOLD_MAX, VI.COST
TOP_N, THEME_WINDOWS = 5, (5, 21)                 # PB 184: top 5 on the 1-week or 1-month list
STRENGTH_ALL, STRENGTH_ALL_MIN = (21, 63, 126), 90.0   # PB 227-228, 277: 90+ on 1, 3 and 6 months
WORST_LOOKBACK, WORST_N, WORST_HELD = 10, 3, 2    # ours (PB 229 gives no number)
UNDERCUT_LAST, RECLAIM_LAST = "09:55", "11:25"    # bar start times: the first 30 minutes; the bar that ends 11:30
SAMPLE_ONE_IN = 3   # rows 4 and 6: one name-week in three (fixed hash, set before any result; the plan's rate limit)


def in_sample(tk: str, day: str) -> bool:
    """Rows 4 and 6 run on a fixed one-in-three sample of name-weeks (Monday-Friday), chosen by a hash of the name and
    the week's Monday, decided before any result was seen: the full pull (about 29,000 calls) would take about four
    hours at the rate FMP allowed. Row 5 (the selection) uses every candidate."""
    d = pd.Timestamp(day)
    mon = str((d - pd.Timedelta(days=d.dayofweek)).date())
    return int(hashlib.md5(f"{tk}|{mon}".encode()).hexdigest(), 16) % SAMPLE_ONE_IN == 0


# ---- the selection frames (read at the close of night t) ----------------------------------------------------------
def selection(W: dict, S: list[str], bk: dict) -> dict[str, pd.DataFrame]:
    from engine import themes as TH  # noqa: PLC0415
    C = W["close"]
    idx = {n: s for n, info in bk.items() if not (s := TH._index(C, info.get("constituents") or [])).empty}
    frame = pd.DataFrame(idx).reindex(C.index)
    top = None
    for n in THEME_WINDOWS:
        rk = frame.pct_change(n, fill_method=None).rank(axis=1, ascending=False, method="min")
        top = (rk <= TOP_N) if top is None else (top | (rk <= TOP_N))
    col = {t: i for i, t in enumerate(S)}
    in_top = np.zeros((len(C.index), len(S)), bool)
    for name in frame.columns:
        mem = [col[t] for t in bk[name].get("constituents") or [] if t in col]
        if mem:
            in_top[:, mem] |= top[name].to_numpy()[:, None]
    theme = pd.DataFrame(in_top, index=C.index, columns=S)
    CS = C[S]
    strong = None
    for n in STRENGTH_ALL:
        pct = (CS / CS.shift(n) - 1).rank(axis=1, pct=True) * 100
        ok = pct >= STRENGTH_ALL_MIN
        strong = ok if strong is None else (strong & ok)
    spy = C["SPY"].pct_change(fill_method=None).to_numpy()
    L = W["low"][S].to_numpy(float)
    held = np.zeros_like(L, dtype=bool)
    held[1:] = L[1:] > L[:-1]
    worst = np.zeros_like(held)
    for i in range(WORST_LOOKBACK, len(C.index)):
        win = np.arange(i - WORST_LOOKBACK + 1, i + 1)
        r = spy[win]
        if np.isnan(r).any():
            continue
        w3 = win[np.argsort(r)[:WORST_N]]
        worst[i] = held[w3].sum(axis=0) >= WORST_HELD
    worst = pd.DataFrame(worst, index=C.index, columns=S)
    first_theme = frame.pct_change(21, fill_method=None).dropna(how="all").index.min()
    return {"theme": theme, "strong": strong.fillna(False).astype(bool), "worst": worst,
            "theme_history_from": str(first_theme.date()) if pd.notna(first_theme) else None, "baskets": int(frame.shape[1])}


# ---- one path walk, the same rules as valen_mb_intraday.simulate ---------------------------------------------------
def walk(path: list, daily_from: int, e: float, stop: float, dd: dict, b: int) -> dict | None:
    end = b + FWD - 1
    if end >= len(dd["c"]):
        return None
    risk = e - stop
    win = path[:daily_from + FWD - 1]
    up, dn = e * 1.15, e * 0.90
    uh = dh = False
    exit_px, stopped_day, two_r = None, False, None
    for n_, (o_, h_, l_, c_, kind) in enumerate(win):
        uh |= bool(h_ >= up)
        dh |= bool(l_ <= dn)
        hit = l_ <= stop
        if two_r is None:
            two_r = "stop" if hit else "2R" if h_ >= e + 2 * risk else None
        if exit_px is None and hit:
            exit_px = stop if kind == "entry" else min(float(o_), stop)
            stopped_day = n_ < daily_from
    r20 = ((exit_px if exit_px is not None else float(dd["c"][end])) - e) / risk
    out = {"closed": True, "up15": uh, "down10": dh, "stopped": exit_px is not None, "stopped_entry_day": stopped_day,
           "two_r_first": two_r == "2R", "r": round(r20, 3), "r_cost": round(r20 - COST * e / risk, 3),
           "risk_pct": round(risk / e * 100, 2)}
    for name in ("ema21", "ema9"):
        out[f"r_his_{name}"] = VI.his_management(path, daily_from, dd, b, e, stop, dd[name])
    return out


def daily_tail(dd: dict, b: int) -> list:
    return [(dd["o"][j], dd["h"][j], dd["l"][j], dd["c"][j], j) for j in range(b + 1, min(b + HOLD_MAX, len(dd["c"]) - 1) + 1)]


def open_entry(dd: dict, t: int, rng: float) -> dict | None:
    """Next open, stop one daily range under it (the base rate and row 7)."""
    b = t + 1
    if b >= len(dd["c"]) or not np.isfinite(rng) or rng <= 0:
        return None
    e = float(dd["o"][b])
    stop = e - rng
    if stop <= 0:
        return None
    path = [(e, dd["h"][b], dd["l"][b], dd["c"][b], "entry")] + daily_tail(dd, b)
    return walk(path, 1, e, stop, dd, b)


# ---- the reclaim entry --------------------------------------------------------------------------------------------
def reclaim(df: pd.DataFrame, levels: dict[str, float], rng: float, dd: dict, b: int) -> dict:
    O, H, L, C, V = (df[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
    hm = df["hm"].to_numpy()
    tp = (H + L + C) / 3
    cv = np.cumsum(V)
    vwap = np.where(cv > 0, np.cumsum(tp * V) / np.where(cv > 0, cv, 1), np.cumsum(tp) / np.arange(1, len(tp) + 1))
    best = None
    for name, lv in levels.items():
        under = [k for k in range(len(df)) if hm[k] <= UNDERCUT_LAST and L[k] < lv]
        if not under:
            continue
        rec = [k for k in range(under[0], len(df)) if hm[k] <= RECLAIM_LAST and C[k] > lv and C[k] > vwap[k]]
        if not rec:
            continue
        cand = (rec[0], -lv, name, lv)
        if best is None or cand < best:
            best = cand
    if best is None:
        return {"skip": "undercut but no reclaim by 11:30" if any(
            (hm[k] <= UNDERCUT_LAST and L[k] < lv) for lv in levels.values() for k in range(len(df))) else "no undercut in the first 30 minutes"}
    k, _, name, lv = best
    e = float(C[k])
    stop = float(L[:k + 1].min())
    risk = e - stop
    if risk <= 0:
        return {"skip": "stop not under the fill"}
    if not np.isfinite(rng) or risk > rng:
        return {"skip": "stop more than one daily range away"}
    path = [(O[j], H[j], L[j], C[j], "intra") for j in range(k + 1, len(df))]
    daily_from = len(path)
    path += daily_tail(dd, b)
    y = walk(path, daily_from, e, stop, dd, b)
    if y is None:
        return {"skip": "20 sessions not run yet"}
    return {**y, "entry_time": hm[k], "entry": round(e, 4), "stop": round(stop, 4), "level": name,
            "risk_range": round(risk / rng, 2)}


# ---- the 5-minute pull, one call per name per week ----------------------------------------------------------------
def fetch_weekly(items: list[dict], cache: Path, workers: int = 6, per_sec: float = 3.0) -> None:
    """Same bars and same per-day cache files as valen_mb_intraday.fetch, but one call per name per Monday-Friday week
    (checked: a week's call returns exactly the bars of the five one-day calls; one call holds up to about 8 sessions).
    Under 4.5 calls a second (SHARED.md)."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    import requests
    cache.mkdir(parents=True, exist_ok=True)
    groups: dict[tuple[str, str], set[str]] = defaultdict(set)
    for x in items:
        if not (cache / f"{x['ticker']}_{x['entry_date']}.json").exists():
            day = pd.Timestamp(x["entry_date"])
            groups[(x["ticker"], str((day - pd.Timedelta(days=day.dayofweek)).date()))].add(x["entry_date"])
    todo = sorted(groups.items())
    print(f"5-minute pull: {sum(len(v) for _, v in todo)} sessions in {len(todo)} weekly calls", flush=True)
    lock, last = threading.Lock(), [0.0]
    local = threading.local()
    done = [0]

    def one(item):
        (tk, mon), days = item
        if not hasattr(local, "s"):
            local.s = requests.Session()
            local.s.headers.update({"apikey": "proxy-injected", "User-Agent": "aqev2-research"})
        fri = str((pd.Timestamp(mon) + pd.Timedelta(days=4)).date())
        body = None
        for attempt in range(8):
            with lock:
                wait = last[0] + 1 / per_sec - time.time()
                if wait > 0:
                    time.sleep(wait)
                last[0] = time.time()
            try:
                r = local.s.get(VI.FMP, params={"symbol": tk, "from": mon, "to": fri}, timeout=60)
                if r.status_code == 429:
                    time.sleep(10 * (attempt + 1))   # the plan's limit is shared with other sessions
                    continue
                body = r.json() if r.status_code == 200 else {"error": r.status_code}
                break
            except (requests.RequestException, ValueError):
                time.sleep(2 * (attempt + 1))
        if body is None:
            return
        for day in days:
            part = [b for b in body if str(b.get("date", ""))[:10] == day] if isinstance(body, list) else body
            (cache / f"{tk}_{day}.json").write_text(json.dumps(part), encoding="utf-8")
        with lock:
            done[0] += 1
            if done[0] % 500 == 0:
                print(f"  {done[0]} of {len(todo)} calls", flush=True)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, todo))


# ---- summaries ----------------------------------------------------------------------------------------------------
def base_same_days(rows: list[dict], base: dict[str, list[dict]]) -> dict:
    cnt = Counter(x["date"] for x in rows)
    acc, w = defaultdict(float), 0
    for day, n in cnt.items():
        bs = base.get(day) or []
        if not bs:
            continue
        w += n
        for k in ("up15", "down10", "r", "r_cost", "r_his_ema21"):
            vals = [float(x[k]) for x in bs if x.get(k) is not None]
            if vals:
                acc[k] += n * float(np.mean(vals))
    if not w:
        return {"nights_weight": 0}
    return {"trades_matched": w, "up15": round(acc["up15"] / w * 100, 1), "down10": round(acc["down10"] / w * 100, 1),
            "avg_r": round(acc["r"] / w, 2), "avg_r_cost": round(acc["r_cost"] / w, 2), "avg_r_his_ema21": round(acc["r_his_ema21"] / w, 2)}


def row_out(rows: list[dict], base: dict) -> dict:
    s = VI.summary(rows)
    s["base_same_days"] = base_same_days(rows, base)
    if rows:
        s["by_year"] = VI.breakdown(rows, lambda x: x["date"][:4])
        r_ = sorted(x["r"] for x in rows)
        s["avg_r_without_best_5"] = round(sum(r_[:-5]) / (len(r_) - 5), 2) if len(r_) > 10 else None
        s["best_5_r"] = r_[-5:]
    return s


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=str(ROOT / "aqev2/data/panel_daily.parquet"))
    ap.add_argument("--deep", default=str(ROOT / "aqev2/data/panel_deep.parquet"))
    ap.add_argument("--universe", default=str(ROOT / "aqev2/data/universe.json"))
    ap.add_argument("--cache", required=True, help="folder for the raw 5-minute bars (outside git)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fetch-only", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    # #236's I1 trades, rebuilt by its own code
    trades, daily_i1, meta = VI.ready_trades(SimpleNamespace(panel=a.panel, deep=a.deep, universe=a.universe, limit=0))
    print(f"{len(trades)} READY nights traded through the line ({time.time() - t0:.0f}s)", flush=True)
    # frames for the selection, the universe and the reclaim candidates
    p, _ = VM.load(a.panel, a.deep)
    uni = json.loads(Path(a.universe).read_text(encoding="utf-8"))["tickers"]
    from engine import baskets as VB  # noqa: PLC0415
    bk = VB.load()["baskets"]
    have = set(p["ticker"].unique())
    stocks = [t for t in uni if t in have]
    W = VM.wide(p, stocks + ["SPY", "QQQ"] + [t for b_ in bk.values() for t in b_.get("constituents") or []])
    S = [t for t in stocks if t in W["close"].columns]
    U = VM.his_universe(W, S)
    SEL = selection(W, S, bk)
    weather = VI.rebuilt_weather(W, S)
    dates = W["close"].index
    print(f"frames ({time.time() - t0:.0f}s); theme ranks from {SEL['theme_history_from']} on {SEL['baskets']} baskets", flush=True)

    def sel_at(tk: str, day: str) -> tuple[bool, bool]:
        ts = pd.Timestamp(day)
        s1 = bool(SEL["theme"].at[ts, tk] and SEL["strong"].at[ts, tk])
        return s1, bool(s1 and SEL["worst"].at[ts, tk])

    daily, cands, base, row7 = {}, [], defaultdict(list), []
    for tk in S:
        o, h, l, c = (W[k][tk].to_numpy(float) for k in ("open", "high", "low", "close"))
        ok = np.isfinite(c) & np.isfinite(o) & np.isfinite(h) & np.isfinite(l)
        if ok.sum() < 300:
            continue
        idx = np.flatnonzero(ok)
        o, h, l, c = o[idx], h[idx], l[idx], c[idx]
        d = [str(z)[:10] for z in dates[idx]]
        ua = U[tk].to_numpy()[idx]
        if not ua.any():
            continue
        dd = {"o": o, "h": h, "l": l, "c": c, "d": d, "ema21": pd.Series(c).ewm(span=21, adjust=False).mean().to_numpy(),
              "ema9": pd.Series(c).ewm(span=9, adjust=False).mean().to_numpy()}
        rng20 = pd.Series(h - l).rolling(20).mean().to_numpy()
        th, st, wd = (SEL[k][tk].to_numpy()[idx] for k in ("theme", "strong", "worst"))
        mine = False
        for t in np.flatnonzero(ua):
            b = t + 1
            if b + FWD - 1 >= len(c):
                continue
            y = open_entry(dd, t, rng20[t])
            if y:
                x = {"ticker": tk, "date": d[t], "entry_time": "09:30", "two_r_first": y["two_r_first"], **y}
                base[d[t]].append(x)
                if th[t] and st[t] and wd[t]:
                    row7.append(x)
            levels = {"prior day's low": float(l[t])}
            if c[t] > dd["ema21"][t]:
                levels["21-day EMA"] = float(dd["ema21"][t])
            if l[b] < max(levels.values()):       # the daily low must go under a level for any undercut
                cands.append({"ticker": tk, "date": d[t], "entry_date": d[b], "t": int(t), "levels": levels,
                              "range20": float(rng20[t]), "sel2": bool(th[t] and st[t] and wd[t]),
                              "weather": (weather.get(d[t]) or {}).get("word", "not rebuilt")})
                mine = True
        if mine:
            daily[tk] = dd
    print(f"universe nights {sum(len(v) for v in base.values())}; reclaim candidates {len(cands)} "
          f"({sum(1 for x in cands if x['sel2'])} in the row-2 selection) ({time.time() - t0:.0f}s)", flush=True)
    cache = Path(a.cache)
    for cd in cands:
        cd["sample"] = in_sample(cd["ticker"], cd["entry_date"])
    cands = [cd for cd in cands if cd["sample"] or cd["sel2"]]
    print(f"reclaim candidates kept: {sum(1 for x in cands if x['sample'])} in the one-in-{SAMPLE_ONE_IN} sample, "
          f"{sum(1 for x in cands if x['sel2'])} in the row-2 selection (all kept)", flush=True)
    fetch_weekly(trades + [cd for cd in cands if cd["sel2"]], cache)   # the selection first (row 5 complete)
    fetch_weekly(trades + cands, cache)
    if a.fetch_only:
        return 0

    # rows 1 and 2: #236's I1 on the selection
    cov_i1, i1, r1, r2 = Counter(), [], [], []
    for tr in trades:
        dd = daily_i1[tr["ticker"]]
        b = tr["t"] + 1
        df, why = VI.day_bars(cache, tr["ticker"], tr["entry_date"], dd, b)
        cov_i1[why] += 1
        if df is None:
            continue
        y = VI.simulate(df, tr, dd, b, "I1")
        if "skip" in y:
            continue
        x = {"ticker": tr["ticker"], "date": tr["date"], "weather": (tr["weather"] or {}).get("word"), **y}
        i1.append(x)
        s1, s2 = sel_at(tr["ticker"], tr["date"])
        if s1:
            r1.append(x)
        if s2:
            r2.append(x)
    # rows 4-6: the reclaim
    cov_r, skips, r4 = defaultdict(Counter), defaultdict(Counter), []
    for cd in cands:
        dd = daily[cd["ticker"]]
        b = cd["t"] + 1
        df, why = VI.day_bars(cache, cd["ticker"], cd["entry_date"], dd, b)
        grp = [g for g, on in (("row 4 sample", cd["sample"]), ("row-2 selection", cd["sel2"])) if on]
        for g in grp:
            cov_r[g][why] += 1
        if df is None:
            continue
        y = reclaim(df, cd["levels"], cd["range20"], dd, b)
        if "skip" in y:
            for g in grp:
                skips[g][y["skip"]] += 1
            continue
        r4.append({"ticker": cd["ticker"], "date": cd["date"], "sel2": cd["sel2"], "sample": cd["sample"],
                   "weather": cd["weather"], **y})
    r5 = [x for x in r4 if x["sel2"]]
    r4 = [x for x in r4 if x["sample"]]
    r6 = [x for x in r4 if x["weather"] == "RISK ON"]
    rows = {"I1 (all, #236 parent)": i1, "1": r1, "2": r2, "4": r4, "5": r5, "6": r6, "7": row7}
    out = {"meta": {**meta, "theme_history_from": SEL["theme_history_from"], "theme_baskets": SEL["baskets"],
                    "stocks": len(S), "universe_nights": sum(len(v) for v in base.values())},
           "coverage": {"I1 trades": dict(cov_i1), **{f"reclaim candidates, {g}": dict(c) for g, c in cov_r.items()}},
           "reclaim_skips": {g: dict(c) for g, c in skips.items()},
           "rows": {k: row_out(v, base) for k, v in rows.items()},
           "base_all_universe": VI.summary([x for v in base.values() for x in v])}
    out["reclaim_by_level"] = VI.breakdown(r4, lambda x: x["level"])
    out["reclaim_by_entry_time"] = VI.breakdown(r4, lambda x: "before 10:00" if x["entry_time"] < "10:00" else "10:00 to 11:30")
    out["reclaim_by_weather"] = VI.breakdown(r4, lambda x: x["weather"])
    out["trades_row2"] = [{k: x.get(k) for k in ("ticker", "date", "entry_time", "r", "r_his_ema21", "up15", "down10")} for x in r2]
    out["trades_row5"] = [{k: x.get(k) for k in ("ticker", "date", "entry_time", "level", "r", "r_his_ema21", "up15", "down10")} for x in r5]
    Path(a.out).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    keys = ("cases", "up15", "down10", "avg_r", "avg_r_his_ema21", "avg_r_cost", "median_stop_pct", "luck90", "base_same_days")
    print(json.dumps({k: {kk: v.get(kk) for kk in keys} for k, v in out["rows"].items()}, indent=1, default=str))
    print(f"wrote {a.out} in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
