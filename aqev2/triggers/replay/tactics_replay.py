"""Replay his 5-minute tactics (tactics.py) over one past session from the PRIOR night's list (19 Dec 2026, conductor phase 2; not part of the
daily run). The tactic reader is tactics.read itself, called at every 5-minute check from 09:35 New York to the close (no time filter); a check
sees only the bars finished by its time, so a signal's push time is the check after its candle.

The list is tactics.execution_feed (the Execution List: his Momentum Breakout READY names, and also the names able to GO) on that close's
Entry Scanner and Execution List files (rebuilt with this branch's code on that night's
data: prices to that close, data.json from that night's daily-data commit), with `extra` = the names able to GO at that close. The funnel at
each signal is tactics.judge on either
  - the trigger book's funnel for the name (BOOK given: the book built at that close, the monitor's own read), or
  - the replay's funnel (no book for that close on this machine), said so on every line: Money = THE FUNNEL'S money stage
    (stages.money_for on that night's short-term read, leadership.build on the price file cut to that close with that night's data.json; the
    same function the book uses, phase 4: ONE FUNNEL); without DATA, the scanner's strong-group and leader layers, labelled. Set-up = its
    graded set-up, held by any no-buy but the night stretch (a preview, PB 986) and the Weather (never a hold: PM ruled 19 Dec);
    Committee = that night's AIC verdict (a skip majority stops it). Able to GO at the close = every stage passes and the scanner's stop is
    within its daily-range limit (row 22).
The Weather is context only (PM ruled 19 Dec: "Drop weather as block"): the labelled what-if of phase 2 is now the desk's read, and gone.
PUSHED, DIGEST or LOGGED: a GO on a listed name is pushed; a held one goes in the hourly held digest (PM 19 Dec, "Same as alerts!").

    python3 tactics_replay.py fetch WORK SESSION ES EX [AIC] [BOOK|-] [DATA]  # 5-minute bars for every listed name (FMP, 2 calls a second)
    python3 tactics_replay.py run WORK SESSION ES EX AIC [BOOK|-] [DATA]     # -> WORK/signals_SESSION.json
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


def night(es_path: str, ex_path: str, extra=()) -> dict:
    es, ex = json.loads(Path(es_path).read_text()), json.loads(Path(ex_path).read_text())
    want, _ = TC.feed_tickers(es, ex, extra)
    bars = TC.panel_bars(want, es["session"])
    return TC.execution_feed(es, ex, bars.get, extra)


def money_close(session: str, data_path: str | None):
    """THE funnel's money stage at that night's close (stages.money_for on leadership.build of the price file cut to the close). -> (money_of(row)
    or None, line). None when no DATA is given (the replay then reads the scanner's layers, labelled)."""
    if not data_path:
        return None, "the scanner's strong-group and leader layers (no short-term read for that night)"
    import pandas as pd
    sys.path.insert(0, str(HERE.parents[1]))
    import leadership as LD
    import stages as SG
    data = json.loads(Path(data_path).read_text())
    panel = pd.read_parquet(LD.PANEL)
    panel = LD.cap(panel[panel["date"] <= pd.Timestamp(session)]) if hasattr(LD, "cap") else panel[panel["date"] <= pd.Timestamp(session)]
    L = LD.build(panel, data)
    strong = ((data.get("brief") or {}).get("sectors") or {}).get("strong_etfs") or []
    mt = SG.money_table(L, strong)
    by_name = {}
    for e, r in (mt.get("etfs") or {}).items():
        by_name[str(r.get("name") or "").lower().replace(" ", "")] = e
    alias = {"healthcare": "healthcare", "informationtechnology": "technology", "communicationservices": "communication"}
    themes_of = SG.theme_members()

    def money_of(row):
        nm = str(row.get("sector") or "").lower().replace(" ", "")
        e = by_name.get(nm) or by_name.get(alias.get(nm, nm))
        return SG.money_for(e, themes_of.get(row["ticker"]) or [], mt)
    return money_of, (f"the funnel's money stage on the {session} short-term read (leaders: {', '.join(L.get('leaders_short') or [])}; "
                      f"strong on the long test: {', '.join(strong) or 'none'})")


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


def layers_funnel(row: dict, aic: dict | None, money_of=None) -> dict:
    """The replay's funnel for one name (no book for that night). Money: the funnel's own money stage when money_of is given (ONE FUNNEL),
    else the scanner's layers, labelled. The Weather never holds (PM ruled 19 Dec): tactics.close_read drops its no-buy."""
    lay = row.get("layers") or {}
    g, ld = lay.get("groups") or {}, lay.get("leader") or {}
    note = " (replay: no trigger book for that night)"
    if money_of is not None:
        m = money_of(row)
        st = [{"stage": "money", "ok": bool(m["ok"]), "line": m["line"] + note}]
    else:
        st = [{"stage": "money", "ok": bool(g.get("ok")) and bool(ld.get("ok")),
               "line": "Money: " + ("in a strong group" if g.get("ok") else "not in a strong group") + "; " + (ld.get("why") or "")[:160]
                       + " (the scanner's layers, labelled: no short-term read for that night)"}]
    holds = [["setup", "blocked: " + x] for x in row.get("no_buy") or []]   # (tactics.close_read: the night stretch is a preview, the Weather never holds)
    mb = row.get("momentum_breakout") or {}
    st.append({"stage": "setup", "ok": bool(row.get("setup")), "line": f"Set-up: {row.get('setup')} {row.get('setup_status') or ''}".strip()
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
    f = {"stages": st, "holds": holds}
    stop_ok = not (row.get("stop_atr") is not None and row.get("stop_limit") is not None and row["stop_atr"] > row["stop_limit"])
    f["able_to_go"] = bool(TC.close_read(f)["ok"]) and stop_ok and row.get("setup_status") in ("TRIGGERED", "READY", "WATCH")
    return f


def funnels_of(es: dict, aic: dict | None, book_path: str | None, data_path: str | None):
    """-> ({ticker: funnel}, able to GO at the close, where the money read comes from)."""
    rows = {r["ticker"]: r for r in es["rows"]}
    if book_path:
        b = json.loads(Path(book_path).read_text())
        return ({s["ticker"]: s.get("funnel") for s in b.get("stocks") or []}, list((b.get("funnel_gate") or {}).get("armed_names") or []),
                "the trigger book")
    money_of, money_src = money_close(es["session"], data_path)
    funnels = {tk: layers_funnel(r, aic, money_of) for tk, r in rows.items()}
    # the close's Trigger hold the book reads too (tier.static_holds): a cross at the buy level itself 4+ daily ranges above the EMA 50
    cand = [tk for tk, f in funnels.items() if f["able_to_go"]]
    pb = TC.panel_bars(cand, es["session"])
    for tk in cand:
        sr = TC.stretch_ref(pb.get(tk), rows[tk]) or {}
        lv = rows[tk].get("pivot")
        if sr.get("range") and lv and (lv - sr["ema50"]) / sr["range"] >= TC.STRETCH_RANGES:
            funnels[tk]["able_to_go"] = False
            funnels[tk]["holds"].append(["trigger", f"a cross at {lv:.2f} would be {(lv - sr['ema50']) / sr['range']:.1f} daily ranges above the EMA 50 (limit 4, PB 979)"])
    return funnels, sorted(tk for tk, f in funnels.items() if f["able_to_go"]), money_src


def run(work: Path, session: str, es_path: str, ex_path: str, aic_path: str | None, book_path: str | None = None,
        data_path: str | None = None) -> dict:
    es = json.loads(Path(es_path).read_text())
    rows = {r["ticker"]: r for r in es["rows"]}
    aic = json.loads(Path(aic_path).read_text()) if aic_path and Path(aic_path).exists() else None
    funnels, extra, money_src = funnels_of(es, aic, book_path, data_path)
    nl = night(es_path, ex_path, extra)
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
                s = TC.judge(s, funnels.get(e["ticker"]), None)
                s["at"] = TC.sgt_iso(t)
                s["check_ny"] = t.strftime("%H:%M")
                s["funnel_source"] = "the trigger book" if book_path else "the replay's funnel (no book that night)"
                sigs.append(s)
                seen.add(s["id"])
        t += timedelta(minutes=5)
    last = max((b_["date"] for bs in allbars.values() for b_ in bs if str(b_.get("date", "")).startswith(session)), default=None)
    out = {"session": session, "list_session": nl["session"], "list_count": nl["count"], "parts": nl.get("parts"),
           "able_to_go": extra, "money_source": money_src, "names": [e["ticker"] for e in nl["names"]],
           "no_bars": sorted(tk for tk, b in allbars.items() if not b), "last_bar": last,
           "checks": checks, "signals": sigs, "rule": TC.RULE,
           "pushed": sum(1 for x in sigs if x["pushed"]), "digest": sum(1 for x in sigs if x["digest"]),
           "logged": sum(1 for x in sigs if not x["pushed"] and not x["digest"]),
           "weather": "context only (PM ruled 19 Dec: the Weather never blocks)"}
    (work / f"signals_{session}.json").write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    cmd, work, session = sys.argv[1], Path(sys.argv[2]), sys.argv[3]
    work.mkdir(parents=True, exist_ok=True)
    if cmd == "fetch":   # fetch WORK SESSION ES EX [AIC] [BOOK|-] [DATA]: the able-to-GO names are on the list too
        es_ = json.loads(Path(sys.argv[4]).read_text())
        aic_ = json.loads(Path(sys.argv[6]).read_text()) if len(sys.argv) > 6 and Path(sys.argv[6]).exists() else None
        _, ex_, _ = funnels_of(es_, aic_, sys.argv[7] if len(sys.argv) > 7 and sys.argv[7] != "-" else None, sys.argv[8] if len(sys.argv) > 8 else None)
        nl = night(sys.argv[4], sys.argv[5], ex_)
        fetch(work, session, [e["ticker"] for e in nl["names"]])
        print(f"fetched {nl['count']} names for {session}")
    elif cmd == "run":
        bk = sys.argv[7] if len(sys.argv) > 7 and sys.argv[7] != "-" else None
        dp = sys.argv[8] if len(sys.argv) > 8 else None
        o = run(work, session, sys.argv[4], sys.argv[5], sys.argv[6] if len(sys.argv) > 6 else None, bk, dp)
        go = [s for s in o["signals"] if s["go"]]
        print(f"{session}: list of the {o['list_session']} close ({o['list_count']} names: {len(o['parts'][TC.PART_MB])} Momentum Breakout READY, "
              f"{len(o['parts'][TC.PART_GO])} also able to GO), {o['checks']} checks, {len(o['signals'])} signals: {o['pushed']} GO pushed, "
              f"{o['digest']} held in the digest, {o['logged']} logged; last bar {o['last_bar']}")
