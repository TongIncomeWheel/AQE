"""Measure Valen's Momentum Breakout, as written (setups.mb_read / mb_trigger_day), on the longest price history we hold.

    python aqev2/daily_scan/research/valen_mb_measure.py [--panel P] [--deep D] [--universe U] [--out ...] [--limit N]

Research only. Inputs: the AQEv2 price file (~3 years) plus the research-only older bars from deep_history.py (from
2020). Writes daily_scan/pack/valen_mb_odds.json.

His universe (PB 240-250, his "top gainers" scan, the one that needs no earnings data): price over $3, average dollar
volume over $50M a day, daily range (ADR, 20-day, PB 682) over 3.5%, strength over 90 on 1, 3, 6 or 9 months (PB 245-250:
"only the strength window changes"); plus above the 50-day EMA (PB 208) and the 200-day (PB 387, PB 977). His growth
scan needs earnings data and is left out (PM 18 Dec: no earnings or news input). His group rank ("top 10 industry
groups", PB 183) has no formula in his material: measured with and without the desk's leading-theme flag.

The read is the night before (session t). The trade is the next session b = t+1 when price trades through his buy line:
filled at the line, or the open if it opens over it; skipped if that is more than 5% past the line (PB 979) or the name
closed 4+ daily ranges over the 50-day (PB 979). Stop: the low of the trigger day (PB 477), skipped when it is more than
one daily range (Wilder ATR, PB 388) under the entry (PB 985). Volume: his gate is read at 10:00 by time-of-day pace
(PB 345, 654), which daily bars cannot see; the proxy is his trigger-day check, volume above the day before (MB 72).
The trigger day itself is not tested against the stop (its low is known only at its close; with an opening-range entry
the low is usually set before the break).

Yardstick, same as the Daily Scan's ladder: from the entry, 20 sessions: touched +15%? touched -10%? which first; and R
two ways: (a) the stop or the close of session 20; (b) his management (PB 780, PB 960-969): at +3R sell a third and
move the stop to breakeven, the rest out on the first close under the 9-day EMA (his APPS exit, PB 514), at most 60
sessions. Luck ranges: the middle 90% of 2,000 re-draws of whole calendar months.
Against: the scan's Momentum high grades on the Watch list (ranks 8, 11, 12) re-measured on the same years with the
reference scan's own code (AQE-field removals not applied), R on the review's 1.2 daily-range stop.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve()
AQ = HERE.parents[2]
ROOT = HERE.parents[3]
sys.path.insert(0, str(AQ))
sys.path.insert(0, str(AQ / "daily_scan"))
import setups as SU  # noqa: E402

SGT = ZoneInfo("Asia/Singapore")
CASES, CASE_DAYS = ("BB", "PANW", "NTSK"), ("2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17")
FWD, HOLD_MAX = 20, 60
PRICE_MIN, DOLLAR_VOL_MIN, ADR_MIN, STRENGTH_MIN = 3.0, 50e6, 3.5, 90.0   # PB 245-250
STRENGTH_WINDOWS = (21, 63, 126, 189)                                    # 1, 3, 6, 9 months (PB 245-250)


# ---- loading ------------------------------------------------------------------------------------------------------
def load(panel_path: str, deep_path: str | None) -> tuple[pd.DataFrame, dict]:
    p = pd.read_parquet(panel_path)
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    info = {"panel_first": str(p["date"].min().date()), "panel_last": str(p["date"].max().date()), "deep": None}
    if deep_path and Path(deep_path).exists():
        d = pd.read_parquet(deep_path)
        d["date"] = pd.to_datetime(d["date"]).astype("datetime64[ns]")
        first = p.groupby("ticker")["date"].min()
        d = d[d["date"] < d["ticker"].map(first).fillna(pd.Timestamp("1900-01-01"))]
        info["deep"] = {"first": str(d["date"].min().date()), "bars": int(len(d)), "tickers": int(d["ticker"].nunique())}
        p = pd.concat([d, p], ignore_index=True)
    elif deep_path:
        info["deep"] = f"MISSING: {deep_path} (only the desk's price file is measured; run research/deep_history.py)"
        print(f"WARNING: the older bars are missing ({deep_path}); measuring the desk's price file only", flush=True)
    p = p[p["date"].dt.dayofweek < 5].drop_duplicates(["ticker", "date"], keep="last").sort_values(["ticker", "date"])
    return p.reset_index(drop=True), info


def wide(panel: pd.DataFrame, tickers) -> dict[str, pd.DataFrame]:
    p = panel[panel["ticker"].isin(set(tickers))]
    return {k: p.pivot(index="date", columns="ticker", values=k).sort_index() for k in ("open", "high", "low", "close", "volume")}


def his_universe(W: dict, S: list[str]) -> pd.DataFrame:
    """His top-gainers scan + above the 50-day EMA + above the 200-day, for every date (read at that close)."""
    C, H, L, V = (W[k][S] for k in ("close", "high", "low", "volume"))
    dv = (C * V).rolling(20, min_periods=20).mean()
    adr = ((H / L - 1) * 100).rolling(20, min_periods=20).mean()
    strong = None
    for n in STRENGTH_WINDOWS:
        pct = (C / C.shift(n) - 1).rank(axis=1, pct=True) * 100
        strong = (pct > STRENGTH_MIN) if strong is None else (strong | (pct > STRENGTH_MIN))
    ema50 = C.ewm(span=50, adjust=False, min_periods=50).mean()
    sma200 = C.rolling(200, min_periods=200).mean()
    return (C > PRICE_MIN) & (dv > DOLLAR_VOL_MIN) & (adr > ADR_MIN) & strong & (C > ema50) & (C > sma200)


def theme_leading(C: pd.DataFrame, baskets: dict) -> pd.DataFrame:
    """Desk's leading-theme flag per stock per date (Theme leaders' rule, engine/themes.py), for the group variant."""
    from engine import themes as TH  # noqa: PLC0415
    idx = {n: s for n, info in baskets.items() if not (s := TH._index(C, info.get("constituents") or [])).empty}
    frame = pd.DataFrame(idx).reindex(C.index)
    rs21 = TH._step5(frame.pct_change(TH.RS_WINDOW, fill_method=None).rank(axis=1, pct=True))
    out = np.zeros(C.shape, bool)
    col = {t: i for i, t in enumerate(C.columns)}
    for name in frame.columns:
        s = frame[name].dropna()
        av = TH._averages(s)
        bull = ((s > av["ema9"]) & (s > av["ema21"]) & (s > av["sma50"])).reindex(C.index).fillna(False).astype(bool)
        lead = (bull & (rs21[name] >= TH.LEADING_RS_MIN)).to_numpy()
        mem = [col[t] for t in baskets[name].get("constituents") or [] if t in col]
        if mem:
            out[:, mem] |= lead[:, None]
    return pd.DataFrame(out, index=C.index, columns=C.columns)


# ---- outcomes -----------------------------------------------------------------------------------------------------
def outcome(O, H, L, C, b: int, e: float, stop: float, same_day: bool) -> dict:
    """+15% / -10% within 20 sessions from the entry (sessions b..b+19, the scan's count), which first, and R with the
    stop or the close of session 20. On the entry day the order of high and low is unknown: same_day False skips it for
    the stop and the marks (break entries); True counts it (an entry at the open)."""
    end = b + FWD - 1
    if end >= len(C):
        return {"closed": False}
    up, dn, first, uh, dh, ex = e * 1.15, e * 0.90, None, False, False, None
    for j in range(b, end + 1):
        live = j > b or same_day
        u, d = live and H[j] >= up, live and L[j] <= dn
        if (u or d) and first is None:
            first = "same day" if (u and d) else "up" if u else "down"
        uh |= bool(u)
        dh |= bool(d)
        if ex is None and live and L[j] <= stop:
            ex = stop if j == b else min(float(O[j]), stop)
    stopped = ex is not None
    ex = float(C[end]) if ex is None else ex
    return {"closed": True, "up15": uh, "down10": dh, "first": first, "stopped": stopped, "r": round((ex - e) / (e - stop), 3),
            "risk_pct": round((e - stop) / e * 100, 2)}


def his_management(O, H, L, C, ema9, b: int, e: float, stop: float) -> float | None:
    """R under his management (PB 780: "At 3R, sell a third and move the stop to breakeven. Trail the rest on the 9-day
    and 21-day lines"; APPS, PB 514: the rest out "on the first close under the 9-day line"). At most 60 sessions."""
    risk = e - stop
    if b + HOLD_MAX >= len(C):
        return None
    left, banked, st, took = 1.0, 0.0, stop, False
    for j in range(b + 1, b + HOLD_MAX + 1):
        if L[j] <= st:
            px = min(float(O[j]), st)
            return round(banked + left * (px - e) / risk, 3)
        if not took and H[j] >= e + 3 * risk:
            banked += (1 / 3) * 3.0
            left, st, took = 2 / 3, e, True
        if took and C[j] < ema9[j]:
            return round(banked + left * (float(C[j]) - e) / risk, 3)
    return round(banked + left * (float(C[b + HOLD_MAX]) - e) / risk, 3)


# ---- summaries ----------------------------------------------------------------------------------------------------
def month_ranges(df: pd.DataFrame, cols: list[str], n: int = 2000, seed: int = 7) -> dict:
    g = df.groupby(df["month"])
    S, N = g[cols].sum().to_numpy(float), g.size().to_numpy(float)
    pick = np.random.default_rng(seed).integers(0, len(N), size=(n, len(N)))
    tot = N[pick].sum(axis=1)
    out = {}
    for j, c in enumerate(cols):
        lo, hi = np.percentile(S[pick, j].sum(axis=1) / tot, [5, 95])
        k = 1 if c.startswith("r") else 100
        out[c] = [round(float(lo) * k, 2 if k == 1 else 1), round(float(hi) * k, 2 if k == 1 else 1)]
    return out


def summarise(rows: list[dict], label: str) -> dict:
    df = pd.DataFrame([r for r in rows if r.get("closed")])
    if df.empty:
        return {"label": label, "cases": 0}
    for c in ("up15", "down10"):
        df[c] = df[c].astype(float)
    df["month"] = pd.to_datetime(df["date"]).dt.to_period("M")
    df["year"] = pd.to_datetime(df["date"]).dt.year
    has_r = "r" in df
    has_m = "r_his" in df and df["r_his"].notna().any()
    cols = ["up15", "down10"] + (["r"] if has_r else [])
    out = {"label": label, "cases": int(len(df)), "names": int(df["ticker"].nunique()),
           "up15": round(df["up15"].mean() * 100, 1), "down10": round(df["down10"].mean() * 100, 1),
           "up_first": round((df["first"] == "up").mean() * 100, 1), "down_first": round((df["first"] == "down").mean() * 100, 1),
           "first_date": str(df["date"].min())[:10], "last_date": str(df["date"].max())[:10], "months": int(df["month"].nunique())}
    if has_r:
        out.update({"avg_r": round(float(df["r"].mean()), 2), "median_r": round(float(df["r"].median()), 2),
                    "stopped": round(df["stopped"].mean() * 100, 1), "win": round((df["r"] > 0).mean() * 100, 1)})
    if has_m:
        m = df.dropna(subset=["r_his"]).copy()
        out["avg_r_his"] = round(float(m["r_his"].mean()), 2)
        out["cases_his"] = int(len(m))
        cols_m = ["r_his"]
        m["month"] = pd.to_datetime(m["date"]).dt.to_period("M")
        out["range90_his"] = month_ranges(m, cols_m)["r_his"]
    out["range90"] = month_ranges(df, cols)
    if "risk_pct" in df:
        rp = df["risk_pct"]
        out["stop_pct_median"] = round(float(rp.median()), 2)
        out["stop_within"] = {f"{b:g}%": round(float((rp <= b).mean() * 100), 1) for b in (3.0, 5.0, 8.0, 10.0)}
    if "risk_atr" in df and df["risk_atr"].notna().any():
        out["stop_ranges_median"] = round(float(df["risk_atr"].median()), 2)
        out["stop_within_one_range"] = round(float((df["risk_atr"] <= SU.MB_STOP_MAX_ATR).mean() * 100), 1)
    out["by_year"] = {int(y): {"cases": int(len(g)), "up15": round(g["up15"].mean() * 100, 1), "down10": round(g["down10"].mean() * 100, 1),
                               **({"avg_r": round(float(g["r"].mean()), 2)} if has_r else {})} for y, g in df.groupby("year")}
    return out


def mh_baseline(p: pd.DataFrame, uni: dict, dates) -> dict[int, list[dict]]:
    sys.path.insert(0, str(AQ / "daily_scan" / "pack"))
    import AQEv2_reference_scan as REF  # noqa: PLC0415
    bars = p[p["ticker"].isin(set(uni))][["ticker", "date", "open", "high", "low", "close", "volume"]]
    prof = pd.DataFrame({"ticker": list(uni), "industry": [(uni[t] or {}).get("industry") for t in uni]})
    ind = REF.indicators(bars.copy(), prof)
    st = REF.setups(ind)
    rank = np.zeros(len(ind), int)
    for rk, col in reversed([(2, "F2"), (4, "R3"), (5, "M3"), (6, "F1"), (7, "R2"), (8, "M2"), (9, "C0"), (10, "R1"), (11, "M1"), (12, "M0")]):
        rank[st[col].to_numpy()] = rk
    ind["rank"] = rank
    out = {8: [], 11: [], 12: []}
    for tk, g in ind.groupby("ticker", sort=False):
        O, H, L, C, A = (g[k].to_numpy(float) for k in ("open", "high", "low", "close", "atr"))
        R, D = g["rank"].to_numpy(), g["date"].to_numpy()
        ok_d = np.isin(D, dates)
        for t in np.flatnonzero(np.isin(R, [8, 11, 12]) & ok_d):
            if t + 1 >= len(C) or not np.isfinite(A[t]) or not np.isfinite(O[t + 1]):
                continue
            e = O[t + 1]
            stop = e - 1.2 * A[t]
            if stop <= 0:
                continue
            out[int(R[t])].append({"ticker": tk, "date": str(D[t])[:10], **outcome(O, H, L, C, t + 1, e, stop, same_day=True)})
    return out


# ---- the walk -----------------------------------------------------------------------------------------------------
def walk_one(o, h, l, c, v, uni_a: np.ndarray) -> list[dict]:
    """Every night-before READY read inside his universe and its next-session trade, all variants recorded."""
    b_ = SU.Bars(pd.DataFrame({"date": pd.RangeIndex(len(c)), "open": o, "high": h, "low": l, "close": c, "volume": v}).assign(
        date=pd.Timestamp("2000-01-01") + pd.to_timedelta(np.arange(len(c)), "D")))
    ema9 = pd.Series(c).ewm(span=9, adjust=False).mean().to_numpy()
    args = (o, h, l, c, v, b_.sma10, b_.sma20, b_.sma50, b_.atr, b_.vol50)
    out = []
    for t in np.flatnonzero(uni_a):
        t = int(t)
        if t + 1 >= len(c):
            continue
        r = SU.mb_read(*args, t)
        if r is None:
            continue
        r_h = SU.mb_read(*args, t, hl_measure="halves")
        r_3 = SU.mb_read(*args, t, hl_measure="last3")
        rec = {"i": t, "ready": r["ready"], "ready_halves": bool(r_h and r_h["ready"]), "ready_last3": bool(r_3 and r_3["ready"]),
               "read": {"line": r["trigger_next"], "top": r["top_high"], "base_sessions": r["base_len"], "depth_pct": r["depth_pct"],
                        "pole_pct": r["pole_pct"], "atr": r["atr"], "swing_stop": r["stop_swing"],
                        "on_top_of": [{"top": x["top_high"], "sessions": x["sessions"]} for x in r["outer"]]},
               "fails": [x["rule"].split(" [")[0] for x in r["checks"] if x["result"] in (SU.FAIL, SU.NOT_YET)]}
        b = t + 1
        a = r["atr"]
        for kind, line in (("line", r["trigger_next"]), ("top", r["top_high"])):
            if not (h[b] > line):
                continue
            e = max(float(o[b]), line)
            td = SU.mb_trigger_day(o, h, l, c, v, b_.atr, b, line)
            x = {"entry": e, "past_buy_pct": round((e / line - 1) * 100, 2), "vol_up": bool(v[b] > v[t]),
                 "trigger_checks_met": all(ck["result"] in (SU.PASS, SU.INFO) for ck in td["checks"][:5])}
            # "floor": one daily range under the entry, the widest stop his skip rule allows, known before the open; tested on
            # the entry day too (a low under it that day counts as stopped). No end-of-day information is used.
            for sname, stop, same in (("lod", round(float(l[b]) - 0.01, 2), False), ("swing", r["stop_swing"], True),
                                      ("floor", round(e - a, 2) if a else None, True)):
                if stop is None:
                    continue
                if e <= stop:
                    continue
                y = outcome(o, h, l, c, b, e, stop, same)
                y["risk_atr"] = None if not a else round((e - stop) / a, 2)
                y["r_his"] = his_management(o, h, l, c, ema9, b, e, stop) if y.get("closed") else None
                x[sname] = y
            rec[kind] = x
        out.append(rec)
    return out


ROWS = [  # key, label, filter on the record, pivot, stop, extra
    ("V0", "NO HINDSIGHT (the fair test): break of his buy line (or the open, if it opens above the line and no more than 5% past), "
           "stop one daily range under the entry, the entry day's own low tested, no volume check (his 10:00 pace is not on daily bars)",
     "ready", "line", "floor", ()),
    ("V1", "PRIMARY: break of his buy line, stop the day's low within one daily range, volume above the day before", "ready", "line", "lod", ("one_range", "vol")),
    ("V2", "Same, without the volume check", "ready", "line", "lod", ("one_range",)),
    ("V3", "Same as V1, buy point = the top of the base (horizontal) instead of the line", "ready", "top", "lod", ("one_range", "vol")),
    ("V4", "Same as V1, stop = the swing low (within one daily range)", "ready", "line", "swing", ("one_range", "vol")),
    ("V5", "Same as V1, WITHOUT the one-daily-range skip (shows what the skip removes)", "ready", "line", "lod", ("vol",)),
    ("V6", "Same as V1, higher lows measured as the base's second half over its first half", "ready_halves", "line", "lod", ("one_range", "vol")),
    ("V6b", "Same as V1, higher lows measured the OLD way (each of the last 3 lows higher), as in the first run", "ready_last3", "line", "lod", ("one_range", "vol")),
    ("V0b", "V0 (no hindsight) with the OLD higher-lows reading (last 3 lows)", "ready_last3", "line", "floor", ()),
    ("V7", "V1 and the trigger day's own checklist met at its close (range 4%+, bigger bar, close top 30%, <=2 up days)", "ready", "line", "lod", ("one_range", "vol", "tdc")),
]


def pick(recs: list[dict], spec, theme=None) -> list[dict]:
    key, _, flt, kind, stop, extra = spec
    out = []
    for r in recs:
        if not r[flt] or r["stretched"] or (theme is not None and not r["theme"]):
            continue
        x = r.get(kind)
        if not x or x["past_buy_pct"] > SU.MB_PAST_BUY_PCT:
            continue
        if "vol" in extra and not x["vol_up"]:
            continue
        if "tdc" in extra and not x["trigger_checks_met"]:
            continue
        y = x.get(stop)
        if not y:
            continue
        if "one_range" in extra and not (y.get("risk_atr") is not None and y["risk_atr"] <= SU.MB_STOP_MAX_ATR):
            continue
        out.append({"ticker": r["ticker"], "date": r["date"], **y})
    return out


def write_ready_list(ready: list[dict], path: str) -> dict:
    """Every READY night (not stretched) the grader on this branch produces, one row per night: the night-before read,
    and whether the next session traded through the line. The intraday (5-minute) test runs on this list. CSV; the
    `on_top_of` column lists the older bases the read sits on as top/sessions (newest first)."""
    rows = []
    for r in sorted(ready, key=lambda x: (x["date"], x["ticker"])):
        x = r.get("line") or {}
        rd = dict(r["read"], on_top_of=" ".join(f"{y['top']:g}/{y['sessions']}" for y in r["read"]["on_top_of"]))
        rows.append({"ticker": r["ticker"], "date": r["date"], **rd, "theme": r["theme"],
                     "next_day_traded_through_line": bool(x), "daily_entry": x.get("entry"), "past_buy_pct": x.get("past_buy_pct"),
                     "vol_up": x.get("vol_up"), "ready_last3": r["ready_last3"], "ready_halves": r["ready_halves"]})
    pd.DataFrame(rows).to_csv(path, index=False)
    print(f"wrote {path}: {len(rows)} READY nights", flush=True)
    return {"file": str(Path(path).relative_to(ROOT)) if Path(path).is_relative_to(ROOT) else path, "nights": len(rows),
            "names": len({x["ticker"] for x in rows}), "traded_next_day": sum(1 for x in rows if x["next_day_traded_through_line"]),
            "what": "date = the night of the read (READY, not stretched, in his universe); the trade is the next session through `line`"}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--panel", default=str(ROOT / "aqev2/data/panel_daily.parquet"))
    ap.add_argument("--deep", default=str(ROOT / "aqev2/data/panel_deep.parquet"))
    ap.add_argument("--universe", default=str(ROOT / "aqev2/data/universe.json"))
    ap.add_argument("--out", default=str(AQ / "daily_scan/pack/valen_mb_odds.json"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ready-out", default=str(AQ / "daily_scan/pack/valen_mb_ready_nights.csv"))
    ap.add_argument("--skip-mh", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    p, info = load(a.panel, a.deep)
    uni = json.loads(Path(a.universe).read_text(encoding="utf-8"))["tickers"]
    if a.limit:
        keep = set(list(uni)[:a.limit]) | set(CASES)
        uni = {t: v for t, v in uni.items() if t in keep}
    from engine import baskets as VB  # noqa: PLC0415
    bk = VB.load()["baskets"]
    have = set(p["ticker"].unique())
    stocks = [t for t in uni if t in have]
    W = wide(p, stocks + ["SPY"] + [t for b in bk.values() for t in b.get("constituents") or []])
    S = [t for t in stocks if t in W["close"].columns]
    U = his_universe(W, S)
    TH = theme_leading(W["close"], bk).reindex(columns=S).fillna(False).astype(bool)
    dates = W["close"].index
    print(f"frames in {time.time() - t0:.0f}s: {len(dates)} sessions {dates[0].date()} to {dates[-1].date()}, {len(S)} stocks", flush=True)
    recs, case_read = [], {}
    for n_, tk in enumerate(S):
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
        for r in walk_one(o, h, l, c, v, ua):
            t = r.pop("i")
            r.update({"ticker": tk, "date": str(d[t])[:10], "theme": bool(th[t]),
                      "stretched": bool(np.isfinite(atr[t]) and atr[t] > 0 and (c[t] - sma50[t]) / atr[t] >= SU.MB_STRETCH_ATR)})
            recs.append(r)
        if tk in CASES:
            for day in CASE_DAYS:
                df = pd.DataFrame({"date": d, "open": o, "high": h, "low": l, "close": c, "volume": v})
                df = df[df["date"] <= pd.Timestamp(day)]
                g = SU.grade_momentum_breakout(SU.Bars(df))
                hit = np.flatnonzero(d == pd.Timestamp(day))
                case_read.setdefault(tk, []).append({
                    "date": day, "in_his_universe": bool(ua[hit[0]]) if len(hit) else None, "leading_theme": bool(th[hit[0]]) if len(hit) else None,
                    "grade": None if not g else {k: g.get(k) for k in ("status", "pivot", "stop", "top_of_base", "base_sessions", "pole_pct",
                                                                       "swing_stop", "lod_floor", "atr", "depth_pct", "outer_bases", "fails", "note")}})
        if n_ % 500 == 0:
            print(f"  {n_} of {len(S)} ({time.time() - t0:.0f}s)", flush=True)
    print(f"walked in {time.time() - t0:.0f}s: {len(recs)} base reads", flush=True)
    res = {"rows": {}, "with_leading_theme": {}}
    for spec in ROWS:
        res["rows"][spec[0]] = summarise(pick(recs, spec), spec[1])
        res["with_leading_theme"][spec[0]] = summarise(pick(recs, spec, theme=True), spec[1] + ", in a leading theme")
    # V0 split by the kind of base (18 Dec fix): a short base (5-25 sessions, the old window), a long base (26+), and a
    # base that sits on top of an older one (the flag on a long base, BB's shape)
    v0 = ROWS[0]
    res["V0_by_base"] = {
        lab: summarise(pick([r for r in recs if f(r["read"])], v0), "V0, " + lab)
        for lab, f in (("short base, 5 to 25 sessions", lambda x: x["base_sessions"] <= 25),
                       ("long base, 26 sessions or more", lambda x: x["base_sessions"] > 25),
                       ("on top of an older base", lambda x: bool(x["on_top_of"])))}
    ready = [r for r in recs if r["ready"] and not r["stretched"]]
    ready_file = write_ready_list(ready, a.ready_out)
    res["counts"] = {"base_reads_in_universe": len(recs), "ready_nights": len(ready),
                     "ready_names": len({r["ticker"] for r in ready}),
                     "next_day_traded_through_line": sum(1 for r in ready if r.get("line")),
                     "of_those_more_than_5pct_past": sum(1 for r in ready if r.get("line") and r["line"]["past_buy_pct"] > SU.MB_PAST_BUY_PCT),
                     "of_those_vol_above_day_before": sum(1 for r in ready if r.get("line") and r["line"]["vol_up"])}
    from collections import Counter
    res["what_stops_a_base"] = dict(Counter(f for r in recs if not r["ready"] for f in r["fails"]).most_common())
    first = pd.Timestamp(min(r["date"] for r in recs)) if recs else dates[300]
    meas = dates[dates >= first]
    base = []
    Om, Hm, Lm, Cm = (W[k][S] for k in ("open", "high", "low", "close"))
    for tk in S:
        mask = U[tk].reindex(meas).to_numpy()
        if not mask.any():
            continue
        o, h, l, c = (x[tk].to_numpy(float) for x in (Om, Hm, Lm, Cm))
        for t in np.flatnonzero(np.isin(dates, meas[mask]))[::5]:   # every fifth day in his universe: the base rate
            if t + 1 < len(c) and np.isfinite(o[t + 1]):
                base.append({"ticker": tk, "date": str(dates[t])[:10], **outcome(o, h, l, c, t + 1, o[t + 1], o[t + 1] * 0.5, True)})
    res["base_his_universe"] = summarise([{k: v for k, v in x.items() if k not in ("r", "risk_pct")} for x in base],
                                         "any day a stock sits in his universe (every fifth day), bought at the next open")
    print(f"base rate in {time.time() - t0:.0f}s", flush=True)
    if not a.skip_mh:
        mh = mh_baseline(p, {t: uni[t] for t in S}, meas)
        res["momentum_high"] = {str(k): summarise(v, f"Momentum high rank {k} (re-measured, same years)") for k, v in mh.items()}
        res["momentum_high"]["watch_all"] = summarise(mh[8] + mh[11] + mh[12], "Momentum high, all three Watch-list grades")
    try:
        ex = json.loads((AQ / "dist/execution_list.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        ex = {"status": "MISSING", "names": []}
    doc = {"as_of": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"), "setup": "Momentum breakout (Valen, as written)",
           "history": info, "sessions": len(dates), "first_session": str(dates[0].date()), "last_session": str(dates[-1].date()),
           "measured_from": str(first.date()), "stocks": len(S),
           "constants": {k: getattr(SU, k) for k in dir(SU) if k.startswith("MB_") and not k.startswith("MB_SOURCES")},
           "sources": SU.MB_SOURCES, "rows": [list(x[:5]) for x in ROWS], "results": res, "cases": case_read, "ready_list": ready_file,
           "execution_list_17_dec": [{k: x.get(k) for k in ("ticker", "name", "close", "trigger", "top_of_base", "skip_floor", "swing_stop",
                                                           "swing_stop_ranges", "dollar_vol_m")} for x in ex.get("names") or []],
           "limits": ["HINDSIGHT in V1 to V7: they use the entry day's final low as the stop (his stop is the low at the time of entry, "
                      "the 5-minute opening range, which daily bars do not show), so the entry day can never stop out and a day that "
                      "opened at its low gives a tiny risk and a huge R. They also skip days whose final low fell more than one range "
                      "below the entry, which drops the days that fell apart. Their average R is not a real figure. V1 also reads the "
                      "full day's volume and V7 the day's close. V0 uses none of this: it is the fair comparison with the scan.",
                      "The stock list is today's (stocks over $2B that still trade): names that fell away are missing, which flatters every row.",
                      "Daily bars: the entry is the line (or the open), standing in for his 5-minute opening-range break; the trigger day is not tested against its own low.",
                      "His volume gate (pace by 10:00) cannot be seen on daily bars; the proxy is his trigger-day check, volume above the day before.",
                      "His universe is his top-gainers scan only; his growth scan needs earnings data (left out) and his group rank has no formula in his material.",
                      "Momentum high grades are re-measured with the reference scan's grade code; the AQE-field removals are not applied."]}
    Path(a.out).write_text(json.dumps(doc, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: {kk: res["rows"][k].get(kk) for kk in ("cases", "up15", "down10", "avg_r", "avg_r_his")} for k in res["rows"]}, indent=0))
    print(f"wrote {a.out} in {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
