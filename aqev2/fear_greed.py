"""AQEv2 -- the desk's own fear and greed gauge (PM, 9 Dec 2026). THE ONE DEFINITION.

    python aqev2/fear_greed.py      (repo root; run by build.py after the data build)

A reading from 0 (extreme fear) to 100 (extreme greed), built only from the AQEv2 price file and FMP. No outside index.
Six inputs. Each is scored 0-100 by where today's value sits in its own one-year range (the last 252 sessions, today
included): 0 = the most fearful value of the year, 100 = the most greedy. The gauge is the plain average of the inputs
that could be read; any input that cannot be read is named, and the reading says "k of 6 inputs".

  1. Volatility      VIX against its 50-day average, in %. A high VIX is fear, so the score is reversed.
  2. Momentum        the S&P 500 fund (SPY) against its 125-day average, in %.
  3. Breadth         the average of two scores: the share of AQEv2 stocks above their 50-day average, and new
                     52-week highs minus new lows (the same counts as market_v2.breadth).
  4. Participation   equal-weight (RSP) less cap-weight (SPY), 20-session return, in points.
  5. Junk-bond demand  junk bonds (HYG) less 7-10 year Treasuries (IEF), 20-session return, in points.
  6. Safe-haven demand stocks (SPY) less Treasuries (IEF), 20-session return, in points. Stocks ahead = greed.

Bands: 0-24 Extreme fear, 25-44 Fear, 45-55 Neutral, 56-75 Greed, 76-100 Extreme greed.

The page re-scores the five price inputs live with the same formula (dashboard dshFG*), from the reference numbers
written here (each input's one-year low and high, the 50- and 125-day averages, the closes 20 sessions back).
Breadth stays at the last close.

Writes dist/fear_greed.json + dist/fear_greed.js (window.AQE_FG). LOUD: status + reason on any failure.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DIST = HERE / "dist"
PANEL = HERE / "data" / "panel_daily.parquet"
UNIVERSE = HERE / "data" / "universe.json"
FMP = "https://financialmodelingprep.com/stable"
SGT = ZoneInfo("Asia/Singapore")
WINDOW = 252
BANDS = [(25, "Extreme fear"), (45, "Fear"), (56, "Neutral"), (76, "Greed"), (101, "Extreme greed")]
BAND_TEXT = "0-24 Extreme fear, 25-44 Fear, 45-55 Neutral, 56-75 Greed, 76-100 Extreme greed"
VIX_WORDS = [(15, "calm"), (20, "normal"), (30, "nervous"), (1e9, "fearful")]
VIX_TEXT = "under 15 calm, 15 to 20 normal, 20 to 30 nervous, 30 or more fearful"
INPUTS = [
    ("vix", "Volatility", "VIX against its 50-day average", "%", False),
    ("momentum", "Momentum", "S&P 500 fund (SPY) against its 125-day average", "%", True),
    ("breadth", "Breadth", "stocks above their 50-day, and new highs less new lows", "", True),
    ("participation", "Participation", "equal-weight (RSP) less S&P 500 (SPY), 20 sessions", "pts", True),
    ("junk", "Junk-bond demand", "junk bonds (HYG) less Treasuries (IEF), 20 sessions", "pts", True),
    ("haven", "Safe-haven demand", "stocks (SPY) less Treasuries (IEF), 20 sessions", "pts", True),
]


def band(score):
    if score is None:
        return None
    for top, name in BANDS:
        if score < top:
            return name
    return BANDS[-1][1]


def vix_word(v):
    for top, w in VIX_WORDS:
        if v < top:
            return w
    return VIX_WORDS[-1][1]


def position(series: pd.Series, greed_high: bool):
    """Score 0-100: where the last value sits in the series' own one-year range. Returns (score, lo, hi, value)."""
    s = series.dropna().iloc[-WINDOW:]
    if len(s) < 120:
        return None, None, None, None
    v, lo, hi = float(s.iloc[-1]), float(s.min()), float(s.max())
    if hi <= lo:
        return 50.0, lo, hi, v
    x = (v - lo) / (hi - lo) * 100
    return round(x if greed_high else 100 - x, 1), lo, hi, v


def score_series(series: pd.Series, greed_high: bool) -> pd.Series:
    """The same score for every session (rolling one-year range), for the gauge's history line."""
    lo = series.rolling(WINDOW, min_periods=120).min()
    hi = series.rolling(WINDOW, min_periods=120).max()
    x = ((series - lo) / (hi - lo).replace(0, np.nan) * 100).clip(0, 100)
    return x if greed_high else 100 - x


def _key():
    k = os.environ.get("FMP_API_KEY")
    if k:
        return k
    env = HERE.parent / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("FMP_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"')
    return None


def fmp_closes(symbol: str, since: date) -> pd.Series:
    url = f"{FMP}/historical-price-eod/light?" + urllib.parse.urlencode({"symbol": symbol, "from": since.isoformat()})
    req = urllib.request.Request(url, headers={"User-Agent": "aqev2-desk/1.0", "apikey": _key() or "proxy-injected"})
    with urllib.request.urlopen(req, timeout=30) as r:
        j = json.loads(r.read().decode("utf-8"))
    if not isinstance(j, list) or not j:
        raise RuntimeError(f"FMP returned no history for {symbol}")
    s = pd.Series({pd.Timestamp(x["date"]): float(x.get("price", x.get("close"))) for x in j}).sort_index()
    return s


def breadth_series(panel: pd.DataFrame, tickers: set) -> pd.DataFrame:
    """% of stocks above the 50-day and new highs less new lows, per session (definitions as market_v2.breadth)."""
    p = panel[panel["ticker"].isin(tickers)][["ticker", "date", "high", "low", "close"]].copy()
    p["date"] = pd.to_datetime(p["date"])
    p = p.sort_values(["ticker", "date"])
    g = p.groupby("ticker", sort=False)["close"]
    ma = g.transform(lambda x: x.rolling(50).mean())
    p["a50"] = (p["close"] > ma).astype(float)
    p.loc[ma.isna(), "a50"] = np.nan
    hi = p.groupby("ticker", sort=False)["high"].transform(lambda x: x.rolling(252, min_periods=200).max())
    lo = p.groupby("ticker", sort=False)["low"].transform(lambda x: x.rolling(252, min_periods=200).min())
    p["nh"], p["nl"] = (p["high"] >= hi).astype(int), (p["low"] <= lo).astype(int)
    d = p.groupby("date").agg(a50=("a50", "mean"), nh=("nh", "sum"), nl=("nl", "sum"), n=("close", "size"))
    d = d[d["n"] >= 500]
    d["a50"] *= 100
    d["net"] = d["nh"] - d["nl"]
    return d


def build() -> dict:
    now = datetime.now(SGT)
    out = {"status": "OK", "reason": None, "built_at": now.strftime("%Y-%m-%d %H:%M SGT"), "window": WINDOW,
           "rule": {"text": __doc__.split("Bands:")[0].split("No outside index.")[1].strip(), "bands": BAND_TEXT,
                    "vix_words": VIX_TEXT},
           "of": len(INPUTS), "parts": [], "missing": []}
    closes, errs = {}, {}
    panel = None
    if PANEL.exists():
        panel = pd.read_parquet(PANEL)
        panel["date"] = pd.to_datetime(panel["date"])
        for sym in ("SPY", "RSP", "HYG", "IEF"):
            s = panel[panel["ticker"] == sym].set_index("date")["close"].sort_index()
            if len(s) >= 300:
                closes[sym] = s
    since = date.today() - timedelta(days=560)
    for sym in ("^VIX", "SPY", "RSP", "HYG", "IEF"):
        if sym in closes:
            continue
        try:
            closes[sym] = fmp_closes(sym, since)
        except Exception as e:  # noqa: BLE001
            errs[sym] = str(e)[:160]
    sessions = closes["SPY"].index if "SPY" in closes else None
    if sessions is None:
        out.update(status="FAILED", reason="no S&P 500 fund (SPY) history: " + errs.get("SPY", "not in the price file"))
        return out
    out["session"] = str(sessions[-1].date())
    ret20 = lambda s: s.pct_change(20) * 100
    series, ref = {}, {}
    if "^VIX" in closes:
        v = closes["^VIX"]
        ma50 = v.rolling(50).mean()
        series["vix"] = (v / ma50 - 1) * 100
        ref["vix"] = {"ma50": round(float(ma50.iloc[-1]), 2), "ma50_live": round(float(v.iloc[-49:].mean()), 2)}
        ma200 = v.rolling(200).mean()
        last = float(v.iloc[-1])
        out["vix"] = {"close": round(last, 2), "as_of": str(v.index[-1].date()), "chg_1d": round((last / float(v.iloc[-2]) - 1) * 100, 2),
                      "ma50": round(float(ma50.iloc[-1]), 2), "ma200": round(float(ma200.iloc[-1]), 2),
                      "high_1y": round(float(v.iloc[-WINDOW:].max()), 2), "low_1y": round(float(v.iloc[-WINDOW:].min()), 2),
                      "word": vix_word(last), "words": VIX_TEXT, "cutoffs": [[t, w] for t, w in VIX_WORDS[:-1]] + [[None, VIX_WORDS[-1][1]]],
                      "spark": [[str(i.date()), round(float(x), 2)] for i, x in v.iloc[-90:].items()]}
    else:
        out["vix"] = {"status": "MISSING", "reason": errs.get("^VIX", "no VIX history")}
    spy = closes["SPY"]
    ma125 = spy.rolling(125).mean()
    series["momentum"] = (spy / ma125 - 1) * 100
    ref["momentum"] = {"ma125": round(float(ma125.iloc[-1]), 2), "ma125_live": round(float(spy.iloc[-124:].mean()), 2)}
    for key, a, b in (("participation", "RSP", "SPY"), ("junk", "HYG", "IEF"), ("haven", "SPY", "IEF")):
        if a in closes and b in closes:
            j = pd.concat([closes[a], closes[b]], axis=1, keys=[a, b]).dropna()
            series[key] = ret20(j[a]) - ret20(j[b])
            ref[key] = {"a": a, "b": b, "base_live": {a: round(float(j[a].iloc[-20]), 4), b: round(float(j[b].iloc[-20]), 4)}}
        else:
            errs[key] = f"no history for {a if a not in closes else b}"
    br = None
    if panel is not None and UNIVERSE.exists():
        try:
            tick = set(json.loads(UNIVERSE.read_text(encoding="utf-8"))["tickers"])
            br = breadth_series(panel, tick)
        except Exception as e:  # noqa: BLE001
            errs["breadth"] = f"breadth could not be read from the price file: {str(e)[:120]}"
    else:
        errs["breadth"] = "the AQEv2 price file (data/panel_daily.parquet) is not on this machine"
    hist = {}
    for key, label, what, unit, gh in INPUTS:
        part = {"key": key, "label": label, "what": what, "unit": unit, "greed_high": gh}
        if key == "breadth":
            if br is None or len(br) < 120:
                part.update(status="MISSING", reason=errs.get("breadth", "too little breadth history"))
            else:
                s1, lo1, hi1, v1 = position(br["a50"], True)
                s2, lo2, hi2, v2 = position(br["net"], True)
                part.update(status="OK", score=round((s1 + s2) / 2, 1), as_of=str(br.index[-1].date()),
                            sub=[{"label": "stocks above their 50-day", "value": round(v1, 1), "unit": "%", "low": round(lo1, 1), "high": round(hi1, 1), "score": s1},
                                 {"label": "new highs less new lows", "value": int(v2), "unit": "", "low": int(lo2), "high": int(hi2), "score": s2}])
                hist[key] = (score_series(br["a50"], True) + score_series(br["net"], True)) / 2
        elif key in series:
            sc, lo, hi, v = position(series[key], gh)
            if sc is None:
                part.update(status="MISSING", reason="less than half a year of history")
            else:
                part.update(status="OK", score=sc, value=round(v, 2), low=round(lo, 2), high=round(hi, 2),
                            as_of=str(series[key].dropna().index[-1].date()), ref=ref.get(key))
                hist[key] = score_series(series[key], gh)
        else:
            part.update(status="MISSING", reason=errs.get(key) or errs.get("^VIX" if key == "vix" else key, "not read"))
        out["parts"].append(part)
    ok = [p for p in out["parts"] if p["status"] == "OK"]
    out["k"] = len(ok)
    out["missing"] = [p["label"] for p in out["parts"] if p["status"] != "OK"]
    if not ok:
        out.update(status="FAILED", reason="no input could be read")
        return out
    out["score"] = round(sum(p["score"] for p in ok) / len(ok), 1)
    out["band"] = band(out["score"])
    if out["missing"]:
        out["status"] = "PARTIAL"
        out["reason"] = f"{len(ok)} of {len(INPUTS)} inputs: missing " + "; ".join(f"{p['label']} ({p['reason']})" for p in out["parts"] if p["status"] != "OK")
    if hist:
        h = pd.concat(hist, axis=1, sort=True).dropna(how="all").iloc[-WINDOW:]
        g = h.mean(axis=1, skipna=True).dropna()
        out["history"] = [[str(i.date()), round(float(x), 1)] for i, x in g.items()]
        out["history_inputs"] = sorted(hist)
        if len(g) > 21:
            out["week_ago"], out["month_ago"] = round(float(g.iloc[-6]), 1), round(float(g.iloc[-22]), 1)
    out["headline"] = (f"{out['band']}, {out['score']:.0f} of 100" + (f" ({out['k']} of {len(INPUTS)} inputs)" if out["missing"] else "")
                       + (f"; a week ago {out['week_ago']:.0f}, a month ago {out['month_ago']:.0f}" if "week_ago" in out else "") + ".")
    return out


def main():
    try:
        out = build()
    except Exception as e:  # noqa: BLE001  LOUD, never silent
        out = {"status": "FAILED", "reason": f"fear and greed builder crashed: {str(e)[:200]}", "built_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT")}
    DIST.mkdir(exist_ok=True)
    s = json.dumps(out, separators=(",", ":"))
    (DIST / "fear_greed.json").write_text(s, encoding="utf-8")
    (DIST / "fear_greed.js").write_text("window.AQE_FG=" + s.replace("<", "\\u003c") + ";", encoding="utf-8")
    print(f"fear_greed {out['status']}: {out.get('headline') or out.get('reason')}")
    return 0 if out["status"] in ("OK", "PARTIAL") else 1


if __name__ == "__main__":
    sys.exit(main())
