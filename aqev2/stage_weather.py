"""AQEv2 Stage weather -- which stage of the cycle are we in, at every level. (PM, 1 Dec 2026: bring back v1's stage
analysis, integrated with the v2 desk.)

    python aqev2/stage_weather.py        (repo root; build.py runs it every build)

One rule for the whole desk: aqev2/market_v2.stage_arrays (weekly close against the 30-week average, a change needs
two weeks in a row). Levels, answer first:
  1. Market      SPY / QQQ / IWM: stage, weeks in it, whether this week's reading already differs (a change in progress),
                 strength against the S&P 500, heavy-volume down days (a close down 0.2%+ on higher volume than the day
                 before; 4 or more in 25 sessions is the usual top warning).
  2. Breadth     the share of every stock on the AQEv2 list (~1,950) in each stage, now vs 1 and 4 weeks ago, and
                 what that says about the index: Confirms / Narrowing / Improving underneath.
  3. Sectors     the 11 SPDR sector funds: stage, weeks, strength against the S&P 500 and whether it is rising.
  4. Changes     every stock whose stage changed this week, grouped by the new stage.
  5. Your book   every held name (stock or options): stage, weeks, and any change.
Past records for "entered Stage 2" and "fell into Stage 4" come from the chart scans' measurement (chart_scans/odds.json).
A stage is a reading, never a gate, a size or a decision.

Writes dist/stage_weather.json + stage_weather.js (window.AQE_STAGES). LOUD on a missing input.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

AQ = Path(__file__).resolve().parent
sys.path.insert(0, str(AQ / "chart_scans"))  # first: aqev2/engine/ (theme ranking) would shadow chart_scans/engine.py
sys.path.insert(1, str(AQ))
import market_v2 as MV  # noqa: E402
import engine as EN  # noqa: E402

SGT = ZoneInfo("Asia/Singapore")
NAME = {1: "Basing", 2: "Rising trend", 3: "Topping", 4: "Falling trend"}
SHORT = {1: "basing", 2: "rising", 3: "topping", 4: "falling"}
SECTORS = {"XLK": "Technology", "XLF": "Financials", "XLI": "Industrials", "XLV": "Health Care", "XLY": "Consumer Discretionary",
           "XLB": "Materials", "XLE": "Energy", "XLRE": "Real Estate", "XLP": "Consumer Staples", "XLC": "Communication Services",
           "XLU": "Utilities"}
INDEX = {"SPY": "S&P 500", "QQQ": "Nasdaq 100", "IWM": "Small caps (Russell 2000)"}
BAND = 3.0          # breadth band, points (v1 IMPL value, chosen once, not fitted)
DD_WINDOW, DD_TOP, DD_MIN = 25, 4, 0.002
CHART_WEEKS = 104   # two years of weekly closes for the stage charts   # heavy-volume down days: canon line 4 in 25 sessions, 0.2% minimum decline


def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _r(x, nd=1):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def weekly_closes(wide: pd.DataFrame, last: pd.Timestamp) -> pd.DataFrame:
    w = wide.resample("W-FRI").last()
    if len(w) and w.index[-1] > last and last.weekday() != 4:
        w = w.iloc[:-1]  # the running week is not finished: never read a half-built week
    return w


def run_len(conf, i):
    if i < 0 or np.isnan(conf[i]):
        return 0
    k = 0
    while i - k >= 0 and conf[i - k] == conf[i]:
        k += 1
    return k


def distribution_days(df: pd.DataFrame):
    d = df.tail(DD_WINDOW + 1)
    c, v = d["close"].to_numpy(float), d["volume"].to_numpy(float)
    days = [str(d.index[i].date()) for i in range(1, len(d)) if c[i] <= c[i - 1] * (1 - DD_MIN) and v[i] > v[i - 1]]
    return len(days), days


def mansfield(stock_w: pd.Series, spy_w: pd.Series):
    """Strength against the S&P 500: the price ratio vs its own 52-week average, in %; and whether it rose over 4 weeks."""
    ratio = (stock_w / spy_w).dropna()
    if len(ratio) < 56:
        return None, None
    rs = (ratio / ratio.rolling(52).mean() - 1) * 100
    return _r(rs.iloc[-1]), bool(rs.iloc[-1] > rs.iloc[-5])


def build():
    uni = json.loads((AQ / "data" / "universe.json").read_text(encoding="utf-8"))["tickers"]
    p = pd.read_parquet(AQ / "data" / "panel_daily.parquet")
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    from sessions import last_closed_session
    p = p[p["date"] <= pd.Timestamp(last_closed_session())]
    D = p["date"].max()
    wide = p.pivot_table(index="date", columns="ticker", values="close").sort_index()
    W = weekly_closes(wide, D)
    week_of = str(W.index[-1].date())
    forming = D.weekday() != 4 and W.index[-1] < D  # a mid-week build: this week is still forming

    # ---- stage per symbol (confirmed + reading), every stock on the list plus the funds
    st = {}
    for t in W.columns:
        wc = W[t].dropna()
        if len(wc) < 35:
            continue
        rd, cf = MV.stage_arrays(wc.to_numpy(float))
        st[t] = (rd, cf, wc)
    warn = []

    def info(t):
        if t not in st:
            return None
        rd, cf, wc = st[t]
        i = len(cf) - 1
        if np.isnan(cf[i]):
            return None
        ma = wc.rolling(30).mean()
        return {"stage": int(cf[i]), "stage_name": NAME[int(cf[i])], "weeks": run_len(cf, i), "reading": int(rd[i]),
                "change_in_progress": int(rd[i]) != int(cf[i]), "prev": None if i < 1 or np.isnan(cf[i - 1]) else int(cf[i - 1]),
                "vs_ma30": _r((wc.iloc[-1] / ma.iloc[-1] - 1) * 100), "ma30_4wk": _r((ma.iloc[-1] / ma.iloc[-5] - 1) * 100, 2),
                "week_close": _r(wc.iloc[-1], 2)}

    spy_w = W["SPY"] if "SPY" in W else None
    if spy_w is None:
        warn.append("SPY missing from the price file: market stage and strength-against-the-index not read")

    # ---- 1. market
    market = []
    for t, nm in INDEX.items():
        x = info(t)
        if not x:
            market.append({"symbol": t, "name": nm, "status": "UNAVAILABLE", "reason": "not enough weekly history"})
            continue
        df = p[p["ticker"] == t].set_index("date").sort_index()
        n, days = distribution_days(df)
        rs, rs_up = (None, None) if t == "SPY" or spy_w is None else mansfield(W[t], spy_w)
        rd_, cf_, wc_ = st[t]
        ma_ = wc_.rolling(30).mean()
        k = min(CHART_WEEKS, len(wc_))
        chart = {"d": [str(x.date()) for x in wc_.index[-k:]], "c": [_r(v, 2) for v in wc_.to_numpy(float)[-k:]],
                 "ma30": [_r(v, 2) for v in ma_.to_numpy(float)[-k:]],
                 "stage": [None if np.isnan(v) else int(v) for v in cf_[-k:]]}
        market.append({"symbol": t, "name": nm, "status": "OK", **x, "dist_days": n, "dist_dates": days,
                       "dist_warning": n >= DD_TOP, "rs": rs, "rs_rising": rs_up, "chart": chart})

    # ---- 2. breadth across the stock list
    stocks = [t for t in uni if t in st]
    def shares(k):
        vals = []
        for t in stocks:
            cf = st[t][1]
            i = len(cf) - 1 - k
            if i >= 0 and not np.isnan(cf[i]):
                vals.append(int(cf[i]))
        n = len(vals)
        return {"n": n, **{str(s): _r(100 * vals.count(s) / n) if n else None for s in (1, 2, 3, 4)}}
    now, wk1, wk4 = shares(0), shares(1), shares(4)
    hist = []
    for k in range(25, -1, -1):
        sh = shares(k)
        hist.append({"week": str(W.index[-1 - k].date()), **{s: sh[s] for s in ("1", "2", "3", "4")}})
    spy = next((m for m in market if m["symbol"] == "SPY" and m["status"] == "OK"), None)
    d2, d4 = now["2"] - wk4["2"], now["4"] - wk4["4"]
    if not spy:
        read, why = "UNTESTED", "the S&P 500's stage could not be read"
    elif spy["stage"] == 2:
        if d2 < -BAND or d4 > BAND:
            read, why = "NARROWING", "the index is rising but fewer stocks are: the advance is being carried by fewer names"
        else:
            read, why = "CONFIRMS", "the index and the stocks under it are both in rising trends"
    else:
        if d2 > BAND or d4 < -BAND:
            read, why = "IMPROVING UNDERNEATH", "the index is not in a rising trend, but more stocks are turning up underneath it"
        else:
            read, why = "CONFIRMS", f"the index is {SHORT[spy['stage']]} and the stocks under it agree"
    breadth = {"now": now, "week_ago": wk1, "four_weeks_ago": wk4, "history": hist, "read": read, "why": why,
               "population": f"{now['n']} stocks on the AQEv2 list (NYSE/Nasdaq, over $2B)"}

    # ---- 3. sectors
    data = _load(AQ / "dist" / "data.json") or {}
    sec_rows = {r.get("etf"): r for r in ((data.get("brief") or {}).get("sectors") or {}).get("rows") or []}
    sectors = []
    for e, nm in SECTORS.items():
        x = info(e)
        if not x:
            sectors.append({"etf": e, "name": nm, "status": "UNAVAILABLE"})
            continue
        rs, rs_up = (None, None) if spy_w is None else mansfield(W[e], spy_w)
        mem = [t for t in stocks if (uni.get(t) or {}).get("gics_etf") == e]
        mem_now = [int(st[t][1][-1]) for t in mem if not np.isnan(st[t][1][-1])]
        sectors.append({"etf": e, "name": nm, "status": "OK", **x, "rs": rs, "rs_rising": rs_up,
                        "members": len(mem_now), "members_rising": sum(1 for s in mem_now if s == 2),
                        "members_falling": sum(1 for s in mem_now if s == 4),
                        "short_term": (sec_rows.get(e) or {}).get("assessment")})
    sectors.sort(key=lambda s: ({2: 0, 1: 1, 3: 2, 4: 3}.get(s.get("stage"), 4), -(s.get("rs") or -99)))

    # ---- 4. this week's changes, 5. held book
    rs_all, _ = EN.strength_panels(p[p["ticker"].isin(set(uni))][["ticker", "date", "close"]])
    rs_now = rs_all.iloc[-1] if len(rs_all) else pd.Series(dtype=float)
    themes = {}
    for b in ((data.get("themes") or {}).get("baskets") or []):
        for m in b.get("members") or []:
            themes.setdefault(m, []).append(((b.get("display_name") or b.get("name")), bool(b.get("bullish"))))
    jr = data.get("journal") or {}
    held = {str(x.get("ticker") or x.get("symbol") or "").upper() for x in jr.get("open_positions") or [] if isinstance(x, dict)}
    held |= {str(o.get("underlying") or "").upper() for o in jr.get("option_positions") or [] if isinstance(o, dict)}
    held.discard("")
    if jr.get("status") != "OK":
        warn.append("journal not in data.json: held names not read")
    scan = _load(AQ / "dist" / "scan.json") or {}
    on_scan = {r["ticker"]: f"{r['list']} #{r['rank']} {r['setup']}" for r in scan.get("rows") or []}
    sq = _load(AQ / "dist" / "sector_query.json") or {}
    tt = {m["ticker"]: (m.get("tt_checks"), m.get("tt_pass")) for s in sq.get("sectors") or [] for m in s.get("members") or []}
    if not sq:
        warn.append("sector drill-down file missing: trend-template checks not shown on the change lists")

    def row(t, x):
        meta = uni.get(t) or {}
        wc = st[t][2]
        th = themes.get(t, [])
        return {"ticker": t, "name": meta.get("name"), "sector": meta.get("gics_sector_name"), "industry": meta.get("industry"),
                "close": x["week_close"], "chg_1w": _r((wc.iloc[-1] / wc.iloc[-2] - 1) * 100) if len(wc) > 1 else None,
                "stage": x["stage"], "prev": x["prev"], "prev_weeks": run_len(st[t][1], len(st[t][1]) - 2),
                "vs_ma30": x["vs_ma30"], "rs": None if t not in rs_now or not np.isfinite(rs_now[t]) else int(round(rs_now[t])),
                "tt_checks": (tt.get(t) or (None, None))[0], "tt_pass": bool((tt.get(t) or (None, False))[1]),
                "held": t in held, "daily_scan": on_scan.get(t), "themes": [a for a, _ in th], "theme_lead": any(b for _, b in th),
                "reading": x["reading"], "change_in_progress": x["change_in_progress"], "weeks": x["weeks"]}

    changes = {str(s): [] for s in (1, 2, 3, 4)}
    pending = {str(s): [] for s in (1, 2, 3, 4)}
    by_ticker = {}
    for t in stocks:
        x = info(t)
        if not x:
            continue
        by_ticker[t] = [x["stage"], x["weeks"], x["reading"]]
        if x["prev"] is not None and x["prev"] != x["stage"]:
            changes[str(x["stage"])].append(row(t, x))
        elif x["change_in_progress"]:
            pending[str(x["reading"])].append(t)
    for k in changes:
        changes[k].sort(key=lambda r: (not r["held"], -(r["rs"] or 0)))
    held_rows = []
    for t in sorted(held):
        x = info(t) if t in uni else None
        if x:
            hr = row(t, x)
            rd_, cf_, wc_ = st[t]
            ma_ = wc_.rolling(30).mean()
            k = min(CHART_WEEKS, len(wc_))
            hr["chart"] = {"d": [str(v.date()) for v in wc_.index[-k:]], "c": [_r(v, 2) for v in wc_.to_numpy(float)[-k:]],
                           "ma30": [_r(v, 2) for v in ma_.to_numpy(float)[-k:]],
                           "stage": [None if np.isnan(v) else int(v) for v in cf_[-k:]]}
            held_rows.append(hr)
        else:
            held_rows.append({"ticker": t, "missing": True,
                              "reason": "not on the AQEv2 stock list (under $2B, an ETF, or no recent price)"})

    od = _load(AQ / "chart_scans" / "odds.json") or {}
    rec = {k: (od.get("scans") or {}).get(k) for k in ("stage2_reentry", "stage4_breakdown")}
    base = od.get("base")

    # ---- the answer first
    m = {x["symbol"]: x for x in market}
    def mline(t):
        x = m.get(t) or {}
        if x.get("status") != "OK":
            return f"{INDEX[t]} not read"
        s = f"{INDEX[t]} {SHORT[x['stage']]} ({x['weeks']} week{'s' if x['weeks'] != 1 else ''})"
        if x["change_in_progress"]:
            s += f", this week reads {SHORT[x['reading']]}"
        return s
    head = (f"The market is {SHORT[spy['stage']] if spy else 'not read'}: {mline('SPY')}; {mline('QQQ')}; {mline('IWM')}. "
            f"Underneath, {now['2']:.0f}% of stocks are in a rising trend ({wk4['2']:.0f}% four weeks ago) and "
            f"{now['4']:.0f}% in a falling trend ({wk4['4']:.0f}%): {read.lower()}, {why}.")
    dd = [f"{x['name']} {x['dist_days']}" for x in market if x.get("status") == "OK"]
    tail = (f"Heavy-volume down days in the last {DD_WINDOW} sessions: {', '.join(dd)}"
            f"{' (4 or more is the warning line)' if any(x.get('dist_warning') for x in market) else ''}. "
            f"This week {len(changes['2'])} stocks entered a rising trend and {len(changes['4'])} fell into a falling trend; "
            f"{len(changes['3'])} started topping and {len(changes['1'])} started basing.")
    hs = [r for r in held_rows if not r.get("missing")]
    hb = {s: [r["ticker"] for r in hs if r["stage"] == s] for s in (1, 2, 3, 4)}
    held_line = (f"Your {len(held_rows)} held names: {len(hb[2])} rising, {len(hb[3])} topping, {len(hb[4])} falling, {len(hb[1])} basing."
                 + (f" Changed stage this week: {', '.join(r['ticker'] + ' to ' + SHORT[r['stage']] for r in hs if r['prev'] is not None and r['prev'] != r['stage'])}."
                    if any(r["prev"] is not None and r["prev"] != r["stage"] for r in hs) else ""))
    doc = {"status": "OK" if not warn else "PARTIAL", "reason": "; ".join(warn) or None, "session": str(D.date()),
           "week_of": week_of, "forming": bool(forming), "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"),
           "headline": head, "tail": tail, "held_line": held_line, "market": market, "breadth": breadth,
           "sectors": sectors, "changes": changes, "pending": {k: len(v) for k, v in pending.items()},
           "held": held_rows, "records": rec, "base": base, "by_ticker": by_ticker,
           "rule": "Weekly close against the 30-week average, completed weeks only. Rising trend: above it, the average up more "
                   "than 0.5% in 4 weeks. Falling trend: below it, the average down more than 0.5%. Otherwise topping (after a "
                   "rise) or basing (after a fall). A new stage needs two weeks in a row; one week is shown as a change in "
                   "progress. Source: Stan Weinstein's four-stage cycle.",
           "dd_rule": f"A heavy-volume down day is a close down {DD_MIN * 100:.1f}% or more on higher volume than the day before. "
                      f"{DD_TOP} or more in {DD_WINDOW} sessions is the warning line (the usual warning level)."}
    (AQ / "dist" / "stage_weather.json").write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    (AQ / "dist" / "stage_weather.js").write_text("window.AQE_STAGES=" + json.dumps(doc, separators=(",", ":")).replace("</", "<\\/") + ";\n",
                                                  encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = build()
    print(f"stage weather {d['session']} (week to {d['week_of']}): {d['headline']} {d['tail']} · {d['status']}")
    print(d["held_line"])
