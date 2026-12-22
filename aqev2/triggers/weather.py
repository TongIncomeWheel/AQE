"""Weather source (PM 3 Dec 2026): the 16 checks of the ONE Weather reading, each as a mechanical test with its value and threshold.

Weather is INFORMATION, never an order cue and never green. Each check is either
  - live: an index/ETF price test the monitor re-reads (QQQ daily trend, QQQ above a rising 5-day line, VIX vs its 20-day), or
  - daily: a close-of-day number (breadth, credit spread, 2-year yield, stage, relative gaps, the PM's own tape) read from the build.
The rules are exactly the ones in market_v2.py / brief.py; the pass/fail here is recomputed from the numbers, and the build's own
pass/fail is kept beside it: if they ever disagree the page says so (a LOUD "check differs").
"""
from __future__ import annotations

import json
import re
from statistics import mean

from common import add_sessions
import sources as S

LIVE = {"qqq_daily", "qqq_5d", "vix"}
_INTRADAY = ("up4", "ratio5", "nh", "a40", "a50", "hilo", "rsp", "smh", "hyg")   # read live from breadth and fund prices since 17 Dec (live_market.INTRADAY)


def _f(m, i=1):
    return float(m.group(i))


def _sgn(x, d=1):
    return f"{x:+.{d}f}"


# key -> (label in weather_one, group, cadence, plain rule, threshold text)
SPEC = [
    ("qqq_daily", "QQQ daily trend up", "Trend", "live", "QQQ's close is above its 20-day and its 50-day average, and the 20-day average is higher than it was 5 sessions ago", "all three true"),
    ("qqq_weekly", "QQQ weekly trend up", "Trend", "daily", "QQQ's weekly close is above its 30-week average, and that average is higher than 4 weeks ago", "weekly close above a rising 30-week average"),
    ("qqq_5d", "QQQ above a rising 5-day line", "Trend", "live", "QQQ's close is above its 5-day average, and the 5-day average is higher than yesterday's", "both true"),
    ("up4", "More stocks up 4% than down 4% today", "Breadth", "daily", "stocks up 4% or more today outnumber stocks down 4% or more", "up greater than down"),
    ("ratio5", "5-day 4% risers against fallers 1.00 or more", "Breadth", "daily", "over 5 sessions, stocks up 4%+ divided by stocks down 4%+", "1.00 or more"),
    ("nh", "Net new highs rising (8-day over 20-day)", "Breadth", "daily", "the 8-day average of (new 52-week highs minus new lows) is above its 20-day average", "8-day above 20-day"),
    ("a40", "Over half of stocks above their 40-day line", "Breadth", "daily", "share of the 1,959 stocks above their 40-day average", "over 50%"),
    ("a50", "Half the universe above its 50-day", "Breadth", "daily", "share of stocks above their 50-day average", "50% or more"),
    ("hilo", "More 52-week highs than lows", "Breadth", "daily", "stocks at a 52-week high against stocks at a 52-week low today", "highs greater than lows"),
    ("rsp", "Average stock keeping up with the index (3 months)", "Participation & leadership", "daily", "RSP (equal-weight) 3-month return minus SPY's", "0 points or more"),
    ("smh", "Chips not lagging the index badly (3 months, better than -5 pts)", "Participation & leadership", "daily", "SMH (chips) 3-month return minus SPY's", "better than -5 points"),
    ("spread", "Junk-bond spread not widening over the week", "Credit", "daily", "change in the junk-bond (high-yield) spread over the week, from the Treasury/credit table, which publishes a day late", "0 bp or lower"),
    ("hyg", "Junk bonds keeping up with investment grade (3 months)", "Credit", "daily", "HYG (junk) 3-month return minus LQD (investment grade)", "-0.5 points or better"),
    ("y2", "2-year yield not jumping (under +10bp on the week)", "Rates", "daily", "change in the 2-year Treasury yield over the week, from a table that publishes a day late", "under +10 bp"),
    ("vix", "VIX under its 20-day average", "Volatility", "live", "the VIX against the average of its last 20 closes", "VIX below its 20-day average"),
    ("last5", "Last 5 closed trades net positive", "Your own tape", "daily", "net profit of your last 5 closed trades, from the Aegis trade journal", "above $0"),
]


def _daily_values(key, det, br, trend, journal):
    """(value_text, ok_from_numbers, as_of) from the build's numbers; None if the number cannot be read (LOUD, never a guess)."""
    rows = {r["label"]: r for r in br}
    if key == "qqq_weekly":
        st = (trend.get("QQQ") or {}).get("stage") or {}
        if st.get("week_close") is None:
            return None
        ok = st["week_close"] > st["ma30"] and st["ma30_4wk_pct"] > 0
        return f"weekly close {st['week_close']:.2f} against its 30-week average {st['ma30']:.2f} ({_sgn(st['ma30_4wk_pct'], 2)}% over 4 weeks)", ok, st.get("week_of")
    if key == "up4":
        m = re.search(r"(\d+) up, (\d+) down", (rows.get("More stocks up 4% than down 4% today") or {}).get("display", ""))
        return (f"{m.group(1)} up and {m.group(2)} down today", int(m.group(1)) > int(m.group(2)), None) if m else None
    if key == "ratio5":
        v = (rows.get("5-day count of 4% risers against 4% fallers (1.00+ is good)") or {}).get("value")
        return (f"{v:.2f}", v >= 1, None) if v is not None else None
    if key == "nh":
        m = re.search(r"(-?[\d.]+) vs (-?[\d.]+)", (rows.get("Net new highs rising (8-day average over 20-day)") or {}).get("display", ""))
        return (f"8-day average {m.group(1)} against 20-day {m.group(2)}", float(m.group(1)) > float(m.group(2)), None) if m else None
    if key == "a40":
        v = (rows.get("Stocks above their 40-day line (%)") or {}).get("value")
        return (f"{v:.1f}%", v > 50, None) if v is not None else None
    if key == "a50":
        m = re.search(r"([\d.]+)% \(a week ago ([\d.]+)%\)", det)
        return (f"{m.group(1)}% (a week ago {m.group(2)}%)", _f(m) >= 50, None) if m else None
    if key == "hilo":
        m = re.search(r"(\d+) highs vs (\d+) lows", det)
        return (f"{m.group(1)} highs against {m.group(2)} lows", int(m.group(1)) > int(m.group(2)), None) if m else None
    if key in ("rsp", "smh", "hyg"):
        m = re.search(r"less (?:SPY|LQD) ([+-][\d.]+) pts", det)
        if not m:
            return None
        v = _f(m)
        return f"{_sgn(v)} points", (v >= 0 if key == "rsp" else v > -5 if key == "smh" else v >= -0.5), None
    if key == "spread":
        m = re.search(r"([\d.]+)bp, ([+-][\d.]+)bp on the week.*?as of ([\d-]+)", det)
        return (f"{m.group(1)} bp, {m.group(2)} bp on the week", _f(m, 2) <= 0, m.group(3)) if m else None
    if key == "y2":
        m = re.search(r"2-year ([\d.]+)%, ([+-][\d.]+)bp on the week \(as of ([\d-]+)", det)
        return (f"{m.group(1)}%, {m.group(2)} bp on the week", _f(m, 2) < 10, m.group(3)) if m else None
    if key == "last5":
        v = (journal or {}).get("last5_net")
        return (f"{'-' if v < 0 else ''}${abs(v):,.2f} net", v > 0, (journal or {}).get("coverage_through")) if v is not None else None
    return None


def numbers(d):
    """The numbers the market flag reads, from the build's own data (None where a number cannot be read: said, never guessed)."""
    w, w1 = d.get("weather") or {}, d.get("weather_one") or {}
    flat = {c["label"]: c for g in w1.get("groups", []) for c in g["checks"]}
    n = {}
    m = re.search(r"([\d.]+)bp, ([+-][\d.]+)bp on the week", (flat.get("Junk-bond spread not widening over the week") or {}).get("detail", ""))
    if m:
        n["spread_bp"], n["spread_chg_bp"] = float(m.group(1)), float(m.group(2))
    m = re.search(r"2-year ([\d.]+)%, ([+-][\d.]+)bp on the week", (flat.get("2-year yield not jumping (under +10bp on the week)") or {}).get("detail", ""))
    if m:
        n["y2"], n["y2_chg_bp"] = float(m.group(1)), float(m.group(2))
    m = re.search(r"([\d.]+)% \(a week ago", (flat.get("Half the universe above its 50-day") or {}).get("detail", ""))
    if m:
        n["a50"] = float(m.group(1))
    m = re.search(r"VIX ([\d.]+) vs 20-day ([\d.]+)", (flat.get("VIX under its 20-day average") or {}).get("detail", ""))
    if m:
        n["vix"], n["vix_ma20"] = float(m.group(1)), float(m.group(2))
    st = (next((t for t in w.get("trend", []) if t.get("symbol") == "QQQ"), {}) or {}).get("stage") or {}
    if st.get("week_close") is not None:
        n["qqq_week_close"], n["qqq_ma30"] = st["week_close"], st["ma30"]
    return n


def build():
    """-> (info, weather dict). weather = {as_of, word, passed, known, headline, checks[], at_build_items{}}."""
    d, why = S._load("data.json")
    if d is None or not isinstance(d.get("weather_one"), dict) or d["weather_one"].get("status") != "OK":
        return {"status": "MISSING", "reason": why or f"the Weather reading is {((d or {}).get('weather_one') or {}).get('status')}: {((d or {}).get('weather_one') or {}).get('reason')}", "count": 0}, None
    w1, w = d["weather_one"], d.get("weather") or {}
    ses = (d.get("meta") or {}).get("session") or w.get("date") or ""
    flat = {c["label"]: c for g in w1["groups"] for c in g["checks"]}
    trend = {t["symbol"]: t for t in w.get("trend", []) if isinstance(t, dict)}
    recs, items, problems = [], {}, []
    for i, (key, label, group, cadence, rule, thr) in enumerate(SPEC, 1):
        c = flat.get(label)
        rid = f"wx{i:02d}"
        rec = {"id": rid, "key": key, "n": i, "group": group, "label": label, "cadence": cadence, "rule": rule, "threshold": thr,
               "symbols": {"qqq_daily": ["QQQ"], "qqq_5d": ["QQQ"], "vix": ["^VIX"]}.get(key, []), "build_ok": None if c is None else c.get("pass")}
        if c is None:
            problems.append(label)
            items[rid] = {"state": "MANUAL", "label": "Manual check", "note": "this check is missing from the Weather reading", "final": True}
            rec["value"] = None
        else:
            got = _daily_values(key, c.get("detail") or "", w.get("breadth") or [], trend, d.get("journal"))
            if key == "vix":
                m = re.search(r"VIX ([\d.]+) vs 20-day ([\d.]+) \(as of ([\d-]+)", c.get("detail") or "")
                got = (f"VIX {m.group(1)} against its 20-day average {m.group(2)}", _f(m) < _f(m, 2), m.group(3)) if m else None
            if got is None:
                rec["value"], ok = (None if cadence == "daily" else "read at the first price check"), c.get("pass")
                rec["as_of"] = ses
            else:
                rec["value"], ok, rec["as_of"] = got[0], got[1], got[2] or ses
                if c.get("pass") is not None and bool(c["pass"]) != bool(ok):
                    rec["differs"] = f"the number says {'met' if ok else 'not met'} but the Weather reading says {'met' if c['pass'] else 'not met'}"
            rec["ok_build"] = None if ok is None else bool(ok)
            items[rid] = {"state": "MANUAL" if ok is None else ("MET" if ok else "NOT_MET"), "label": "Manual check" if ok is None else ("Met" if ok else "Not met"),
                          "value": rec["value"], "final": True, "as_of": rec["as_of"], "note": "from the last data refresh"}
        recs.append(rec)
    info = {"status": "OK" if not problems else "PARTIAL", "reason": None if not problems else "missing from the Weather reading: " + "; ".join(problems),
            "session": ses, "count": len(recs),
            "note": (f"{sum(1 for r in recs if r['cadence'] == 'live' or r['key'] in _INTRADAY)} checks are read live on every price check while the market is open "
                     f"(QQQ, the VIX, breadth and the fund gaps: live_market.py), {sum(1 for r in recs if r['cadence'] == 'daily' and r['key'] not in _INTRADAY)} "
                     "once a day from the last data refresh, each saying why.")}
    return info, {"nums": numbers(d), "as_of": w.get("date") or ses, "word": w1.get("word"), "passed": w1.get("passed"), "known": w1.get("known"), "headline": w1.get("headline"),
                  "checks": recs, "at_build_items": items}


# ------------------------------------------------------------------ live evaluation (pure; the monitor feeds it prices)
def evaluate_live(rec: dict, series: list[float] | None, live: bool, checked_at: str) -> dict:
    """series = closes NEWEST FIRST; when live, series[0] is the current price and the rest are earlier closes."""
    k = rec["key"]
    need = {"qqq_daily": 56, "qqq_5d": 7, "vix": 20}[k]
    if not series or len(series) < need:
        return {"state": "NO_QUOTE", "label": "No price", "final": False, "last_checked": checked_at, "note": "the price history needed for this check could not be read"}
    c = series[0]
    if k == "qqq_daily":
        s20, s50, s20_5 = mean(series[:20]), mean(series[:50]), mean(series[5:25])
        ok = c > s20 and c > s50 and s20 > s20_5
        val = f"QQQ {c:.2f}; 20-day average {s20:.2f}; 50-day average {s50:.2f}; the 20-day was {s20_5:.2f} five sessions ago"
    elif k == "qqq_5d":
        s5, s5p = mean(series[:5]), mean(series[1:6])
        ok = c > s5 and s5 > s5p
        val = f"QQQ {c:.2f}; 5-day average {s5:.2f}; it was {s5p:.2f} yesterday"
    else:
        m20 = mean(series[:20])
        ok = c < m20
        val = f"VIX {c:.2f} against its 20-day average {m20:.2f}"
    base = "Met" if ok else "Not met"
    out = {"state": "MET" if ok else "NOT_MET", "label": base if not live else base + " now (the close decides)", "value": val, "final": not live, "last_checked": checked_at}
    if k == "vix":
        out["nums"] = {"vix": round(c, 2), "vix_ma20": round(m20, 2)}
    return out
