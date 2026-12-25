"""AQEv2 -- build the desk's data file. Everything comes from AQEv2's own feed (PM 30 Nov 2026: nothing from v1).

    python aqev2/build.py            (repo root; no arguments)

Writes aqev2/dist/data.json, next to aqev2/dist/index.html (the page).
The page reads ONLY data.json, so it can later be lifted into AEGIS as-is.

Inputs:
  * prices, stock list ........... aqev2/data/panel_daily.parquet + universe.json (aqev2/feed.py, FMP)
  * trend, breadth, stages ....... aqev2/market_v2.py (computed from the price file)
  * theme + industry-group blocks  aqev2/engine/themes.py
  * journal (Aegis, the PM's fund)  aegis/data/persistent ARCHIVE + aegis/data/journal/*.json

A missing source is LOUD: its section carries status UNAVAILABLE + the reason,
never an empty table that reads as "nothing today" (AQE rule).
"""
from __future__ import annotations

import glob
import json
import math
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "aqev2"))  # aqev2/engine
OUT = os.path.join(ROOT, "aqev2", "dist", "data.json")
OUT_JS = os.path.join(ROOT, "aqev2", "dist", "data.js")
# The desk server (aqev2/server.py) pulls the latest AQE outputs from GitHub into a side
# folder and points here; without it, read the copies in this checkout.
INPUT_ROOT = os.environ.get("AQEV2_INPUT_ROOT") or ROOT
SGT = ZoneInfo("Asia/Singapore")

PANEL = "aqev2/data/panel_daily.parquet"
ARCHIVE = "aegis/data/persistent/aegis_trade_journal_ARCHIVE_master.json"
JOURNALS = "aegis/data/journal/aegis_journal_*.json"
FUND = "aegis/plugin/aegis-core/config/aegis_fund.md"


def _load(rel):
    p = os.path.join(INPUT_ROOT, rel)
    if not os.path.exists(p):
        return None, f"{rel} not found"
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{rel}: {type(exc).__name__}: {exc}"


def _num(x, nd=2):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


def _unavail(reason):
    return {"status": "UNAVAILABLE", "reason": reason}


def _one_r():
    try:
        with open(os.path.join(ROOT, FUND), encoding="utf-8") as f:
            for line in f:
                if line.startswith("one_r_usd:"):
                    return float(line.split(":", 1)[1].strip())
    except Exception:  # noqa: BLE001
        pass
    return None


# ---------------------------------------------------------------- weather
# ---------------------------------------------------------------- panel helpers
def _member_stats(panel, tickers):
    """close, MA50/150, returns, off-high, 20d avg dollar volume per ticker."""
    import pandas as pd
    sub = panel[panel["ticker"].isin(tickers)]
    if sub.empty:
        return {}
    close = sub.pivot(index="date", columns="ticker", values="close").sort_index().tail(260)
    vol = sub.pivot(index="date", columns="ticker", values="volume").sort_index().tail(260)
    last = close.ffill().iloc[-1]
    ma50 = close.rolling(50, min_periods=40).mean().iloc[-1]
    ma150 = close.rolling(150, min_periods=120).mean().iloc[-1]
    hi = close.max()
    dv = (close * vol).tail(20).mean() / 1e6
    out = {}
    for t in close.columns:
        s = close[t].dropna()
        if len(s) < 22:
            continue
        c = float(last[t])

        def ret(n, s=s, c=c):
            return _num((c / float(s.iloc[-1 - n]) - 1) * 100) if len(s) > n else None
        m50, m150 = _num(ma50.get(t)), _num(ma150.get(t))
        if m50 is None or m150 is None:
            dot = None
        elif c > m50 and c > m150:
            dot = "strong"
        elif c < m50 and c < m150:
            dot = "weak"
        else:
            dot = "mediocre"
        out[t] = {"close": _num(c), "ret_1d": ret(1), "ret_1w": ret(5), "ret_1m": ret(21), "ret_3m": ret(63),
                  "off_high": _num((c / float(hi[t]) - 1) * 100), "dot": dot,
                  "dv_m": _num(dv.get(t), 1) if not pd.isna(dv.get(t)) else None}
    return out


# ---------------------------------------------------------------- themes / industry
def build_themes(panel, held):
    if panel is None:
        return _unavail(f"{PANEL} missing -- theme block not computed")
    from engine import themes as T
    tb = T.compute_theme_block(panel)
    if tb.get("status") != "OK":
        return _unavail(tb.get("reason"))
    members = sorted({m for b in tb["baskets"] for m in b.get("members") or []})
    stats = _member_stats(panel, members)
    from engine import stage_overlay as SO  # stage overlay (Where the money is): stock stage + trend template, theme stage
    stg = SO.stocks(panel, members)
    SO.themes(panel, tb["baskets"], stg)
    for b in tb["baskets"]:
        rows = []
        for m in b.get("members") or []:
            s = stats.get(m)
            if not s:
                continue
            rows.append({"ticker": m, **s, **stg.get(m, {}), "held": m in held})
        rows.sort(key=lambda r: (r["ret_1m"] is None, -(r["ret_1m"] or 0)))
        b["leaders"] = rows
    return {"status": "OK", "as_of": tb.get("as_of"), "summary": tb.get("summary"),
            "baskets": tb["baskets"], "reclaimed_today": tb.get("reclaimed_today"),
            "lost_today": tb.get("lost_today"), "definitions": tb.get("definitions")}


def build_industry(panel):
    if panel is None:
        return _unavail(f"{PANEL} missing -- group block not computed")
    from engine import themes as T
    gb = T.compute_group_block(panel)
    if gb.get("status") != "OK":
        return _unavail(gb.get("reason"))
    stats = _member_stats(panel, [g["ticker"] for g in gb["groups"]])
    for g in gb["groups"]:
        s = stats.get(g["ticker"]) or {}
        g["off_high"] = s.get("off_high")
        g["dot"] = s.get("dot")
    from engine import stage_overlay as SO  # stage overlay (Where the money is): each group fund's own stage
    gst = SO.groups(panel, [g["ticker"] for g in gb["groups"]])
    for g in gb["groups"]:
        g.update(gst.get(g["ticker"]) or {})
    return {"status": "OK", "as_of": gb.get("as_of"), "n": gb.get("n"), "groups": gb["groups"],
            "leading": gb.get("leading"), "fresh_surge": gb.get("fresh_surge"),
            "cooling": gb.get("cooling"), "definitions": gb.get("definitions")}


# ---------------------------------------------------------------- journal (Aegis)
def build_journal():
    arch, err = _load(ARCHIVE)
    if arch is None:
        return _unavail(err)
    trades = {}
    for t in arch.get("closed_trades_ledger") or []:
        trades[t["id"]] = {"id": t["id"], "ticker": t.get("ticker"), "type": t.get("type"),
                           "exit_date": t.get("exitDate"), "pnl": _num(t.get("pnlUsd")),
                           "r": _num(t.get("rRealised")), "broker": t.get("broker"), "note": t.get("note")}
    files = sorted(glob.glob(os.path.join(INPUT_ROOT, JOURNALS)))
    latest = None
    for f in files:
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        latest = (f, d)
        for t in d.get("closed_trades") or []:
            # journal rows: {ticker, qty, entry, exit, realised_usd, closed_date}; the archive
            # id is "<TICKER>-<exit date>", so the same fill merges instead of doubling.
            xd = t.get("closed_date") or t.get("exitDate")
            tid = f"{t.get('ticker')}-{xd}"
            row = trades.setdefault(tid, {"id": tid, "ticker": t.get("ticker"), "type": "STK",
                                          "exit_date": xd, "pnl": _num(t.get("realised_usd")), "r": None,
                                          "broker": t.get("broker"), "note": t.get("source")})
            row.update({"qty": _num(t.get("qty"), 4), "entry": _num(t.get("entry"), 4),
                        "exit": _num(t.get("exit"), 4), "partial": t.get("partial")})
    # Broker-confirmed fixes to a journal row (v2 file; the Aegis journal itself is not edited here).
    fixes, _ = _load(os.path.join(ROOT, "aqev2", "data", "journal_corrections.json"))
    for tid, fx in ((fixes or {}).get("trades") or {}).items():
        if tid in trades:
            trades[tid].update({"pnl": _num(fx.get("pnl")), "note": fx.get("note"), "corrected": True})
    closed = sorted(trades.values(), key=lambda t: t["exit_date"] or "")
    pnls = [t["pnl"] for t in closed if t["pnl"] is not None]
    last5 = sum(pnls[-5:]) if len(pnls) >= 5 else None
    out = {"status": "OK", "closed": closed, "last5_net": _num(last5),
           "coverage_through": (arch.get("archive_meta") or {}).get("coverage_through"),
           "one_r_usd": _one_r()}
    if latest:
        f, d = latest
        out["latest_file"] = os.path.relpath(f, INPUT_ROOT)
        out["latest_date"] = d.get("date")
        out["dyncap"] = (d.get("dyncap") or {}).get("value")
        out["open_positions"] = d.get("open_positions") or []
        out["option_positions"] = [{k: o.get(k) for k in ("underlying", "right", "strike", "expiry", "qty",
                                                          "entry", "mark_price", "unrealised_usd", "aegis_status")}
                                   for o in d.get("option_positions") or []]
    return out


def main():
    import pandas as pd
    panel_path = os.path.join(ROOT, PANEL)
    panel = pd.read_parquet(panel_path) if os.path.exists(panel_path) else None
    if panel is not None:  # never a part-day bar, even from a price file pulled during New York hours
        from sessions import cap
        panel = cap(panel)
    journal = build_journal()
    held = {str(p.get("ticker") or p.get("symbol") or "").upper() for p in (journal.get("open_positions") or []) if isinstance(p, dict)}
    import market_v2 as MV  # aqev2/market_v2.py: trend, breadth and stages from the AQEv2 price file
    try:
        uni = json.load(open(os.path.join(ROOT, "aqev2", "data", "universe.json"), encoding="utf-8")).get("tickers") or {}
        weather = MV.weather(panel, set(uni), journal)
    except Exception as exc:  # noqa: BLE001
        weather = _unavail(f"trend and breadth not computed: {type(exc).__name__}: {exc}")
    themes = build_themes(panel, held)
    industry = build_industry(panel)
    asof = str(panel["date"].max())[:10] if panel is not None else None
    data = {
        "meta": {"built_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"),
                 "session": asof, "panel_as_of": asof, "source": "AQEv2 feed (FMP)", "errors": []},
        "weather": weather, "themes": themes, "industry": industry, "journal": journal,
    }
    # Market Brief (mechanical view, daily + weekly) and the CS Weekly facts. Wrapped so an addition can
    # never take the rest of the page down; a failure shows on the Brief tab with its reason.
    try:
        from aqev2 import brief as BR
        data["brief"] = BR.build(panel, INPUT_ROOT)
    except Exception as exc:  # noqa: BLE001
        data["brief"] = _unavail(f"brief failed: {type(exc).__name__}: {exc}")
    # THE strong-industry test (PM 6 Dec, route b): the stocks' own industries, one rule, read by every section downstream.
    try:
        uni_i = json.load(open(os.path.join(ROOT, "aqev2", "data", "universe.json"), encoding="utf-8")).get("tickers") or {}
        data["stock_industries"] = MV.industry_funnel(panel, uni_i)
    except Exception as exc:  # noqa: BLE001
        data["stock_industries"] = _unavail(f"industry test failed: {type(exc).__name__}: {exc}")
    # Week structure: archive this session (brief + the trend-and-themes daily), then bundle this week and last week.
    try:
        from aqev2 import week as WK
        WK.save(data["brief"], WK.desk_daily(data))
        data["week"] = WK.view()
    except Exception as exc:  # noqa: BLE001
        data["week"] = _unavail(f"week view failed: {type(exc).__name__}: {exc}")
    # ONE Weather reading: trend + breadth (weather file) and credit/rates/volatility/participation (brief).
    try:
        from aqev2 import weather_one as WO
        data["weather_one"] = WO.build((data.get("weather") or {}).get("checks"), (data.get("brief") or {}).get("confirmation"))
    except Exception as exc:  # noqa: BLE001
        data["weather_one"] = _unavail(f"weather reading failed: {type(exc).__name__}: {exc}")
    # Cockpit (the strip on every tab): latest session against its week's weekly brief, and what turned.
    try:
        from aqev2 import cockpit as CK
        data["cockpit"] = CK.build(data["week"])
        CK.attach(data["week"])
    except Exception as exc:  # noqa: BLE001
        data["cockpit"] = _unavail(f"cockpit failed: {type(exc).__name__}: {exc}")
    # CS Weekly facts go to their own file (cs_view.json / cs_view.js; committed, PM 2026-11-30). They are read
    # from the week's PDF when one is on this machine and archived as JSON (aqev2/archive/cs_weekly/). With no
    # PDF here, the newest archived week is used and says so -- a good CS read is never overwritten by "not found".
    try:
        from aqev2 import brief as BR
        cs = BR.cs_view()
    except Exception as exc:  # noqa: BLE001
        cs = _unavail(f"CS view failed: {type(exc).__name__}: {exc}")
    cs_arch = os.path.join(ROOT, "aqev2", "archive", "cs_weekly")
    if cs.get("status") == "OK":
        os.makedirs(cs_arch, exist_ok=True)
        wk = "".join(ch for ch in str(cs.get("week") or "") if ch.isdigit())[:2]
        with open(os.path.join(cs_arch, f"{datetime.now(SGT):%Y}-W{wk or 'XX'}.json"), "w", encoding="utf-8") as f:
            json.dump(cs, f, indent=1, default=str)
    else:
        saved = sorted(glob.glob(os.path.join(cs_arch, "*.json")))
        if saved:
            with open(saved[-1], encoding="utf-8") as f:
                cs = json.load(f)
            cs["source_note"] = f"no CS PDF on this machine: using the archived {os.path.basename(saved[-1])}"
    cs_body = json.dumps(cs, separators=(",", ":"), default=str)
    with open(os.path.join(os.path.dirname(OUT), "cs_view.json"), "w", encoding="utf-8") as f:
        f.write(cs_body)
    with open(os.path.join(os.path.dirname(OUT), "cs_view.js"), "w", encoding="utf-8") as f:
        f.write("window.AQE_CS=" + cs_body.replace("</", "<\\/") + ";\n")
    print(f"  cs_view     {cs.get('status')} {cs.get('reason') or cs.get('week') or ''}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    body = json.dumps(data, separators=(",", ":"), default=str)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(body)
    # The same data as a script, so index.html also works opened straight from the folder
    # (file://), where browsers block fetch(). "</" is escaped so no string can close the tag.
    with open(OUT_JS, "w", encoding="utf-8") as f:
        f.write("window.AQE_DATA=" + body.replace("</", "<\\/") + ";\n")
    print(f"wrote {OUT} ({os.path.getsize(OUT) // 1024} KB) and {os.path.basename(OUT_JS)}")
    for k in ("weather", "themes", "industry", "stock_industries", "journal", "brief"):
        print(f"  {k:11s} {data[k].get('status')} {data[k].get('reason') or ''}")
    import insights  # aqev2/insights.py: Adhoc insights -> dist/insights.js
    print(f"  insights    {insights.build()['status']}")
    import ev_view  # aqev2/ev_view.py: EV Finder -> dist/ev_finder.js
    print('  ev_finder   ' + ' · '.join(f"{k} {v.get('status')}" for k, v in ev_view.build().items()))
    import subprocess
    # Short-term leadership (aqev2/leadership.py, Where the money is, PM 17 Dec): sectors and themes over 1, 3 and 5 sessions
    # beside the longer sector rank (data.json, just written), and the rotation line. Early, so every later step can read
    # dist/leadership.json. No network, about a second. LOUD on failure: the file then carries status + reason.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "leadership.py")], capture_output=True, text=True, timeout=5 * 60)
    tail = (r.stdout.strip().splitlines() or r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  leadership  {'OK · ' if r.returncode == 0 else 'FAILED (the page says why): '}{tail[:300]}")
    # Daily Scan module (aqev2/daily_scan/): the scan + Top picks -> dist/scan.js. Runs after data.json and
    # ev_finder.js are written (Top picks read both). Own process; a failure is LOUD and keeps the last scan.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "daily_scan", "scan.py")],
                       capture_output=True, text=True, timeout=15 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  daily_scan  {'OK · ' if r.returncode == 0 else 'FAILED (page keeps the last scan): '}{tail}")
    # Live track record (aqev2/daily_scan/track.py): every archived scan measured like the backtest. LOUD on failure.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "daily_scan", "track.py")],
                       capture_output=True, text=True, timeout=10 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  track       {'OK · ' if r.returncode == 0 else 'FAILED (page shows no track record): '}{tail[:300]}")
    # Chart scans (aqev2/chart_scans/): the WEEKLY run. Runs itself only when due (Friday's close not yet
    # scanned, or the last run is over 7 days old); otherwise it says "not due" and the page keeps last week's.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "chart_scans", "run.py")],
                       capture_output=True, text=True, timeout=45 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[-1] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  chart_scans {'OK · ' if r.returncode == 0 else 'FAILED (page keeps last week): '}{tail[:300]}")
    # Sector drill-down (aqev2/sector_query.py): every stock in each sector fund, daily; also carries each stock's
    # trend-template checks, which the Daily Scan filter reads. After the scans so their flags are current.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "sector_query.py")], capture_output=True, text=True, timeout=10 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  sector_q    {'OK · ' if r.returncode == 0 else 'FAILED (page keeps the last one): '}{tail[:200]}")
    # Stage weather (aqev2/stage_weather.py): the four-stage cycle at market, breadth, sector, change and held-book level.
    # Last, so it can read the scans' flags, the drill-down's trend checks and the chart scans' measured records.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "stage_weather.py")], capture_output=True, text=True, timeout=10 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  stages      {'OK · ' if r.returncode == 0 else 'FAILED (page keeps the last one): '}{tail[:200]}")
    # Entry Scanner (aqev2/daily_scan/entry_scanner.py): the Playbook's six layers (Weather, strongest and weakest sectors
    # and themes, leaders, catalyst, set-up, entry and risk) on the AQEv2 price file. Independent of the AQEv2 scan.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "daily_scan", "entry_scanner.py")],
                       capture_output=True, text=True, timeout=30 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  entry_scan  {'OK · ' if r.returncode == 0 else 'FAILED (page keeps the last Entry Scanner): '}{tail[:300]}")
    # Where the money is, live (aqev2/money_live.py): picks the sectors and themes the market-hours job watches and stores
    # their reference closes (dist/money_live_ref.json). No network, about a second. LOUD on failure: the reference then carries status + reason.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "money_live.py")], capture_output=True, text=True, timeout=5 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or ["no output"])[-1]
    print(f"  money_live  {'OK · ' if r.returncode == 0 else 'FAILED (the live money card will say why): '}{tail[:300]}")
    # Fear and greed (aqev2/fear_greed.py): the desk's own 0-100 gauge, six inputs on their one-year range (the ONE definition).
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "fear_greed.py")], capture_output=True, text=True, timeout=5 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or ["no output"])[-1]
    print(f"  fear_greed  {'OK · ' if r.returncode == 0 else 'FAILED (the gauge says why): '}{tail[:300]}")
    # Triggers (aqev2/triggers/): the trigger book from the six sources, read once against the last close. Last, so it
    # sees this build's scan, Entry Scanner and TrendScan. The 30-minute monitor (GitHub job) refreshes it live.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "triggers", "book.py")], capture_output=True, text=True, timeout=5 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  triggers    {'OK · ' if r.returncode == 0 else 'FAILED (page keeps the last book): '}{tail[:300]}")
    # Mission control on the desk (aqev2/mission/build.py, PM 25 Dec: folded into the desk): money flow and the module tag of
    # every level, for the Money flow and Signal engines tabs. After the trigger book, which it tags. LOUD: the tabs say so.
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "mission", "build.py")], capture_output=True, text=True, timeout=5 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  mission     {'OK · ' if r.returncode == 0 else 'FAILED (the tabs keep the last file): '}{tail[:300]}")
    import bundle  # aqev2/bundle.py: the one-file desk for the Claude app
    print(f"wrote {bundle.bundle()} (the whole desk in one file)")


if __name__ == "__main__":
    main()
