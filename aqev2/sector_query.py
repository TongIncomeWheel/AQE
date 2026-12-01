"""AQEv2 Sector drill-down -- every stock inside each SPDR sector fund, what drives the fund, and where the movers are.

    python aqev2/sector_query.py        (repo root; build.py runs it every build)

PM, 1 Dec 2026: "help me understand the top counters within a sector ... I was struggling to think of what fell
under XLC, and where the movers are." For each of the 11 sector funds: its members on the AQEv2 stock list (the
feed's sector map), the largest names by market value (the funds are weighted by size, so these move the fund),
the week's biggest risers and fallers, the industries inside it, and every member's trend and strength.
Flags: on today's Daily Scan, on this week's chart scans, held (stock or options), in a leading theme.

Inputs: aqev2/data/panel_daily.parquet + universe.json, dist/data.json (sector read, themes, journal),
dist/scan.json, dist/chart_scans.json. Writes dist/sector_query.json + sector_query.js. LOUD on a missing input.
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
sys.path.insert(0, str(AQ / "chart_scans"))
sys.path.insert(1, str(AQ))
import engine as EN  # noqa: E402  (strength percentiles and the stage rule)

SGT = ZoneInfo("Asia/Singapore")
NAMES = {"XLK": "Technology", "XLF": "Financials", "XLI": "Industrials", "XLV": "Health Care", "XLY": "Consumer Discretionary",
         "XLB": "Materials", "XLE": "Energy", "XLRE": "Real Estate", "XLP": "Consumer Staples", "XLC": "Communication Services",
         "XLU": "Utilities"}
STAGE = {1: "Basing", 2: "Rising", 3: "Topping", 4: "Falling"}


def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _r(x, nd=1):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


TT_RULES = ["price above its 150-day and 200-day averages", "150-day above 200-day", "200-day rising for a month",
            "50-day above the 150-day and 200-day", "price above its 50-day", "at least 30% above its 52-week low",
            "within 25% of its 52-week high", "12-month strength in the top 30%"]


def trend_checks(c, lo, hi, rs):
    """The eight trend-template checks (same rule as the chart scans' trend template), read on the latest close.
    Returns (checks passed, passes all eight, list of the checks it misses)."""
    if len(c) < 260:
        return None, False, ["under a year of prices"]
    m = lambda k, end=None: c[:end][-k:].mean() if end else c[-k:].mean()
    s50, s150, s200, s200_ago = m(50), m(150), m(200), c[:-21][-200:].mean()
    l52, h52 = np.nanmin(lo[-252:]), np.nanmax(hi[-252:])
    ok = [c[-1] > s150 and c[-1] > s200, s150 > s200, s200 > s200_ago, s50 > s150 and s50 > s200, c[-1] > s50,
          c[-1] >= 1.3 * l52, c[-1] >= 0.75 * h52, rs is not None and np.isfinite(rs) and rs >= 70]
    return int(sum(ok)), all(ok), [TT_RULES[i] for i, v in enumerate(ok) if not v]


def build():
    uni = json.loads((AQ / "data" / "universe.json").read_text(encoding="utf-8"))["tickers"]
    p = pd.read_parquet(AQ / "data" / "panel_daily.parquet")
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    from sessions import last_closed_session
    p = p[p["date"] <= pd.Timestamp(last_closed_session())]
    D = p["date"].max()
    bars = p[p["ticker"].isin(set(uni))]
    rs, _ = EN.strength_panels(bars[["ticker", "date", "close"]])
    rs_now = rs.iloc[-1] if len(rs) else pd.Series(dtype=float)
    etf_px = {e: p[p["ticker"] == e].sort_values("date")["close"].to_numpy(float) for e in NAMES}

    data = _load(AQ / "dist" / "data.json") or {}
    sec_rows = {r.get("etf"): r for r in ((data.get("brief") or {}).get("sectors") or {}).get("rows") or []}
    themes = {}
    for b in ((data.get("themes") or {}).get("baskets") or []):
        for m in b.get("members") or []:
            themes.setdefault(m, []).append(((b.get("display_name") or b.get("name")), bool(b.get("bullish"))))
    jr = data.get("journal") or {}
    held = {str(x.get("ticker") or x.get("symbol") or "").upper() for x in jr.get("open_positions") or [] if isinstance(x, dict)}
    held |= {str(o.get("underlying") or "").upper() for o in jr.get("option_positions") or [] if isinstance(o, dict)}
    sc = _load(AQ / "dist" / "scan.json") or {}
    on_scan = {r["ticker"]: f"{r['list']} #{r['rank']} {r['setup']}" for r in sc.get("rows") or []}
    cs = _load(AQ / "dist" / "chart_scans.json") or {}
    on_cs = {}
    for s in cs.get("scans") or []:
        for h in s.get("hits") or []:
            on_cs.setdefault(h["ticker"], []).append(s["title"].replace(" (strength list)", "").replace(" (risk list)", ""))
    warn = []
    if not sec_rows:
        warn.append("sector read missing from data.json: assessments not shown")
    if not sc:
        warn.append("Daily Scan file missing: 'on the Daily Scan' flags off")
    if not cs:
        warn.append("chart scans file missing: 'on chart scans' flags off")

    members = {e: [] for e in NAMES}
    for t, df in bars.groupby("ticker", sort=False):
        meta = uni.get(t) or {}
        e = meta.get("gics_etf")
        if e not in members:
            continue
        df = df.sort_values("date")
        c = df["close"].to_numpy(float)
        if not len(c) or df["date"].iloc[-1] != D:
            continue
        n = len(c)
        ch = lambda k: None if n <= k else _r((c[-1] / c[-1 - k] - 1) * 100)
        ma = lambda k: None if n < k else _r((c[-1] / c[-k:].mean() - 1) * 100)
        hi = np.nanmax(df["high"].to_numpy(float)[-252:])
        wk = df.set_index("date")["close"].resample("W-FRI").last().dropna()
        if len(wk) and D.weekday() != 4 and wk.index[-1] > D:
            wk = wk.iloc[:-1]
        stg = EN.stage_series(wk.to_numpy(float)) if len(wk) >= 35 else np.array([np.nan])
        st = None if np.isnan(stg[-1]) else int(stg[-1])
        ytd0 = df[df["date"] < pd.Timestamp(D.year, 1, 1)]["close"]
        tt = trend_checks(c, df["low"].to_numpy(float), df["high"].to_numpy(float), rs_now.get(t))
        th = themes.get(t, [])
        members[e].append({
            "ticker": t, "name": meta.get("name"), "industry": meta.get("industry"),
            "mcap_b": None if not meta.get("market_cap") else round(meta["market_cap"] / 1e9, 1),
            "close": _r(c[-1], 2), "chg_1d": ch(1), "chg_1w": ch(5), "chg_1m": ch(21), "chg_3m": ch(63),
            "ytd": None if not len(ytd0) else _r((c[-1] / ytd0.iloc[-1] - 1) * 100),
            "vs_50d": ma(50), "vs_200d": ma(200), "from_high": _r((c[-1] / hi - 1) * 100),
            "rs": None if t not in rs_now or not np.isfinite(rs_now[t]) else int(round(rs_now[t])),
            "stage": STAGE.get(st), "held": t in held, "daily_scan": on_scan.get(t), "chart_scans": on_cs.get(t, []),
            "themes": [x for x, _ in th], "theme_lead": any(b for _, b in th),
            "tt_checks": tt[0], "tt_pass": tt[1], "tt_missing": tt[2]})

    out = []
    for e, rows in members.items():
        rows.sort(key=lambda r: -(r["mcap_b"] or 0))
        tot = sum(r["mcap_b"] or 0 for r in rows) or 1
        for r in rows:
            r["weight"] = _r((r["mcap_b"] or 0) / tot * 100)
        px = etf_px.get(e)
        fund = {k: (None if px is None or len(px) <= n else _r((px[-1] / px[-1 - n] - 1) * 100))
                for k, n in (("chg_1d", 1), ("chg_1w", 5), ("chg_1m", 21), ("chg_3m", 63))}
        ok = [r for r in rows if r["chg_1w"] is not None]
        up = sum(1 for r in ok if r["chg_1w"] > 0)
        a50 = sum(1 for r in rows if (r["vs_50d"] or -1) > 0)
        top = rows[:10]
        top_w = sum(r["weight"] or 0 for r in top)
        # size-weighted week move of the top 10 vs the rest: who actually moved the fund
        wavg = lambda L: (sum((r["chg_1w"] or 0) * (r["mcap_b"] or 0) for r in L) / (sum(r["mcap_b"] or 0 for r in L) or 1)) if L else None
        ind = {}
        for r in rows:
            ind.setdefault(r["industry"] or "Other", []).append(r)
        inds = []
        for k, L in ind.items():
            m = lambda f: _r(float(np.mean([r[f] for r in L if r[f] is not None]))) if any(r[f] is not None for r in L) else None
            best = max((r for r in L if r["chg_1w"] is not None), key=lambda r: r["chg_1w"], default=None)
            inds.append({"industry": k, "n": len(L), "chg_1w": m("chg_1w"), "chg_1m": m("chg_1m"), "chg_3m": m("chg_3m"),
                         "above_50d": round(100 * sum(1 for r in L if (r["vs_50d"] or -1) > 0) / len(L)),
                         "weight": _r(sum(r["weight"] or 0 for r in L)),
                         "best": None if not best else f"{best['ticker']} {best['chg_1w']:+.1f}%"})
        inds.sort(key=lambda x: -(x["chg_1m"] if x["chg_1m"] is not None else -999))
        risers = sorted(ok, key=lambda r: -r["chg_1w"])[:5]
        fallers = sorted(ok, key=lambda r: r["chg_1w"])[:5]
        sr = sec_rows.get(e) or {}
        lead = (f"{NAMES[e]} ({e}) holds {len(rows)} stocks on our list. The 10 largest are {top_w:.0f}% of its market value, "
                f"so they set the fund's direction: they moved {wavg(top):+.1f}% this week (size-weighted) against "
                f"{wavg(rows[10:]) if len(rows) > 10 else 0:+.1f}% for the other {max(0, len(rows) - 10)}. ")
        lead += (f"{up} of {len(ok)} members rose this week and {a50} of {len(rows)} sit above their 50-day average. "
                 f"Biggest risers: {', '.join(f'{r['ticker']} {r['chg_1w']:+.0f}%' for r in risers)}; "
                 f"biggest fallers: {', '.join(f'{r['ticker']} {r['chg_1w']:+.0f}%' for r in fallers)}.")
        if inds:
            lead += f" Strongest industry over a month: {inds[0]['industry']} ({inds[0]['chg_1m']:+.1f}% average)."
        out.append({"etf": e, "name": NAMES[e], "assessment": sr.get("assessment"), "stage": sr.get("stage"),
                    "fund": fund, "n": len(rows), "up_1w": up, "above_50d": a50, "top10_weight": _r(top_w),
                    "summary": lead, "industries": inds, "risers": [r["ticker"] for r in risers],
                    "fallers": [r["ticker"] for r in fallers], "members": rows})
    order = {"STRONG": 0, "NEUTRAL": 1, None: 1, "WEAK": 2}
    out.sort(key=lambda x: (order.get(x["assessment"], 1), -(x["fund"]["chg_1m"] or -99)))
    doc = {"status": "OK" if not warn else "PARTIAL", "reason": "; ".join(warn) or None, "session": str(D.date()),
           "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"),
           "note": "Members come from the AQEv2 stock list (NYSE/Nasdaq, over $2B) mapped to the SPDR sector funds; weights are "
                   "each stock's share of the sector's market value on our list. The real fund caps any one company at about a "
                   "quarter of the fund, so a giant (Alphabet in XLC) shows more weight here than it has in the fund.",
           "sectors": out}
    (AQ / "dist" / "sector_query.json").write_text(json.dumps(doc, separators=(",", ":")), encoding="utf-8")
    (AQ / "dist" / "sector_query.js").write_text("window.AQE_SECTORQ=" + json.dumps(doc, separators=(",", ":")).replace("</", "<\\/") + ";\n",
                                                 encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = build()
    print(f"sector drill-down {d['session']}: {len(d['sectors'])} sectors, {sum(s['n'] for s in d['sectors'])} stocks · {d['status']}")
    x = next(s for s in d["sectors"] if s["etf"] == "XLC")
    print(x["summary"])
