"""Replay his 5-minute tactics (tactics.py) over one past session from the PRIOR night's list (19 Dec 2026, conductor phase 2; not part of the
daily run). The tactic reader is tactics.read itself, called at every 5-minute check from 09:35 New York to the close (no time filter); a check
sees only the bars finished by its time, so a signal's push time is the check after its candle.

The night's list is tactics.night_list on that night's Entry Scanner and Execution List files (rebuilt with this branch's code on that night's
data: prices to that close, data.json from that night's daily-data commit). The funnel at each signal is tactics.judge on either
  - the trigger book's funnel for the name (BOOK given: the book built at that close, the monitor's own read), or
  - the night-list layers (no book for that night on this machine): Money = the scanner's strong-group and leader layers (the leader layer is
    the RS 80+ test on 1, 3 and 6 months, which the RS gate reads); Set-up = its graded set-up, held by any no-buy; Committee = that night's
    AIC verdict (a skip majority stops it). Said so on every line.

    python3 tactics_replay.py fetch WORK SESSION ES EX            # 5-minute bars for every night-list name (FMP, 2 calls a second)
    python3 tactics_replay.py run WORK SESSION ES EX AIC [BOOK]   # -> WORK/signals_SESSION.json
    python3 tactics_replay.py whatif WORK SESSION ES EX AIC       # the same, LABELLED what-if: the weather no-buy left out (FUNNEL row 1)
The FMP key is read from the environment (or the proxy injects it); never printed."""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import tactics as TC  # noqa: E402
from run_replay import _fmp  # noqa: E402

NY = TC.NY


def night(es_path: str, ex_path: str) -> dict:
    es, ex = json.loads(Path(es_path).read_text()), json.loads(Path(ex_path).read_text())
    want, _ = TC.night_tickers(es, ex)
    bars = TC.panel_bars(want, es["session"])
    return TC.night_list(es, ex, bars.get)


def fetch(work: Path, session: str, tickers: list):
    d = work / f"bars_{session}"
    d.mkdir(parents=True, exist_ok=True)
    for tk in tickers:
        f = d / f"{tk}.json"
        if f.exists() and json.loads(f.read_text()):
            continue
        r = _fmp(f"historical-chart/5min?symbol={tk}&from={session}&to={session}")
        f.write_text(json.dumps(r if isinstance(r, list) else []))
        time.sleep(0.5)


WEATHER_NOBUY = "the market reads risk off"


def layers_funnel(row: dict, aic: dict | None, drop_weather: bool = False) -> dict:
    """The night-list layers as funnel stages (no book for that night). drop_weather=True is a LABELLED what-if only: it leaves out the
    Entry Scanner's weather no-buy ("the market reads risk off"), which FUNNEL.md row 1 says should never block on its own."""
    lay = row.get("layers") or {}
    g, ld = lay.get("groups") or {}, lay.get("leader") or {}
    note = " (night-list layers: no trigger book for that night)"
    st = [{"stage": "money", "ok": bool(g.get("ok")) and bool(ld.get("ok")),
           "line": "Money: " + ("in a strong group" if g.get("ok") else "not in a strong group") + "; " + (ld.get("why") or "")[:160] + note}]
    nob = [x for x in row.get("no_buy") or [] if not (drop_weather and x == WEATHER_NOBUY)]
    holds = [["setup", "blocked: " + x] for x in nob]   # every no-buy (tactics.judge moves the night stretch / past-the-buy-point ones to a preview)
    mb = row.get("momentum_breakout") or {}
    st.append({"stage": "setup", "ok": True, "line": f"Set-up: {row.get('setup')} {row.get('setup_status') or ''}".strip()
               + (f"; Momentum Breakout {mb.get('status')} line {mb.get('pivot')}" if mb.get("status") else "")})
    v = None
    for n in (aic or {}).get("names") or []:
        if n.get("ticker") == row["ticker"]:
            v = n
            break
    if v is None:
        st.append({"stage": "committee", "ok": True, "line": "Committee: not reviewed by the AIC that night (no skip majority)"})
    else:
        c = v.get("counts") or {}
        skip = (c.get("SKIP") or 0) + (c.get("PASS") or 0)
        st.append({"stage": "committee", "ok": skip * 2 <= (v.get("voters") or 7),
                   "line": f"Committee: {v.get('verdict')} (" + ", ".join(f"{k.lower()} {x}" for k, x in c.items() if x) + ")"})
    return {"stages": st, "holds": holds}


def run(work: Path, session: str, es_path: str, ex_path: str, aic_path: str | None, book_path: str | None = None,
        drop_weather: bool = False) -> dict:
    nl = night(es_path, ex_path)
    es = json.loads(Path(es_path).read_text())
    rows = {r["ticker"]: r for r in es["rows"]}
    aic = json.loads(Path(aic_path).read_text()) if aic_path and Path(aic_path).exists() else None
    funnels = {}
    if book_path:
        b = json.loads(Path(book_path).read_text())
        funnels = {s["ticker"]: s.get("funnel") for s in b.get("stocks") or []}
    d = work / f"bars_{session}"
    allbars = {e["ticker"]: json.loads((d / f"{e['ticker']}.json").read_text()) if (d / f"{e['ticker']}.json").exists() else [] for e in nl["names"]}
    day = datetime.fromisoformat(session)
    t = datetime(day.year, day.month, day.day, 9, 35, tzinfo=NY)
    end = datetime(day.year, day.month, day.day, 16, 0, tzinfo=NY)
    seen, sigs, checks = set(), [], 0
    while t <= end:
        checks += 1
        for e in nl["names"]:
            for s in TC.read(e, TC.bars_regular(allbars[e["ticker"]], session, t.timestamp()), session, seen):
                f = funnels.get(e["ticker"]) if book_path else layers_funnel(rows.get(e["ticker"]) or {"ticker": e["ticker"]}, aic, drop_weather)
                s = TC.judge(s, f, None)
                s["at"] = TC.sgt_iso(t)
                s["check_ny"] = t.strftime("%H:%M")
                s["funnel_source"] = "the trigger book" if book_path else "the night-list layers"
                sigs.append(s)
                seen.add(s["id"])
        t += timedelta(minutes=5)
    out = {"session": session, "night": nl["session"], "night_count": nl["count"], "execution_list": nl.get("execution_list"),
           "night_names": [e["ticker"] for e in nl["names"]], "no_bars": sorted(tk for tk, b in allbars.items() if not b),
           "checks": checks, "signals": sigs, "rule": TC.RULE,
           "what_if": ("WHAT-IF, not the desk's read: the Entry Scanner's weather no-buy (the market reads risk off) left out, "
                       "because FUNNEL.md row 1 says the weather never blocks on its own") if drop_weather else None}
    (work / (f"signals_{session}" + ("_whatif" if drop_weather else "") + ".json")).write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    cmd, work, session = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    work.mkdir(parents=True, exist_ok=True)
    if cmd == "fetch":
        nl = night(sys.argv[4], sys.argv[5])
        fetch(work, session, [e["ticker"] for e in nl["names"]])
        print(f"fetched {nl['count']} names for {session}")
    elif cmd in ("run", "whatif"):
        bk = sys.argv[7] if len(sys.argv) > 7 and sys.argv[7] != "-" else None
        o = run(work, session, sys.argv[4], sys.argv[5], sys.argv[6] if len(sys.argv) > 6 else None, bk, cmd == "whatif")
        go = [s for s in o["signals"] if s["go"]]
        print(f"{session}: night {o['night']} ({o['night_count']} names), {o['checks']} checks, {len(o['signals'])} signals, {len(go)} GO")
