"""AQEv2 Mission control -- the data file behind the desk's Mission control views (PM, 10 Dec 2026; folded into the desk 25 Dec).

    python3 aqev2/mission/build.py        (run by build.py after the trigger book; reads aqev2/dist/*, writes aqev2/dist/mission.js)

PM, 25 Dec 2026: "Fold it into the desk as planned". The separate Mission control artifact is retired. Its views live on the desk:
  Money flow       -> Where the money is (#money-flow)       reads flow from this file, live from money_status.json
  Signal engines   -> Triggers (#trig-engines)               reads the level tags from this file, live from the desk's monitor read
  Committee board  -> AIC (#aic-board)                       reads aic.js directly (always the latest AIC run)
  Status strip     -> top of the Dashboard                   reads the Dashboard's own sources; breadth from this file
This file carries only what the page cannot work out itself:
  breadth    share of the sector drill-down's stocks above their 50-day (the Dashboard strip); armed = armed.json counts at build
  flow       11 sector funds + the PM's special-watch baskets against the S&P 500 (last session / this week / 1 month / 3 months),
             strong-sector checks, top industries, strength leaders; live on the page from money_status.json (5-minute monitor)
  engines    every trigger level the monitor watches, tagged by the module that wrote it (the page joins it to the live
             live monitor file), plus each module's measured record so far, always with its sample size
Nothing here decides or sizes anything: readings and levels only. Nothing reads v1 files.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / "aqev2" / "dist"
OUT = DIST / "mission.js"
SGT = ZoneInfo("Asia/Singapore")
WATCH = [("Gaming", "Gambling"), ("Online betting", "Gambling Online"), ("Ad Tech", "Advertising Technology"), ("Cyber", "Cyber Security")]
MODS = ["Daily Scan", "Entry Scanner", "TrendScan", "AIC", "Desk standard levels", "Market read", "Adhoc insights", "Weather"]


def J(name):
    p = DIST / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def tag(src: str) -> str:
    s = src.split(" (")[0].split(":")[0]
    if s.startswith("AIC"):
        return "AIC"
    if s.startswith("Daily Scan"):
        return "Daily Scan"
    if s.startswith("Desk standard"):
        return "Desk standard levels"
    if s.startswith("Adhoc"):
        return "Adhoc insights"
    if s.startswith("Market read") or s.startswith("Weather"):
        return "Market read" if s.startswith("Market read") else "Weather"
    return s


def triggers_data(name):
    try:
        subprocess.run(["git", "fetch", "-q", "origin", "triggers-data"], cwd=ROOT, check=True, timeout=60)
        return json.loads(subprocess.run(["git", "show", f"FETCH_HEAD:{name}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout)
    except Exception:  # noqa: BLE001
        return None


def rets(panel, t, week):
    c = panel[panel.ticker == t].sort_values("date").close.values
    if len(c) < 70:
        return None
    return {k: round(float(c[-1] / c[-1 - n] - 1) * 100, 2) for k, n in (("1d", 1), ("1w", week), ("1m", 21), ("3m", 63))}


def main():
    data, sq, trg, aic, hv = J("data.json"), J("sector_query.json"), J("triggers.json"), J("aic.json"), J("house_view.json")
    fg, track, pw, sl = J("fear_greed.json"), J("track.json"), J("pilot_watch.json") or {}, J("shortlist.json") or {}
    panel = pd.read_parquet(ROOT / "aqev2" / "data" / "panel_daily.parquet", columns=["date", "ticker", "close"])
    status, money = triggers_data("triggers_status.json"), triggers_data("money_status.json")
    armed_now = triggers_data("armed.json")
    ses = trg.get("session")
    armed_set = {i["t"] for i in (pw.get("items") or [])} | {i["t"] for i in (sl.get("items") or [])}

    # ---- status strip
    day = (hv.get("days") or {}).get(ses) or {}
    w1 = data.get("weather_one") or {}
    mem = [m for s in sq["sectors"] for m in s["members"] if m.get("vs_50d") is not None]
    hud = {"session": ses, "call": day.get("outlook"), "headline": day.get("headline"), "weather": [w1.get("passed"), w1.get("known")],
           "breadth": round(100 * sum(1 for m in mem if m["vs_50d"] > 0) / max(1, len(mem)), 1),
           "fear_greed": {"score": (fg or {}).get("score"), "week_ago": (fg or {}).get("week_ago")},
           "aic": {"counts": aic.get("counts"), "total": aic.get("total"), "session": aic.get("session")},
           "armed": {"names": (armed_now or {}).get("counts", {}).get("names"), "levels": (armed_now or {}).get("counts", {}).get("levels"),
                     "at": (armed_now or {}).get("armed_at")},
           "paper": ((status or {}).get("paper") or {}).get("summary"), "monitor_at": (status or {}).get("checked_at")}

    # ---- money flow
    rows = data["brief"]["sectors"]["rows"]
    sqm = {s["etf"]: s for s in sq["sectors"]}
    sectors = []
    for r in rows:
        q = sqm.get(r["etf"], {})
        lead = sorted([m for m in q.get("members", []) if (m.get("rs") or 0) >= 80 and m.get("stage") in ("Rising", "Basing")
                       and m.get("vs_50d") is not None and m["vs_50d"] <= 20], key=lambda m: (-m["rs"], m["vs_50d"]))[:10]
        st = r["strength"]
        sectors.append({"id": r["etf"], "name": r["name"], "kind": "sector", "ret": {k: r["chg_" + k] for k in ("1d", "1w", "1m", "3m")},
                        "above50": r["breadth"]["above_50"], "above50_1w": r["breadth"].get("above_50_1w"), "n": r["breadth"]["n"],
                        "stage": r["stage"], "stage_weeks": r["stage_weeks"], "rs_rising": r["rs_rising"], "strong": st["strong"],
                        "checks": [st["breadth"], st["trend"]], "why": st.get("why"),
                        "leaders": [{"t": m["ticker"], "name": m["name"], "rs": m["rs"], "stage": m["stage"], "vs50": m["vs_50d"],
                                     "high": m.get("from_high"), "armed": m["ticker"] in armed_set} for m in lead],
                        "industries": [{"name": i["industry"], "w": i.get("chg_1w"), "best": i.get("best")}
                                       for i in sorted(q.get("industries") or [], key=lambda i: -(i.get("chg_1w") or -99))[:4]]})
    th = {b["name"]: b for b in data["themes"]["baskets"]}
    themes = []
    for lab, nm in WATCH:
        b = th.get(nm)
        if not b:
            continue
        themes.append({"id": nm, "name": lab, "kind": "theme", "ret": b["ret_pct"], "above50": b["share_above"]["sma50"], "n": b["n_names"],
                       "stage": b.get("stage_name"), "stage_weeks": b.get("weeks_in_stage"), "rs": b.get("rs_1m"), "leading": b.get("leading"),
                       "members": [{"t": t, "armed": t in armed_set} for t in b["members"]]})
    flow = {"spy": rets(panel, "SPY", 3), "qqq": rets(panel, "QQQ", 3), "iwm": rets(panel, "IWM", 3), "spy5": rets(panel, "SPY", 5),
            "sectors": sectors, "themes": themes, "rule": data["brief"]["sectors"]["strong_rule"],
            "money_snapshot": money}

    # ---- signal engines: every level the monitor watches, by module
    lv = {}
    books = [trg]   # the monitor's file may still be on an earlier book: tag those levels too
    try:
        for h in subprocess.run(["git", "log", "-4", "--format=%H", "origin/main", "--", "aqev2/dist/triggers.json"], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.split():
            books.append(json.loads(subprocess.run(["git", "show", f"{h}:aqev2/dist/triggers.json"], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout))
    except Exception:  # noqa: BLE001
        pass
    for t in (t for b in books for t in b.get("triggers") or []):
        lv.setdefault(t["id"], {"t": t["ticker"], "role": t["role"], "kind": t["kind"], "level": t.get("level"), "m": sorted({tag(s) for s in t["sources"]})})
    prev_set = (((status or {}).get("armed") or {}).get("set") or {}).get("names") or {}
    for tk, v in list(((armed_now or {}).get("names") or {}).items()) + list(prev_set.items()):
        for t in v.get("triggers") or []:
            lv.setdefault(t["id"], {"t": tk, "role": t["role"], "kind": t["kind"], "level": t.get("level"), "m": sorted({tag(s) for s in t["sources"]})})
    rec = {"Daily Scan": {"what": "Daily Scan signals since 18 Nov: touched +15% before -10% within 20 sessions",
                          "sentence": ((track or {}).get("verdict_all") or {}).get("sentence"), "headline": (track or {}).get("headline")}}
    logs = sorted((ROOT / "aqev2" / "pilot" / "log").glob("*.json"))
    engines = {"mods": MODS, "levels": lv, "status_snapshot": {k: (status or {}).get(k) for k in ("checked_at", "session_date", "items", "names", "summary", "log")},
               "record": rec, "pilot_sessions": len(logs)}

    engines.pop("status_snapshot")   # the desk reads the live monitor file itself

    out = {"built_at": datetime.now(SGT).strftime("%a %d %b %H:%M SGT"), "session": ses, "breadth": hud["breadth"], "armed": hud["armed"],
           "flow": {k: v for k, v in flow.items() if k != "money_snapshot"}, "engines": engines}
    OUT.write_text("window.AQE_MISSION=" + json.dumps(out, separators=(",", ":"), default=str).replace("</", "<\\/") + ";\n", encoding="utf-8")
    print(f"mission data {ses}: {OUT.stat().st_size // 1024} KB · {len(sectors)} sectors, {len(themes)} watched groups, {len(lv)} levels, "
          f"live files: status {'OK' if status else 'MISSING'}, money {'OK' if money else 'MISSING'}")


if __name__ == "__main__":
    main()
