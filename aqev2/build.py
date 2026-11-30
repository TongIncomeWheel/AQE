"""AQEv2 -- build the dashboard's data file from AQE's own outputs.

    python aqev2/build.py            (repo root; no arguments)

Playbook and Model book still read v1's LAST files (frozen 28 Nov 2026, v1 retired 30 Nov); each carries a
"source" block so the page says so loudly until their rebuild on the AQEv2 feed.

Writes aqev2/dist/data.json, next to aqev2/dist/index.html (the page).
The page reads ONLY data.json, so it can later be lifted into AEGIS as-is.

Reuses AQE's own calculations, never re-derives them:
  * weather / no-buy / setups ... aegis/output/aqe_valen_dashboard.json (Step 6i)
  * theme + industry-group blocks  aqev2/engine/themes.py (same functions the v1 weather page calls)
  * focus flags, brackets ........ aegis/output/aqe_daily_export.json
  * journal ...................... aegis/data/persistent ARCHIVE + aegis/data/journal/*.json
Adds only: per-member leader rows inside each theme, and chart bars for the Model Book.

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

WEATHER = "aegis/output/aqe_valen_dashboard.json"
EXPORT = "aegis/output/aqe_daily_export.json"
PANEL = "aqev2/data/panel_daily.parquet"
ARCHIVE = "aegis/data/persistent/aegis_trade_journal_ARCHIVE_master.json"
JOURNALS = "aegis/data/journal/aegis_journal_*.json"
FUND = "aegis/plugin/aegis-core/config/aegis_fund.md"
CHART_BARS = 120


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
def build_weather(v, journal):
    if v is None:
        return _unavail("weather file missing")
    trend = {t["symbol"]: t for t in v.get("trend") or []}
    br = {b["label"]: b for b in v.get("breadth") or []}

    def b_ok(label):
        r = br.get(label) or {}
        return None if r.get("status") != "OK" else bool(r.get("flag", r.get("value")))

    q = trend.get("QQQ") or {}
    t2108 = (br.get("T2108 — stocks above their 40-day line") or {})
    last5 = journal.get("last5_net") if isinstance(journal, dict) else None
    checks = [
        {"group": "Trend, on QQQ", "label": "Daily buy signal", "pass": q.get("daily_buy_signal")},
        {"group": "Trend, on QQQ", "label": "Weekly buy signal", "pass": q.get("weekly_buy_signal")},
        {"group": "Trend, on QQQ", "label": "Above a rising 5-day line", "pass": q.get("above_rising_5d")},
        {"group": "Breadth, whole market", "label": "More up 4% than down 4% today", "pass": b_ok("Today's count green")},
        {"group": "Breadth, whole market", "label": "5-day up/down ratio 1.00 or more", "pass": b_ok("5-day count (1.00+ to pass)")},
        {"group": "Breadth, whole market", "label": "Net new highs rising (8-day over 20-day)", "pass": b_ok("Net High/Net Low (8d vs 20d)")},
        {"group": "Breadth, whole market", "label": "T2108 over 50",
         "pass": None if t2108.get("status") != "OK" else t2108.get("value", 0) > 50},
        {"group": "Your own tape", "label": "Last 5 closed trades net positive",
         "pass": None if last5 is None else last5 > 0},
    ]
    rm = dict(v.get("read_me_first") or {})
    # Artifacts written before the 2026-11-30 explain.py fix say "sits -1.88 ATRs above";
    # restate a negative multiple as "below" so an old file never reads as a stretch.
    import re
    fix = lambda t: re.sub(r"sits -(\d+(?:\.\d+)?) ATRs above", r"sits \1 ATRs below", t or "")
    rm["because"] = [fix(x) for x in rm.get("because") or []]
    rm["headline"] = fix(rm.get("headline"))
    fresh = (v.get("data_freshness") or {}).get("legs_table") or []
    return {
        "status": "OK", "date": v.get("date"), "exported_at": v.get("exported_at"),
        "stance": (v.get("stance") or {}).get("word"), "stance_status": (v.get("stance") or {}).get("status"),
        "regime": v.get("regime"), "headline": rm.get("headline"), "because": rm.get("because") or [],
        "so_what": rm.get("so_what"), "watch_for": rm.get("watch_for") or [], "caveats": rm.get("caveats") or [],
        "checks": checks, "trend": v.get("trend") or [], "extension": v.get("extension") or [],
        "breadth": v.get("breadth") or [], "history": v.get("history") or [], "gex": v.get("gex") or {},
        "cockpit": v.get("crown_cockpit") or {}, "neighbourhood": v.get("neighbourhood") or [],
        "freshness": [{"leg": f.get("leg"), "as_of": f.get("as_of"), "reason": f.get("reason")} for f in fresh],
    }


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


def _bars(panel, ticker, n=CHART_BARS):
    s = panel[panel["ticker"] == ticker].sort_values("date").tail(n)
    return [[str(r.date)[:10], _num(r.open), _num(r.high), _num(r.low), _num(r.close)]
            for r in s.itertuples()]


# ---------------------------------------------------------------- themes / industry
def build_themes(panel, export_rows):
    if panel is None:
        return _unavail(f"{PANEL} missing -- theme block not computed")
    from engine import themes as T
    tb = T.compute_theme_block(panel)
    if tb.get("status") != "OK":
        return _unavail(tb.get("reason"))
    members = sorted({m for b in tb["baskets"] for m in b.get("members") or []})
    stats = _member_stats(panel, members)
    for b in tb["baskets"]:
        rows = []
        for m in b.get("members") or []:
            s = stats.get(m)
            if not s:
                continue
            x = export_rows.get(m) or {}
            focus = bool(x.get("on_longlist") and x.get("on_elder"))
            rows.append({"ticker": m, **s, "dot": "focus" if focus and s["dot"] == "strong" else s["dot"],
                         "on_longlist": bool(x.get("on_longlist")), "on_elder": bool(x.get("on_elder")),
                         "held": bool(x.get("held")), "rs_rank": _num(x.get("rs_rank_pct"), 0)})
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
    return {"status": "OK", "as_of": gb.get("as_of"), "n": gb.get("n"), "groups": gb["groups"],
            "leading": gb.get("leading"), "fresh_surge": gb.get("fresh_surge"),
            "cooling": gb.get("cooling"), "definitions": gb.get("definitions")}


def _v1_source(v, exp, panel):
    """Where the Playbook and Model book read from: v1's LAST nightly files, frozen since v1 was retired
    (30 Nov 2026). The page shows this loudly on both tabs until their rebuild on the AQEv2 feed."""
    run_date = (v or {}).get("date")
    close = behind = None
    if panel is not None and run_date:
        days = sorted({str(d)[:10] for d in panel["date"].unique()})
        prior = [d for d in days if d < run_date]  # the v1 run is dated in Singapore, the morning after the US close
        close = prior[-1] if prior else None
        behind = sum(1 for d in days if close and d > close)
    return {"frozen": True, "file": WEATHER, "run_date": run_date,
            "exported_at": (v or {}).get("exported_at"), "us_close": close,
            "export_file": EXPORT, "export_date": (exp or {}).get("date"),
            "prices_to": str(panel["date"].max())[:10] if panel is not None else None,
            "sessions_behind": behind}


# ---------------------------------------------------------------- model book
def build_model_book(v, panel, export_rows):
    if v is None:
        return _unavail("weather file missing")
    house = v.get("house") or {}
    if not house.get("graded"):
        return _unavail(house.get("grade_reason") or "setups not graded this run")
    entries = []
    for s in house.get("setups") or []:
        for g in s.get("grades") or []:
            if g.get("status") == "FAILED":
                continue
            x = export_rows.get(s["ticker"]) or {}
            entries.append({
                "ticker": s["ticker"], "setup": g.get("setup"), "status": g.get("status"),
                "pivot": _num(g.get("pivot")), "stop": _num(g.get("stop")), "note": g.get("note"),
                "as_of": g.get("as_of"), "gap_day": g.get("gap_day"),
                "checks": g.get("checks") or [], "fails": g.get("fails") or [],
                "held": s.get("held"), "on_longlist": s.get("on_longlist"), "on_elder": s.get("on_elder"),
                "sector": x.get("gics_sector_name") or x.get("gics_sector"),
                "stage": x.get("stage"), "days_to_earnings": x.get("days_to_earnings"),
                "bars": _bars(panel, s["ticker"]) if panel is not None else [],
            })
    order = {"TRIGGERED": 0, "READY": 1, "WATCH": 2, "PAST_PIVOT": 3, "WARNING": 4}
    entries.sort(key=lambda e: (order.get(e["status"], 9), e["setup"] or "", e["ticker"]))
    return {"status": "OK", "n_graded": len(house.get("setups") or []), "entries": entries}


# ---------------------------------------------------------------- journal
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


# ---------------------------------------------------------------- playbook
def build_playbook(v, weather, themes, model, journal):
    if v is None:
        return _unavail("weather file missing")
    sel = v.get("selection") or {}
    ex = v.get("execution") or {}
    leading = [b for b in (themes.get("baskets") or []) if b.get("leading")] if themes.get("status") == "OK" else []
    leading.sort(key=lambda b: -(b.get("rs_1m") or 0))
    best = {}
    for b in leading:
        for r in b.get("leaders", []):
            if r["dot"] in ("strong", "focus"):
                best[r["ticker"]] = max(best.get(r["ticker"], -1e9), r["ret_1m"] or -1e9)
    strong_in_leading = sorted(best, key=lambda t: -best[t])  # strongest month first
    ents = model.get("entries") or [] if model.get("status") == "OK" else []
    passed = [c for c in weather.get("checks", []) if c["pass"] is True]
    known = [c for c in weather.get("checks", []) if c["pass"] is not None]
    valid = [e for e in ex.get("entries") or [] if e.get("bracket_valid")]
    return {"status": "OK", "layers": [
        {"n": 1, "name": "Market weather", "tab": "weather",
         "asks": "Is the tape paying breakouts right now, and how hard should I lean in?",
         "answer": f"{weather.get('stance') or 'No stance'} · {len(passed)} of {len(known)} checks pass",
         "detail": weather.get("so_what")},
        {"n": 2, "name": "Themes and groups", "tab": "themes",
         "asks": "Where is the money going this week and this month?",
         "answer": f"{len(leading)} themes leading",
         "detail": ", ".join(b["display_name"] for b in leading[:6]) or "None leading"},
        {"n": 3, "name": "Leaders", "tab": "themes",
         "asks": "Which names inside the leading themes sit above both the 50- and 150-day lines?",
         "answer": f"{len(strong_in_leading)} strong names inside leading themes",
         "detail": ", ".join(strong_in_leading[:14])},
        {"n": 4, "name": "Catalyst", "tab": "model-book",
         "asks": "Is there a fresh reason for buyers to show up: an earnings gap, news, a first surprise?",
         "answer": f"{sum(1 for e in ents if 'pivot' in (e['setup'] or '').lower() and e['status'] in ('READY', 'WATCH', 'TRIGGERED'))} episodic pivots live",
         "detail": ", ".join(f"{e['ticker']} ({e['status'].lower()})" for e in ents if 'pivot' in (e['setup'] or '').lower())},
        {"n": 5, "name": "Setup", "tab": "model-book",
         "asks": "Is the chart a setup with a defined pivot and a stop that fits?",
         "answer": f"{sum(1 for e in ents if e['status'] in ('READY', 'TRIGGERED'))} ready · {sum(1 for e in ents if e['status'] == 'WATCH')} on watch · {len(valid)} entries with a valid bracket",
         "detail": ", ".join(f"{e['ticker']} stop {e['stop']} ({e['risk_pct']}%)" for e in valid[:10])},
        {"n": 6, "name": "Risk", "tab": "playbook",
         "asks": "Does it clear the no-buy list, and is the size set from the stop, not the story?",
         "answer": f"{len(sel.get('no_buy_list') or [])} names on the no-buy list · 1R ${journal.get('one_r_usd') or '-'}",
         "detail": "Stop breaches today: " + (", ".join(b.get("ticker", "?") for b in ex.get("stop_breaches") or []) or "none")},
    ], "funnel": sel.get("funnel") or [], "no_buy": sel.get("no_buy_list") or [],
        "entries": ex.get("entries") or [], "one_r_usd": journal.get("one_r_usd")}


def main():
    import pandas as pd
    v, verr = _load(WEATHER)
    exp, eerr = _load(EXPORT)
    export_rows = {r["ticker"]: r for r in (exp or {}).get("daily_list") or []}
    for r in (exp or {}).get("held_positions") or []:
        export_rows.setdefault(r.get("ticker"), r)["held"] = True
    panel_path = os.path.join(ROOT, PANEL)
    panel = pd.read_parquet(panel_path) if os.path.exists(panel_path) else None
    journal = build_journal()
    weather = build_weather(v, journal)
    themes = build_themes(panel, export_rows)
    industry = build_industry(panel)
    model = build_model_book(v, panel, export_rows)
    playbook = build_playbook(v, weather, themes, model, journal)
    src = _v1_source(v, exp, panel)
    for sec in (playbook, model):
        sec["source"] = src
    data = {
        "meta": {"built_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"),
                 "session": (v or {}).get("date"), "export_date": (exp or {}).get("date"),
                 "panel_as_of": str(panel["date"].max())[:10] if panel is not None else None,
                 "errors": [e for e in (verr, eerr) if e]},
        "weather": weather, "themes": themes, "industry": industry,
        "playbook": playbook, "model_book": model, "journal": journal,
    }
    # Market Brief (mechanical view, daily + weekly) and the CS Weekly facts. Wrapped so an addition can
    # never take the rest of the page down; a failure shows on the Brief tab with its reason.
    try:
        from aqev2 import brief as BR
        data["brief"] = BR.build(panel, INPUT_ROOT)
    except Exception as exc:  # noqa: BLE001
        data["brief"] = _unavail(f"brief failed: {type(exc).__name__}: {exc}")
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
    for k in ("weather", "themes", "industry", "playbook", "model_book", "journal", "brief"):
        print(f"  {k:11s} {data[k].get('status')} {data[k].get('reason') or ''}")
    import insights  # aqev2/insights.py: Adhoc insights -> dist/insights.js
    print(f"  insights    {insights.build()['status']}")
    import ev_view  # aqev2/ev_view.py: EV Finder -> dist/ev_finder.js
    print('  ev_finder   ' + ' · '.join(f"{k} {v.get('status')}" for k, v in ev_view.build().items()))
    # Daily Scan module (aqev2/daily_scan/): the scan + Top picks -> dist/scan.js. Runs after data.json and
    # ev_finder.js are written (Top picks read both). Own process; a failure is LOUD and keeps the last scan.
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(ROOT, "aqev2", "daily_scan", "scan.py")],
                       capture_output=True, text=True, timeout=15 * 60)
    tail = (r.stdout.strip().splitlines() or [""])[0] if r.returncode == 0 else (r.stderr.strip().splitlines() or ["no output"])[-1]
    print(f"  daily_scan  {'OK · ' if r.returncode == 0 else 'FAILED (page keeps the last scan): '}{tail}")
    import bundle  # aqev2/bundle.py: the one-file desk for the Claude app
    print(f"wrote {bundle.bundle()} (the whole desk in one file)")


if __name__ == "__main__":
    main()
