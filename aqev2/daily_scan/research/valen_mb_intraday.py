"""Valen's Momentum Breakout measured on 5-minute bars, the way he trades it (research only; no gate, no page).

    python aqev2/daily_scan/research/valen_mb_intraday.py --cache DIR --out FILE.json
        [--panel P] [--deep D] [--universe U] [--fetch-only] [--limit N]

The READY nights come from the Momentum Breakout grader on this branch (setups.mb_read, walked by valen_mb_measure.py
exactly as the daily-bar measurement walks them): every night a stock in his universe reads READY and is not stretched,
and the next session's daily high trades through his buy line.

For each of those next sessions the 5-minute bars are pulled from FMP (historical-chart/5min, one day per call) into
--cache (raw prices: kept outside git, never committed). Then, per his Playbook (PB = his Playbook text):

  Entry   the first 5-minute bar after the opening range (09:30-09:35 New York) whose high crosses his line, inside
          09:35-11:30 (PB 25: "I trade only the first one to two hours"; PB 345-347, 420-431). Filled at the line, or at
          the bar's open if it opened above the line. Skipped if the fill is more than 5% past the line (PB 979).
  Stop    the low of the day so far (PB 345, 477). When the entry bar opened above the line, its own low comes after the
          fill, so the stop is the low of the bars before it and the entry bar can stop the trade. When the entry bar
          opened below the line, 5-minute bars cannot say whether its low came before or after the break: the main
          reading counts it in the stop (low first); the strict reading leaves it out and counts the trade stopped.
          Skipped if entry minus stop is more than one 20-day average daily range (PB 985).
  Variants  I1 the above; I2 the same with no entry before 10:00 (the PM's habit); I3 his literal wording, "buy the
          opening-range high" (PB 347): the level is the higher of his line and the 09:30 bar's high; I4 = I3 with no
          entry before 10:00. I1_strict = I1 with the strict stop reading.
  Volume  his gate is read at 10:00 (PB 345-347: "confirm with volume ... No volume, no trade"; PB 654: "by each time of
          the morning, a set share of a normal day's volume must already have traded", no number given). Ours: the
          5-minute volume 09:30-10:00 against 15% of the 20-day average daily volume. *_volume_gate rows act on it: a
          trade not yet filled at 10:00 is skipped when the pace is under normal; a trade already filled is sold at the
          10:00 bar's open (unless its stop came first). FMP's 5-minute volume sums to about 70-90% of the daily volume
          (no auctions), which makes this gate a little stricter than a full-tape reading.
  Outcome  after the entry bar, the rest of the day on 5-minute bars, then daily bars, to the end of session 20 counted
          from the entry day (the scan's and the daily measurement's count). +15% / -10% touched (same definitions as the
          daily measurement), the stop touched by any later low (exit at the stop, or the open if it gapped under), a bar
          that holds both the stop and a target counts the stop. R over 20 sessions = stop, or the close of session 20.
          His management (PB 891-919): at 3R a third off (1R banked), stop to breakeven, the rest out on the first daily
          close under the 21-day line (main) or the 9-day line (as the daily measurement did); at most 60 sessions.
  Against  the daily measurement's V0 (stop one daily range under the entry) and V1 (the entry day's final low) on the
          SAME trades. Luck range: the middle 90% of 2,000 re-draws of whole calendar months.
  Weather  the desk's Weather is archived only from Nov 2026. For history the trend-and-breadth half of it is rebuilt
          night by night with market_v2's checks (QQQ daily / weekly / 5-day trend, 4% risers vs fallers today and over
          5 days, net new highs rising, over half above the 40-day): RISK ON at 5+ of 7, RISK OFF at 2 or fewer. The
          cross-asset checks and the PM's own trades are not in it.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve()
AQ = HERE.parents[2]
ROOT = HERE.parents[3]
sys.path.insert(0, str(AQ))
sys.path.insert(0, str(AQ / "daily_scan"))
sys.path.insert(0, str(HERE.parent))
import setups as SU  # noqa: E402
import valen_mb_measure as VM  # noqa: E402

FMP = "https://financialmodelingprep.com/stable/historical-chart/5min"
FWD, HOLD_MAX = 20, 60
FIRST_HALF_HOUR_SHARE = 0.15   # ours: a normal day trades about 15% of its volume by 10:00 (his "set share", PB 654, has no number)
COST = 0.001   # a cost reading only: 0.1% of the price for the round trip (spread and slippage), taken off R
OR_END, WIN_END, PM_START = "09:35", "11:25", "10:00"   # bar start times: 11:25 is the bar that ends 11:30


# ---- the READY-night list (same walk as valen_mb_measure.main) ----------------------------------------------------
def ready_trades(a) -> tuple[list[dict], dict, dict]:
    p, info = VM.load(a.panel, a.deep)
    uni = json.loads(Path(a.universe).read_text(encoding="utf-8"))["tickers"]
    if a.limit:
        uni = {t: v for t, v in list(uni.items())[:a.limit]}
    from engine import baskets as VB  # noqa: PLC0415
    bk = VB.load()["baskets"]
    have = set(p["ticker"].unique())
    stocks = [t for t in uni if t in have]
    W = VM.wide(p, stocks + ["SPY", "QQQ"] + [t for b in bk.values() for t in b.get("constituents") or []])
    S = [t for t in stocks if t in W["close"].columns]
    U = VM.his_universe(W, S)
    TH = VM.theme_leading(W["close"], bk).reindex(columns=S).fillna(False).astype(bool)
    dates = W["close"].index
    weather = rebuilt_weather(W, S)
    trades, daily = [], {}
    for tk in S:
        o, h, l, c, v = (W[k][tk].to_numpy(float) for k in ("open", "high", "low", "close", "volume"))
        ok = np.isfinite(c) & np.isfinite(o) & np.isfinite(h) & np.isfinite(l)
        if ok.sum() < 300:
            continue
        idx = np.flatnonzero(ok)
        o, h, l, c, v = o[idx], h[idx], l[idx], c[idx], np.nan_to_num(v[idx])
        d = dates[idx]
        ua, th = U[tk].to_numpy()[idx], TH[tk].to_numpy()[idx]
        sma50 = pd.Series(c).rolling(50).mean().to_numpy()
        atr = SU._atr(h, l, c)
        rng20 = pd.Series(h - l).rolling(20).mean().to_numpy()
        vol20 = pd.Series(v).rolling(20).mean().to_numpy()
        mine = []
        for r in VM.walk_one(o, h, l, c, v, ua):
            t = r["i"]
            stretched = bool(np.isfinite(atr[t]) and atr[t] > 0 and (c[t] - sma50[t]) / atr[t] >= SU.MB_STRETCH_ATR)
            if not r["ready"] or stretched or not r.get("line"):
                continue
            rd = r["read"]
            x = r["line"]
            mine.append({"ticker": tk, "date": str(d[t])[:10], "entry_date": str(d[t + 1])[:10], "t": int(t),
                         "line": float(rd["line"]), "atr": rd["atr"],
                         "base": "on top of an older base" if rd["on_top_of"] else "short base, 5 to 25 sessions"
                         if rd["base_sessions"] <= 25 else "long base, 26 sessions or more", "range20": float(rng20[t]), "vol20": float(vol20[t]),
                         "theme": bool(th[t]), "weather": weather.get(str(d[t])[:10]),
                         "daily_entry": x["entry"], "daily_past_pct": x["past_buy_pct"], "vol_up": x["vol_up"],
                         "v0": x.get("floor"), "lod": x.get("lod")})
        if mine:
            trades += mine
            daily[tk] = {"o": o, "h": h, "l": l, "c": c, "d": [str(z)[:10] for z in d],
                         "ema21": pd.Series(c).ewm(span=21, adjust=False).mean().to_numpy(),
                         "ema9": pd.Series(c).ewm(span=9, adjust=False).mean().to_numpy()}
    return trades, daily, {"history": info, "first_session": str(dates[0].date()), "last_session": str(dates[-1].date()),
                           "stocks": len(S)}


def rebuilt_weather(W: dict, S: list[str]) -> dict[str, dict]:
    """The trend-and-breadth half of the desk's ONE Weather (market_v2.weather checks), night by night."""
    C, H, L = W["close"][S], W["high"][S], W["low"][S]
    ret = C.pct_change(fill_method=None)
    up4, dn4 = (ret >= 0.04).sum(axis=1), (ret <= -0.04).sum(axis=1)
    n = C.notna().sum(axis=1)
    m40 = C.rolling(40).mean()
    a40 = ((C > m40).where(m40.notna())).mean(axis=1) * 100
    nh = (H >= H.rolling(252, min_periods=200).max()).sum(axis=1)
    nl = (L <= L.rolling(252, min_periods=200).min()).sum(axis=1)
    net = nh - nl
    r5 = up4.rolling(5).sum() / dn4.rolling(5).sum().replace(0, np.nan)
    q = W["close"]["QQQ"].dropna()
    s5, s20, s50 = q.rolling(5).mean(), q.rolling(20).mean(), q.rolling(50).mean()
    wk = q.resample("W-FRI").last().dropna()
    m30 = wk.rolling(30).mean()
    wk_up = (wk > m30) & (m30 > m30.shift(4))
    s20_5, s5_1 = s20.shift(5), s5.shift(1)
    nh8, nh20 = net.rolling(8).mean(), net.rolling(20).mean()
    out = {}
    for dt in q.index:
        if n.get(dt, 0) < 500 or dt not in s50.index or pd.isna(s50.get(dt)):
            continue
        done = wk_up[wk_up.index <= dt]
        checks = [bool(q[dt] > s20[dt] and q[dt] > s50[dt] and s20[dt] > s20_5[dt]),
                  None if done.empty or pd.isna(m30[done.index[-1]]) else bool(done.iloc[-1]),
                  bool(q[dt] > s5[dt] and s5[dt] > s5_1[dt]),
                  bool(up4[dt] > dn4[dt]),
                  None if pd.isna(r5.get(dt)) else bool(r5[dt] >= 1),
                  bool(nh8[dt] > nh20[dt]),
                  None if pd.isna(a40.get(dt)) else bool(a40[dt] > 50)]
        known = [x for x in checks if x is not None]
        if len(known) < 5:
            continue
        share = sum(known) / len(known)
        out[str(dt.date())] = {"word": "RISK ON" if share >= 0.65 else "RISK OFF" if share <= 0.35 else "NEUTRAL",
                               "held": sum(known), "known": len(known)}
    return out


# ---- the 5-minute pull --------------------------------------------------------------------------------------------
def fetch(trades: list[dict], cache: Path) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    s = requests.Session()
    s.headers.update({"apikey": os.environ.get("FMP_API_KEY") or "proxy-injected", "User-Agent": "aqev2-research"})
    todo = sorted({(t["ticker"], t["entry_date"]) for t in trades if not (cache / f"{t['ticker']}_{t['entry_date']}.json").exists()})
    print(f"5-minute pull: {len(todo)} sessions to fetch", flush=True)
    for i, (tk, day) in enumerate(todo):
        for attempt in range(4):
            try:
                r = s.get(FMP, params={"symbol": tk, "from": day, "to": day}, timeout=30)
                if r.status_code == 429:
                    time.sleep(5 * (attempt + 1))
                    continue
                body = r.json() if r.status_code == 200 else {"error": r.status_code}
                (cache / f"{tk}_{day}.json").write_text(json.dumps(body), encoding="utf-8")
                break
            except (requests.RequestException, ValueError):
                time.sleep(2 * (attempt + 1))
        time.sleep(0.25)   # under 4.5 calls a second (SHARED.md)
        if i % 100 == 0:
            print(f"  {i} of {len(todo)}", flush=True)


def day_bars(cache: Path, tk: str, day: str, dd: dict, b: int) -> tuple[pd.DataFrame | None, str]:
    f = cache / f"{tk}_{day}.json"
    if not f.exists():
        return None, "not pulled"
    js = json.loads(f.read_text(encoding="utf-8"))
    if not isinstance(js, list) or not js:
        return None, "no 5-minute bars served"
    df = pd.DataFrame(js)
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"].dt.strftime("%Y-%m-%d") == day].sort_values("date")
    df["hm"] = df["date"].dt.strftime("%H:%M")
    df = df[(df["hm"] >= "09:30") & (df["hm"] <= "15:55")].reset_index(drop=True)
    if df.empty or df["hm"].iloc[0] != "09:30":
        return None, "no 09:30 bar"
    if len(df) < 40:                     # half sessions (42 bars) are real sessions
        return None, "fewer than 40 bars that day"
    # same price basis as the daily file (splits, bad prints)
    if abs(df["open"].iloc[0] / dd["o"][b] - 1) > 0.02 or abs(df["high"].max() / dd["h"][b] - 1) > 0.02:
        return None, "5-minute prices do not match the daily bar"
    return df, "covered"


# ---- one trade ----------------------------------------------------------------------------------------------------
def simulate(df: pd.DataFrame, tr: dict, dd: dict, b: int, variant: str, strict: bool = False) -> dict:
    line = tr["line"]
    O, Hh, Ll, Cc, hm = (df[k].to_numpy(float) if k != "hm" else df[k].to_numpy() for k in ("open", "high", "low", "close", "hm"))
    level = max(line, Hh[0]) if variant in ("I3", "I4") else line
    start = PM_START if variant in ("I2", "I4") else OR_END
    cand = [k for k in range(1, len(df)) if start <= hm[k] <= WIN_END and Hh[k] > level]
    if not cand:
        return {"skip": "no break in the window"}
    k = cand[0]
    e = float(max(O[k], level))
    if (e / line - 1) * 100 > SU.MB_PAST_BUY_PCT:
        return {"skip": "fill more than 5% past the line"}
    opened_above = O[k] >= level
    if opened_above or strict:
        stop = float(min(Ll[:k].min(), O[k]))
        entry_low_counts = True          # the entry bar's own low is after the fill (or counted as such)
    else:
        stop = float(Ll[:k + 1].min())
        entry_low_counts = False
    risk = e - stop
    if risk <= 0:
        return {"skip": "stop not under the fill"}
    if not np.isfinite(tr["range20"]) or risk > tr["range20"] * SU.MB_STOP_MAX_ATR:
        return {"skip": "stop more than one daily range away"}
    end = b + FWD - 1
    if end >= len(dd["c"]):
        return {"skip": "20 sessions not run yet"}
    # the path after the fill: (open, high, low, close, kind)
    path = [(e, Hh[k], Ll[k] if entry_low_counts else np.inf, Cc[k], "entry")]
    path += [(O[j], Hh[j], Ll[j], Cc[j], "intra") for j in range(k + 1, len(df))]
    daily_from = len(path)
    path += [(dd["o"][j], dd["h"][j], dd["l"][j], dd["c"][j], j) for j in range(b + 1, min(b + HOLD_MAX, len(dd["c"]) - 1) + 1)]
    win = path[:daily_from + FWD - 1]          # the entry day plus sessions b+1..b+19
    up, dn = e * 1.15, e * 0.90
    uh = dh = False
    first = None
    exit_px, stopped_on_entry_day, two_r = None, False, None
    for n_, (o_, h_, l_, c_, kind) in enumerate(win):
        u, d = h_ >= up, l_ <= dn
        if (u or d) and first is None:
            first = "same day" if (u and d) else "up" if u else "down"
        uh |= bool(u)
        dh |= bool(d)
        hit = l_ <= stop
        if two_r is None:
            two_r = "stop" if hit else "2R" if h_ >= e + 2 * risk else None
        if exit_px is None and hit:
            exit_px = stop if kind == "entry" else min(float(o_), stop)
            stopped_on_entry_day = n_ < daily_from
    r20 = ((exit_px if exit_px is not None else float(dd["c"][end])) - e) / risk
    v = df["volume"].to_numpy(float)
    pace = float(v[hm < "10:00"].sum()) / (FIRST_HALF_HOUR_SHARE * tr["vol20"]) if tr.get("vol20") else None
    i10 = [n_ for n_ in range(k + 1, len(df)) if hm[n_] == PM_START]
    stopped_before_10 = None
    if i10:
        lows = [Ll[j] for j in range(k + 1, i10[0])] + ([Ll[k]] if entry_low_counts else [])
        stopped_before_10 = bool(lows and min(lows) <= stop)
    exit10_r = round((O[i10[0]] - e) / risk, 3) if i10 else None
    out = {"pace_10": None if pace is None else round(pace, 2), "exit10_r": exit10_r, "stopped_before_10": stopped_before_10,
           "entry_time": hm[k], "entry": round(e, 4), "stop": round(stop, 4), "risk_pct": round(risk / e * 100, 2),
           "risk_range": round(risk / tr["range20"], 2), "past_line_pct": round((e / line - 1) * 100, 2),
           "opened_above": bool(opened_above), "closed": True, "up15": uh, "down10": dh, "first": first,
           "stopped": exit_px is not None, "stopped_entry_day": stopped_on_entry_day, "r": round(r20, 3),
           "two_r_first": two_r == "2R", "r_cost": round(r20 - COST * e / risk, 3)}
    for name in ("ema21", "ema9"):
        out[f"r_his_{name}"] = his_management(path, daily_from, dd, b, e, stop, dd[name])
    return out


def his_management(path, daily_from, dd, b, e, stop, ema) -> float | None:
    """PB 891-919: at 3R sell a third (1R banked), stop to breakeven, the rest out on the first daily close under the
    line. A bar that holds both the stop and 3R counts the stop. At most 60 sessions."""
    if b + HOLD_MAX >= len(dd["c"]):
        return None
    risk = e - stop
    left, banked, st, took = 1.0, 0.0, stop, False
    for n_, (o_, h_, l_, c_, kind) in enumerate(path):
        if l_ <= st:
            px = st if kind == "entry" else min(float(o_), st)
            return round(banked + left * (px - e) / risk, 3)
        if not took and h_ >= e + 3 * risk:
            banked, left, st, took = 1.0, 2 / 3, e, True
        if n_ == daily_from - 1 and took and dd["c"][b] < ema[b]:      # the entry day's close
            return round(banked + left * (float(dd["c"][b]) - e) / risk, 3)
        if n_ >= daily_from and took and c_ < ema[kind]:
            return round(banked + left * (float(c_) - e) / risk, 3)
    return round(banked + left * (float(dd["c"][b + HOLD_MAX]) - e) / risk, 3)


# ---- summaries ----------------------------------------------------------------------------------------------------
def summary(rows: list[dict], r_cols=("r", "r_his_ema21", "r_his_ema9", "r_cost")) -> dict:
    df = pd.DataFrame([x for x in rows if x.get("closed")])
    if df.empty:
        return {"cases": 0}
    df["month"] = pd.to_datetime(df["date"]).dt.to_period("M")
    for c in ("up15", "down10"):
        df[c] = df[c].astype(float)
    out = {"cases": int(len(df)), "names": int(df["ticker"].nunique()),
           "up15": round(df["up15"].mean() * 100, 1), "down10": round(df["down10"].mean() * 100, 1)}
    cols = ["up15", "down10"]
    for c in r_cols:
        if c in df and df[c].notna().any():
            out[f"avg_{c}"] = round(float(df[c].mean()), 2)
            out[f"n_{c}"] = int(df[c].notna().sum())
    if "r" in df:
        cols.append("r")
        out.update({"median_r": round(float(df["r"].median()), 2), "win": round(float((df["r"] > 0).mean() * 100), 1),
                    "stopped": round(float(df["stopped"].mean() * 100), 1)})
    if "stopped_entry_day" in df:
        out["stopped_entry_day"] = round(float(df["stopped_entry_day"].mean() * 100), 1)
        out["two_r_before_stop"] = round(float(df["two_r_first"].mean() * 100), 1)
        out["entry_before_10"] = round(float((df["entry_time"] < "10:00").mean() * 100), 1)
    if "risk_pct" in df:
        out["median_stop_pct"] = round(float(df["risk_pct"].median()), 2)
    if df["month"].nunique() >= 3:
        out["luck90"] = VM.month_ranges(df, cols)
        for c in r_cols[1:]:
            if c in df and df[c].notna().sum() > 10:
                m = df.dropna(subset=[c])
                out["luck90"][c] = VM.month_ranges(m, [c])[c]
    return out


def breakdown(rows: list[dict], key) -> dict:
    g: dict = {}
    for x in rows:
        g.setdefault(key(x), []).append(x)
    return {str(k): {kk: v for kk, v in summary(v).items() if kk in ("cases", "up15", "down10", "avg_r", "avg_r_his_ema21", "win")}
            for k, v in sorted(g.items(), key=lambda z: str(z[0]))}


def daily_row(tr: dict, key: str) -> dict | None:
    y = tr.get(key)
    if not y or not y.get("closed"):
        return None
    return {"ticker": tr["ticker"], "date": tr["date"], "closed": True, "up15": y["up15"], "down10": y["down10"],
            "r": y["r"], "r_his_ema9": y.get("r_his"), "stopped": y["stopped"], "risk_pct": y["risk_pct"]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=str(ROOT / "aqev2/data/panel_daily.parquet"))
    ap.add_argument("--deep", default=str(ROOT / "aqev2/data/panel_deep.parquet"))
    ap.add_argument("--universe", default=str(ROOT / "aqev2/data/universe.json"))
    ap.add_argument("--cache", required=True, help="folder for the raw 5-minute bars (outside git)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fetch-only", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    t0 = time.time()
    trades, daily, meta = ready_trades(a)
    print(f"{len(trades)} READY nights whose next session traded through the line ({time.time() - t0:.0f}s)", flush=True)
    ready_csv = AQ / "daily_scan/pack/valen_mb_ready_nights.csv"
    check = None
    if ready_csv.exists():   # the grader's own READY-night list: the two must be the same nights
        rc = pd.read_csv(ready_csv)
        theirs = {(r.ticker, r.date) for r in rc[rc["next_day_traded_through_line"]].itertuples()}
        mine = {(t["ticker"], t["date"]) for t in trades}
        check = {"csv": len(theirs), "here": len(mine), "only_in_csv": len(theirs - mine), "only_here": len(mine - theirs)}
        print(f"against {ready_csv.name}: {check}", flush=True)
    cache = Path(a.cache)
    fetch(trades, cache)
    if a.fetch_only:
        return 0
    cov = Counter()
    res = {v: [] for v in ("I1", "I2", "I3", "I4", "I1_strict")}
    skips = {v: Counter() for v in res}
    for tr in trades:
        dd = daily[tr["ticker"]]
        b = tr["t"] + 1
        df, why = day_bars(cache, tr["ticker"], tr["entry_date"], dd, b)
        cov[why] += 1
        tr["coverage"] = why
        if df is None:
            continue
        for v in res:
            y = simulate(df, tr, dd, b, v.split("_")[0], strict=v.endswith("strict"))
            if "skip" in y:
                skips[v][y["skip"]] += 1
                continue
            res[v].append({"ticker": tr["ticker"], "date": tr["date"], "entry_date": tr["entry_date"],
                           "weather": (tr["weather"] or {}).get("word", "not rebuilt"), "theme": tr["theme"], "base": tr["base"], **y})
    # his volume gate read at 10:00 and acted on (PB 345-347 "confirm with volume ... No volume, no trade"): a trade whose pace
    # by 10:00 is under normal is skipped if it had not filled yet, or sold at the 10:00 bar's open if it had (unless the
    # stop came first). Pace = 5-minute volume 09:30-10:00 over 15% of the 20-day average daily volume (ours).
    for v in ("I1", "I3"):
        rows_p = []
        for x in res[v]:
            if x["pace_10"] is None:
                continue
            if x["pace_10"] >= 1:
                rows_p.append(x)
            elif x["entry_time"] < PM_START and x["exit10_r"] is not None:
                y = dict(x)
                if not x["stopped_before_10"]:
                    y.update({"r": x["exit10_r"], "r_his_ema21": x["exit10_r"], "r_his_ema9": x["exit10_r"],
                              "r_cost": round(x["exit10_r"] - COST * x["entry"] / (x["entry"] - x["stop"]), 3), "stopped": False,
                              "stopped_entry_day": False, "two_r_first": False, "sold_at_10": True})
                rows_p.append(y)
        res[v + "_volume_gate"] = rows_p
    for v in ("I2", "I4"):
        res[v + "_volume_gate"] = [x for x in res[v] if (x["pace_10"] or 0) >= 1]
    by_key = {(t["ticker"], t["date"]): t for t in trades}
    out = {"meta": meta, "ready_traded": len(trades), "ready_list_check": check, "coverage": dict(cov),
           "coverage_by_year": {str(y): dict(Counter(t["coverage"] for t in trades if t["date"][:4] == y))
                                for y in sorted({t["date"][:4] for t in trades})},
           "skips": {v: dict(c) for v, c in skips.items()}, "rows": {}, "same_trades": {}, "by_year": {}, "by_weather": {},
           "by_theme": {}}
    v0_all = [x for t in trades if t["daily_past_pct"] <= SU.MB_PAST_BUY_PCT and (x := daily_row(t, "v0"))]
    v1_all = [x for t in trades if t["daily_past_pct"] <= SU.MB_PAST_BUY_PCT and t["vol_up"] and t.get("lod")
              and (t["lod"].get("risk_atr") or 9) <= SU.MB_STOP_MAX_ATR and (x := daily_row(t, "lod"))]
    out["daily_rows_from_this_list"] = {"V0": summary(v0_all, ("r", "r_his_ema9")), "V1": summary(v1_all, ("r", "r_his_ema9"))}
    for v, rows in res.items():
        out["rows"][v] = summary(rows)
        keys = [(x["ticker"], x["date"]) for x in rows]
        v0 = [x for k in keys if (x := daily_row(by_key[k], "v0")) and by_key[k]["daily_past_pct"] <= SU.MB_PAST_BUY_PCT]
        lod = [x for k in keys if (x := daily_row(by_key[k], "lod"))]
        v1 = [x for k in keys if (t := by_key[k])["vol_up"] and t.get("lod") and (t["lod"].get("risk_atr") or 9) <= SU.MB_STOP_MAX_ATR
              and t["daily_past_pct"] <= SU.MB_PAST_BUY_PCT and (x := daily_row(t, "lod"))]
        k_v0 = {(x["ticker"], x["date"]) for x in v0}
        k_v1 = {(x["ticker"], x["date"]) for x in v1}
        k_vol = {(t["ticker"], t["date"]) for t in trades if t["vol_up"]}
        k_rng = {(t["ticker"], t["date"]) for t in trades if t.get("lod") and (t["lod"].get("risk_atr") or 9) <= SU.MB_STOP_MAX_ATR}
        out.setdefault("filters", {})[v] = {
            "volume above the day before (full day, known only at the close)": summary([x for x in rows if (x["ticker"], x["date"]) in k_vol]),
            "the day's final low within one range (known only at the close)": summary([x for x in rows if (x["ticker"], x["date"]) in k_rng]),
            "pace by 10:00 at least normal (ours: 15% of a normal day)": summary([x for x in rows if (x["pace_10"] or 0) >= 1]),
            "pace by 10:00 at least twice normal": summary([x for x in rows if (x["pace_10"] or 0) >= 2]),
            "pace by 10:00 under normal": summary([x for x in rows if x["pace_10"] is not None and x["pace_10"] < 1])}
        out["same_trades"][v] = {"intraday_on_v0_trades": summary([x for x in rows if (x["ticker"], x["date"]) in k_v0]),
                                 "intraday_on_v1_trades": summary([x for x in rows if (x["ticker"], x["date"]) in k_v1]),
                                 "V0_daily": summary(v0, ("r", "r_his_ema9")),
                                 "V1_stop_daily_final_low": summary(lod, ("r", "r_his_ema9")),
                                 "V1_proper_subset": summary(v1, ("r", "r_his_ema9"))}
        out["by_year"][v] = breakdown(rows, lambda x: x["date"][:4])
        out["by_weather"][v] = breakdown(rows, lambda x: x["weather"])
        out["by_theme"][v] = breakdown(rows, lambda x: "leading theme" if x["theme"] else "not in a leading theme")
        out.setdefault("by_base", {})[v] = breakdown(rows, lambda x: x["base"])
        out["by_open"] = out.get("by_open", {})
        out["by_open"][v] = breakdown(rows, lambda x: "entry bar opened above the level" if x["opened_above"] else "broke during the bar")
    out["entry_time_hist"] = dict(sorted(Counter(x["entry_time"][:4] + "x" for x in res["I1"]).items()))
    for v in ("I1", "I2"):
        r_ = sorted(x["r"] for x in res[v])
        out.setdefault("concentration", {})[v] = {
            "avg_r_without_best_5": round(sum(r_[:-5]) / max(len(r_) - 5, 1), 2) if len(r_) > 5 else None,
            "best_5_r": r_[-5:], "share_of_trades_with_stop_under_half_pct": round(
                sum(1 for x in res[v] if x["risk_pct"] < 0.5) / max(len(res[v]), 1) * 100, 1)}
    out["trades_I1"] = [{k: x[k] for k in ("ticker", "date", "entry_time", "entry", "stop", "risk_pct", "r", "up15", "down10",
                                            "r_his_ema21", "weather")} for x in res["I1"]]
    Path(a.out).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print(json.dumps({v: {k: out["rows"][v].get(k) for k in ("cases", "up15", "down10", "avg_r", "avg_r_his_ema21", "median_stop_pct")}
                      for v in out["rows"]}, indent=0))
    print(f"coverage {dict(cov)}; wrote {a.out} in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
