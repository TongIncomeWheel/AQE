"""AQEv2 -- the Market Brief (mechanical view), daily and weekly.

Built by aqev2/build.py into data.json["brief"]. Every number comes from a named source:
  * AQE outputs ...... Crown macro (positioning, volatility, key levels, calendar), Stage Weather,
                       macro scenarios, the weather card
  * price panel ...... aqev2/data/panel_daily.parquet (ETFs, breadth across AQE's universe, technicals)
  * FMP .............. index quotes/history (^GSPC ^RUT ^DJI ^IXIC ^VIX), gold/silver/Brent, FX,
                       crypto, Treasury curve, economic + earnings calendars
  * FRED ............. junk-bond spread (ICE BofA HY OAS), breakevens, 10y real yield (free, no key)
  * Cboe ............. daily put/call ratios, VIX history (free, no key)
Proxies are labelled (QQQ for the Nasdaq 100, USO for WTI, UUP for the dollar, CPER for copper:
the FMP Starter plan does not serve those). A source that fails makes its section UNAVAILABLE
with the reason (AQE rule: loud, never blank). Readings only: this module states what the data
shows. The house view (Claude-written, aqev2/dist/house_view.json) is separate.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
import re
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

try:  # plain English for v1 text (PM writing rule, 30 Nov 2026)
    from aqev2.plain import deep as _plain_deep, plain as _plain, stage_name as _stage_name
except ImportError:  # run from inside aqev2/
    from plain import deep as _plain_deep, plain as _plain, stage_name as _stage_name

ROOT = Path(__file__).resolve().parents[1]
FMP = "https://financialmodelingprep.com/stable"
UA = {"User-Agent": "Mozilla/5.0 (aqev2)"}

IDX = [("^GSPC", "S&P 500"), ("QQQ", "Nasdaq 100 (QQQ)"), ("IWM", "Russell 2000 (IWM)"), ("^RUT", "Russell 2000"),
       ("^DJI", "Dow Jones"), ("^IXIC", "Nasdaq Composite"), ("^VIX", "VIX")]
# US100 cash (^NDX) answers 402 on the FMP Starter plan: the page says so on its card instead of guessing.
TECH = [("SPY", "S&P 500"), ("QQQ", "Nasdaq 100"), ("IWM", "Russell 2000"), ("DIA", "Dow")]
SECTORS = [("XLK", "Technology"), ("XLV", "Health Care"), ("XLF", "Financials"), ("XLE", "Energy"),
           ("XLI", "Industrials"), ("XLY", "Discretionary"), ("XLP", "Staples"), ("XLU", "Utilities"),
           ("XLRE", "Real Estate"), ("XLC", "Communication"), ("XLB", "Materials")]
ASSETS = [("GCUSD", "Gold (spot)", "fmp"), ("SIUSD", "Silver (spot)", "fmp"), ("BZUSD", "Brent crude", "fmp"),
          ("USO", "WTI crude (USO fund)", "panel"), ("CPER", "Copper (CPER fund)", "fmphist"),
          ("UUP", "US dollar (UUP fund)", "panel"), ("EURUSD", "EUR / USD", "fmp"), ("USDJPY", "USD / JPY", "fmp"),
          ("BTCUSD", "Bitcoin", "fmp"), ("ETHUSD", "Ether", "fmp"), ("SOLUSD", "Solana", "fmp"),
          ("TLT", "20+y Treasuries (TLT)", "panel"), ("HYG", "High yield (HYG)", "panel"),
          ("LQD", "Investment grade (LQD)", "panel"), ("GLD", "Gold fund (GLD)", "panel")]
PAIRS = [("IWM", "SPY", "Small caps vs the index"), ("SMH", "SPY", "Chips vs the index"),
         ("RSP", "SPY", "Average stock vs the index"), ("XLF", "SPY", "Financials vs the index"),
         ("HYG", "LQD", "Junk vs investment-grade bonds")]


# ---------------------------------------------------------------- plumbing
def _num(x, nd=2):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


def _unavail(reason):
    return {"status": "UNAVAILABLE", "reason": reason}


def _http(url, params=None, timeout=30, headers=None):
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers=headers or UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _key():
    if os.environ.get("FMP_API_KEY"):
        return os.environ["FMP_API_KEY"]
    for f in (ROOT / ".env", ROOT / "FMP.env", ROOT.parent / "FMP.env", ROOT.parent / ".env"):
        try:
            for line in f.read_text(encoding="utf-8-sig").splitlines():
                k, _, v = line.partition("=")
                if k.strip() == "FMP_API_KEY" and len(v.strip()) > 5:
                    os.environ["FMP_API_KEY"] = v.strip().strip('"').strip("'")
                    return os.environ["FMP_API_KEY"]
        except OSError:
            continue
    return None


def _fmp(path, **params):
    # Key in the `apikey` header: the laptop's own key, or in a cloud session the network proxy's.
    body = _http(f"{FMP}/{path}", params, headers={**UA, "apikey": _key() or "proxy-injected"})
    j = json.loads(body)
    if isinstance(j, dict) and ("Error Message" in j or "error" in j):
        raise RuntimeError(str(j)[:160])
    return j


# "As of" support: build(as_of=...) rebuilds a past session from history (the backfill). _CUT trims every
# series to that date; _CACHE keeps one download per source per process so a backfill does not refetch.
_CUT: pd.Timestamp | None = None
_CACHE: dict = {}
# Live builds stop every series at the last COMPLETED US session (_CLOSED). FMP's daily history carries a
# partial bar for today while New York is open; without this cap a build run during US hours wrote intraday
# quotes into the previous close's snapshot (30 Nov 2026: S&P 7,351 saved as Friday's 7,297).
_CLOSED: pd.Timestamp | None = None
SETTLED_ET_HOUR = 18  # a US day's bar counts as final from 18:00 New York time (close 16:00 + settle)


def last_closed_session(now=None) -> pd.Timestamp:
    """The latest weekday whose US close has settled, by New York time. Holidays need no list: the series
    simply has no bar that day, so capping at the date is still right."""
    from zoneinfo import ZoneInfo
    now = now or datetime.now(ZoneInfo("America/New_York"))
    d = now.date()
    if d.weekday() >= 5 or now.hour < SETTLED_ET_HOUR:
        d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return pd.Timestamp(d)


def _today():
    return _CUT.date() if _CUT is not None else date.today()


def _cap():
    return _CUT if _CUT is not None else _CLOSED


def _trim(s: pd.Series) -> pd.Series:
    c = _cap()
    return s[s.index <= c] if c is not None else s


def _cached(key, fn):
    if key not in _CACHE:
        _CACHE[key] = fn()
    return _CACHE[key]


def _fred(series, start=None):
    def fetch():
        st = (date.today() - timedelta(days=1900)).isoformat()
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}&cosd={st}"
        # FRED stalls requests whose User-Agent pretends to be a browser (30 Nov 2026): send a plain one.
        hdr = {"User-Agent": "aqev2-desk/1.0"}
        try:
            body = _http(url, headers=hdr).decode()
        except Exception:  # noqa: BLE001  one retry for a genuine blip
            body = _http(url, timeout=60, headers=hdr).decode()
        rows = [r for r in csv.reader(io.StringIO(body))][1:]
        return pd.Series({pd.Timestamp(d): float(v) for d, v in rows if v not in ("", ".")}, dtype=float).sort_index()
    return _trim(_cached(("fred", series), fetch))


def _safe(name, fn, errors):
    try:
        return fn()
    except Exception as exc:  # noqa: BLE001
        errors.append(f"{name}: {type(exc).__name__}: {str(exc)[:140]}")
        return _unavail(f"{type(exc).__name__}: {str(exc)[:160]}")


def _chg(s: pd.Series, n):
    s = s.dropna()
    if len(s) <= n:
        return None
    return _num((s.iloc[-1] / s.iloc[-1 - n] - 1) * 100)


def _wk(s: pd.Series):
    """Week over week: last close against the last close of the previous calendar week
    (holiday weeks with four sessions still compare Friday with Friday)."""
    s = s.dropna()
    if len(s) < 7:
        return None
    y, w = s.index[-1].isocalendar()[:2]
    prev = s[[d.isocalendar()[:2] < (y, w) for d in s.index]]
    return _num((s.iloc[-1] / prev.iloc[-1] - 1) * 100) if len(prev) else None


def _ytd(s: pd.Series):
    s = s.dropna()
    if s.empty:
        return None
    prev = s[s.index.year < s.index[-1].year]
    return _num((s.iloc[-1] / prev.iloc[-1] - 1) * 100) if len(prev) else None


def _hist_from_fmp(sym, years=3):
    def fetch():
        start = (date.today() - timedelta(days=int(365 * 3) + 10)).isoformat()
        j = _fmp("historical-price-eod/light", symbol=sym, **{"from": start})
        return pd.Series({pd.Timestamp(r["date"]): float(r.get("price") or r.get("close")) for r in j}, dtype=float).sort_index()
    return _trim(_cached(("fmp", sym), fetch))


def _pct_rank(series: pd.Series, value):
    s = series.dropna()
    if s.empty or value is None:
        return None
    return _num((s < value).mean() * 100, 0)


# ---------------------------------------------------------------- technicals
def _ema(s, n):
    return s.ewm(span=n, adjust=False).mean()


def _macd(c, f=12, sl=26, sig=9):
    line = _ema(c, f) - _ema(c, sl)
    signal = _ema(line, sig)
    hist = line - signal
    norm = hist.iloc[-1] / (hist.abs().tail(52).mean() or np.nan)
    return _num(line.iloc[-1], 3), _num(signal.iloc[-1], 3), _num(hist.iloc[-1], 3), _num(norm), _num(hist.iloc[-2], 3)


def _adx(h, l, c, n=14):
    up, dn = h.diff(), -l.diff()
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    ndm = np.where((dn > up) & (dn > 0), dn, 0.0)
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / n, adjust=False).mean()
    pdi = 100 * pd.Series(pdm, index=c.index).ewm(alpha=1 / n, adjust=False).mean() / atr
    ndi = 100 * pd.Series(ndm, index=c.index).ewm(alpha=1 / n, adjust=False).mean() / atr
    dx = 100 * (pdi - ndi).abs() / (pdi + ndi)
    adx = dx.ewm(alpha=1 / n, adjust=False).mean()
    return _num(adx.iloc[-1]), _num(adx.iloc[-2]), _num(pdi.iloc[-1], 1), _num(ndi.iloc[-1], 1)


def _stoch_rsi(c, n=14, k=3, d=3):
    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rsi = 100 - 100 / (1 + gain / loss)
    st = (rsi - rsi.rolling(n).min()) / (rsi.rolling(n).max() - rsi.rolling(n).min()) * 100
    kk = st.rolling(k).mean()
    return _num(kk.iloc[-1], 0), _num(kk.rolling(d).mean().iloc[-1], 0), _num(rsi.iloc[-1], 1)


def _tech(df):
    """df: daily OHLCV for one ETF (date index). Daily + weekly reads, all AQE's own measures."""
    c, h, l = df["close"], df["high"], df["low"]
    w = df.resample("W-FRI").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    out = {"close": _num(c.iloc[-1]), "chg_1d": _chg(c, 1), "chg_1w": _wk(c)}
    for tf, frame, mas in (("daily", df, (10, 20, 50, 200)), ("weekly", w, (10, 20, 40, 50))):
        cc = frame["close"]
        ml, ms, mh, mn, mh_prev = _macd(cc)
        adx, adx_prev, pdi, ndi = _adx(frame["high"], frame["low"], cc)
        k, d, rsi = _stoch_rsi(cc)
        ma = {str(m): _num(cc.rolling(m).mean().iloc[-1]) for m in mas}
        slope = {str(m): _num(cc.rolling(m).mean().diff(5 if tf == "daily" else 2).iloc[-1], 3) for m in mas}
        out[tf] = {"macd_hist": mh, "macd_hist_prev": mh_prev, "macd_hist_norm": mn, "macd_line": ml, "macd_signal": ms,
                   "adx": adx, "adx_prev": adx_prev, "plus_di": pdi, "minus_di": ndi, "stoch_k": k, "stoch_d": d, "rsi": rsi,
                   "ma": ma, "ma_slope": slope,
                   "above": [m for m, v in ma.items() if v and cc.iloc[-1] > v],
                   "below": [m for m, v in ma.items() if v and cc.iloc[-1] <= v]}
        if tf == "daily":
            out[tf]["vol_vs_10d"] = _num((frame["volume"].iloc[-1] / frame["volume"].tail(11).head(10).mean() - 1) * 100, 0)
            out[tf]["low_5d"] = _num(l.tail(5).min())
            out[tf]["high_5d"] = _num(h.tail(5).max())
            out[tf]["low_20d"] = _num(l.tail(20).min())
    return out


# ---------------------------------------------------------------- sections
def _scorecard(errors):
    rows = []
    for sym, name in IDX:
        try:
            s = _hist_from_fmp(sym, 3)
            rec = s.max()
            rows.append({"symbol": sym, "name": name, "close": _num(s.iloc[-1]), "chg_1d": _chg(s, 1), "chg_1w": _wk(s),
                         "chg_1m": _chg(s, 21), "ytd": _ytd(s), "high_3y": _num(rec),
                         "high_3y_date": str(s.idxmax().date()), "from_high": _num((s.iloc[-1] / rec - 1) * 100),
                         "ma_200": _num(s.tail(200).mean()), "ma_50": _num(s.tail(50).mean()), "ma_100": _num(s.tail(100).mean()), "ma_20": _num(s.tail(20).mean()),
                         "week_closes": [[str(d.date()), _num(v)] for d, v in s.tail(6).items()],
                         "proxy": sym == "QQQ"})
        except Exception as exc:  # noqa: BLE001
            errors.append(f"scorecard {sym}: {exc}")
            rows.append({"symbol": sym, "name": name, "status": "UNAVAILABLE", "reason": str(exc)[:120]})
    return {"status": "OK", "rows": rows, "note": "Nasdaq 100 shown through QQQ (the index itself is not on the FMP Starter plan). "
            "'From high' is from the highest close of the last 3 years."}


def _breadth(panel, tickers):
    sub = panel[panel["ticker"].isin(tickers)]
    c = sub.pivot(index="date", columns="ticker", values="close").sort_index().tail(300)
    c = c.loc[:, c.notna().sum() > 220]
    last = c.iloc[-1]
    out = {"population": f"{c.shape[1]} US stocks on NYSE/Nasdaq over $2B", "n": int(c.shape[1]),
           "as_of": str(c.index[-1].date())}
    for m in (5, 20, 50, 100, 150, 200):
        ma = c.rolling(m).mean()
        out[f"above_{m}"] = _num((c.iloc[-1] > ma.iloc[-1]).mean() * 100, 1)
        out[f"above_{m}_1w"] = _num((c.iloc[-6] > ma.iloc[-6]).mean() * 100, 1)
    hi252, lo252 = c.rolling(252, min_periods=200).max(), c.rolling(252, min_periods=200).min()
    days = []
    for i in range(-5, 0):
        d = c.index[i]
        r = c.iloc[i] / c.iloc[i - 1] - 1
        days.append({"date": str(d.date()), "up": int((r > 0).sum()), "down": int((r < 0).sum()),
                     "highs_52w": int((c.iloc[i] >= hi252.iloc[i]).sum()), "lows_52w": int((c.iloc[i] <= lo252.iloc[i]).sum())})
    out["days"] = days
    out["highs_5d"] = int((last >= c.tail(5).max()).sum())
    out["lows_5d"] = int((last <= c.tail(5).min()).sum())
    out["highs_52w"], out["lows_52w"] = days[-1]["highs_52w"], days[-1]["lows_52w"]
    wk = c.iloc[-1] / c.iloc[-6] - 1
    out["week_up"], out["week_down"] = int((wk > 0).sum()), int((wk < 0).sum())
    return out


def _sector_breadth(panel, smap):
    by = {}
    for t, v in smap.items():
        by.setdefault(v.get("gics_etf"), []).append(t)
    out = {}
    for etf, names in by.items():
        if not etf:
            continue
        sub = panel[panel["ticker"].isin(names)]
        c = sub.pivot(index="date", columns="ticker", values="close").sort_index().tail(260)
        c = c.loc[:, c.notna().sum() > 210]
        if c.shape[1] < 3:
            continue
        out[etf] = {"n": int(c.shape[1]), **{f"above_{m}": _num((c.iloc[-1] > c.rolling(m).mean().iloc[-1]).mean() * 100, 0)
                                             for m in (5, 20, 50, 100, 150, 200)},
                    "above_50_1w": _num((c.iloc[-6] > c.rolling(50).mean().iloc[-6]).mean() * 100, 0)}
    return out


def _closes(panel, tickers):
    sub = panel[panel["ticker"].isin(tickers)]
    return sub.pivot(index="date", columns="ticker", values="close").sort_index()


def _sectors(panel, smap, stage):
    c = _closes(panel, [s for s, _ in SECTORS] + ["SPY"])
    br = _sector_breadth(panel, smap)
    rows = []
    for etf, name in SECTORS:
        if etf not in c:
            continue
        s = c[etf]
        b = br.get(etf, {})
        a5, a50 = b.get("above_5"), b.get("above_50")
        if a50 is None:
            label = "N/A"
        elif a50 >= 50:
            label = "STRONG"
        elif (a5 or 0) >= 80 and a50 < 40:
            label = "SHORT-TERM BOUNCE"
        elif a50 < 30:
            label = "WEAK"
        else:
            label = "MIXED"
        st = ((stage or {}).get("sectors") or {}).get(etf) or {}
        rows.append({"etf": etf, "name": name, "chg_1d": _chg(s, 1), "chg_1w": _wk(s), "chg_1m": _chg(s, 21),
                     "chg_3m": _chg(s, 63), "ytd": _ytd(s), "vs_spy_1m": _num((_chg(s, 21) or 0) - (_chg(c["SPY"], 21) or 0)),
                     "breadth": b, "assessment": label,
                     "stage": _stage_name(st.get("stage_name") or st.get("stage")), "stage_weeks": st.get("weeks_in_stage")})
    rows.sort(key=lambda r: -(r["chg_1w"] or -999))
    return {"status": "OK", "rows": rows,
            "rule": "STRONG = at least half of members above their 50-day; SHORT-TERM BOUNCE = 80%+ above the 5-day but under "
                    "40% above the 50-day; WEAK = under 30% above the 50-day; otherwise MIXED. Members from AQE's sector map."}


def _pairs(panel):
    c = _closes(panel, sorted({a for a, _, _ in PAIRS} | {b for _, b, _ in PAIRS}))
    out = []
    for a, b, label in PAIRS:
        if a not in c or b not in c:
            out.append({"pair": f"{a} - {b}", "label": label, "status": "UNAVAILABLE", "reason": f"{a} or {b} not in the panel"})
            continue
        x = (c[a].pct_change(63) - c[b].pct_change(63)) * 100
        x = x.dropna()
        now = _num(x.iloc[-1])
        pct = _pct_rank(x.tail(252 * 5), now)
        out.append({"pair": f"{a} - {b}", "label": label, "gap_3m": now, "gap_3m_1w": _num(x.iloc[-6]), "gap_3m_1m": _num(x.iloc[-22]),
                    "pctile_5y": pct, "band": "HIGH" if (pct or 50) >= 90 else "LOW" if (pct or 50) <= 10 else "USUAL RANGE"})
    return out


def _sentiment(panel, crown, errors):
    out = {"status": "OK"}
    try:
        def fetch_vix():
            body = _http("https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv").decode()
            rows = list(csv.DictReader(io.StringIO(body)))
            return pd.Series({pd.Timestamp(datetime.strptime(r["DATE"], "%m/%d/%Y")): float(r["CLOSE"]) for r in rows}).sort_index()
        vix = _trim(_cached(("cboe", "vix"), fetch_vix))
        spy = _closes(panel, ["SPY"])["SPY"].dropna()
        rv = (np.log(spy).diff().rolling(20).std() * math.sqrt(252) * 100)
        gap = (vix.reindex(rv.index).ffill() - rv).dropna()
        out["vix"] = {"close": _num(vix.iloc[-1]), "as_of": str(vix.index[-1].date()), "chg_1d": _num(vix.iloc[-1] - vix.iloc[-2]),
                      "chg_1w": _num(vix.iloc[-1] - vix.iloc[-6]), "ma_10": _num(vix.tail(10).mean()), "ma_20": _num(vix.tail(20).mean()),
                      "ma_40": _num(vix.tail(40).mean()), "pctile_2y": _pct_rank(vix.tail(504), vix.iloc[-1]),
                      "realised_20d": _num(rv.iloc[-1]), "vix_less_realised": _num(gap.iloc[-1]),
                      "vix_less_realised_1w": _num(gap.iloc[-6]), "vix_less_realised_pctile_5y": _pct_rank(gap.tail(1260), gap.iloc[-1])}
    except Exception as exc:  # noqa: BLE001
        errors.append(f"vix: {exc}")
        out["vix"] = _unavail(str(exc)[:160])
    try:
        d = pd.Timestamp(panel["date"].max())
        got = None
        for back in range(0, 6):
            dd = (d - timedelta(days=back)).date().isoformat()
            try:
                j = _cached(("cboe", dd), lambda dd=dd: json.loads(
                    _http(f"https://cdn.cboe.com/data/us/options/market_statistics/daily/{dd}_daily_options")))
                got = (dd, j)
                break
            except Exception:  # noqa: BLE001
                continue
        if not got:
            raise RuntimeError("no Cboe daily statistics in the last 6 days")
        keep = {"TOTAL PUT/CALL RATIO": "Total", "EQUITY PUT/CALL RATIO": "Equity", "INDEX PUT/CALL RATIO": "Index",
                "SPX + SPXW + SPXO PUT/CALL RATIO": "S&P 500 (SPX)", "CBOE VOLATILITY INDEX (VIX) PUT/CALL RATIO": "VIX"}
        out["put_call"] = {"as_of": got[0], "ratios": {keep[r["name"].upper()]: _num(r["value"]) for r in got[1].get("ratios", [])
                                                       if r.get("name", "").upper() in keep}}
    except Exception as exc:  # noqa: BLE001
        errors.append(f"put/call: {exc}")
        out["put_call"] = _unavail(str(exc)[:160])
    r = (crown or {}).get("readings") or {}
    out["positioning"] = r.get("positioning") or _unavail("Crown positioning missing")
    out["volatility"] = r.get("volatility") or _unavail("Crown volatility missing")
    out["fear_greed"] = _unavail("CNN Fear & Greed blocks automated reads; no free feed. Shown only in the house view if read by hand.")
    return out


def _rates_credit(errors):
    out = {"status": "OK"}
    try:
        # FMP serves about three months per call, oldest first if asked for more: ask for 45 days here,
        # and ago() fetches the 1-year-ago point with its own call.
        start = (_today() - timedelta(days=45)).isoformat()
        tr = _cached(("tr", start), lambda: _fmp("treasury-rates", **{"from": start, "to": _today().isoformat()}))
        df = pd.DataFrame(tr)
        df["date"] = pd.to_datetime(df["date"])
        df = df.set_index("date").sort_index()
        if _cap() is not None:
            df = df[df.index <= _cap()]
        cols = ["month1", "month3", "month6", "year1", "year2", "year3", "year5", "year7", "year10", "year20", "year30"]
        last = df.iloc[-1]

        def ago(days):
            t = df.index[-1] - timedelta(days=days)
            p = df[df.index <= t]
            if len(p):
                return p.iloc[-1]
            try:  # FMP returns about three months per call: fetch the older point on its own
                j = _fmp("treasury-rates", **{"from": (t - timedelta(days=10)).date().isoformat(), "to": t.date().isoformat()})
                q = pd.DataFrame(j)
                q["date"] = pd.to_datetime(q["date"])
                return q.set_index("date").sort_index().iloc[-1]
            except Exception:  # noqa: BLE001
                return pd.Series({c: np.nan for c in df.columns})
        w, m, y = ago(7), ago(30), ago(365)
        out["curve"] = {"as_of": str(df.index[-1].date()), "rows": [
            {"tenor": c.replace("month", "").replace("year", "") + ("M" if "month" in c else "Y"), "now": _num(last[c]),
             "chg_1w_bp": _num((last[c] - w[c]) * 100, 0), "chg_1m_bp": _num((last[c] - m[c]) * 100, 0),
             "chg_1y_bp": _num((last[c] - y[c]) * 100, 0)} for c in cols]}
        s210 = (df["year10"] - df["year2"]) * 100
        out["spreads"] = {"2s10s_bp": _num(s210.iloc[-1], 0), "2s10s_1w_bp": _num(s210.iloc[-1] - (w["year10"] - w["year2"]) * 100, 0),
                          "10s30s_bp": _num((last["year30"] - last["year10"]) * 100, 0),
                          "1y_minus_6m_bp": _num((last["year1"] - last["month6"]) * 100, 0)}
    except Exception as exc:  # noqa: BLE001
        errors.append(f"treasury: {exc}")
        out["curve"] = _unavail(str(exc)[:160])
    try:
        start = (date.today() - timedelta(days=400)).isoformat()
        hy = _fred("BAMLH0A0HYM2", start) * 100

        def back(s, days):
            t = s.index[-1] - timedelta(days=days)
            p = s[s.index <= t]
            return p.iloc[-1] if len(p) else None
        ytd0 = hy[hy.index.year < hy.index[-1].year]
        out["hy_spread"] = {"bp": _num(hy.iloc[-1], 0), "as_of": str(hy.index[-1].date()),
                            "chg_1d_bp": _num(hy.iloc[-1] - hy.iloc[-2], 0), "chg_1w_bp": _num(hy.iloc[-1] - back(hy, 7), 0),
                            "chg_1m_bp": _num(hy.iloc[-1] - back(hy, 30), 0),
                            "chg_ytd_bp": _num(hy.iloc[-1] - ytd0.iloc[-1], 0) if len(ytd0) else None,
                            "high_1y_bp": _num(hy.tail(260).max(), 0), "is_1y_high": bool(hy.iloc[-1] >= hy.tail(260).max()),
                            "last_10": [[str(d.date()), _num(v, 0)] for d, v in hy.tail(10).items()],
                            "source": "ICE BofA US High Yield OAS via FRED (published one business day late)"}
        be5, be10, real10 = _fred("T5YIE", start), _fred("T10YIE", start), _fred("DFII10", start)
        out["inflation"] = {"be5": _num(be5.iloc[-1]), "be5_1w_bp": _num((be5.iloc[-1] - back(be5, 7)) * 100, 0),
                            "be10": _num(be10.iloc[-1]), "be10_1w_bp": _num((be10.iloc[-1] - back(be10, 7)) * 100, 0),
                            "real10": _num(real10.iloc[-1]), "real10_1w_bp": _num((real10.iloc[-1] - back(real10, 7)) * 100, 0),
                            "as_of": str(be10.index[-1].date()), "source": "FRED T5YIE / T10YIE / DFII10"}
    except Exception as exc:  # noqa: BLE001
        errors.append(f"fred: {exc}")
        out["hy_spread"] = _unavail(str(exc)[:160])
    return out


def _assets(panel, errors):
    pc = _closes(panel, [s for s, _, src in ASSETS if src == "panel"])
    rows = []
    for sym, name, src in ASSETS:
        try:
            if src == "panel":
                s = pc[sym].dropna()
            else:
                s = _hist_from_fmp(sym, 2)
            rows.append({"symbol": sym, "name": name, "close": _num(s.iloc[-1], 4 if sym in ("EURUSD",) else 2),
                         "as_of": str(s.index[-1].date()), "chg_1d": _chg(s, 1), "chg_1w": _wk(s), "chg_1m": _chg(s, 21),
                         "ytd": _ytd(s), "chg_1y": _chg(s, 252), "proxy": "fund" in name or "(" in name})
        except Exception as exc:  # noqa: BLE001
            errors.append(f"asset {sym}: {exc}")
            rows.append({"symbol": sym, "name": name, "status": "UNAVAILABLE", "reason": str(exc)[:120]})
    return {"status": "OK", "rows": rows,
            "note": "WTI, copper and the dollar index are not on the FMP Starter plan: shown through the USO, CPER and UUP funds."}


def _calendar(smap, errors):
    out = {"status": "OK"}
    today = _today()
    try:
        ev = _cached(("econ", today), lambda: _fmp("economic-calendar", **{"from": (today - timedelta(days=8)).isoformat(),
                                                                          "to": (today + timedelta(days=8)).isoformat()}))
        from zoneinfo import ZoneInfo
        et, utc = ZoneInfo("America/New_York"), ZoneInfo("UTC")
        # Live: now. As of a past session: that day's close (17:00 ET), so "ahead" means after that close.
        now_et = datetime.now(et) if _CUT is None else datetime(today.year, today.month, today.day, 17, 0, tzinfo=et)
        us = []
        for e in ev:
            if e.get("country") != "US" or e.get("impact") not in ("High", "Medium") or "CFTC" in (e.get("event") or ""):
                continue
            t = datetime.fromisoformat(e["date"]).replace(tzinfo=utc).astimezone(et)  # FMP times are UTC
            e = {**e, "date": t.strftime("%a %d %b %H:%M ET"), "_t": t}
            us.append(e)
        us.sort(key=lambda e: e["_t"])
        for e in us:
            if e.get("actual") is None and e["_t"] < now_et:
                e["actual"] = "n/a"  # past release with no actual published: not 'ahead'
        out["past"] = [{"date": e["date"], "event": e["event"], "actual": e.get("actual"), "estimate": e.get("estimate"),
                        "previous": e.get("previous"), "impact": e.get("impact"), "unit": e.get("unit")}
                       for e in us if e.get("actual") is not None][-40:]
        out["ahead"] = [{"date": e["date"], "event": e["event"], "estimate": e.get("estimate"), "previous": e.get("previous"),
                         "impact": e.get("impact"), "unit": e.get("unit")} for e in us if e.get("actual") is None][:40]
    except Exception as exc:  # noqa: BLE001
        errors.append(f"econ calendar: {exc}")
        out["past"] = out["ahead"] = None
        out["econ_error"] = str(exc)[:160]
    try:
        er = _cached(("earn", today), lambda: _fmp("earnings-calendar", **{"from": today.isoformat(), "to": (today + timedelta(days=7)).isoformat()}))
        uni = set(smap)
        big = [e for e in er if e.get("symbol") in uni]
        big.sort(key=lambda e: -(e.get("revenueEstimated") or 0))
        out["earnings"] = [{"date": e["date"], "symbol": e["symbol"], "sector": (smap.get(e["symbol"]) or {}).get("gics_sector_name"),
                            "eps_est": _num(e.get("epsEstimated")), "rev_est_bn": _num((e.get("revenueEstimated") or 0) / 1e9)}
                           for e in big[:25]]
    except Exception as exc:  # noqa: BLE001
        errors.append(f"earnings calendar: {exc}")
        out["earnings"] = None
    return out


def _confirmation(br, pairs, sent, rc):
    """Cross-asset confirmation for the Weather tab: does the rest of the market back the tape?"""
    pr = {p["pair"]: p for p in pairs if p.get("gap_3m") is not None}
    hy = rc.get("hy_spread") or {}
    curve = {r["tenor"]: r for r in ((rc.get("curve") or {}).get("rows") or [])}
    vix = sent.get("vix") or {}
    checks = []

    def add(group, label, ok, detail):
        checks.append({"group": group, "label": label, "pass": ok, "detail": detail})
    if hy.get("bp") is not None:
        add("Credit", "Junk-bond spread not widening over the week", hy["chg_1w_bp"] <= 0,
            f"{hy['bp']}bp, {hy['chg_1w_bp']:+}bp on the week{' · widest of the past year' if hy.get('is_1y_high') else ''} (as of {hy['as_of']})")
    else:
        add("Credit", "Junk-bond spread not widening over the week", None, "spread not read")
    p = pr.get("HYG - LQD")
    add("Credit", "Junk bonds keeping up with investment grade (3 months)", None if not p else p["gap_3m"] >= -0.5,
        f"HYG less LQD {p['gap_3m']:+} pts, higher than {p['pctile_5y']}% of 5 years" if p else "not read")
    y2 = curve.get("2Y")
    add("Rates", "2-year yield not jumping (under +10bp on the week)", None if not y2 else y2["chg_1w_bp"] < 10,
        f"2-year {y2['now']}%, {y2['chg_1w_bp']:+}bp on the week" if y2 else "curve not read")
    if vix.get("close") is not None:
        add("Volatility", "VIX under its 20-day average", vix["close"] < vix["ma_20"], f"VIX {vix['close']} vs 20-day {vix['ma_20']}")
    p = pr.get("RSP - SPY")
    add("Participation", "Average stock keeping up with the index (3 months)", None if not p else p["gap_3m"] >= 0,
        f"RSP less SPY {p['gap_3m']:+} pts, higher than {p['pctile_5y']}% of 5 years" if p else "not read")
    p = pr.get("SMH - SPY")
    add("Leadership", "Chips not lagging the index badly (3 months, better than -5 pts)", None if not p else p["gap_3m"] > -5,
        f"SMH less SPY {p['gap_3m']:+} pts, higher than {p['pctile_5y']}% of 5 years" if p else "not read")
    if br.get("above_50") is not None:
        add("Breadth", "Half the universe above its 50-day", br["above_50"] >= 50, f"{br['above_50']}% (a week ago {br['above_50_1w']}%)")
        add("Breadth", "More 52-week highs than lows", br["highs_52w"] > br["lows_52w"], f"{br['highs_52w']} highs vs {br['lows_52w']} lows")
    known = [c for c in checks if c["pass"] is not None]
    n_ok = sum(1 for c in known if c["pass"])
    share = n_ok / len(known) if known else None
    word = None if share is None else "CONFIRMS" if share >= 0.7 else "MIXED" if share >= 0.4 else "DOES NOT CONFIRM"
    return {"status": "OK", "checks": checks, "passed": n_ok, "known": len(known), "word": word,
            "means": "Whether credit, rates, volatility, participation and breadth back what the index is doing. "
                     "A reading beside the 8-check score, not part of it."}


def _lines(score):
    spx = next((r for r in score.get("rows", []) if r.get("symbol") == "^GSPC" and r.get("close")), None)
    if not spx:
        return _unavail("S&P 500 history not read")
    wk = pd.Timestamp(spx["week_closes"][-1][0]).isocalendar()[:2]
    closes = [v for d, v in spx["week_closes"] if pd.Timestamp(d).isocalendar()[:2] == wk] or [spx["close"]]
    lv = [("200-day average", spx["ma_200"]), ("50-day average", spx["ma_50"]), ("20-day average", spx["ma_20"]),
          ("this week's lowest close", min(closes)), ("this week's highest close", max(closes))]
    c = spx["close"]
    above = sorted([(n, v) for n, v in lv if v and v > c], key=lambda x: x[1])
    below = sorted([(n, v) for n, v in lv if v and v < c * 0.9995], key=lambda x: -x[1])  # skip a level that is the close
    return {"status": "OK", "close": c,
            "above": [{"what": n, "level": _num(v), "distance_pct": _num((v / c - 1) * 100)} for n, v in above],
            "below": [{"what": n, "level": _num(v), "distance_pct": _num((v / c - 1) * 100)} for n, v in below]}


def build(panel: pd.DataFrame | None, input_root: str, as_of: str | None = None) -> dict:
    """as_of=None: the live build. as_of='YYYY-MM-DD': rebuild that session from history (backfill). AQE's
    context files (Crown, Stage Weather, scenarios) exist only for today, so a backfilled session leaves
    them out and says so instead of showing today's reading under a past date."""
    global _CUT, _CLOSED
    _CUT = pd.Timestamp(as_of) if as_of else None
    _CLOSED = None if as_of else last_closed_session()
    try:
        return _build(panel, input_root, as_of)
    finally:
        _CUT = _CLOSED = None


def _build(panel, input_root, as_of):
    errors: list[str] = []
    def load(rel):
        # The desk server's GitHub download first, then this checkout's copy.
        for base in (Path(input_root), ROOT):
            f = base / rel
            if f.exists():
                return json.loads(f.read_text(encoding="utf-8"))
        errors.append(f"{rel} not found")
        return None
    crown = load("aegis/output/aqe_crown_macro.json")
    stage = load("aegis/output/aqe_stage_weather.json")
    scen = load("aegis/output/macro_scenarios.json")
    # The stock list and sectors come from the AQEv2 feed (aqev2/feed.py -> aqev2/data/universe.json).
    try:
        smap = json.loads((ROOT / "aqev2" / "data" / "universe.json").read_text(encoding="utf-8")).get("tickers") or {}
    except Exception as exc:  # noqa: BLE001
        smap = {}
        errors.append(f"stock list unreadable (run the feed): {type(exc).__name__}: {exc}")
    if panel is None:
        return _unavail("aqev2/data/panel_daily.parquet missing -- press Build data & refresh with the FMP key set")
    panel = panel.copy()
    panel["date"] = pd.to_datetime(panel["date"])
    panel = panel[panel["date"] <= _cap()]  # never a partial (intraday) bar, live or backfill
    if as_of:
        crown = stage = scen = None  # not archived for past sessions: left out, never today's under a past date
    score = _safe("scorecard", lambda: _scorecard(errors), errors)
    br = _safe("breadth", lambda: _breadth(panel, set(smap)), errors)
    pairs = _safe("pairs", lambda: _pairs(panel), errors)
    sent = _safe("sentiment", lambda: _sentiment(panel, crown, errors), errors)
    rc = _safe("rates", lambda: _rates_credit(errors), errors)
    tech = {}
    for t, name in TECH:
        try:
            df = panel[panel["ticker"] == t].set_index("date").sort_index()[["open", "high", "low", "close", "volume"]]
            tech[t] = {"name": name, **_tech(df)}
        except Exception as exc:  # noqa: BLE001
            errors.append(f"tech {t}: {exc}")
            tech[t] = {"name": name, **_unavail(str(exc)[:120])}
    for t in tech:
        st = ((stage or {}).get("market") or {}).get(t) or {}
        tech[t]["stage"] = _stage_name(st.get("stage_name") or st.get("stage"))
        tech[t]["stage_weeks"] = st.get("weeks_in_stage")
    out = {
        "status": "OK", "built_at": datetime.now().astimezone().isoformat(timespec="minutes"),
        "as_of": str(panel["date"].max().date()),
        "scorecard": score,
        "breadth": {"status": "OK", **br} if isinstance(br, dict) and br.get("status") != "UNAVAILABLE" else br,
        "pairs": pairs if isinstance(pairs, list) else [],
        "sentiment": sent,
        "rates_credit": rc,
        "assets": _safe("assets", lambda: _assets(panel, errors), errors),
        "sectors": _safe("sectors", lambda: _sectors(panel, smap, stage), errors),
        "technicals": tech,
        "key_levels": [dict(k, what=_plain(k.get("what")), if_it_breaks=_plain(k.get("if_it_breaks")))
                       for k in (crown or {}).get("key_levels") or []],
        "calendar": _safe("calendar", lambda: _calendar(smap, errors), errors),
        "crown": {k: (_plain_deep((crown or {}).get(k)) if k in ("read_me_first", "the_call", "what_is_coming") else (crown or {}).get(k))
                  for k in ("read_me_first", "the_call", "scenario", "what_is_coming", "status", "how_current")},
        "stage_market": _plain_deep((stage or {}).get("market_read")),
        "stage_read": _plain_deep((stage or {}).get("read_me_first")),
        "scenarios": {k: (scen or {}).get(k) for k in ("leading", "runner_up", "contested", "reading", "as_of")},
    }
    out["confirmation"] = _confirmation(out["breadth"] if isinstance(out["breadth"], dict) else {}, out["pairs"],
                                        sent if isinstance(sent, dict) else {}, rc if isinstance(rc, dict) else {})
    out["lines"] = _lines(score if isinstance(score, dict) else {})
    out["errors"] = errors
    if as_of:
        out["backfilled"] = ("Rebuilt after the fact from price history. Crown, Stage Weather, scenarios and that "
                             "day's trend weather were not archived for this session, so they are left out.")
    return out


# ---------------------------------------------------------------- CS weekly (Collin Seow) -- facts only
CS_DIRS = [ROOT.parent / "CS Weekly", ROOT / "aegis" / "data" / "persistent" / "cs_weekly", Path.home() / "Downloads"]


def cs_view() -> dict:
    """Newest CS Weekly Market Overview PDF -> a few facts (week, his directional word, key levels, sector
    assessments). Short facts only, never his prose: the page shows them beside our reading."""
    pdfs = []
    for d in CS_DIRS:
        if d.exists():
            pdfs += [p for p in d.glob("CS Weekly Market Overview*.pdf")]
    if not pdfs:
        return _unavail(f"no CS Weekly PDF found in {', '.join(str(d) for d in CS_DIRS[:2])} (or Downloads)")
    pdf = max(pdfs, key=lambda p: p.stat().st_mtime)
    try:
        import logging
        from pypdf import PdfReader
        logging.getLogger("pypdf").setLevel(logging.ERROR)
        text = "\n".join(page.extract_text() or "" for page in PdfReader(str(pdf)).pages)
    except Exception as exc:  # noqa: BLE001
        return _unavail(f"could not read {pdf.name}: {exc}")
    out = {"status": "OK", "file": pdf.name, "read_at": datetime.now().astimezone().isoformat(timespec="minutes")}
    m = re.search(r"Week\s+(\d+)\s*:\s*([^\n]+?2026|[^\n]+?\d{4})", text)
    out["week"] = m.group(0).strip() if m else pdf.stem
    m = re.search(r"9\.3 Directional Read[^\n]*?\b(UP|DOWN|FLAT|BULLISH|BEARISH|NEUTRAL)\b", text)
    out["direction"] = m.group(1) if m else None
    m = re.search(r"KEY LEVEL\s*\n?\s*THIS WEEK\s*([\d,\.]+)", text)
    lv = re.findall(r"\n([\d,]{3,7})\n(?:The )", text[text.find("KEY LEVEL"):text.find("KEY LEVEL") + 4000]) if "KEY LEVEL" in text else []
    out["key_levels"] = {"S&P 500": m.group(1) if m else None}
    for name, val in zip(["Nasdaq 100", "Russell 2000 (IWM)", "Dow (DIA)"], lv):
        out["key_levels"][name] = val
    m = re.search(r"no lean until the S&P 500 closes above[^\n]*?near ([\d,\.]+) or under ([\d,\.]+)", text)
    out["lines"] = {"above": m.group(1).rstrip("."), "below": m.group(2).rstrip(".")} if m else None
    sect = {}
    for name in ["Energy", "Information Technology", "Financials", "Health Care", "Communication Services", "Consumer Staples",
                 "Materials", "Industrials", "Consumer Discretionary", "Real Estate", "Utilities"]:
        mm = re.search(re.escape(name) + r"\s+[\d% ]+?\s(STRONG|SHORT-TERM BOUNCE|WEAK|MIXED|AVOID)", text)
        if mm:
            sect[name] = mm.group(1)
    out["sector_assessment"] = sect
    # Each sector's own row in table 7.1 (from its name to the next sector's name): "Prefer" / "avoid" in that row.
    a0 = text.find("7.1 Index and Sector Breadth")
    a1 = text.find("7.2 Sector Performance")
    seg = text[a0:a1] if 0 <= a0 < a1 else ""
    prefer, avoid = [], []
    for s in sect:
        a = seg.find(s)
        if a < 0:
            continue
        nxt = [seg.find(n, a + len(s)) for n in sect if n != s]
        nxt = [x for x in nxt if x > a]
        row = seg[a:min(nxt) if nxt else len(seg)]
        if re.search(r"\bPrefer\b", row):
            prefer.append(s)
        if re.search(r"\bavoid\b", row, re.I):
            avoid.append(s)
    out["prefer"], out["avoid"] = prefer, avoid
    return out
