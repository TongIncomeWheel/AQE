"""AQEv2 Daily Scan -- which set-up is each stock in, and what has that set-up done historically?

    python aqev2/daily_scan/scan.py [YYYY-MM-DD]      (repo root; default = the latest session in the price file)

Rules: AQEv2_build_spec.md, frozen in aqev2/daily_scan/scan_spec.py (source pack: daily_scan/pack/). The indicator and set-up code below is the review
session's reference implementation (AQEv2_reference_scan.py) carried over line for line; the one difference is
that the three AQE fields, the divergence count and the 30-week slope are computed here from the ported v1
formulas (aqev2/daily_scan/aqe_fields.py) instead of being read from a research extract.

Writes aqev2/dist/scan.json (the page) and aqev2/daily_scan/archive/<date>.json (the record).
Top picks (daily_scan/picks.py) are built on top and written into the same file.
LOUD: a stock whose AQE fields or readings cannot be computed carries the reason on its row and in `status`;
a missing reading never passes as "no divergence" or "not weak".
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent          # aqev2/daily_scan
AQ = HERE.parent                                 # aqev2
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(AQ))
import scan_spec as S  # noqa: E402
import picks as PK  # noqa: E402
import playbook as PB  # noqa: E402
import aqe_fields as F  # noqa: E402
import tags as TG  # noqa: E402
import leader_ticks as LT  # noqa: E402

PANEL = AQ / "data" / "panel_daily.parquet"
UNIVERSE = AQ / "data" / "universe.json"
OUT = AQ / "dist" / "scan.json"
ARCH = HERE / "archive"
SGT = ZoneInfo("Asia/Singapore")


# ---------------------------------------------------------------- reference: indicators (verbatim logic)
def indicators(p, profile):
    p = p.sort_values(["ticker", "date"]).reset_index(drop=True)
    tk = p["ticker"]
    g = p.groupby("ticker", sort=False)
    c, h, l, v = p["close"], p["high"], p["low"], p["volume"]

    def roll(s, w, f="mean", mp=None):
        return s.groupby(tk, sort=False).transform(lambda x: getattr(x.rolling(w, min_periods=mp or w), f)())

    def wilder(x, n=14):
        return pd.Series(np.asarray(x, float), index=p.index).groupby(tk, sort=False).transform(
            lambda s: s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean())

    pc = g["close"].shift(1)
    tr = pd.concat([h - l, (h - pc).abs(), (l - pc).abs()], axis=1).max(axis=1)
    p["atr"] = roll(tr, 14, "mean", 7)
    p["atr_pct"] = p["atr"] / c * 100
    p["atr100"] = roll(tr, 100, "mean", 60)
    p["eligible"] = (c >= S.MIN_PRICE) & p["atr_pct"].between(S.ATR_PCT_FLOOR, S.ATR_PCT_CAP)
    for k in (20, 50, 100, 200):
        p[f"sma{k}"] = roll(c, k)
    p["vol20"], p["vol100"] = roll(v, 20), roll(v, 100)
    p["hi20"] = roll(h, 20, "max")
    p["hi252"] = roll(h, 252, "max", 200)
    p["ret252"] = c / g["close"].shift(252) - 1
    p["ret126"] = c / g["close"].shift(126) - 1
    p["ret1"] = c / pc - 1
    dlt = g["close"].diff()
    au, ad = wilder(dlt.clip(lower=0)), wilder((-dlt).clip(lower=0))
    p["rsi"] = 100 - 100 / (1 + au / ad.replace(0, np.nan))
    upm, dnm = g["high"].diff(), -g["low"].diff()
    pdm = np.where((upm > dnm) & (upm > 0), upm, 0.0)
    ndm = np.where((dnm > upm) & (dnm > 0), dnm, 0.0)
    atrw = wilder(tr)
    pdi, ndi = 100 * wilder(pdm) / atrw, 100 * wilder(ndm) / atrw
    p["adx"] = wilder(100 * (pdi - ndi).abs() / (pdi + ndi).replace(0, np.nan))
    rng = (h - l).replace(0, np.nan)
    p["cmf"] = roll(((2 * c - h - l) / rng).fillna(0) * v, 20, "sum") / roll(v, 20, "sum")
    tp = (h + l + c) / 3
    mf = tp * v
    dtp = tp - tp.groupby(tk, sort=False).shift(1)
    p["mfi"] = 100 - 100 / (1 + roll(mf * (dtp > 0), 14, "sum") / roll(mf * (dtp < 0), 14, "sum").replace(0, np.nan))
    p["pullback_atr"] = (p["hi20"] - c) / p["atr"]
    ind = p[["ticker"]].merge(profile[["ticker", "industry"]], on="ticker", how="left")["industry"].fillna("NA").to_numpy()
    p["industry"] = ind
    gi = pd.Series(np.where(p["eligible"], p["ret126"], np.nan)).groupby([p["date"].to_numpy(), ind]).transform("mean")
    p["industry_rank"] = gi.groupby(p["date"].to_numpy()).rank(pct=True).to_numpy()
    return p


def setups(p):
    c, el = p["close"], p["eligible"]
    mover = el & (p["atr_pct"] >= S.MOVER_ATR_PCT)
    r0 = mover & (p["sma50"] > p["sma100"]) & (p["sma100"] > p["sma200"]) & (c > p["sma200"]) \
        & (p["pullback_atr"] >= S.RETRACE_PULLBACK_ATR) & (c < p["sma20"])
    r1 = r0 & (p["ret252"] > S.RETRACE_LEADER_12M)
    r2 = r1 & (p["vol20"] < S.RETRACE_VOL_DRY * p["vol100"])
    r3 = r2 & (p["rsi"] < S.RETRACE_OVERSOLD_RSI)
    m0 = mover & (p["ret252"] > S.MH_12M) & (c >= (1 - S.MH_NEAR_HIGH) * p["hi252"]) & (c > p["sma50"]) & (c > p["sma200"])
    m1 = m0 & (p["industry_rank"] >= S.MH_INDUSTRY_RANK)
    m2 = m1 & (p["ret1"] <= S.MH_SHAKEOUT_DAY)
    m3 = m0 & (p["atr_pct"] > S.MF_ATR_PCT) & (p["cmf"] > S.MF_CMF) & (p["mfi"] > S.MF_MFI)
    c0 = el & (p["atr100"] / c * 100 >= S.COIL_ATR100_PCT) & (p["atr"] < S.COIL_ATR_RATIO * p["atr100"]) \
        & (p["vol20"] < S.COIL_VOL_RATIO * p["vol100"]) & (c > p["sma50"]) & (c >= (1 - S.COIL_NEAR_HIGH) * p["hi252"])
    f1 = el & (p["atr_pct"] > S.FLUSH_ATR_PCT) & (p["rsi"] < S.FLUSH_RSI)
    f2 = f1 & (p["adx"] > S.FLUSH_READY_ADX) & (p["ret1"] <= S.FLUSH_READY_DAY)
    return pd.DataFrame({"mover": mover, "R0": r0, "R1": r1, "R2": r2, "R3": r3, "M0": m0, "M1": m1, "M2": m2, "M3": m3,
                         "C0": c0, "F1": f1, "F2": f2}).fillna(False).astype(bool)


def reason(r, rank: int) -> str:
    """Why this stock is on the scan, in plain sentences (PM 30 Nov: a reason for every stock; 2 Dec: plain English,
    no indicator codes)."""
    def n(x, nd=0):
        return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{nd}f}"
    gain = r["ret252"] * 100 if pd.notna(r["ret252"]) else None
    off_hi = (1 - r["close"] / r["hi252"]) * 100 if pd.notna(r["hi252"]) and r["hi252"] else None
    div = int(r["bull_div_count"]) if pd.notna(r.get("bull_div_count")) else None
    acc_hi = pd.notna(r.get("accum_score_v2_rank")) and r["accum_score_v2_rank"] >= S.TOP_FIFTH
    dry = pd.notna(r["vol20"]) and pd.notna(r["vol100"]) and r["vol20"] < S.RETRACE_VOL_DRY * r["vol100"]
    day = r["ret1"] * 100 if pd.notna(r["ret1"]) else None
    swing = f"It normally swings about {n(r['atr_pct'])}% a day."
    s = []
    if rank in (1, 2, 6):  # Flush
        s.append(f"Sold off hard: its oversold reading (RSI) is {n(r['rsi'])}, where under 30 means stretched to the downside.")
        s.append(swing)
        if rank == 2:
            s.append(f"Today it fell another {n(abs(day or 0), 1)}% on a forceful move.")
        if div is not None and div >= S.DIVERGENCE_MIN:
            s.append(f"As the price made a new low, {div} of 5 momentum gauges did not follow it down: often an early sign the selling is easing.")
        s.append("It was keeping up with the market before the drop.")
    elif rank in (3, 4, 7, 10):  # Retrace
        s.append(f"A strong stock pulling back: up {n(gain)}% in the past year and still in an uptrend, "
                 f"now about {n(r['pullback_atr'], 1)} normal days' swings below its recent high.")
        if dry:
            s.append("Selling has dried up: volume is below normal.")
        if rank == 4 or (pd.notna(r["rsi"]) and r["rsi"] < S.RETRACE_OVERSOLD_RSI):
            s.append(f"Its oversold reading (RSI) is {n(r['rsi'])}, under 40.")
        if rank == 3:
            if div is not None and div >= S.DIVERGENCE_MIN:
                s.append(f"As the price dipped, {div} of 5 momentum gauges did not follow it down.")
            if acc_hi:
                s.append("Buying pressure has been rising.")
    elif rank == 5:  # Momentum high, money flow
        s.append(f"Near its high with heavy buying: {n(off_hi, 1)}% below its 52-week high after a {n(gain)}% rise in a year, "
                 f"and money is flowing in strongly.")
        s.append(swing)
    elif rank in (8, 11, 12):  # Momentum high
        s.append(f"Near its high: {n(off_hi, 1)}% below its 52-week high, up {n(gain)}% in a year, and above its 50- and 200-day averages.")
        if rank in (8, 11) and pd.notna(r.get("industry_rank")):
            s.append(f"Its industry is among the top {max(1, round((1 - r['industry_rank']) * 100))}% over the past six months.")
        if rank == 8:
            s.append(f"Today it dipped {n(abs(day or 0), 1)}%: a shake-out inside a strong trend.")
    elif rank == 9:  # Coil
        s.append(f"Usually a big mover, now quiet: its daily swings and its volume are both below normal. "
                 f"It is above its 50-day average and {n(off_hi, 1)}% below its 52-week high.")
    return " ".join(s)


def assign(row):
    """Reference assign(); a missing reading is NOT treated as a pass (spec section 7)."""
    def lo(x):
        return pd.notna(x) and x <= S.BOTTOM_FIFTH

    weak = lo(row["rs_spy_score_v2_rank"])
    acc_lo = lo(row["accum_score_v2_rank"])
    acc_hi = pd.notna(row["accum_score_v2_rank"]) and row["accum_score_v2_rank"] >= S.TOP_FIFTH
    choppy_steep = lo(row["fip_quality_v2_rank"]) and pd.notna(row["slope_30wk"]) and row["slope_30wk"] >= S.STEEP_30WK_SLOPE
    div = pd.notna(row["bull_div_count"]) and row["bull_div_count"] >= S.DIVERGENCE_MIN
    mh_ok = not (acc_lo or choppy_steep)
    fl_ok = not weak
    if row["F1"] and fl_ok and div: return 1, ""
    if row["F2"] and fl_ok: return 2, ""
    if row["R2"] and (div or acc_hi): return 3, ""
    if row["R3"]: return 4, ""
    if row["M3"] and mh_ok: return 5, ""
    if row["F1"] and fl_ok: return 6, ""
    if row["R2"]: return 7, ""
    if row["M2"] and mh_ok: return 8, ""
    if row["C0"]: return 9, ""
    if row["R1"]: return 10, ""
    if row["M1"] and mh_ok: return 11, ""
    if row["M0"] and mh_ok: return 12, ""
    if row["F1"] and weak: return 0, "Flush removed: weak against SPY"
    if row["M0"] and acc_lo: return 0, "Momentum high removed: being sold into"
    if row["M0"] and choppy_steep: return 0, "Momentum high removed: choppy and overextended"
    return 0, ""


# ---------------------------------------------------------------- AQE fields + readings, computed here
def aqe_fields(bars: pd.DataFrame, spy: pd.Series, tickers, day) -> pd.DataFrame:
    out = []
    for t, df in bars[bars["ticker"].isin(set(tickers))].groupby("ticker", sort=False):
        df = df[df["date"] <= day].sort_values("date").reset_index(drop=True)
        rec = {"ticker": t}
        try:
            c = df["close"].astype(float)
            rec["rs_spy_score_v2"] = float(F.rs_spy_score_v2(c, df["date"].map(spy).astype(float)).iloc[-1])
            rec["accum_score_v2"] = float(F.accum_score_v2(df["high"].astype(float), df["low"].astype(float), c,
                                                           df["volume"].astype(float)).iloc[-1])
            rec["fip_quality_v2"] = float(F.fip_quality_v2(c).iloc[-1])
        except Exception as exc:  # noqa: BLE001
            rec["field_error"] = f"{type(exc).__name__}: {exc}"[:80]
        out.append(rec)
    return pd.DataFrame(out)


def readings(bars: pd.DataFrame, tickers, day) -> pd.DataFrame:
    out = []
    for t in tickers:
        df = bars[(bars["ticker"] == t) & (bars["date"] <= day)].sort_values("date").reset_index(drop=True)
        rec = {"ticker": t, "bull_div_count": np.nan, "slope_30wk": np.nan}
        try:
            v = F.div_bull_count(df.iloc[-400:])
            rec["bull_div_count"] = np.nan if v is None else v
        except Exception as exc:  # noqa: BLE001
            rec["reading_error"] = f"divergence: {exc}"[:80]
        try:
            v = F.slope_30wk(df, day)
            rec["slope_30wk"] = np.nan if v is None else v
        except Exception as exc:  # noqa: BLE001
            rec["reading_error"] = f"30-week slope: {exc}"[:80]
        out.append(rec)
    return pd.DataFrame(out)


CHART_BARS = 100


def charts(ind: pd.DataFrame, tickers, day) -> dict:
    """Last 100 sessions per name for the page's charts: OHLC, volume and the 20/50/200-day averages the rules use, plus the
    150-day average and the 52-week low and high (latest values; the Triggers module's trend-template levels)."""
    sub = ind[ind["ticker"].isin(set(tickers)) & (ind["date"] <= day)]
    out = {}
    for t, g in sub.groupby("ticker", sort=False):
        full = g.sort_values("date")
        s150 = full["close"].astype(float).rolling(150).mean().tail(CHART_BARS)   # PM 4 Dec: the Triggers trend-template levels
        lo52, hi52 = full["low"].astype(float).tail(252).min(), full["high"].astype(float).tail(252).max()
        g = full.tail(CHART_BARS)
        r2 = lambda col: [None if pd.isna(x) else round(float(x), 2) for x in g[col]]
        out[t] = {"d": [str(x.date()) for x in g["date"]], "o": r2("open"), "h": r2("high"), "l": r2("low"),
                  "c": r2("close"), "v": [None if pd.isna(x) else int(x) for x in g["volume"]],
                  "s20": r2("sma20"), "s50": r2("sma50"), "s200": r2("sma200"),
                  "s150": [None if pd.isna(x) else round(float(x), 2) for x in s150],
                  "lo52": None if pd.isna(lo52) else round(float(lo52), 2), "hi52": None if pd.isna(hi52) else round(float(hi52), 2)}
    return out


def _clean(x):
    if isinstance(x, (np.floating, float)):
        return None if not np.isfinite(x) else round(float(x), 2)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.bool_,)):
        return bool(x)
    return x


def run(day: str | None = None) -> dict:
    t0 = time.time()
    uni = json.loads(UNIVERSE.read_text(encoding="utf-8"))
    tick = uni["tickers"]
    p = pd.read_parquet(PANEL)
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    from sessions import last_closed_session  # aqev2/sessions.py: never a part-day bar
    p = p[p["date"] <= pd.Timestamp(last_closed_session())]
    spy = p[p["ticker"] == "SPY"].set_index("date")["close"].astype(float)
    bars = p[p["ticker"].isin(set(tick))].copy()
    profile = pd.DataFrame({"ticker": list(tick), "industry": [v.get("industry") for v in tick.values()]})
    D = pd.Timestamp(day) if day else bars["date"].max()
    ind = indicators(bars, profile)
    ind = pd.concat([ind, setups(ind)], axis=1)
    d = ind[ind["date"] == D].reset_index(drop=True)
    if not len(d):
        raise SystemExit(f"NO PRICE ROWS FOR {D.date()} - scan not produced")
    movers = d.loc[d["mover"], "ticker"].tolist()
    fx = aqe_fields(bars, spy, movers, D)
    d = d.merge(fx, on="ticker", how="left")
    for f in ("rs_spy_score_v2", "accum_score_v2", "fip_quality_v2"):
        d[f + "_rank"] = pd.Series(np.where(d["mover"], pd.to_numeric(d.get(f), errors="coerce"), np.nan)).rank(pct=True).to_numpy()
    cand = d[d[["R1", "M0", "C0", "F1"]].any(axis=1)].copy()
    cand = cand.merge(readings(bars, cand["ticker"].tolist(), D), on="ticker", how="left")
    res = cand.apply(assign, axis=1)
    cand["rank"] = [x[0] for x in res]
    cand["removed"] = [x[1] for x in res]
    lad = {r[0]: r for r in S.LADDER}
    keep = cand[cand["rank"] > 0].sort_values(["rank", "atr_pct"], ascending=[True, False])
    rows = []
    for _, r in keep.iterrows():
        L = lad[int(r["rank"])]
        notes = [x for x in (r.get("field_error"), r.get("reading_error")) if isinstance(x, str)]
        rows.append({k: _clean(v) for k, v in {
            "rank": int(r["rank"]), "list": L[2], "setup": L[1], "ticker": r["ticker"],
            "name": (tick.get(r["ticker"]) or {}).get("name"), "industry": r["industry"],
            "sector": (tick.get(r["ticker"]) or {}).get("gics_sector_name"), "sector_etf": (tick.get(r["ticker"]) or {}).get("gics_etf"), "close": r["close"],
            "rise15": L[3], "drop10": L[4], "best": L[5], "worst": L[6],
            "atr_pct": r["atr_pct"], "rsi": r["rsi"], "gain_12m_pct": r["ret252"] * 100,
            "from_52wk_high_pct": (r["close"] / r["hi252"] - 1) * 100, "pullback_atr": r["pullback_atr"],
            "bull_div_count": r["bull_div_count"], "slope_30wk": r["slope_30wk"],
            "day_change_pct": r["ret1"] * 100, "industry_rank": r["industry_rank"],
            "rs_rank": r["rs_spy_score_v2_rank"], "accum_rank": r["accum_score_v2_rank"],
            "reason": reason(r, int(r["rank"])), "notes": "; ".join(notes) or None}.items()})
    removed = cand.loc[cand["removed"] != "", "removed"].value_counts().to_dict()
    missing = int(d.loc[d["mover"], "fip_quality_v2"].isna().sum()) if "fip_quality_v2" in d else len(movers)
    doc = {"status": "OK" if missing <= 0.2 * max(1, len(movers)) else "PARTIAL",
           "reason": None if missing <= 0.2 * max(1, len(movers)) else f"AQE fields missing for {missing} of {len(movers)} movers",
           "session": str(D.date()), "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"),
           "universe": f"{len(tick)} NYSE/Nasdaq stocks over $2B (AQEv2 feed)",
           "counts": {"universe": int(len(d)), "eligible": int(d["eligible"].sum()), "movers": int(d["mover"].sum()),
                      "on_scan": len(rows), "main": sum(1 for x in rows if x["list"] == "Main"),
                      "watch": sum(1 for x in rows if x["list"] == "Watch"), "removed": int(sum(removed.values()))},
           "removed": removed, "fields_missing": missing, "rows": rows,
           "charts": charts(ind, [x["ticker"] for x in rows], D),
           "ladder": [{"rank": r[0], "setup": r[1], "list": r[2], "rise15": r[3], "drop10": r[4], "best": r[5],
                       "worst": r[6], "per_day": r[7], "cases": r[8]} for r in S.LADDER],
           "baseline": S.BASELINE, "odds_meaning": S.ODDS_MEANING, "limits": S.LIMITS, "entry_note": S.ENTRY_NOTE,
           "spec": S.SPEC_SOURCE}
    try:
        doc["picks"] = PK.build(rows, ind, spy, doc["session"])
    except Exception as e:  # LOUD, never silent
        doc["picks"] = {"status": "FAILED", "reason": f"Top picks could not be built: {type(e).__name__}: {e}"}
    try:  # Playbook: the entry overlay (entry rules, levels, set-up check, sector and theme view)
        doc["playbook"] = PB.build(rows, bars, doc["session"])
    except Exception as e:  # LOUD, never silent
        doc["playbook"] = {"status": "FAILED", "reason": f"Playbook could not be built: {type(e).__name__}: {e}"}
    try:  # filter chips + trend template per row (PM 4 Dec): strong theme / group / sector, RS leader, tt_pass, tt_levels
        doc["tags"] = TG.build(rows, bars, D, tick)
    except Exception as e:  # LOUD, never silent
        doc["tags"] = {"status": "FAILED", "reason": f"Row tags could not be built: {type(e).__name__}: {e}"}
    try:  # four yes/no filters per row + their past record (PM 7 Dec): averages stacked, strength at a new high,
        # strength leads price, dollar volume. Filters only: they never change the rules, ranks, Top picks or the odds.
        pools = {k: ind.pivot(index="date", columns="ticker", values=k) for k in ("eligible", "mover")}
        doc["leader_ticks"] = LT.build(rows, bars, spy, D, {"eligible": pools["eligible"], "movers": pools["mover"]})
    except Exception as e:  # LOUD, never silent
        doc["leader_ticks"] = {"status": "FAILED", "reason": f"The four tick columns could not be built: {type(e).__name__}: {e}"}
    doc["seconds"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    body = json.dumps(doc, separators=(",", ":"))
    (AQ / "dist" / "scan.js").write_text("window.AQE_SCAN=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    ARCH.mkdir(parents=True, exist_ok=True)
    (ARCH / f"{doc['session']}.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = run(sys.argv[1] if len(sys.argv) > 1 else None)
    c = d["counts"]
    print(f"AQEv2 scan {d['session']}: {c['eligible']} eligible, {c['movers']} pass the mover filter, {c['on_scan']} on the scan "
          f"({c['main']} main, {c['watch']} watch), {c['removed']} removed as weak · {d['status']} · {d['seconds']}s")
    for k, v in d["removed"].items():
        print(f"  {k}: {v}")
