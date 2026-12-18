"""Impact radius (PM, 12 Dec 2026: "think of it like a trading terminal with triggers, impact radius on market and weather and execution
reviews and levels").

What a move in the market does to each trigger and to the paper book, read on the desk's own market lines:

  betas     each stock's beta to the S&P 500 (SPY) over the last 120 sessions, and how closely it follows (correlation), from the AQEv2
            price file. Written once per build to dist/betas.json (every name in the file, so a new paper trade always has one).
  ladder    every S&P line the desk watches (Market read: 50-day, 200-day, 7,183, 7,000 ...), its distance from the S&P now, what it means
            for the call, and what a move to it does to the paper book on beta: the change in R and the stops it would reach.
  per 1%    the book's change in R for a 1% S&P move (the book's beta in R).
  weather   how many weather signals are good, how many the market check needs, and the nearest market lines either way.
  names     beta and correlation for every GO, READY and held name, so the page can say where each stop sits in S&P terms.

Arithmetic on the PM's own numbers only: beta is the past, not a forecast; AQE makes no decision and sets no size.
"""
from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
DIST = HERE.parents[0] / "dist"
PANEL = HERE.parents[0] / "data" / "panel_daily.parquet"
BETAS = DIST / "betas.json"
SGT = ZoneInfo("Asia/Singapore")
WINDOW = 120            # sessions of daily returns behind each beta
MIN_OBS = 60            # fewer returns than this: no beta (said so, never guessed)
BETA_FLOOR = 0.2        # below this the stock barely follows the S&P: no S&P level is given for its stop
SP_FALL_CAP = 10.0      # a stop that needs more than a 10% S&P fall on beta is "beyond a 10% S&P fall", not a made-up index level
SECTOR_FILE = DIST / "sector_query.json"
SECTOR_WORD = {"Health Care": "Healthcare", "Consumer Staples": "Staples", "Consumer Discretionary": "Discretionary"}
WEATHER_SHARE = 0.5


def sector_of(path: Path | None = None) -> dict:
    """{ticker: (sector word, SPDR fund)} from the sector drill-down."""
    try:
        q = json.loads(Path(path or SECTOR_FILE).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    return {m["ticker"]: (SECTOR_WORD.get(s.get("name"), s.get("name")), s.get("etf")) for s in q.get("sectors") or [] for m in s.get("members") or []}


def _bc(x, m, n_min=MIN_OBS):
    ok = x.notna() & m.notna()
    if int(ok.sum()) < n_min:
        return None
    v = m[ok].var()
    if not v or not math.isfinite(v):
        return None
    b, c = float(x[ok].cov(m[ok]) / v), float(x[ok].corr(m[ok]))
    return (round(b, 2), round(c, 2), int(ok.sum())) if math.isfinite(b) and math.isfinite(c) else None


def build_betas(panel: Path | None = None, window: int = WINDOW) -> dict:
    """{ticker: [beta, corr, n, sector beta, sector corr, sector fund]} against SPY (and the stock's SPDR sector fund) over the last
    `window` sessions of daily closes."""
    import pandas as pd  # the build has pandas; the monitor only reads the json
    p = pd.read_parquet(panel or PANEL, columns=["date", "ticker", "close"])
    px = p.pivot_table(index="date", columns="ticker", values="close").sort_index()
    px = px.iloc[-(window + 1):]
    r = px.pct_change().iloc[1:]
    if "SPY" not in r:
        raise ValueError("SPY is not in the price file")
    m, sec = r["SPY"], sector_of()
    out = {}
    for tk in r.columns:
        a = _bc(r[tk], m)
        if not a:
            continue
        row = list(a)
        etf = (sec.get(tk) or (None, None))[1]
        if etf and etf in r and etf != tk:
            sb = _bc(r[tk], r[etf])
            if sb:
                row += [sb[0], sb[1], etf]
        out[tk] = row
    return {"built_at": datetime.now(SGT).strftime("%a %d %b %H:%M SGT"), "asof": str(px.index[-1].date()), "window": window,
            "against": "SPY", "note": (f"[beta, correlation, sessions] of daily returns against SPY over the last {window} sessions; then, for stocks in a "
                                       "SPDR sector fund, [beta, correlation, fund] against that fund"), "betas": out}


def write_betas(path: Path | None = None) -> dict:
    b = build_betas()
    Path(path or BETAS).write_text(json.dumps(b, separators=(",", ":")), encoding="utf-8")
    return b


def load_betas(path: Path | None = None) -> dict:
    try:
        return json.loads(Path(path or BETAS).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def _beta(betas: dict, tk: str):
    v = (betas.get("betas") or {}).get(tk)
    return (v[0], v[1]) if v else (None, None)


def _sbeta(betas: dict, tk: str):
    v = (betas.get("betas") or {}).get(tk) or []
    return (v[3], v[4], v[5]) if len(v) >= 6 else (None, None, None)


def _sp_lines(flag: dict) -> list:
    """The desk's S&P lines (flag.levels whose id starts 'sp'), with their level."""
    out = []
    for lv in (flag or {}).get("levels") or []:
        if str(lv.get("plain", "")).startswith("S&P 500") and lv.get("thr"):   # the spread line's id also starts "sp": read the words
            out.append(lv)
    return out


def _open_trades(paper: dict | None) -> list:
    p = paper or {}
    marks = p.get("marks") or {}
    out = []
    for t in p.get("trades") or []:
        if t.get("status", "open") != "open":
            continue
        m = marks.get(t.get("id")) or {}
        px = m.get("price") or t.get("entry")
        if not px or not t.get("shares"):
            continue
        out.append({"id": t.get("id"), "ticker": str(t.get("ticker", "")).upper(), "shares": float(t["shares"]), "price": float(px),
                    "stop": t.get("stop"), "one_r": float(m.get("one_r") or 620.0), "pnl_r": m.get("pnl_r"),
                    "through": bool(t.get("stop")) and (m.get("stop_state") not in (None, "OK") or float(px) <= float(t["stop"]))})
    return out


def stop_in_sp(price: float, stop: float | None, beta: float | None, sp: float | None):
    """The S&P level at which, on beta alone, the stock would reach its stop (None when the stock barely follows the S&P)."""
    if not (price and stop and beta and sp) or beta < BETA_FLOOR or stop >= price:
        return None
    fall = (stop / price - 1) / beta
    return round(sp * (1 + fall), 0) if -fall * 100 <= SP_FALL_CAP else None


def impact(paper: dict | None, flag: dict | None, weather: dict | None, betas: dict, tickers=(), sectors: dict | None = None) -> dict:
    f = flag or {}
    sp = f.get("sp_now") or (f.get("readings") or {}).get("sp")
    if not betas.get("betas"):
        return {"status": "MISSING", "reason": "dist/betas.json is missing or empty: the impact radius needs each stock's beta (rebuilt with the Build button)."}
    if not sp:
        return {"status": "MISSING", "reason": "the S&P price is not in hand at this check, so no impact radius can be read."}
    trades = _open_trades(paper)
    sec = sectors if sectors is not None else sector_of()
    rows, per1, nob = [], 0.0, []
    for t in trades:
        b, c = _beta(betas, t["ticker"])
        if b is None:
            nob.append(t["ticker"])
        sb, sc, etf = _sbeta(betas, t["ticker"])
        t.update({"beta": b, "corr": c, "stop_sp": stop_in_sp(t["price"], t["stop"], b, sp), "sector": (sec.get(t["ticker"]) or (None,))[0] or "Unknown sector",
                  "fund": etf or (sec.get(t["ticker"]) or (None, None))[1], "fund_beta": sb, "fund_corr": sc})
        if b is not None:
            per1 += t["shares"] * t["price"] * b * 0.01 / t["one_r"]
        rows.append(t)

    def at(level: float) -> dict:
        pct = level / sp - 1
        dr, hits = 0.0, []
        for t in rows:
            if t["beta"] is None:
                continue
            move = t["beta"] * pct
            dr += t["shares"] * t["price"] * move / t["one_r"]
            if t["stop"] and pct < 0 and not t["through"] and t["price"] * (1 + move) <= t["stop"]:   # a stop already hit is not the market's doing
                hits.append(t["ticker"])
        return {"book_dr": round(dr, 2), "stops_hit": hits, "pct": round(pct * 100, 1)}

    funds: dict = {}
    for t in rows:   # the sector radius: what a 1% move in each SPDR fund does to the book, on each name's beta to its own fund
        k = t["sector"]
        g = funds.setdefault(k, {"sector": k, "fund": t["fund"], "names": [], "per_1pct_r": 0.0, "risk_now_r": 0.0})
        g["names"].append(t["ticker"])
        if t["fund_beta"] is not None:
            g["per_1pct_r"] += t["shares"] * t["price"] * t["fund_beta"] * 0.01 / t["one_r"]
        if t["stop"]:
            g["risk_now_r"] += t["shares"] * max(0.0, t["price"] - float(t["stop"])) / t["one_r"]
    funds_l = sorted(({**g, "per_1pct_r": round(g["per_1pct_r"], 2), "risk_now_r": round(g["risk_now_r"], 2)} for g in funds.values()), key=lambda g: -g["per_1pct_r"])
    ladder = []
    for lv in _sp_lines(f):
        a = at(float(lv["thr"]))
        side = "below" if lv["thr"] < sp else "above"
        ladder.append({"id": lv["id"], "level": round(float(lv["thr"]), 0), "side": side, "dist_pct": a["pct"], "plain": lv.get("plain"),
                       "means": lv.get("means"), "hit": bool(lv.get("hit")), "book_dr": a["book_dr"], "stops_hit": a["stops_hit"]})
    ladder.sort(key=lambda x: -x["level"])
    below = [x for x in ladder if x["side"] == "below"]
    above = [x for x in ladder if x["side"] == "above"]
    dn, up = (below[0] if below else None), (above[-1] if above else None)
    for t in rows:
        if t["beta"] is not None and dn:
            t["at_down_r"] = round(t["shares"] * t["price"] * t["beta"] * (dn["level"] / sp - 1) / t["one_r"], 2)
    w = weather or {}
    need = math.ceil((w.get("of") or 0) * WEATHER_SHARE) if w.get("of") else None
    wline = (f"Weather {w.get('met')} of {w.get('of')} good; the market check needs {need}" + (f" ({need - w['met']} short)" if need and w.get("met") is not None and w["met"] < need else "")
             + (f", or a desk call that is not bearish (now {str(f.get('word') or '').lower()})" if f.get("word") else "") + "."
             if w.get("of") else "Weather not in hand at this check.")
    other = sorted([lv for lv in (f.get("levels") or []) if not str(lv.get("id", "")).startswith("sp") and lv.get("dist_pct") is not None and not lv.get("hit")],
                   key=lambda lv: lv["dist_pct"])[:3]
    head = []
    thru = [t["ticker"] for t in rows if t["through"]]
    if thru:
        head.append(f"{', '.join(thru)} {'is' if len(thru) == 1 else 'are'} already at or through the stop (recorded closed only on the PM's word)")
    if dn:
        head.append((f"S&P {sp:,.0f}: a fall to" if not thru else f"with the S&P at {sp:,.0f}, a fall to") + f" {dn['level']:,.0f} ({dn['dist_pct']:+.1f}%, {dn['means']}) costs the paper book about {abs(dn['book_dr']):.2f}R on beta"
                    + (f" and reaches the stop{'s' if len(dn['stops_hit']) > 1 else ''} of {', '.join(dn['stops_hit'])}" if dn["stops_hit"] else ", with no stop reached"))
    if up:
        head.append(f"a rise to {up['level']:,.0f} ({up['dist_pct']:+.1f}%) adds about {up['book_dr']:.2f}R")
    head.append(f"each 1% on the S&P moves the book about {per1:.2f}R")
    if funds_l and funds_l[0]["per_1pct_r"] > per1 * 0.6 and len(funds_l[0]["names"]) > 1:
        g = funds_l[0]
        head.append(f"the bigger radius is {g['sector']}: each 1% in {g['fund']} moves its {len(g['names'])} names about {g['per_1pct_r']:.2f}R")
    names = {}
    for tk in sorted(set(tickers) | {t["ticker"] for t in rows}):
        b, c = _beta(betas, tk)
        sb, sc, etf = _sbeta(betas, tk)
        names[tk] = {"beta": b, "corr": c, "fund_beta": sb, "fund_corr": sc, "fund": etf}
    return {"status": "OK", "sp": sp, "headline": "; ".join(head) + ".", "ladder": ladder, "down": dn, "up": up, "per_1pct_r": round(per1, 2),
            "sectors": funds_l, "book": rows, "through_stop": thru, "no_beta": nob, "weather": {"met": w.get("met"), "of": w.get("of"), "need": need, "line": wline,
                                                       "other_lines": [{"plain": lv.get("plain"), "means": lv.get("means"), "dist_pct": lv.get("dist_pct")} for lv in other]},
            "names": names, "betas_asof": betas.get("asof"), "window": betas.get("window"),
            "note": (f"On beta over the last {betas.get('window') or WINDOW} sessions: the past, not a forecast; a stock that follows the S&P loosely (low correlation) "
                     "moves on its own news more than on this. A stop needing more than a 10% S&P fall on beta shows no S&P level.")}


if __name__ == "__main__":
    b = write_betas()
    print(f"betas: {len(b['betas'])} names, as of {b['asof']}, against {b['against']}")
