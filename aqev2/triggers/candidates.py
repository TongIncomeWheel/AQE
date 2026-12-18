"""Candidate levels for EVERY name on every module (PM, 7 Dec: "a name I tick is watched on its own module's levels"; "ARM ALERTS").

A candidate level is a level a module already wrote for a stock. It is NOT watched by itself: it is watched only when the PM ticks the
name (today's shortlist at the build) or presses ARM ALERTS on the Monitor (the page writes the armed set to `armed.json` on the
branch `triggers-data`, which the 5-minute monitor reads). The funnel lanes (gated Entry Scanner set-ups, the committee's ADVANCE
names, the open rebounds) keep their own behaviour in book.py; this module only adds what a tick asks for.

  Daily Scan     the plan's own levels (Main + Watch): the check line ("a close above X within N sessions"), the skip-above line
                 (do not chase), the stop, the +15% mark. Exactly what `sources.daily_scan()` builds.
  TrendScan      triangle or wedge (daily or weekly chart), read at the line's value on the latest bar (it slopes):
                   forming   -> acts on a close above the upper line; wrong on a close below the lower line
                   broke up  -> wrong on a close back below the upper line (the break failing); no fresh buy level (already through)
                   broke down-> no level (TrendScan gives no buy level on a break down)
                 downtrend line broken -> wrong on a close back below the line (already through, like "broke up")
                 a drawn horizontal level (anchored VWAP, 50-week, band top, floor, divergence low) within 12% of the close: the
                 existing rule (under the close = wrong on a close below; over it = acts on a close back above)
                 every other TrendScan list draws no line: no level, and the reason says so.
  Entry Scanner  every set-up with a buy point and a stop (including the moving-average ones); a Catalyst-list or daily-routine
                 name with no set-up has no buy point, and the reason says so.
  AIC            each voice's own acts_when / wrong_if levels on ADVANCE and HOLD names (only phrasings the desk can read), from the
                 voices that did NOT vote skip (PM, 7 Dec: a SKIP voice's wrong-if must never mark a name broken; "skip" was "pass" before 12 Dec).
  Desk standard  a name a module lists but gives no level (PM, 7 Dec: "I picked them from our available scanners today") gets three
                 levels read from its own daily chart (aqev2/data/panel_daily.parquet) at the book's session:
                   breakout  acts on a close above its 20-day high (the highest high of the last 20 sessions)
                   pullback  acts on a trade down to its 21-day exponential average (a touch counts during the session)
                   wrong-if  wrong on a close below its 50-day simple average
                 Source "Desk standard levels (no set-up on the chart)". These are the desk's own standard levels on the stock's own
                 chart, said as such on every tile; they are never presented as a module's set-up.

Never invents a level: a name with none (no module level and no price history) gets `none` reasons in words.
"""
from __future__ import annotations

from pathlib import Path

import sources as S
from common import add_sessions

NEAR_DRAWN_PCT = 12.0   # the existing TrendScan rule for a drawn horizontal level
STD_SOURCE = "Desk standard levels (no set-up on the chart)"
PANEL = Path(__file__).resolve().parents[1] / "data" / "panel_daily.parquet"


def panel_charts(tickers, session: str, panel_path=None, bars: int = 100) -> dict:
    """A daily chart in the desk's chart shape ({d, o, h, l, c, v, s20, s50, s150, s200, hi52, lo52}) from the AQEv2 price file, up to and
    including `session`, for names no module charts (a ticked name with only TrendScan's list or the desk's standard levels, PM 7 Dec).
    Every stock on the Monitor has a chart and a last close to measure against. {} when the file is not on this machine."""
    tickers = sorted(set(t for t in tickers if t))
    path = Path(panel_path) if panel_path else PANEL
    if not tickers or not session or not path.exists():
        return {}
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "ticker", "open", "high", "low", "close", "volume"], filters=[("ticker", "in", tickers)])
    df = df[df["date"] <= pd.Timestamp(session)].sort_values(["ticker", "date"])
    out = {}
    for t, g in df.groupby("ticker"):
        if len(g) < 2:
            continue
        c = g["close"]
        ma = {k: c.rolling(n).mean() for k, n in (("s20", 20), ("s50", 50), ("s150", 150), ("s200", 200))}
        tail = g.tail(bars)
        r2 = lambda s: [None if pd.isna(x) else round(float(x), 2) for x in s]
        yr = g.tail(252)
        out[t] = {"d": [str(x)[:10] for x in tail["date"]], "o": r2(tail["open"]), "h": r2(tail["high"]), "l": r2(tail["low"]), "c": r2(tail["close"]),
                  "v": [int(x) for x in tail["volume"]], **{k: r2(s.loc[tail.index]) for k, s in ma.items()},
                  "hi52": round(float(yr["high"].max()), 2), "lo52": round(float(yr["low"].min()), 2), "src": "the AQEv2 price file"}
    return out


def standard_levels(tickers, session: str, panel_path=None) -> tuple[dict, dict, dict]:
    """The desk's three standard levels for names no module gives a level (PM, 7 Dec), from each stock's own daily chart up to and
    including `session`: a close above the 20-day high (breakout), a touch of the 21-day exponential average (pullback), a close
    below the 50-day simple average (wrong-if). -> (items by ticker, reasons by ticker for names it cannot read, status)."""
    tickers = sorted(set(tickers))
    path = Path(panel_path) if panel_path else PANEL
    if not tickers:
        return {}, {}, {"status": "OK", "reason": None, "session": session, "count": 0}
    if not session:
        why = "no module session to read the charts at"
        return {}, {t: [f"Desk standard levels: {why}"] for t in tickers}, {"status": "MISSING", "reason": why}
    if not path.exists():
        why = f"the price file {path.name} is not on this machine, so the desk's standard levels cannot be read"
        return {}, {t: [f"Desk standard levels: {why}"] for t in tickers}, {"status": "MISSING", "reason": why}
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "ticker", "high", "close"], filters=[("ticker", "in", tickers)])
    df = df[df["date"] <= pd.Timestamp(session)].sort_values(["ticker", "date"])
    until = add_sessions(session, S.HORIZON)
    items: dict[str, list] = {}
    none: dict[str, list] = {}
    for t, g in ((t, df[df["ticker"] == t]) for t in tickers):
        if len(g) < 50:
            none[t] = [f"Desk standard levels: only {len(g)} sessions of price history on file, and the 50-day average needs 50"]
            continue
        last = str(g["date"].iloc[-1])[:10]
        if last != session:
            none[t] = [f"Desk standard levels: its price history ends on {last}, not the {session} session"]
            continue
        hi20 = round(float(g["high"].tail(20).max()), 2)
        ema21 = round(float(g["close"].ewm(span=21, adjust=False).mean().iloc[-1]), 2)
        sma50 = round(float(g["close"].tail(50).mean()), 2)
        base = {"ticker": t, "source": STD_SOURCE, "session": session, "valid_until": until}
        items[t] = [
            {**base, "role": "acts", "kind": "close_above", "level": hi20,
             "plain": f"Desk standard level (no set-up on the chart): a close above its 20-day high, {hi20:.2f}: the stock breaking out of its last month's range."},
            {**base, "role": "acts", "kind": "price_below", "level": ema21,
             "plain": f"Desk standard level (no set-up on the chart): a pullback to its 21-day average, {ema21:.2f}: the moving-average pullback entry: the bounce back above it after a dip under it (read intraday, FUNNEL.md row 14); not GO while the market is called bearish."},
            {**base, "role": "wrong", "kind": "close_below", "level": sma50,
             "plain": f"Desk standard level (no set-up on the chart): wrong on a close below its 50-day average, {sma50:.2f}."}]
    return items, none, {"status": "OK", "reason": None, "session": session, "count": len(items)}


def _line(h: dict, which: str):
    """(value at the latest bar, drawn) for the triangle's Upper / Lower line; the detail field when there is no drawn line."""
    for ln in (h.get("draw") or {}).get("lines") or []:
        if ln.get("t") == which and ln.get("p1") is not None:
            return float(ln["p1"]), True
    v = (h.get("detail") or {}).get(f"{which} line")
    return (float(v), False) if isinstance(v, (int, float)) else (None, False)


def trendscan_levels(d: dict) -> tuple[dict, dict]:
    """-> (items by ticker, reasons by ticker for hits that give no level)."""
    ses = d["session"]
    until = add_sessions(ses, S.HORIZON)
    items: dict[str, list] = {}
    none: dict[str, list] = {}
    for sc in d.get("scans", []):
        title, tf = sc["title"], str(sc.get("tf") or "").lower() or "daily"
        for h in sc.get("hits", []):
            t = h["ticker"]
            base = {"ticker": t, "name": h.get("name"), "source": f"TrendScan: {title}", "session": ses, "valid_until": until}
            got = []
            if title.startswith("Triangle or wedge"):
                kind = h.get("kind") or (h.get("detail") or {}).get("Pattern") or "Triangle"
                st = h.get("status") or (h.get("detail") or {}).get("Status")
                up, _ = _line(h, "Upper")
                lo, _ = _line(h, "Lower")
                what = f"{kind.lower()} on the {tf} chart"
                slope = "the line slopes, so this level moves a little each session; read at its value on the latest bar"
                if st == "forming" and up is not None:
                    got.append({**base, "role": "acts", "kind": "close_above", "level": round(up, 2),
                                "plain": f"TrendScan, {what} (forming): acts on a close above the upper line, {up:.2f} ({slope})."})
                    if lo is not None:
                        got.append({**base, "role": "wrong", "kind": "close_below", "level": round(lo, 2),
                                    "plain": f"TrendScan, {what} (forming): wrong on a close below the lower line, {lo:.2f} ({slope})."})
                elif st == "broke up" and up is not None:
                    got.append({**base, "role": "wrong", "kind": "close_below", "level": round(up, 2),
                                "plain": f"TrendScan, {what} (broke up): wrong on a close back below the upper line, {up:.2f}: the break failing ({slope}). "
                                         "No fresh buy level: the price is already through."})
                elif st == "broke down":
                    none.setdefault(t, []).append(f"TrendScan: the {what} broke down, so it gives no buy level")
                    continue
            elif title.startswith("Downtrend line broken"):
                ln = next((x for x in (h.get("draw") or {}).get("lines") or [] if x.get("p1") is not None), None)
                v = float(ln["p1"]) if ln else (h.get("detail") or {}).get("Line today")
                if isinstance(v, (int, float)):
                    got.append({**base, "role": "wrong", "kind": "close_below", "level": round(float(v), 2),
                                "plain": f"TrendScan, downtrend line broken on the {tf} chart: wrong on a close back below the line, {float(v):.2f} "
                                         "(the line slopes, so this level moves a little each session; read at its value on the latest bar). No fresh buy level: already through."})
            for lv in (h.get("draw") or {}).get("levels") or []:
                p = lv.get("p")
                if not p or not h.get("close") or abs(p / h["close"] - 1) * 100 > NEAR_DRAWN_PCT:
                    continue
                above = h["close"] >= p
                got.append({**base, "role": "wrong" if above else "acts", "kind": "close_below" if above else "close_above", "level": round(p, 2),
                            "plain": f"TrendScan drew {lv.get('t')} at {p:.2f} on the {tf} chart ({title}): " + ("a close below it." if above else "a close back above it.")})
            if got:
                items.setdefault(t, []).extend(got)
            else:
                short = title.split(" (")[0]
                none.setdefault(t, []).append(f"TrendScan: its {short[0].lower() + short[1:]} list draws no line" if not (h.get("draw") or {}).get("levels")
                                              else f"TrendScan: its {short[0].lower() + short[1:]} line is more than {NEAR_DRAWN_PCT:.0f}% from the close")
    return items, none


def build(extra=(), panel_path=None) -> dict:
    """-> {"session", "items": {ticker: [items]}, "none": {ticker: [reasons]}, "names": {ticker: name}, "status": {module: info},
    "standard": {ticker: [why no module gives it a level]}, "es_blocked": {ticker: [{text, source}]}, "es_entry": {ticker: acts item}}. `extra`: ticked names (today's shortlist), which get the standard levels
    too when no module gives them one."""
    items: dict[str, list] = {}
    none: dict[str, list] = {}
    names: dict[str, str] = {}
    status: dict[str, dict] = {}
    es_blocked: dict[str, list] = {}   # the Entry Scanner's no-buys and warnings by name
    es_entry: dict[str, dict] = {}     # the Entry Scanner's buy level by name (its set-up, status and stop's daily ranges)
    sessions = []

    def add(t, lst):
        items.setdefault(t, []).extend(lst)

    # Daily Scan: the plans
    info, it = S.daily_scan()
    status["Daily Scan"] = info
    if info.get("status") == "OK":
        sessions.append(info["session"])
        for x in it:
            add(x["ticker"], [x])
        scan, _ = S._load("scan.json")
        for r in (scan or {}).get("rows", []):
            names.setdefault(r["ticker"], r.get("name"))
            if r["ticker"] not in items:
                none.setdefault(r["ticker"], []).append("Daily Scan: no plan with a level for it")
    # TrendScan
    cs, why = S._load("chart_scans.json")
    if cs is None or cs.get("status") not in ("OK", "PARTIAL"):
        status["TrendScan"] = {"status": "MISSING", "reason": why or f"TrendScan is {(cs or {}).get('status')}"}
    else:
        status["TrendScan"] = {"status": "OK", "reason": None, "session": cs["session"]}
        sessions.append(cs["session"])
        ti, tn = trendscan_levels(cs)
        for t, lst in ti.items():
            add(t, lst)
        for t, rs in tn.items():
            none.setdefault(t, []).extend(rs)
        for sc in cs.get("scans", []):
            for h in sc.get("hits", []):
                names.setdefault(h["ticker"], h.get("name"))
    # Entry Scanner (every set-up with a buy point and a stop, the moving-average ones included)
    info, it = S.entry_scanner(None, everything=True)
    status["Entry Scanner"] = info
    if info.get("status") == "OK":
        sessions.append(info["session"])
        have = set()
        for x in it:
            if x["role"] == "block_text":   # the scanner's no-buys and warnings travel with the name (19 Dec: an armed or ticked name carries the
                es_blocked.setdefault(x["ticker"], []).append({"text": x["plain"], "source": x["source"]})   # same block the book's copy does)
                continue
            if x["role"] == "acts":
                es_entry.setdefault(x["ticker"], x)
            add(x["ticker"], [x])
            have.add(x["ticker"])
        es, _ = S._load("entry_scanner.json")
        rows = {}
        for r in (((es or {}).get("weekend_scan") or {}).get("rows") or []) + (es or {}).get("rows", []):
            rows[r["ticker"]] = r   # one row per stock: the Entry Scanner's own row wins over the daily-routine copy
        for r in rows.values():
            names.setdefault(r["ticker"], r.get("name"))
            if r["ticker"] in have:
                continue
            msg = ("Entry Scanner: no set-up on its chart, so no buy point" if not r.get("setup")
                   else f"Entry Scanner: the {r['setup']} set-up has no buy point and stop yet")
            if r.get("catalyst") and not r.get("setup"):
                msg += " (a catalyst is a bonus, not a level)"
            if msg not in none.get(r["ticker"], []):
                none.setdefault(r["ticker"], []).append(msg)
    # AIC: the voices' own levels on ADVANCE and HOLD names
    info, it = S.aic()
    status["AIC"] = {k: v for k, v in info.items() if k != "note"}
    if info.get("status") == "OK":
        sessions.append(info["session"])
        ctx = it.pop()["_ctx"] if it and "_ctx" in it[-1] else {}
        have = set()
        pass_only = set()
        for x in it:
            if x["kind"] == "manual":
                continue
            if x["source"].endswith(("(skip)", "(pass)")):   # a voice that voted skip (pass before 12 Dec): its levels are never used (PM, 7 Dec)
                pass_only.add(x["ticker"])
                continue
            add(x["ticker"], [x])
            have.add(x["ticker"])
        for t, c in ctx.items():
            names.setdefault(t, c.get("name"))
            if t in have:
                continue
            n = (c.get("counts") or {}).get("ADVANCE")
            none.setdefault(t, []).append(f"AIC: the committee skipped it ({n} of {c.get('voters') or 7} on advance), so its voices' levels are not used"
                                          if c["verdict"] in ("SKIP", "PASS") else
                                          "AIC: only the voices that voted skip wrote a price level, and a skip vote's levels are not used" if t in pass_only
                                          else "AIC: none of its voices wrote a price level the desk can read")
    for t in items:
        none.pop(t, None)
    session = max(sessions) if sessions else None
    # the desk's standard levels for every listed name (and every ticked name) that no module gives a level (PM, 7 Dec)
    need = (set(none) | {t for t in extra if t}) - set(items)
    si, sn, status["Desk standard levels"] = standard_levels(need, session, panel_path)
    standard = {}
    for t, lst in si.items():
        add(t, lst)
        standard[t] = none.pop(t, None) or ["no module lists it today"]
    for t, rs in sn.items():
        none.setdefault(t, []).extend(rs)
    return {"session": session, "items": items, "none": none, "names": names, "status": status, "standard": standard,
            "es_blocked": es_blocked, "es_entry": es_entry}
