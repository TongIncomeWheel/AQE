"""AQEv2 Leadership pass (PM, 17 Dec 2026): fresh levels and a committee read for the stocks in the SHORT-TERM leading groups.

    python aqev2/daily_scan/leadership.py [YYYY-MM-DD]     (repo root; rebuilds the pass into dist/entry_scanner.json/js)

Why (PM, 17 Dec): for three sessions money rotated into tech, chips and cyber, but the scan, the Entry Scanner and the AIC packet
were all built around the desk's slow strong-sector test (Health Care only), so names like RBRK, NET, OKTA, CRWD, ZS, PANW, S and
FTNT had no fresh levels and no committee read. This pass runs every build (inside entry_scanner.py) and does three things:

  1. Groups. It reads the short-term sector and theme read from dist/leadership.json (built by Where the money is). Until that
     file exists, or when it is for another session, it computes the same read itself from the price file and SAYS SO (status
     PARTIAL + reason, shown on the page). The rule it applies (one place: RULE below):
       a sector fund leads short-term when it beat the S&P 500 (SPY) over BOTH the last 3 and the last 5 sessions, and it is in
       the top 3 of the 11 sector funds on its 3-day or its 5-day gain (leadership.json's own `leaders_short` when the file is there);
       a theme basket leads short-term on the same test against the 96 baskets (top 10 on the 3-day or 5-day gain, the equal-weighted
       average of its stocks, 4 or more stocks on file).
  2. Names. Every stock in a leading sector or a leading theme that is (a) in a rising or basing weekly stage (the desk's ONE stage
     rule, market_v2.stage_arrays, read from the Sector drill-down), (b) 12-month strength 80 or better (the desk's RS-leader line),
     (c) passing at least 6 of the 8 trend-template checks (sector_query.trend_checks) and (d) ahead of the S&P 500 over the last
     3 sessions (moving with the rotation now). The full list: no cap.
  3. Levels. The Entry Scanner's own set-up levels (buy point and stop) where the stock is in an Entry Scanner set-up; otherwise the
     desk's standard levels, computed exactly as the trigger book computes them (aqev2/triggers/candidates.py standard_levels):
     breakout = a close above the 20-day high; pullback (above the 21-day exponential average) or reclaim (below it) = the 21-day
     average; stop = a close below the 50-day average. The stop's distance is checked against the monitor's 8% GO limit.

The names go to the AIC packet as a third source (aqev2/aic/packet.py) and to the pilot watch list as their own group
(aqev2/pilot/watch.py), so the trigger book gives them levels and the pilot arms them. AQE makes no decision and sets no size.
The frozen scan and its odds are untouched: this pass never changes a scan rule, rank or odds.
Writes `leadership_pass` into dist/entry_scanner.json/js (charts for every name go in its `charts`), and one record per session in
daily_scan/archive_leadership/<date>.json (names in and out against the previous session).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
AQ = HERE.parent
DIST = AQ / "dist"
ARCH = HERE / "archive_leadership"
SGT = ZoneInfo("Asia/Singapore")

SECTORS = {"XLK": "Technology", "XLF": "Financials", "XLI": "Industrials", "XLV": "Health Care", "XLY": "Consumer Discretionary",
           "XLB": "Materials", "XLE": "Energy", "XLRE": "Real Estate", "XLP": "Consumer Staples", "XLC": "Communication Services",
           "XLU": "Utilities"}
SECTOR_TOP = 3        # top 3 of the 11 sector funds on the 3-day or 5-day gain
THEME_TOP = 10        # top 10 of the ~96 theme baskets on the 3-day or 5-day gain
THEME_MIN = 4         # a basket needs 4+ stocks on file to be read
RS_MIN = 80           # 12-month strength percentile (the desk's RS-leader line)
TT_MIN = 6            # trend-template checks passed, of 8
STAGES = ("Rising", "Basing")
BEAT_DAYS = 3         # the stock beat the S&P 500 over the last 3 sessions
LONG_TOP, LONG_LOW = 5, 3   # rotation words: "rising" = top 3 on 3 days and outside the top 5 on the month; "fading" = top 3 on the month, bottom 3 on 3 days
try:  # the monitor's GO limit on the stop's distance (aqev2/triggers/tier.py), so the page says when a stop is too wide for a GO
    sys.path.insert(0, str(AQ / "triggers"))
    from tier import GO_STOP_CAP as GO_STOP_PCT  # noqa: E402
except Exception:  # noqa: BLE001
    GO_STOP_PCT = 8.0

RULE = [
    f"A sector fund leads short-term when it beat the S&P 500 over both the last 3 and the last 5 sessions and it is in the top {SECTOR_TOP} "
    f"of the 11 sector funds on its 3-day or its 5-day gain.",
    f"A theme basket leads short-term on the same test against all the theme baskets: ahead of the S&P 500 over 3 and 5 sessions and in the "
    f"top {THEME_TOP} on its 3-day or 5-day gain (the average of its stocks, {THEME_MIN} or more stocks on file).",
    f"A stock from those groups makes the pass when it is in a rising or basing weekly stage, its 12-month strength is {RS_MIN} or better "
    f"(of 100), it passes at least {TT_MIN} of the 8 trend-template checks, and it beat the S&P 500 over the last {BEAT_DAYS} sessions. "
    "Every stock that passes is listed: no cap.",
    "Levels: the Entry Scanner's buy point and stop when the stock is in an Entry Scanner set-up; otherwise the desk's standard levels: "
    "a close above the 20-day high (breakout), the 21-day average (a dip to it and a bounce back above it when the stock is above it; "
    "a close back above it when it is below), and a close below the 50-day average (the stop).",
]
SOURCE_NOTE = ("These stocks come from the short-term read of where money is moving (the last 3 and 5 sessions), not from the desk's "
               "slower strong-sector test. They are the names in the leading sector funds and theme baskets that are already strong on "
               "their own charts. The pass adds levels and sends them to the committee and the monitor; it never changes the Daily Scan.")


def _r(x, nd=2):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def changes(w: pd.DataFrame, tickers) -> dict:
    """{ticker: (1-day, 3-day, 5-day % change)} on the last row of `w` (date x ticker closes). A ticker without a close on the last row or
    without enough history gets None for that span."""
    out = {}
    if w.empty:
        return out
    last = w.iloc[-1]
    for t in tickers:
        if t not in w.columns or not np.isfinite(last.get(t, np.nan)):
            continue
        col = w[t].to_numpy(float)
        vals = []
        for n in (1, 3, 5):
            b = col[-1 - n] if len(col) > n else np.nan
            vals.append(_r((col[-1] / b - 1) * 100) if np.isfinite(b) and b > 0 else None)
        out[t] = tuple(vals)
    return out


def _rank(vals: dict) -> dict:
    """1 = biggest gain; None values get no rank."""
    ok = sorted(((v, k) for k, v in vals.items() if v is not None), key=lambda x: -x[0])
    return {k: i + 1 for i, (_, k) in enumerate(ok)}


def _beats(c3, c5, spy3, spy5) -> bool:
    if c3 is None or c5 is None:
        return False
    if spy3 is None or spy5 is None:          # no S&P 500 figure: a gain is the bar (said in the reason)
        return c3 > 0 and c5 > 0
    return c3 > spy3 and c5 > spy5


def compute_read(w: pd.DataFrame, baskets: list, long_chg: dict | None = None) -> dict:
    """The short-term sector and theme read from the price file (the fallback until dist/leadership.json exists).
    w: date x ticker closes (sector funds, SPY and every basket stock). baskets: [{name, members}]. long_chg: {etf: 1-month % change}.
    Same shape as the leadership.json contract (sectors, themes, leaders_short, rotation) plus `leading_themes`."""
    spy = changes(w, ["SPY"]).get("SPY") or (None, None, None)
    ch = changes(w, list(SECTORS))
    secs = []
    r3, r5 = _rank({e: v[1] for e, v in ch.items()}), _rank({e: v[2] for e, v in ch.items()})
    rl = _rank({e: v for e, v in (long_chg or {}).items() if e in ch})
    for e, (c1, c3, c5) in ch.items():
        rot = None
        if r3.get(e) and r3[e] <= SECTOR_TOP and (rl.get(e) is None or rl[e] > LONG_TOP):
            rot = "rising"
        elif rl.get(e) and rl[e] <= SECTOR_TOP and r3.get(e) and r3[e] > len(ch) - LONG_LOW:
            rot = "fading"
        secs.append({"etf": e, "name": SECTORS[e], "chg_1d": c1, "chg_3d": c3, "chg_5d": c5, "rank_3d": r3.get(e), "rank_5d": r5.get(e),
                     "rank_long": rl.get(e), "rotation": rot})
    secs.sort(key=lambda s: s["rank_3d"] or 99)
    leaders = [s["name"] for s in secs if _beats(s["chg_3d"], s["chg_5d"], spy[1], spy[2])
               and ((s["rank_3d"] or 99) <= SECTOR_TOP or (s["rank_5d"] or 99) <= SECTOR_TOP)]
    stock_ch = changes(w, sorted({t for b in baskets for t in b.get("members") or []}))
    ths = []
    for b in baskets:
        got = [stock_ch[t] for t in b.get("members") or [] if t in stock_ch and None not in stock_ch[t]]
        if len(got) < THEME_MIN:
            continue
        a = np.array(got, float)
        ths.append({"name": b["name"], "n": len(got), "chg_1d": _r(a[:, 0].mean()), "chg_3d": _r(a[:, 1].mean()), "chg_5d": _r(a[:, 2].mean())})
    t3, t5 = _rank({t["name"]: t["chg_3d"] for t in ths}), _rank({t["name"]: t["chg_5d"] for t in ths})
    for t in ths:
        t["rank_3d"], t["rank_5d"] = t3.get(t["name"]), t5.get(t["name"])
    ths.sort(key=lambda t: t["rank_3d"] or 999)
    lead_th = [t["name"] for t in ths if _beats(t["chg_3d"], t["chg_5d"], spy[1], spy[2])
               and ((t["rank_3d"] or 999) <= THEME_TOP or (t["rank_5d"] or 999) <= THEME_TOP)]
    rising = [s["name"] for s in secs if s["rotation"] == "rising"]
    fading = [s["name"] for s in secs if s["rotation"] == "fading"]
    txt = None
    if rising or fading:
        txt = ((f"Money moved into {', '.join(rising)} over the last 3 sessions, from outside the top {LONG_TOP} on the month" if rising else "")
               + ("; " if rising and fading else "")
               + (f"{', '.join(fading)} faded: top {SECTOR_TOP} on the month, bottom {LONG_LOW} over 3 sessions" if fading else "") + ".")
    return {"status": "OK", "reason": None, "as_of": str(pd.Timestamp(w.index[-1]).date()) if len(w) else None,
            "spy": {"chg_1d": spy[0], "chg_3d": spy[1], "chg_5d": spy[2]},
            "sectors": secs, "themes": ths, "leaders_short": leaders, "leading_themes": lead_th,
            "rotation": {"flag": bool(rising or fading), "text": txt}}


def read_file(lf, session: str, spy: dict) -> tuple[dict | None, str | None]:
    """Use Where the money is's dist/leadership.json when it is there, for this session, and in the agreed shape.
    -> (read in compute_read's shape, None) or (None, why it was not used)."""
    if lf is None:
        return None, "the short-term read from Where the money is (dist/leadership.json) is not on file yet"
    if not isinstance(lf, dict) or not isinstance(lf.get("sectors"), list) or not isinstance(lf.get("leaders_short"), list):
        return None, "dist/leadership.json is not in the agreed shape (sectors and leaders_short)"
    if lf.get("status") not in ("OK", "PARTIAL"):
        return None, f"dist/leadership.json says {lf.get('status')}: {lf.get('reason') or 'no reason given'}"
    if str(lf.get("as_of") or "")[:10] != session:
        return None, f"dist/leadership.json is for {lf.get('as_of') or 'an unknown session'}, not the {session} session"
    by_name = {s.get("name"): s for s in lf["sectors"]}
    leaders = [n for n in lf["leaders_short"] if n in by_name]
    ths = [t for t in lf.get("themes") or [] if isinstance(t, dict) and t.get("name")]
    if "leaders_short_themes" in lf and isinstance(lf["leaders_short_themes"], list):
        lead_th = [n for n in lf["leaders_short_themes"] if isinstance(n, str)]
    else:   # the contract gives theme ranks only: the same theme test as the fallback, on its numbers
        lead_th = [t["name"] for t in ths if _beats(t.get("chg_3d"), t.get("chg_5d"), spy.get("chg_3d"), spy.get("chg_5d"))
                   and ((t.get("rank_3d") or 999) <= THEME_TOP or (t.get("rank_5d") or 999) <= THEME_TOP)]
    return {"status": lf.get("status"), "reason": lf.get("reason"), "as_of": lf.get("as_of"), "spy": spy,
            "sectors": lf["sectors"], "themes": ths, "leaders_short": leaders, "leading_themes": lead_th,
            "rotation": lf.get("rotation") or {"flag": False, "text": None}}, None


def select(read: dict, members: dict, theme_members: dict, stock_ch: dict) -> dict:
    """The names. members: {ticker: Sector drill-down row + 'etf'}; theme_members: {theme: [tickers]}; stock_ch: {ticker: (1d, 3d, 5d)}.
    -> {rows (every pick, unsorted), funnel, near (one check short), not_read (in a leading group, no drill-down row)}."""
    lead_e = {s["etf"] for s in read["sectors"] if s.get("name") in read["leaders_short"]}
    sec_name = {s["etf"]: s.get("name") for s in read["sectors"]}     # the read's own sector names (leadership.json may shorten them)
    spy3 = (read.get("spy") or {}).get("chg_3d")
    pool: dict[str, list] = {}
    for t, m in members.items():
        if m.get("etf") in lead_e:
            pool.setdefault(t, []).append({"kind": "sector", "name": sec_name.get(m["etf"]) or SECTORS.get(m["etf"], m.get("sector")), "etf": m["etf"]})
    for th in read["leading_themes"]:
        for t in theme_members.get(th) or []:
            pool.setdefault(t, []).append({"kind": "theme", "name": th})
    checks = [("stage", "in a rising or basing weekly stage", lambda m, c: m.get("stage") in STAGES),
              ("rs", f"12-month strength {RS_MIN}+", lambda m, c: (m.get("rs") or 0) >= RS_MIN),
              ("tt", f"{TT_MIN}+ of 8 trend-template checks", lambda m, c: (m.get("tt_checks") or 0) >= TT_MIN),
              ("beat", f"ahead of the S&P 500 over {BEAT_DAYS} sessions",
               lambda m, c: c is not None and c[1] is not None and (c[1] > spy3 if spy3 is not None else c[1] > 0))]
    funnel = [{"label": "Stocks in a leading sector fund or theme basket", "count": len(pool)}]
    rows, near, not_read = [], [], []
    passed = {k: 0 for k, *_ in checks}
    alive = set(pool)
    for t in sorted(pool):
        m = members.get(t)
        if m is None:
            not_read.append(t)
    alive -= set(not_read)
    for k, lbl, fn in checks:
        alive = {t for t in alive if fn(members[t], stock_ch.get(t))}
        funnel.append({"label": "..." + lbl, "count": len(alive)})
        passed[k] = len(alive)
    for t in sorted(pool):
        m = members.get(t)
        if m is None:
            continue
        miss = [lbl for k, lbl, fn in checks if not fn(m, stock_ch.get(t))]
        c = stock_ch.get(t) or (None, None, None)
        base = {"ticker": t, "groups": pool[t], "chg_1d": c[0], "chg_3d": c[1], "chg_5d": c[2]}
        if not miss:
            rows.append(base)
        elif len(miss) == 1:
            near.append({**base, "misses": miss[0], "rs": m.get("rs"), "stage": m.get("stage"), "tt_checks": m.get("tt_checks")})
    return {"rows": rows, "funnel": funnel, "near": near, "not_read": not_read}


def standard_levels(g: pd.DataFrame) -> dict | None:
    """The desk's three standard levels from one stock's daily bars (same formulas as triggers/candidates.py standard_levels):
    20-day high, 21-day exponential average, 50-day simple average. None under 50 sessions."""
    if len(g) < 50:
        return None
    return {"breakout": round(float(g["high"].tail(20).max()), 2),
            "ma21": round(float(g["close"].ewm(span=21, adjust=False).mean().iloc[-1]), 2),
            "stop": round(float(g["close"].tail(50).mean()), 2)}


def levels_for(close: float, es_row: dict | None, g: pd.DataFrame | None) -> dict:
    """Fresh levels for one name: the Entry Scanner set-up's buy point and stop when it has one, else the desk's standard levels."""
    if es_row and ((es_row.get("layers") or {}).get("setup") or {}).get("ok") and es_row.get("pivot") and es_row.get("stop"):
        buy, stop = float(es_row["pivot"]), float(es_row["stop"])
        risk = (max(buy, close) - stop) / max(buy, close) * 100 if stop < max(buy, close) else None
        st = {"TRIGGERED": "triggered today", "READY": "ready", "WATCH": "forming"}.get(es_row.get("setup_status"), "")
        txt = (f"Entry Scanner set-up: {es_row['setup']} ({st}). Buy point: a close above {buy:.2f}. Stop: {stop:.2f}"
               + (f", {risk:.1f}% under the buy point" if risk is not None else "") + ".")
        return {"source": "Entry Scanner set-up", "setup": es_row["setup"], "setup_status": es_row.get("setup_status"), "buy": round(buy, 2),
                "stop": round(stop, 2), "stop_pct": None if risk is None else round(risk, 1),
                "stop_ok": risk is not None and risk <= GO_STOP_PCT, "text": txt}
    lv = standard_levels(g) if g is not None else None
    if lv is None:
        return {"source": None, "text": "No levels: under 50 sessions of prices on file, so the desk's standard levels cannot be read."}
    above = close >= lv["ma21"]
    stop_pct = (close - lv["stop"]) / close * 100
    parts = [f"Breakout: a close above its 20-day high, {lv['breakout']:.2f}" + (" (today's close is at it)" if close >= lv["breakout"] else "") + ".",
             (f"Pullback: a dip to its 21-day average, {lv['ma21']:.2f}, and a bounce back above it." if above else
              f"Reclaim: a close back above its 21-day average, {lv['ma21']:.2f}."),
             (f"Stop: a close below its 50-day average, {lv['stop']:.2f}, {stop_pct:.1f}% under the close"
              + (f"; wider than the monitor's {GO_STOP_PCT:g}% limit for a GO, so a GO needs a pullback closer to it." if stop_pct > GO_STOP_PCT else ".")
              if stop_pct >= 0 else
              f"Stop: its 50-day average, {lv['stop']:.2f}, is ABOVE the close: the standard stop line is already crossed, so the first level to "
              f"watch is a close back above {lv['stop']:.2f}.")]
    return {"source": "Desk standard levels", "breakout": lv["breakout"], "ma21": lv["ma21"], "ma21_role": "pullback" if above else "reclaim",
            "stop": lv["stop"], "stop_pct": round(stop_pct, 1), "stop_ok": 0 <= stop_pct <= GO_STOP_PCT, "text": " ".join(parts)}


def _gwords(groups: list) -> str:
    sec = [g["name"] for g in groups if g["kind"] == "sector"]
    th = [g["name"] for g in groups if g["kind"] == "theme"]
    return "; ".join(x for x in ((f"the {sec[0]} sector fund" if sec else ""), (("the " + ", ".join(th) + " theme" + ("s" if len(th) > 1 else "")) if th else "")) if x)


def _load(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _changes_vs_last(session: str, tickers: list) -> dict:
    prev = sorted(x.stem for x in ARCH.glob("*.json") if x.stem < session) if ARCH.exists() else []
    if not prev:
        return {"status": "NONE", "reason": "No earlier session is on file yet: names in and out start with the next session."}
    old = _load(ARCH / f"{prev[-1]}.json") or {}
    o = set(old.get("tickers") or [])
    n = set(tickers)
    return {"status": "OK", "since": prev[-1], "in": sorted(n - o), "out": sorted(o - n)}


def build(p: pd.DataFrame, D: pd.Timestamp, d: dict, es_rows: list, charts: dict, chart_fn, sq: dict | None = None,
          lead_file=None, scan: dict | None = None, write_archive: bool = True) -> dict:
    """p: the price file up to and including D (long: date, ticker, open, high, low, close, volume; sector funds and SPY included).
    d: dist/data.json. es_rows / charts: the Entry Scanner's rows and chart dict (charts is filled for every name that has none).
    sq: dist/sector_query.json (stage, 12-month strength, trend-template checks). lead_file: dist/leadership.json or None."""
    ses = str(pd.Timestamp(D).date())
    now = datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT")
    if sq is None or not sq.get("sectors"):
        return {"status": "FAILED", "session": ses, "run_at": now,
                "reason": "The Sector drill-down (dist/sector_query.json) is missing, so no stock's stage, 12-month strength or trend checks "
                          "can be read: no leadership pass this run."}
    if str(sq.get("session")) != ses:
        return {"status": "FAILED", "session": ses, "run_at": now,
                "reason": f"The Sector drill-down is for {sq.get('session')}, not the {ses} session: its stages and strength would be stale, "
                          "so no leadership pass this run."}
    members = {m["ticker"]: {**m, "etf": s["etf"], "sector": s["name"]} for s in sq["sectors"] for m in s.get("members") or []}
    baskets = [{"name": b.get("display_name") or b.get("name"), "members": b.get("members") or []}
               for b in (d.get("themes") or {}).get("baskets") or []]
    long_chg = {r["etf"]: r.get("chg_1m") for r in ((d.get("brief") or {}).get("sectors") or {}).get("rows") or [] if r.get("etf")}
    need = set(SECTORS) | {"SPY"} | {t for b in baskets for t in b["members"]} | set(members)
    q = p[p["ticker"].isin(need)]
    w = q.pivot_table(index="date", columns="ticker", values="close", aggfunc="last").sort_index()
    w = w[w.index <= pd.Timestamp(D)].tail(30)
    own = compute_read(w, baskets, long_chg)
    read, why = read_file(lead_file, ses, own["spy"])
    used = read is not None
    if not used:
        read = own
    stock_ch = changes(w, list(members))
    theme_members = {b["name"]: b["members"] for b in baskets}
    sel = select(read, members, theme_members, stock_ch)
    es_by = {r["ticker"]: r for r in es_rows or []}
    on_scan = {r["ticker"]: r for r in (scan or {}).get("rows") or []}
    bars = {t: g for t, g in q[q["ticker"].isin({r["ticker"] for r in sel["rows"]})].sort_values("date").groupby("ticker", sort=False)}
    rows = []
    for x in sel["rows"]:
        t = x["ticker"]
        m = members[t]
        g = bars.get(t)
        close = float(m.get("close") or (g["close"].iloc[-1] if g is not None else np.nan))
        er = es_by.get(t)
        lv = levels_for(close, er, g.tail(400) if g is not None else None)
        sr = on_scan.get(t)
        if t not in charts and g is not None and len(g) >= 2:
            charts[t] = chart_fn(g.tail(400))
        spy3 = (read.get("spy") or {}).get("chg_3d")
        why_t = (f"{t} is in {_gwords(x['groups'])}, a short-term leading group. It is in a {m['stage'].lower()} weekly stage, its 12-month "
                 f"strength is {m.get('rs')} of 100 and it passes {m.get('tt_checks')} of the 8 trend-template checks; it moved "
                 f"{x['chg_3d']:+.1f}% over 3 sessions" + (f" against the S&P 500's {spy3:+.1f}%" if spy3 is not None else "") + ".")
        rows.append({**x, "name": m.get("name"), "sector": m.get("sector"), "industry": m.get("industry"), "close": _r(close),
                     "rs": m.get("rs"), "stage": m.get("stage"), "tt_checks": m.get("tt_checks"), "tt_missing": m.get("tt_missing"),
                     "vs_50d": m.get("vs_50d"), "from_high": m.get("from_high"), "themes": m.get("themes") or [],
                     "on_scan": f"{sr['list']} #{sr['rank']} ({sr['setup']})" if sr else None,
                     "es_setup": (er or {}).get("setup"), "in_entry_scanner": er is not None,
                     "levels": lv, "why": why_t, "has_chart": t in charts})
    rows.sort(key=lambda r: (r["levels"].get("source") != "Entry Scanner set-up", -(r["chg_3d"] or -99), r["ticker"]))
    lead_s, lead_t = read["leaders_short"], read["leading_themes"]
    n_set = sum(1 for r in rows if r["levels"].get("source") == "Entry Scanner set-up")
    if not (lead_s or lead_t):
        head = "No sector fund or theme basket leads over the last 3 and 5 sessions, so the pass has no names today."
    else:
        head = (f"{len(rows)} stock{'s' if len(rows) != 1 else ''} in the short-term leading groups get fresh levels today. "
                + (f"Leading sector fund{'s' if len(lead_s) != 1 else ''}: {', '.join(lead_s)}. " if lead_s else "No sector fund leads. ")
                + (f"Leading theme{'s' if len(lead_t) != 1 else ''}: {', '.join(lead_t)}. " if lead_t else "No theme basket leads. ")
                + (f"{n_set} of them are in an Entry Scanner set-up and carry its buy point and stop; the rest carry the desk's standard levels."
                   if rows else ""))
    status, reason = ("OK", None) if used else ("PARTIAL", f"{why[0].upper() + why[1:]}, so this pass computed the same 3-day and 5-day "
                                                         "sector and theme read itself from the price file.")
    if read is own and own["spy"]["chg_3d"] is None:
        status, reason = "PARTIAL", (reason or "") + " The S&P 500 (SPY) has no 3- and 5-day figure, so a gain was the bar instead of beating it."
    doc = {"status": status, "reason": reason, "session": ses, "run_at": now, "headline": head, "source_note": SOURCE_NOTE,
           "source": {"file": "dist/leadership.json", "used": used, "why": why},
           "rule": RULE, "go_stop_pct": GO_STOP_PCT, "spy": read.get("spy"),
           "sectors": read["sectors"], "themes": read["themes"], "leading_sectors": lead_s, "leading_themes": lead_t,
           "rotation": read.get("rotation"), "funnel": sel["funnel"], "rows": rows,
           "near": sorted(sel["near"], key=lambda r: r["ticker"]), "not_read": sel["not_read"],
           "counts": {"names": len(rows), "with_setup": n_set, "standard": len(rows) - n_set,
                      "stop_within_limit": sum(1 for r in rows if r["levels"].get("stop_ok"))},
           "changes": _changes_vs_last(ses, [r["ticker"] for r in rows])}
    if write_archive:
        ARCH.mkdir(parents=True, exist_ok=True)
        rec = {k: v for k, v in doc.items() if k not in ("rows", "near", "themes", "rule", "source_note")}
        rec["tickers"] = [r["ticker"] for r in rows]
        rec["levels"] = {r["ticker"]: {k: v for k, v in r["levels"].items() if k != "text"} for r in rows}
        (ARCH / f"{ses}.json").write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    return doc


def lead_file():
    return _load(DIST / "leadership.json")


def main(day: str | None = None) -> dict:
    """Rebuild the pass on its own (after the Entry Scanner): reads the price file and the dist files, writes into entry_scanner.json/js."""
    import entry_scanner as ES   # noqa: E402  (same folder; its chart shape)
    es = _load(DIST / "entry_scanner.json")
    if es is None:
        raise SystemExit("leadership pass: dist/entry_scanner.json is missing: run the Entry Scanner first")
    p = pd.read_parquet(ES.PANEL)
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    D = pd.Timestamp(day or es["session"])
    p = p[p["date"] <= D]
    doc = build(p, D, _load(DIST / "data.json") or {}, es.get("rows") or [], es.setdefault("charts", {}), ES._chart,
                _load(DIST / "sector_query.json"), lead_file(), _load(DIST / "scan.json"))
    es["leadership_pass"] = doc
    body = json.dumps(es, separators=(",", ":"), default=str)
    (DIST / "entry_scanner.json").write_text(body, encoding="utf-8")
    (DIST / "entry_scanner.js").write_text("window.AQE_ES=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    return doc


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    o = main(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"leadership pass {o['session']} {o['status']}: {o.get('headline') or ''}" + (f" · {o['reason']}" if o.get("reason") else ""))
