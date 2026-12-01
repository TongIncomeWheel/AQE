"""AQEv2 Entry Scanner: which names on today's AQEv2 scan are forming a recognisable entry pattern (PM, 1 Dec 2026).

    python aqev2/daily_scan/entry_scanner.py [YYYY-MM-DD]      (repo root; default = the scan's session)

A chart layer on top of the AQEv2 scan, NOT a second source of picks. It looks only at the names on today's scan
(Main and Watch, dist/scan.json) and grades each with daily_scan/setups.py: VCP (tight coil), high tight flag,
undercut and rally (prior low, 9/21-day average, trendline, gap), episodic pivot; plus the long-only risk warnings
(parabolic, failed leader) and a possible-takeover check. Each name keeps the AQEv2 scan's odds; a pattern carries
no odds of its own ("patterns show the shape; the odds are the scan's"). Charts are the scan's own (scan.js).

Then builds the Playbook (funnel.py: six questions, Weather -> sector and theme -> scan -> pattern -> entry -> risk)
into the same file. Writes aqev2/dist/entry_scanner.json + entry_scanner.js and
aqev2/daily_scan/archive_entry_scanner/<date>.json.

Inputs: the price file + stock list (feed), dist/scan.json (today's scan), dist/data.json (leading themes, Weather),
dist/chart_scans.json (weekly patterns), the FMP earnings calendar. Everything AQEv2; nothing read from aegis/output.
A missing input is LOUD in `inputs`.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
AQ = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(AQ))
import setups as SU  # noqa: E402

PANEL = AQ / "data" / "panel_daily.parquet"
UNIVERSE = AQ / "data" / "universe.json"
DATA = AQ / "dist" / "data.json"
SCAN = AQ / "dist" / "scan.json"
EARN_CACHE = AQ / "data" / "earnings_calendar.json"          # gitignored runtime cache
OUT = AQ / "dist" / "entry_scanner.json"
ARCH = HERE / "archive_entry_scanner"
SGT = ZoneInfo("Asia/Singapore")
FMP = "https://financialmodelingprep.com/stable"
LIVE = ("TRIGGERED", "READY", "WATCH", "PAST_PIVOT")
WARN = ("WARNING", "CRACKED", "BROKEN")
PIN_GAP, PIN_RANGE_ATR, PIN_VOL = 0.10, 0.35, 3.0   # possible takeover: 10%+ gap on 3x volume, then a range under 0.35 ATR

STATUS_WORDS = {"TRIGGERED": "Triggered today", "READY": "Ready: waiting for the trigger",
                "WATCH": "Forming", "PAST_PIVOT": "Past the buy point",
                "WARNING": "Risk warning", "CRACKED": "Risk warning: first crack", "BROKEN": "Risk warning: broke support"}
PATTERNS = {
    "VCP": "Tight coil (VCP): after a run of 30% or more, each pullback in the base is shallower and quieter than the "
           "last. Buy point: a close through the last pullback's high on a strong day; stop: that day's low.",
    "High tight flag": "High tight flag: roughly doubled in eight weeks or less, then a shallow, quiet rest (no more "
                       "than 25% off the high). Buy point: a break above the high on rising volume.",
    "Undercut and rally": "Undercut and rally: in a rising trend, a dip below a support level (a prior low, the 9- or "
                          "21-day average, a trendline or a gap) and a close back above it. Buy point: the reclaim; "
                          "stop: the dip's low.",
    "Episodic pivot": "Episodic pivot: the first big surprise after months of quiet: a gap of 10% or more (or a 4%+ "
                      "day on earnings) on three times normal volume that holds. Buy point: the gap day, or a later "
                      "reclaim of the gap-day high.",
}


def family(setup: str) -> str:
    if setup.startswith("Undercut and rally"):
        return "Undercut and rally"
    if setup.startswith("Episodic pivot"):
        return "Episodic pivot"
    return setup


def earnings_calendar(session: date) -> tuple[dict, dict]:
    """{ticker: [iso dates]} from 30 days before to 21 days after the session; FMP one week per call (4,000-row cap)."""
    try:
        if EARN_CACHE.exists():
            c = json.loads(EARN_CACHE.read_text(encoding="utf-8"))
            if c.get("session") == str(session):
                return c["dates"], {"status": "OK", "names": len(c["dates"])}
    except Exception:  # noqa: BLE001
        pass
    import os
    import requests
    key = os.environ.get("FMP_API_KEY") or "proxy-injected"
    out, fails = {}, []
    d0, d1 = session - timedelta(days=30), session + timedelta(days=21)
    while d0 <= d1:
        e = min(d0 + timedelta(days=6), d1)
        try:
            r = requests.get(f"{FMP}/earnings-calendar", params={"from": d0.isoformat(), "to": e.isoformat()},
                             headers={"apikey": key}, timeout=30)
            r.raise_for_status()
            for x in r.json() or []:
                if x.get("symbol") and x.get("date"):
                    out.setdefault(x["symbol"], []).append(x["date"][:10])
        except Exception as exc:  # noqa: BLE001
            fails.append(f"{d0}: {type(exc).__name__}")
        d0 = e + timedelta(days=1)
        time.sleep(0.25)
    if fails and not out:
        return {}, {"status": "UNAVAILABLE", "reason": "earnings calendar not read: " + "; ".join(fails)}
    try:
        EARN_CACHE.write_text(json.dumps({"session": str(session), "dates": out}), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    st = {"status": "PARTIAL" if fails else "OK", "names": len(out)}
    if fails:
        st["reason"] = f"{len(fails)} week(s) of the earnings calendar not read"
    return out, st


def leading_theme_members() -> tuple[set | None, dict]:
    try:
        d = json.loads(DATA.read_text(encoding="utf-8"))
        bs = (d.get("themes") or {}).get("baskets") or []
        return {t for b in bs if b.get("leading") for t in (b.get("members") or [])}, {"status": "OK"}
    except Exception as exc:  # noqa: BLE001
        return None, {"status": "UNAVAILABLE", "reason": f"themes not read (dist/data.json): {type(exc).__name__}"}


def run(day: str | None = None) -> dict:
    t0 = time.time()
    uni = json.loads(UNIVERSE.read_text(encoding="utf-8"))["tickers"]
    try:
        scan = json.loads(SCAN.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"Entry Scanner: today's scan not read (dist/scan.json): {type(exc).__name__}")
    rows = {r["ticker"]: r for r in scan.get("rows") or []}
    D = pd.Timestamp(day or scan["session"])
    p = pd.read_parquet(PANEL)
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    p = p[p["date"] <= D]
    spy = p[p["ticker"] == "SPY"].set_index("date")["close"].astype(float)
    allb = p[p["ticker"].isin(set(uni))].sort_values(["ticker", "date"])
    # 12-month strength rank (0-100) across the whole list, for the undercut-and-rally "strength still holding" rule
    last = allb.groupby("ticker").tail(1).set_index("ticker")
    yr = allb[allb["date"] <= D - pd.Timedelta(days=365)].groupby("ticker").tail(1).set_index("ticker")["close"]
    rs = ((last["close"] / yr.reindex(last.index) - 1).rank(pct=True) * 100).to_dict()
    theme_set, theme_st = leading_theme_members()
    earn, earn_st = earnings_calendar(D.date())
    found, risks, atr = [], {}, {}
    counts = {"on_scan": len(rows), "graded": 0, "failed_shapes": 0, "errors": 0, "missing_prices": 0}
    bars = allb[allb["ticker"].isin(set(rows))]
    for tk, df in bars.groupby("ticker", sort=False):
        if df["date"].iloc[-1] != D:
            counts["missing_prices"] += 1
            continue
        df = df.tail(400)
        H, L, C, O = (df[k].to_numpy(float) for k in ("high", "low", "close", "open"))
        aa = SU._atr(H, L, C)
        if np.isfinite(aa[-1]):
            atr[tk] = (float(aa[-1]), float(C[-1]))
        # Possible takeover (PM 1 Dec, after LIND's $41 cash deal cleared every gate on 30 Nov): a 10%+ gap on 3x
        # volume, then a day that barely moves. A deal price pins the stock; it is not a breakout. Price-based only.
        if len(C) > 51 and np.isfinite(aa[-2]) and aa[-2] > 0:
            gap = O[-1] / C[-2] - 1
            v50 = float(df["volume"].iloc[-51:-1].mean())
            if gap >= PIN_GAP and (H[-1] - L[-1]) <= PIN_RANGE_ATR * aa[-2] and v50 > 0 and df["volume"].iloc[-1] >= PIN_VOL * v50:
                risks.setdefault(tk, []).append({
                    "setup": "Possible takeover", "status": "WARNING",
                    "words": (f"price pinned after a {gap * 100:.0f}% gap on {df['volume'].iloc[-1] / v50:.0f}x volume: "
                              f"it traded a {H[-1] - L[-1]:.2f} range against a normal {aa[-2]:.2f}, as when a takeover price is agreed")})
        r = rs.get(tk)
        e = {date.fromisoformat(x) for x in earn.get(tk, []) if x}
        grades = SU.grade_ticker(df, rs_rank=None if r is None or not np.isfinite(r) else float(r),
                                 in_theme=None if theme_set is None else tk in theme_set,
                                 earnings_dates=e, spy_close=spy)
        counts["graded"] += 1
        sr = rows[tk]
        for g in grades:
            st = g.get("status")
            if st == "ERROR":
                counts["errors"] += 1
            elif st == "FAILED":
                counts["failed_shapes"] += 1
            elif st in WARN:
                risks.setdefault(tk, []).append({"setup": g["setup"].split(" — ")[0], "status": st,
                                                 "words": STATUS_WORDS.get(st, st)})
            elif st in LIVE:
                close = float(C[-1])
                piv, stop = g.get("pivot"), g.get("stop")
                entry = max(piv, close) if piv else close
                g.update({"ticker": tk, "name": sr.get("name"), "sector": sr.get("sector"), "industry": sr.get("industry"),
                          "list": sr["list"], "rank": sr["rank"], "scan_setup": sr["setup"],
                          "rise15": sr.get("rise15"), "drop10": sr.get("drop10"), "close": round(close, 2),
                          "family": family(g["setup"]), "words": STATUS_WORDS.get(st, st),
                          "risk_pct": round((entry - stop) / entry * 100, 1) if stop and entry > stop else None,
                          "above_pivot_pct": round((close / piv - 1) * 100, 1) if piv else None,
                          "in_leading_theme": None if theme_set is None else tk in theme_set,
                          "passed": sum(1 for c in g.get("checks") or [] if c["result"] == "PASS"),
                          "rules": sum(1 for c in g.get("checks") or [] if c["result"] in ("PASS", "FAIL", "NOT_YET"))})
                found.append(g)
    order = {s: i for i, s in enumerate(LIVE)}
    found.sort(key=lambda g: (order[g["status"]], g["rank"], g["ticker"]))
    by_fam = {}
    for g in found:
        by_fam.setdefault(g["family"], {s: 0 for s in LIVE})[g["status"]] += 1
    names = sorted({g["ticker"] for g in found if g["status"] != "PAST_PIVOT"})
    ready = sorted({g["ticker"] for g in found if g["status"] in ("TRIGGERED", "READY")})
    flag = lambda t: t + (" (" + "; ".join(w["setup"].lower() for w in risks[t]) + ")" if t in risks else "")
    headline = (f"{len(names)} of the {len(rows)} names on today's scan {'shows' if len(names) == 1 else 'show'} an entry pattern"
                + (f"; {len(ready)} {'is' if len(ready) == 1 else 'are'} at the buy point: {', '.join(flag(t) for t in ready)}." if ready
                   else "; none is at its buy point yet, so these are shapes to watch.")
                + " Patterns show the shape; the odds are the scan's.")
    missing = [(k, s) for k, s in (("themes", theme_st), ("earnings", earn_st)) if s.get("status") != "OK"]
    doc = {"status": "PARTIAL" if missing else "OK",
           "reason": "; ".join(f"{k}: {s.get('reason')}" for k, s in missing) or None,
           "session": str(D.date()), "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"),
           "headline": headline,
           "counts": {**counts, "with_pattern": len(names), "at_buy_point": len(ready),
                      "past_pivot": sum(1 for g in found if g["status"] == "PAST_PIVOT"), "risk_names": len(risks)},
           "by_pattern": by_fam, "setups": found, "risks": risks, "patterns": PATTERNS, "status_words": STATUS_WORDS,
           "inputs": {"themes": theme_st, "earnings": earn_st},
           "limits": ["Pattern rules ported unchanged from the archived setup graders onto the AQEv2 price file.",
                      "A pattern carries no odds of its own: each name's odds are its AQEv2 scan rank's.",
                      "Earnings dates come from the FMP calendar; a missing date means a 4%-on-earnings episodic pivot is not seen.",
                      "The takeover check reads prices only (no news feed): a pinned price after a big gap."]}
    try:  # the Playbook: six questions over the same names (funnel.py)
        import funnel as FU
        doc["playbook"] = FU.build(doc, uni, earn, doc["session"], None, atr)
    except Exception as e:  # LOUD, never silent
        doc["playbook"] = {"status": "FAILED", "reason": f"Playbook could not be built: {type(e).__name__}: {e}"}
    # One definition on both pages (conductor 1 Dec): a scan name "has an entry pattern" when one of the four entry
    # patterns is triggered, ready or forming, OR a completed weekly chart pattern / breakout / pullback is on it.
    pb = doc.get("playbook") or {}
    chart_only = [{"ticker": r["ticker"], "list": r.get("daily_scan"), "patterns": r["gates"]["pattern"]["why"]}
                  for r in pb.get("rows") or [] if r["gates"]["pattern"]["ok"] and r["ticker"] not in names]
    doc["chart_patterns"] = chart_only
    doc["counts"]["chart_pattern_only"] = len(chart_only)
    doc["counts"]["with_any_pattern"] = len(names) + len(chart_only)
    doc["headline"] = (f"{len(names) + len(chart_only)} of the {len(rows)} names on today's scan have an entry pattern: "
                       f"{len(names)} with one of the four entry patterns below"
                       + (f": {', '.join(flag(t) for t in names)}," if names else "")
                       + f" and {len(chart_only)} with a weekly chart pattern only (listed below; detail on Chart scans). "
                       + (f"At the buy point: {', '.join(flag(t) for t in ready)}. " if ready else "None is at its buy point yet. ")
                       + "Patterns show the shape; the odds are the scan's.")
    doc["seconds"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(doc, indent=1, default=str), encoding="utf-8")
    body = json.dumps(doc, separators=(",", ":"), default=str)
    (AQ / "dist" / "entry_scanner.js").write_text("window.AQE_ES=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    ARCH.mkdir(parents=True, exist_ok=True)
    (ARCH / f"{doc['session']}.json").write_text(json.dumps(doc, indent=1, default=str), encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = run(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"entry scanner {d['session']}: {d['headline']} · {d['status']} · {d['seconds']}s")
    pb = d.get("playbook") or {}
    print(f"playbook      {pb.get('status')}: {pb.get('headline') or pb.get('reason')}")
