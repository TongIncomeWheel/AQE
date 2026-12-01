"""AQEv2 Model book: every live example of the four house entry setups across the whole stock list (PM, 1 Dec 2026).

    python aqev2/daily_scan/model_book.py [YYYY-MM-DD]      (repo root; default = the latest closed session)

Grades every stock in the AQEv2 list with daily_scan/setups.py (VCP, high tight flag, undercut and rally, episodic
pivot) plus the two long-only risk warnings (parabolic, failed leader). Keeps the live shapes (triggered, ready,
watch, past the pivot); failed shapes are counted, not shown. Writes aqev2/dist/model_book.json + model_book.js
(the page) and aqev2/daily_scan/archive_model_book/<date>.json (the record, without chart bars).

PM 1 Dec 2026: search every stock, not only the Daily Scan's fast movers (a tight base is quiet by definition);
show the setups now, labelled "not yet measured", and add each setup's measured past record next.

Inputs: the price file + stock list (feed), dist/data.json (leading themes), the FMP earnings calendar (one call a
week of dates, for the earnings-day episodic pivot and the risk gate). A missing input is LOUD in `inputs`.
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
EARN_CACHE = AQ / "data" / "earnings_calendar.json"          # gitignored with the rest of aqev2/data runtime files
OUT = AQ / "dist" / "model_book.json"
ARCH = HERE / "archive_model_book"
SGT = ZoneInfo("Asia/Singapore")
FMP = "https://financialmodelingprep.com/stable"
CHART_BARS = 120
LIVE = ("TRIGGERED", "READY", "WATCH", "PAST_PIVOT")
WARN = ("WARNING", "CRACKED", "BROKEN")
PIN_GAP, PIN_RANGE_ATR = 0.10, 0.35   # possible-buyout check: 10%+ gap, then a range under 0.35 of the normal daily range

SETUP_FAMILY = {"VCP": "VCP", "High tight flag": "High tight flag", "Episodic pivot": "Episodic pivot",
                "Episodic pivot (delayed)": "Episodic pivot"}
STATUS_WORDS = {"TRIGGERED": "Triggered today", "READY": "Ready: waiting for the trigger",
                "WATCH": "Forming: a rule is not met yet", "PAST_PIVOT": "Past the buy point",
                "WARNING": "Risk warning", "CRACKED": "Risk warning: first crack", "BROKEN": "Risk warning: broke support"}
SETUP_MEANS = {
    "VCP": "A stock that ran 30% or more, then based with each pullback shallower and quieter than the last. "
           "The buy is a close through the last pullback's high on an expansion day; the stop is that day's low.",
    "High tight flag": "A stock that roughly doubled in eight weeks or less, then rested in a shallow, quiet flag "
                       "(no more than 25% off the high, 3 to 8 weeks). The buy is a break above the pole high on rising volume.",
    "Undercut and rally": "A stock in a rising trend that dips below a support level (a prior low, its 9- or 21-day "
                          "average, a trendline or a gap) and closes back above it. The reclaim is the buy; the stop is the dip's low.",
    "Episodic pivot": "A first big surprise after months of neglect: a gap of 10% or more (or a 4%+ day on earnings) on "
                      "three times normal volume that holds. The buy is the gap day, or a later reclaim of the gap-day high.",
}


def family(setup: str) -> str:
    if setup.startswith("Undercut and rally"):
        return "Undercut and rally"
    return SETUP_FAMILY.get(setup, setup)


# ---------------------------------------------------------------- inputs
def earnings_calendar(session: date, log=print) -> tuple[dict, dict]:
    """{ticker: [iso dates]} from 30 days before the session to 21 days after, from FMP one week per call
    (the endpoint returns at most 4,000 rows a call). Cached for the session; LOUD on failure."""
    try:
        if EARN_CACHE.exists():
            c = json.loads(EARN_CACHE.read_text(encoding="utf-8"))
            if c.get("session") == str(session):
                return c["dates"], {"status": "OK", "source": "cache", "names": len(c["dates"])}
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


def _chart(df: pd.DataFrame) -> dict:
    g = df.tail(CHART_BARS)
    c = g["close"].astype(float)
    r2 = lambda s: [None if pd.isna(x) else round(float(x), 2) for x in s]
    full = df["close"].astype(float)
    return {"d": [str(pd.Timestamp(x).date()) for x in g["date"]], "o": r2(g["open"]), "h": r2(g["high"]),
            "l": r2(g["low"]), "c": r2(c), "v": [None if pd.isna(x) else int(x) for x in g["volume"]],
            "s20": r2(full.rolling(20).mean().tail(CHART_BARS)), "s50": r2(full.rolling(50).mean().tail(CHART_BARS)),
            "s200": r2(full.rolling(200).mean().tail(CHART_BARS))}


# ---------------------------------------------------------------- run
def run(day: str | None = None, log=print) -> dict:
    t0 = time.time()
    uni = json.loads(UNIVERSE.read_text(encoding="utf-8"))["tickers"]
    p = pd.read_parquet(PANEL)
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    from sessions import last_closed_session  # never a part-day bar
    p = p[p["date"] <= pd.Timestamp(last_closed_session())]
    D = pd.Timestamp(day) if day else p.loc[p["ticker"].isin(set(uni)), "date"].max()
    p = p[p["date"] <= D]
    spy = p[p["ticker"] == "SPY"].set_index("date")["close"].astype(float)
    bars = p[p["ticker"].isin(set(uni))].sort_values(["ticker", "date"])
    # 12-month strength rank (0-100) across the list, for the undercut-and-rally "strength still holding" rule
    last = bars.groupby("ticker").tail(1).set_index("ticker")
    yr = bars[bars["date"] <= D - pd.Timedelta(days=365)].groupby("ticker").tail(1).set_index("ticker")["close"]
    ret = (last["close"] / yr.reindex(last.index) - 1)
    rs = (ret.rank(pct=True) * 100).to_dict()
    theme_set, theme_st = leading_theme_members()
    earn, earn_st = earnings_calendar(D.date(), log)
    found, risks, counts = [], {}, {"graded": 0, "failed_shapes": 0, "errors": 0, "stale": 0}
    atr = {}  # latest 14-day average daily range and close per stock, for the Playbook's standard entry rule
    for tk, df in bars.groupby("ticker", sort=False):
        if df["date"].iloc[-1] != D:
            counts["stale"] += 1
            continue
        df = df.tail(400)
        e = {date.fromisoformat(x) for x in earn.get(tk, []) if x}
        r = rs.get(tk)
        grades = SU.grade_ticker(df, rs_rank=None if r is None or not np.isfinite(r) else float(r),
                                 in_theme=None if theme_set is None else tk in theme_set,
                                 earnings_dates=e, spy_close=spy)
        counts["graded"] += 1
        H, L, C, O = (df[k].to_numpy(float) for k in ("high", "low", "close", "open"))
        aa = SU._atr(H, L, C)
        a = aa[-1]
        if np.isfinite(a):
            atr[tk] = (float(a), float(C[-1]))
        # Possible buyout (PM 1 Dec, after LIND's $41 cash deal cleared every gate): a 10%+ gap on heavy volume,
        # then a day that barely moves (range under a third of the normal daily range). A deal price pins the
        # stock; it is not a breakout. Price-based only (no news feed); shown as a risk, never a setup.
        if len(C) > 51 and np.isfinite(aa[-2]) and aa[-2] > 0:
            gap = O[-1] / C[-2] - 1
            vol50 = float(df["volume"].iloc[-51:-1].mean())
            if gap >= PIN_GAP and (H[-1] - L[-1]) <= PIN_RANGE_ATR * aa[-2] and vol50 > 0 and df["volume"].iloc[-1] >= 3 * vol50:
                risks.setdefault(tk, []).append({"setup": "Possible buyout", "status": "WARNING",
                                                 "words": f"gapped {gap * 100:.0f}% then traded a {H[-1] - L[-1]:.2f} range "
                                                          f"(normal {aa[-2]:.2f}): the price looks pinned, as by a takeover offer",
                                                 "checks": []})
        info = uni.get(tk) or {}
        for g in grades:
            st = g.get("status")
            if st == "ERROR":
                counts["errors"] += 1
                continue
            if st == "FAILED":
                counts["failed_shapes"] += 1
                continue
            if st in WARN:
                risks.setdefault(tk, []).append({"setup": g["setup"].split(" — ")[0], "status": st,
                                                 "words": STATUS_WORDS.get(st, st), "checks": g.get("checks")})
                continue
            if st not in LIVE:
                continue
            close = float(df["close"].iloc[-1])
            piv, stop = g.get("pivot"), g.get("stop")
            entry = max(piv, close) if piv else close
            g.update({"ticker": tk, "name": info.get("name"), "sector": info.get("gics_sector_name"),
                      "sector_etf": info.get("gics_etf"), "industry": info.get("industry"), "close": round(close, 2),
                      "family": family(g["setup"]), "words": STATUS_WORDS.get(st, st),
                      "risk_pct": round((entry - stop) / entry * 100, 1) if stop and entry > stop else None,
                      "above_pivot_pct": round((close / piv - 1) * 100, 1) if piv else None,
                      "rs_rank": None if r is None or not np.isfinite(r) else round(float(r)),
                      "in_leading_theme": None if theme_set is None else tk in theme_set,
                      "passed": sum(1 for c in g.get("checks") or [] if c["result"] == "PASS"),
                      "rules": sum(1 for c in g.get("checks") or [] if c["result"] in ("PASS", "FAIL", "NOT_YET"))})
            found.append(g)
    order = {s: i for i, s in enumerate(LIVE)}
    found.sort(key=lambda g: (order[g["status"]], g["family"], -(g.get("rs_rank") or 0)))
    by_fam = {}
    for g in found:
        f = by_fam.setdefault(g["family"], {"TRIGGERED": 0, "READY": 0, "WATCH": 0, "PAST_PIVOT": 0})
        f[g["status"]] += 1
    charts = {}
    want = {g["ticker"] for g in found if g["status"] in ("TRIGGERED", "READY", "WATCH")}
    for tk, df in bars[bars["ticker"].isin(want)].groupby("ticker", sort=False):
        charts[tk] = _chart(df)
    ready = sum(1 for g in found if g["status"] in ("TRIGGERED", "READY"))
    watch = sum(1 for g in found if g["status"] == "WATCH")
    trig = sorted({g["ticker"] for g in found if g["status"] == "TRIGGERED"})
    headline = (f"{ready} setup{'s' if ready != 1 else ''} ready or triggered and {watch} forming, across "
                f"{counts['graded']:,} stocks. " + (f"Triggered today: {', '.join(t + (' (flagged: ' + '; '.join(w['setup'].lower() for w in risks[t]) + ')' if t in risks else '') for t in trig)}. " if trig else "Nothing triggered today. ")
                + "None of the four setups has a measured past record on our prices yet.")
    missing = [k for k, s in (("themes", theme_st), ("earnings", earn_st)) if s.get("status") != "OK"]
    doc = {"status": "PARTIAL" if missing else "OK",
           "reason": "; ".join(f"{k}: {s.get('reason')}" for k, s in (("themes", theme_st), ("earnings", earn_st)) if s.get("status") != "OK") or None,
           "session": str(D.date()), "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"),
           "headline": headline, "counts": {**counts, "live": len(found), "ready": ready, "watch": watch,
                                            "past_pivot": sum(1 for g in found if g["status"] == "PAST_PIVOT"),
                                            "risk_names": len(risks)},
           "by_setup": by_fam, "setups": found, "risks": risks, "charts": charts,
           "setup_means": SETUP_MEANS, "status_words": STATUS_WORDS,
           "record": {"status": "NOT_MEASURED",
                      "note": "None of these four setups has a past record on our prices yet. "
                              "Their odds (chance of +15% and of -10%) will be measured on our history and added here."},
           "inputs": {"themes": theme_st, "earnings": earn_st},
           "limits": ["Rules ported unchanged from the archived setup graders; thresholds frozen until measured.",
                      "Earnings dates come from the FMP calendar; a missing date means the 4%-on-earnings episodic pivot is not seen.",
                      "Undercut-and-rally against a moving average, trendline or gap is shown only when live (not when failed)."]}
    try:  # the Playbook: six questions as a funnel over the same stocks (funnel.py)
        import funnel as FU
        doc["playbook"] = FU.build(doc, uni, earn, doc["session"], None, atr)
    except Exception as e:  # LOUD, never silent
        doc["playbook"] = {"status": "FAILED", "reason": f"Playbook could not be built: {type(e).__name__}: {e}"}
    doc["seconds"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(doc, indent=1, default=str), encoding="utf-8")
    body = json.dumps(doc, separators=(",", ":"), default=str)
    (AQ / "dist" / "model_book.js").write_text("window.AQE_MB=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    ARCH.mkdir(parents=True, exist_ok=True)
    rec = {k: v for k, v in doc.items() if k != "charts"}
    if isinstance(rec.get("playbook"), dict):
        rec["playbook"] = {k: v for k, v in rec["playbook"].items() if k != "rows"} | {
            "rows": [{k: r[k] for k in ("ticker", "cleared", "failed")} for r in rec["playbook"].get("rows") or []]}
    (ARCH / f"{doc['session']}.json").write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = run(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"model book {d['session']}: {d['headline']} · {d['status']} · {d['seconds']}s")
    pb = d.get("playbook") or {}
    print(f"playbook   {pb.get('status')}: {pb.get('headline') or pb.get('reason')}")
