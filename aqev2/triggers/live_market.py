"""Live weather (PM, 17 Dec 2026): the breadth signals and the sector ranking refreshed during the session, not frozen at the last close.

On 17 Dec the monitor's weather was 13 of 16 signals frozen at the last close (only QQQ daily, QQQ 5-day and the VIX were live) while
SPY was +2.3%, QQQ +3.1%, SMH +5.9% and XLV +0.5%, so the GO review read the market off the day before. This module reads the market
again on every check.

Two halves:

  build_ref(panel, universe, session)   runs with the trigger book (book.py; the build machine has the price file). For every stock on the
                                        desk's list it keeps the few numbers a live price needs to be compared with: the last close, the
                                        sums of the last 39 and 49 closes (for the 40- and 50-day averages with today's price in them), the
                                        highest and lowest close and the highest high and lowest low of the past 251 sessions (52-week
                                        highs and lows), and the last 19 sessions' counts (4% risers and fallers, new highs less new lows),
                                        so the 5-day and the 8-day / 20-day readings can take today in. For the funds: the last close and the
                                        close 63 sessions back (3-month returns). Stored in triggers.json as `live_ref` (not in triggers.js).
  evaluate(ref, stocks, quotes, ...)    pure: today's readings from live prices (the monitor fetches them; tests feed made-up ones).

FMP calls a check (the plan has no batch quote, 402): ONE call to the stock screener (every NYSE/Nasdaq stock over $1B with its live price,
2,000+ rows; the desk's own list is picked out of it) plus ONE quote for each of the 11 SPDR sector funds and SPY, RSP, SMH, HYG, LQD
(16 quotes, each with its previous close and its time). 17 calls a check, open and settling runs only.

The same rules as the close-of-day readings (market_v2.breadth, brief._breadth, brief._pairs), with today's live price where the close
would be. Proxies, said in words: a new 52-week high or low is read from the price now (the day's own high and low are not in the
screener); the population is the desk's stock list that the screener returned. Readings only: no decision, no size.
"""
from __future__ import annotations

import json
import math
from datetime import date, datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
PANEL = HERE.parents[0] / "data" / "panel_daily.parquet"
UNIVERSE = HERE.parents[0] / "data" / "universe.json"

SECTORS = [("XLK", "Technology"), ("XLC", "Communication Services"), ("XLY", "Consumer Discretionary"), ("XLP", "Consumer Staples"),
           ("XLE", "Energy"), ("XLF", "Financials"), ("XLV", "Health Care"), ("XLI", "Industrials"), ("XLB", "Materials"),
           ("XLRE", "Real Estate"), ("XLU", "Utilities")]
PAIR_FUNDS = ["SPY", "RSP", "SMH", "HYG", "LQD"]
FUNDS = [e for e, _ in SECTORS] + PAIR_FUNDS
SCREENER = "company-screener?marketCapMoreThan=1000000000&isEtf=false&isFund=false&limit=10000"
CALLS_PER_CHECK = 1 + len(FUNDS)

MIN_COVER = 0.8      # under 80% of the desk's list read = PARTIAL (said); under half = MISSING (no breadth reading at all)
MAX_JUMP = 0.6       # a price more than 60% away from the last close is a split or a bad print: left out, counted
HILO_MIN_BARS = 220  # the 52-week high / low needs a year of closes (brief._breadth: more than 220 of the last 300)

# the weather checks this module refreshes (weather.SPEC keys) and the ones it cannot, with the reason in words
INTRADAY = ("up4", "ratio5", "nh", "a40", "a50", "hilo", "rsp", "smh", "hyg")
NOT_LIVE = {"qqq_weekly": "a weekly reading: it changes only on a Friday close",
            "spread": "the credit-spread table publishes a day late",
            "y2": "the Treasury yield table publishes a day late",
            "last5": "your own closed trades, from the trade journal"}


# ------------------------------------------------------------------ the reference (build time, from the price file)
def _r(x, d=2):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), d)


def build_ref(panel=None, universe: dict | set | None = None, session: str | None = None) -> dict:
    """-> {status, reason, session, built_from, stocks: {tk: [pc, s39, s49, hc, lc, hh, ll]}, days: [{date, up4, dn4, net}], funds: {sym: {pc, c63}}}.
    panel = the AQEv2 price file (DataFrame or path), bars up to and including `session` only."""
    import pandas as pd  # (the monitor never imports pandas: only the book builds this)
    try:
        if panel is None or isinstance(panel, (str, Path)):
            panel = pd.read_parquet(Path(panel or PANEL), columns=["date", "ticker", "high", "low", "close"])
        if universe is None:
            universe = (json.loads(UNIVERSE.read_text(encoding="utf-8")).get("tickers") or {})
    except Exception as exc:  # noqa: BLE001
        return {"status": "MISSING", "reason": f"the desk's price history or stock list could not be read at the morning refresh ({type(exc).__name__}: {exc}); no live breadth today"}
    uni = set(universe)
    p = panel.copy()
    p["date"] = pd.to_datetime(p["date"])
    if session:
        p = p[p["date"] <= pd.Timestamp(session)]
    if p.empty:
        return {"status": "MISSING", "reason": "the desk's price history has no bars up to the last session"}
    last = p["date"].max()
    sp = p[p["ticker"].isin(uni)]
    c = sp.pivot(index="date", columns="ticker", values="close").sort_index().tail(300)
    h = sp.pivot(index="date", columns="ticker", values="high").sort_index().reindex(c.index)
    lo = sp.pivot(index="date", columns="ticker", values="low").sort_index().reindex(c.index)
    if c.empty or c.index[-1] != last:
        return {"status": "MISSING", "reason": f"no stock on the desk's list has a bar on {last.date()}"}
    stocks = {}
    n_hist = c.notna().sum()
    for tk in c.columns:
        col = c[tk]
        pc = col.iloc[-1]
        if pd.isna(pc):
            continue   # no bar on the last session: not counted
        tail39, tail49 = col.tail(39), col.tail(49)
        s39 = tail39.sum() if tail39.notna().all() else None
        s49 = tail49.sum() if tail49.notna().all() else None
        if n_hist[tk] > HILO_MIN_BARS:
            hc, lc = col.tail(251).max(), col.tail(251).min()
            hh, ll = h[tk].tail(251).max(), lo[tk].tail(251).min()
        else:
            hc = lc = hh = ll = None
        stocks[tk] = [_r(pc, 4), _r(s39), _r(s49), _r(hc, 4), _r(lc, 4), _r(hh, 4), _r(ll, 4)]
    # the last 19 sessions' counts, by market_v2.breadth's own rules (4% movers; high >= the 252-session highest high, low <= the lowest low)
    ret = c.pct_change(fill_method=None)
    hi252 = h.rolling(252, min_periods=200).max()
    lo252 = lo.rolling(252, min_periods=200).min()
    full_c = sp.pivot(index="date", columns="ticker", values="close").sort_index()
    if len(full_c) > len(c):   # the rolling year needs more than the 300 rows kept above: recompute on the whole history for the last 19 days
        fh = sp.pivot(index="date", columns="ticker", values="high").sort_index()
        fl = sp.pivot(index="date", columns="ticker", values="low").sort_index()
        hi252 = fh.rolling(252, min_periods=200).max().reindex(c.index)
        lo252 = fl.rolling(252, min_periods=200).min().reindex(c.index)
    days = []
    for d in c.index[-19:]:
        n = int(c.loc[d].notna().sum())
        if n < 500:
            continue
        days.append({"date": str(d.date()), "up4": int((ret.loc[d] >= 0.04).sum()), "dn4": int((ret.loc[d] <= -0.04).sum()),
                     "net": int((h.loc[d] >= hi252.loc[d]).sum()) - int((lo.loc[d] <= lo252.loc[d]).sum())})
    funds = {}
    for sym in FUNDS:
        f = p[p["ticker"] == sym].sort_values("date")
        if f.empty or f["date"].iloc[-1] != last:
            continue
        cl = f["close"].tolist()
        funds[sym] = {"pc": _r(cl[-1], 4), "c63": _r(cl[-63], 4) if len(cl) >= 63 else None}
    miss = [s for s in FUNDS if s not in funds]
    return {"status": "OK" if stocks else "MISSING", "reason": None if stocks else "no stock had enough history",
            "session": str(last.date()), "n": len(stocks), "fields": ["last close", "sum of the last 39 closes", "sum of the last 49 closes",
                                                                        "highest close of 251 sessions", "lowest close of 251 sessions",
                                                                        "highest high of 251 sessions", "lowest low of 251 sessions"],
            "stocks": stocks, "days": days, "funds": funds, "funds_missing": miss}


# ------------------------------------------------------------------ the live read (pure)
def prev_session(session_date: str, holidays: dict | None = None) -> str:
    """The trading session before `session_date` (weekends and FMP's fully-closed days skipped)."""
    d = date.fromisoformat(session_date) - timedelta(days=1)
    for _ in range(12):
        if d.weekday() < 5 and not ((holidays or {}).get(d.isoformat()) or {}).get("closed"):
            return d.isoformat()
        d -= timedelta(days=1)
    return d.isoformat()


def _pct(a, b):
    return None if a is None or not b else (float(a) / float(b) - 1) * 100


def _sg(x, d=1):
    return ("+" if x > 0 else "\u2212" if x < 0 else "") + f"{abs(x):.{d}f}"


def _ord(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def breadth(ref: dict, rows: list | None) -> dict:
    """Today's breadth from the screener rows ({symbol, price}) against the reference. Each number says what it is."""
    st = (ref or {}).get("stocks") or {}
    if not st:
        return {"status": "MISSING", "reason": (ref or {}).get("reason") or "the morning data refresh left no closes to compare live prices with, so breadth is not read today"}
    if not rows:
        return {"status": "MISSING", "reason": "the stock screener returned nothing at this check"}
    px = {}
    for r in rows:
        s, p = r.get("symbol"), r.get("price")
        if s in st and p:
            px[s] = float(p)
    up4 = dn4 = up = down = hi = lo = nhh = nll = a40 = a40n = a50 = a50n = jumps = 0
    read = 0
    for tk, v in st.items():
        p = px.get(tk)
        if p is None:
            continue
        pc, s39, s49, hc, lc, hh, ll = v
        if not pc or abs(p / pc - 1) > MAX_JUMP:
            jumps += 1
            continue
        read += 1
        r = p / pc - 1
        up4 += r >= 0.04
        dn4 += r <= -0.04
        up += r > 0
        down += r < 0
        if hc is not None:
            hi += p >= hc
            lo += p <= lc
            nhh += p >= hh
            nll += p <= ll
        if s39 is not None:
            a40n += 1
            a40 += p > (s39 + p) / 40
        if s49 is not None:
            a50n += 1
            a50 += p > (s49 + p) / 50
    n = len(st)
    if read < 0.5 * n:
        return {"status": "MISSING", "reason": f"the screener gave live prices for only {read} of the {n} stocks on the desk's list: too few to read breadth"}
    days = (ref.get("days") or [])
    net = nhh - nll
    d4 = days[-4:]
    r5 = None
    if len(d4) == 4:
        u5, d5 = sum(x["up4"] for x in d4) + up4, sum(x["dn4"] for x in d4) + dn4
        r5 = round(u5 / d5, 2) if d5 else None
    nh8 = nh20 = None
    if len(days) >= 19:
        nh8 = round((sum(x["net"] for x in days[-7:]) + net) / 8, 1)
        nh20 = round((sum(x["net"] for x in days[-19:]) + net) / 20, 1)
    out = {"status": "OK" if read >= MIN_COVER * n else "PARTIAL", "reason": None if read >= MIN_COVER * n else
           f"live prices for {read} of the {n} stocks on the desk's list (under {MIN_COVER:.0%}): the counts cover those only",
           "n": n, "read": read, "left_out": jumps, "up4": int(up4), "dn4": int(dn4), "up": int(up), "down": int(down),
           "highs": int(hi), "lows": int(lo), "nh_net": int(net), "nh8": nh8, "nh20": nh20, "ratio5": r5,
           "a40": round(a40 / a40n * 100, 1) if a40n else None, "a50": round(a50 / a50n * 100, 1) if a50n else None}
    out["line"] = (f"{out['up4']:,} stocks are up 4% or more today and {out['dn4']:,} are down 4% or more ({out['up']:,} up, {out['down']:,} down of the {read:,} read); "
                   f"{out['highs']} are at a 52-week closing high and {out['lows']} at a low on the price now"
                   + (f"; {out['a50']:.0f}% are above their 50-day average" if out["a50"] is not None else "") + ".")
    return out


def _q(quotes: dict, sym: str):
    q = (quotes or {}).get(sym) or {}
    if not q.get("price") or not q.get("previousClose"):
        return None
    return q


def sectors(quotes: dict, at_of=None) -> dict:
    """The 11 SPDR sector funds ranked by today's move (1 = up the most), each against the S&P (SPY)."""
    spy = _q(quotes, "SPY")
    rows = []
    for etf, name in SECTORS:
        q = _q(quotes, etf)
        if not q:
            continue
        chg = q.get("changePercentage")
        chg = float(chg) if chg is not None else _pct(q["price"], q["previousClose"])
        rows.append({"etf": etf, "name": name, "price": round(float(q["price"]), 2), "prev_close": round(float(q["previousClose"]), 2), "chg_pct": round(chg, 2),
                     "at": at_of(q) if at_of else None})
    if len(rows) < 6:
        return {"status": "MISSING", "reason": f"only {len(rows)} of the 11 sector funds had a live quote at this check: no live sector rank"}
    rows.sort(key=lambda r: -r["chg_pct"])
    spy_chg = None
    if spy:
        spy_chg = float(spy["changePercentage"]) if spy.get("changePercentage") is not None else _pct(spy["price"], spy["previousClose"])
    for i, r in enumerate(rows, 1):
        r["rank"], r["of"] = i, len(rows)
        r["vs_spy_pts"] = round(r["chg_pct"] - spy_chg, 2) if spy_chg is not None else None
    miss = [e for e, _ in SECTORS if e not in {r["etf"] for r in rows}]
    lead = ", ".join(f"{r['name']} ({_sg(r['chg_pct'])}%)" for r in rows[:3])
    lag = ", ".join(f"{r['name']} ({_sg(r['chg_pct'])}%)" for r in rows[-3:][::-1])
    line = (f"Money today: {lead} lead; {lag} trail" + (f", against the S&P's {_sg(spy_chg)}%" if spy_chg is not None else "") + ".")
    return {"status": "OK" if not miss else "PARTIAL", "reason": None if not miss else "no live quote for " + ", ".join(miss) + ": ranked among the others",
            "rows": rows, "spy_chg": round(spy_chg, 2) if spy_chg is not None else None, "line": line}


def pairs(ref: dict, quotes: dict) -> dict:
    """Equal weight against the index today (RSP less SPY, in points), and the three 3-month gaps of the weather with today's price in them."""
    fund = (ref or {}).get("funds") or {}
    out = {}
    r, s = _q(quotes, "RSP"), _q(quotes, "SPY")
    if r and s:
        rc = float(r["changePercentage"]) if r.get("changePercentage") is not None else _pct(r["price"], r["previousClose"])
        sc = float(s["changePercentage"]) if s.get("changePercentage") is not None else _pct(s["price"], s["previousClose"])
        out["rsp_spy_today"] = {"rsp": round(rc, 2), "spy": round(sc, 2), "gap": round(rc - sc, 2),
                                "text": f"the equal-weight S&P (RSP) is {_sg(rc, 2)}% today against {_sg(sc, 2)}% for SPY: "
                                        + (f"the average stock is ahead by {rc - sc:.2f} points" if rc >= sc else f"the average stock is behind by {sc - rc:.2f} points")}
    else:
        out["rsp_spy_today"] = {"status": "MISSING", "reason": "no live quote for RSP or SPY at this check"}
    for key, a, b in (("rsp", "RSP", "SPY"), ("smh", "SMH", "SPY"), ("hyg", "HYG", "LQD")):
        qa, qb, fa, fb = _q(quotes, a), _q(quotes, b), fund.get(a) or {}, fund.get(b) or {}
        if qa and qb and fa.get("c63") and fb.get("c63"):
            gap = (float(qa["price"]) / fa["c63"] - float(qb["price"]) / fb["c63"]) * 100
            out[key] = {"gap": round(gap, 2), "text": f"{a} less {b} {_sg(gap, 2)} points over 3 months, with today's prices"}
        else:
            out[key] = {"status": "MISSING", "reason": f"no live quote for {a} or {b}, or no close 63 sessions back from the morning refresh"}
    return out


def evaluate(ref: dict | None, rows: list | None, quotes: dict | None, at: str, at_iso: str, session_date: str, holidays: dict | None = None,
             phase: str = "open", at_of=None) -> dict:
    """The status file's `live_market` block: today's breadth, equal weight against the index, the 11 sector funds ranked, and a line, answer first.
    A reference from an older session than the last one is STALE: the counts would be measured against the wrong close, so no breadth reading."""
    ref = ref or {"status": "MISSING", "reason": "the morning data refresh left no closes to compare live prices with (refreshed before 17 Dec, or without the price history)"}
    want = prev_session(session_date, holidays)
    if ref.get("status") != "OK":
        br = {"status": "MISSING", "reason": ref.get("reason") or "no closes to compare live prices with"}
    elif ref.get("session") != want:
        br = {"status": "STALE", "reason": f"the reference closes are from {ref.get('session')}, not the last session ({want}): the levels were not refreshed this morning, so today's breadth is not read"}
    else:
        br = breadth(ref, rows)
    sec = sectors(quotes or {}, at_of)
    pr = pairs(ref if ref.get("session") == want else {}, quotes or {})
    when = "live" if phase == "open" else "after the close"
    bits = []
    if br.get("up4") is not None:
        bits.append(f"{br['up4']:,} stocks up 4% or more against {br['dn4']:,} down 4% or more")
    if (pr.get("rsp_spy_today") or {}).get("gap") is not None:
        g = pr["rsp_spy_today"]["gap"]
        bits.append(f"the equal-weight S&P {'ahead of' if g >= 0 else 'behind'} SPY by {abs(g):.1f} points")
    if br.get("highs") is not None:
        bits.append(f"{br['highs']} new 52-week highs against {br['lows']} lows")
    if sec.get("rows"):
        t, b = sec["rows"][0], sec["rows"][-1]
        bits.append(f"{t['name']} leads ({_sg(t['chg_pct'])}%), {b['name']} trails ({_sg(b['chg_pct'])}%)")
    line = (f"Market {when} at {at}: " + "; ".join(bits) + ".") if bits else f"No live market read at {at}."
    loud = [f"Breadth: {br['reason']}"] if br.get("status") in ("MISSING", "STALE", "PARTIAL") and br.get("reason") else []
    if sec.get("status") != "OK" and sec.get("reason"):
        loud.append(f"Sectors: {sec['reason']}")
    status = "OK" if br.get("status") == "OK" and sec.get("status") == "OK" else ("MISSING" if br.get("status") in ("MISSING", "STALE") and sec.get("status") == "MISSING" else "PARTIAL")
    return {"status": status, "reason": " ".join(loud) or None, "phase": phase, "at": at, "at_iso": at_iso, "session_date": session_date,
            "ref_session": ref.get("session"), "breadth": br, "pairs": pr, "sectors": sec, "line": line, "calls": CALLS_PER_CHECK,
            "note": ("Read from live prices on every check: one stock-screener call for the desk's list and one quote for each of the 11 sector funds and "
                     "SPY, RSP, SMH, HYG and LQD. A 52-week high or low is read from the price now (a proxy: the day's own high and low are not in the screener).")}


def _fmt(n):
    return f"{n:,}"


def weather_item(key: str, lm: dict | None, checked: str) -> dict | None:
    """One weather check (weather.SPEC key) read from the live block, with the same rule as the close-of-day reading; None = not readable now."""
    if not lm or key not in INTRADAY:
        return None
    br, pr = lm.get("breadth") or {}, lm.get("pairs") or {}
    ok = val = None
    if key == "up4" and br.get("up4") is not None:
        ok, val = br["up4"] > br["dn4"], f"{_fmt(br['up4'])} up 4% or more and {_fmt(br['dn4'])} down 4% or more today (of {_fmt(br['read'])} stocks read)"
    elif key == "ratio5" and br.get("ratio5") is not None:
        ok, val = br["ratio5"] >= 1, f"{br['ratio5']:.2f} (the last 4 sessions plus today so far)"
    elif key == "nh" and br.get("nh8") is not None:
        ok, val = br["nh8"] > br["nh20"], f"8-day average {br['nh8']} against 20-day {br['nh20']} (today so far: {br['nh_net']:+d} new highs less new lows, on the price now)"
    elif key == "a40" and br.get("a40") is not None:
        ok, val = br["a40"] > 50, f"{br['a40']:.1f}% (each stock's price now against its 40-day average)"
    elif key == "a50" and br.get("a50") is not None:
        ok, val = br["a50"] >= 50, f"{br['a50']:.1f}% (each stock's price now against its 50-day average)"
    elif key == "hilo" and br.get("highs") is not None:
        ok, val = br["highs"] > br["lows"], f"{br['highs']} at a 52-week closing high against {br['lows']} at a low, on the price now"
    elif key in ("rsp", "smh", "hyg") and (pr.get(key) or {}).get("gap") is not None:
        g = pr[key]["gap"]
        ok = g >= 0 if key == "rsp" else g > -5 if key == "smh" else g >= -0.5
        val = f"{_sg(g, 2)} points over 3 months, with today's prices"
        if key == "rsp" and (pr.get("rsp_spy_today") or {}).get("gap") is not None:
            val += f"; today {_sg(pr['rsp_spy_today']['gap'], 2)} points"
    if ok is None:
        return None
    live = lm.get("phase") == "open"
    base = "Met" if ok else "Not met"
    return {"state": "MET" if ok else "NOT_MET", "label": base + (" now (the close decides)" if live else ""), "value": val, "final": not live, "last_checked": checked,
            "live": True, "read_at": lm.get("at"),
            "note": (f"live: read at {lm.get('at')}" if live else f"read after the close at {lm.get('at')}; the next data refresh confirms it")}
