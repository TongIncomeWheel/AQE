"""AQEv2 Playbook: six questions before any buy, as a funnel over the whole stock list (PM, 1 Dec 2026).

    1 Weather      is the market paying for buys?                 the one Weather reading (dist/data.json weather_one)
    2 Groups       is the money in its sector or theme?           sector strength + leading theme baskets (playbook._context)
    3 Scan         is it on today's AQEv2 scan?                   the Daily Scan, Main or Watch list
    4 Pattern      is it forming an entry pattern?                the Entry Scanner (tight coil / VCP, high tight flag,
                                                                  undercut and rally, episodic pivot: triggered, ready or
                                                                  forming) or a completed weekly chart pattern / breakout
    5 Entry        is there a trigger and a stop that fits?       pattern pivot and stop, or the scan's entry rule
                                                                  (next open, stop 1.2 daily ranges); risk 8% or less,
                                                                  no more than 5% past the pivot
    6 Risk         any reason not to buy?                         earnings within 7 days, a parabolic or failed-leader
                                                                  warning, a broken price floor, a possible buyout
                                                                  (price pinned after a big gap)

PM 1 Dec 2026: every name on today's scan shows how many of the six gates it clears (not hard gates); the shortlist
is the names that clear all six. The risk question is reasons not to buy; shares at 1R are arithmetic on the PM's
own $620, never a size. Readings and levels only: AQEv2 makes no decision and sets no size; shares at 1R are arithmetic
on the PM's own 1R. Weather rule: Risk on = cleared for all; Neutral = "be choosy, only the best setups", so it is
cleared only by names whose entry pattern is ready or triggered today, or that sit on the Daily Scan's Main list
(its highest-odds ranks); Risk off = cleared by none. A name with no setup levels and no Daily Scan plan gets the
desk's standard entry: buy at the next open, stop 1.2 daily ranges (14-day average) under it.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
AQ = HERE.parent
DIST = AQ / "dist"
MAX_RISK_PCT = 8.0          # stop no wider than 8% of the entry (the desk's earlier stop ceiling)
MAX_PAST_PIVOT_PCT = 5.0    # no more than 5% above the buy point (the desk's earlier "extended" line)
EARN_DAYS = 7               # earnings inside the next 7 calendar days = a reason to wait
STOP_ATR = 1.2              # the scan's stop: 1.2 daily ranges (the Daily Scan playbook)
GATES = [("weather", "Weather", "Is the market paying for buys?"),
         ("groups", "Sector and theme", "Is the money flowing into its sector or theme?"),
         ("lists", "AQEv2 scan", "Is it on today's AQEv2 scan (Main or Watch)?"),
         ("pattern", "Entry pattern", "Is it forming a recognisable entry pattern?"),
         ("entry", "Entry", "Is there a trigger, and a stop that fits?"),
         ("risk", "Risk", "Is there any reason not to buy?")]


def _load(name):
    try:
        return json.loads((DIST / name).read_text(encoding="utf-8")), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{name} not read: {type(exc).__name__}"


def _r(x, nd=2):
    return None if x is None else round(float(x), nd)


def build(mb: dict, uni: dict, earn: dict, session: str, one_r: float | None, atr: dict | None = None) -> dict:
    import playbook as PB  # same sector and theme reading as the Daily Scan's playbook view
    data, derr = _load("data.json")
    scan, serr = _load("scan.json")
    cs, cerr = _load("chart_scans.json")
    sect, themes, one_r_j = PB._context()
    one_r = one_r or one_r_j
    wo = (data or {}).get("weather_one") or {}
    word = wo.get("word")
    inputs = {"weather": {"status": "OK" if word else "UNAVAILABLE", "reason": None if word else (derr or "Weather not read")},
              "daily_scan": {"status": "OK" if scan else "UNAVAILABLE", "reason": serr},
              "chart_scans": {"status": "OK" if cs else "UNAVAILABLE", "reason": cerr},
              "sectors": {"status": "OK" if sect else "UNAVAILABLE", "reason": None if sect else "sector readings missing (dist/data.json)"}}

    # ---- per-stock evidence
    scan_rows = {r["ticker"]: r for r in (scan or {}).get("rows") or []}
    plans = {p["ticker"]: p for p in ((scan or {}).get("playbook") or {}).get("plans") or []}
    cs_hits, cs_risk = {}, {}
    for s in (cs or {}).get("scans") or []:
        for h in s.get("hits") or []:
            if s.get("family") == "Risk":
                cs_risk.setdefault(h["ticker"], []).append(s["title"])
            else:
                cs_hits.setdefault(h["ticker"], []).append({"title": s["title"], "family": s.get("family"),
                                                            "status": h.get("status"), "verdict": s.get("verdict")})
    setups = {}
    for g in mb.get("setups") or []:
        setups.setdefault(g["ticker"], []).append(g)
    best_order = {"TRIGGERED": 0, "READY": 1, "WATCH": 2, "PAST_PIVOT": 3}
    for v in setups.values():
        v.sort(key=lambda g: (best_order[g["status"]], g.get("risk_pct") or 99))
    risks = mb.get("risks") or {}
    today = date.fromisoformat(session)
    pool = set(scan_rows)  # PM 1 Dec: the Playbook works on the names on today's AQEv2 scan

    rows = []
    for t in pool:
        info = uni.get(t) or {}
        etf = info.get("gics_etf")
        s = sect.get(etf) or {}
        ts = themes.get(t) or []
        lead = [x["name"] for x in ts if x["leading"]]
        sr, best = scan_rows.get(t), (setups.get(t) or [None])[0]
        gates = {}
        # 2 groups
        g2 = s.get("word") == "Strong" or bool(lead)
        why = []
        if s.get("word"):
            why.append(f"{s.get('name')} sector {s['word'].lower()}")
        why.append(f"in leading theme{'s' if len(lead) > 1 else ''} {', '.join(lead)}" if lead else "in no leading theme")
        gates["groups"] = {"ok": g2, "why": "; ".join(why)}
        # 3 lists
        gates["lists"] = {"ok": bool(sr), "why": (f"{sr['list']} list, rank {sr['rank']} ({sr['setup']}): "
                                                   f"{sr.get('rise15')}% chance of +15%, {sr.get('drop10')}% chance of -10% within 20 sessions")
                          if sr else "not on today's scan"}
        # 4 pattern
        pat_ok, pat_why = False, []
        if best:
            pat_ok = best["status"] in ("TRIGGERED", "READY", "WATCH")
            pat_why.append(f"{best['setup']}: {best['words'].lower()}")
        cs_pat = [h for h in cs_hits.get(t, []) if h["family"] in ("Pattern", "Breakout", "Pullback")
                  and h.get("status") != "forming"]
        if cs_pat:
            pat_ok = True
            pat_why.append(", ".join(h["title"] for h in cs_pat))
        forming = [h["title"] for h in cs_hits.get(t, []) if h.get("status") == "forming"]
        if forming:
            pat_why.append("forming: " + ", ".join(forming))
        gates["pattern"] = {"ok": pat_ok, "why": "; ".join(pat_why) or "no entry pattern on the chart"}
        # 5 entry: levels from the best entry pattern, else the scan's next-open rule
        entry = stop = None
        src = None
        close = (best or {}).get("close") or (sr or {}).get("close")
        if best and best["status"] in ("TRIGGERED", "READY", "WATCH") and best.get("pivot") and best.get("stop"):
            entry, stop, src = max(best["pivot"], close or 0), best["stop"], f"{best['family']} pivot"
        elif t in plans and plans[t].get("one_r_per_share"):
            p = plans[t]
            entry, stop, src = p["signal_close"], p["stop_if_open_at_close"], "next open (Daily Scan rule)"
        elif (atr or {}).get(t):
            a, cl = atr[t]
            close = close or cl
            entry, stop, src = cl, cl - STOP_ATR * a, "next open, stop 1.2 daily ranges"
        if entry and stop and entry > stop:
            risk = (entry - stop) / entry * 100
            past = (close / best["pivot"] - 1) * 100 if best and best.get("pivot") and close else None
            ok = risk <= MAX_RISK_PCT and (past is None or past <= MAX_PAST_PIVOT_PCT) and \
                (not best or best["status"] != "PAST_PIVOT")
            why = (f"{src}: buy {entry:.2f}, stop {stop:.2f}, risk {risk:.1f}%"
                   + (f", {past:.1f}% past the pivot" if past is not None and past > 0 else ""))
            if risk > MAX_RISK_PCT:
                why += f" (stop wider than {MAX_RISK_PCT:.0f}%)"
            gates["entry"] = {"ok": ok, "why": why}
        else:
            risk = None
            gates["entry"] = {"ok": False, "why": "no trigger level yet"
                              + (": the setup is past its buy point" if best and best["status"] == "PAST_PIVOT" else "")}
        # 6 risk
        flags = []
        nxt = sorted(d for d in (earn.get(t) or []) if date.fromisoformat(d) > today)
        if nxt and (date.fromisoformat(nxt[0]) - today).days <= EARN_DAYS:
            flags.append(f"earnings on {date.fromisoformat(nxt[0]):%a %d %b}")
        for w in risks.get(t, []):
            flags.append(f"{w['setup'].lower()} ({w['words'].lower()})")
        for x in cs_risk.get(t, []):
            flags.append(x.lower())
        gates["risk"] = {"ok": not flags, "why": "; ".join(flags) or "no earnings within 7 days, no warning, no broken floor, no sign of a buyout"}
        # 1 weather (market-wide; Neutral counts only for a ready pattern)
        ready = bool(best and best["status"] in ("TRIGGERED", "READY")) or (sr or {}).get("list") == "Main"
        if word == "RISK ON":
            gates["weather"] = {"ok": True, "why": "Risk on"}
        elif word == "NEUTRAL":
            gates["weather"] = {"ok": ready, "why": "Neutral: only the best setups" + (" (this one is ready, or on the Daily Scan Main list)" if ready else " (no setup ready and not on the Daily Scan Main list)")}
        else:
            gates["weather"] = {"ok": False, "why": "Risk off" if word else "Weather not read"}
        n = sum(1 for k, *_ in GATES if gates[k]["ok"])
        failed = [lbl for k, lbl, _ in GATES if not gates[k]["ok"]]
        # the pattern shown is the one that clears gate 4: an entry pattern on the chart, else a chart-scan pattern, else what is forming
        shown = (best if best and best["status"] in ("TRIGGERED", "READY", "WATCH") else
                 {"setup": cs_pat[0]["title"]} if cs_pat else best or {})
        shares = int(one_r // (entry - stop)) if one_r and entry and stop and entry > stop else None
        rows.append({"ticker": t, "name": info.get("name"), "sector": info.get("gics_sector_name"),
                     "industry": info.get("industry"), "close": _r(close), "cleared": n, "gates": gates,
                     "failed": failed, "setup": shown.get("setup"), "setup_status": shown.get("status"),
                     "entry": _r(entry), "stop": _r(stop), "risk_pct": _r(risk, 1), "shares_at_1r": shares,
                     "daily_scan": (sr or {}).get("list"), "chart_scans": [h["title"] for h in cs_hits.get(t, [])]})
    rows.sort(key=lambda r: (-r["cleared"], r["risk_pct"] if r["risk_pct"] is not None else 99, r["ticker"]))

    # ---- the funnel: gates 2-6 in order over the whole list, then the Weather
    graded = len(uni)
    steps = [{"label": "Stocks in the list", "count": graded}]
    alive = [r for r in rows]
    names_in_groups = sum(1 for t, v in uni.items()
                          if (sect.get(v.get("gics_etf")) or {}).get("word") == "Strong"
                          or any(x["leading"] for x in themes.get(t) or []))
    steps.append({"label": "In a strong sector or a leading theme", "count": names_in_groups})
    alive = [r for r in alive if r["gates"]["groups"]["ok"] and r["gates"]["lists"]["ok"]]
    steps.append({"label": "...and on today's AQEv2 scan", "count": len(alive)})
    for k, lbl in (("pattern", "...with an entry pattern (one of the four, or a weekly chart pattern)"), ("entry", "...with a trigger and a stop that fits"),
                   ("risk", "...and no reason not to buy")):
        alive = [r for r in alive if r["gates"][k]["ok"]]
        steps.append({"label": lbl, "count": len(alive)})
    five = len(alive)
    alive = [r for r in alive if r["gates"]["weather"]["ok"]]
    steps.append({"label": f"...that the Weather allows ({(word or 'not read').title()})", "count": len(alive)})
    short = [r["ticker"] for r in rows if r["cleared"] == 6]
    near = [r for r in rows if r["cleared"] == 5]
    wl = {"RISK ON": "Risk on: the market is paying for buys",
          "NEUTRAL": "Neutral: be choosy, only setups that are ready count",
          "RISK OFF": "Risk off: no new buys clear the first gate"}.get(word, "Weather not read")
    if short:
        head = (f"{len(short)} stock{'s clear' if len(short) > 1 else ' clears'} all six questions today: "
                f"{', '.join(short)}. ")
    else:
        head = "No stock clears all six questions today. "
    if near:
        held = {}
        for r in near:
            held.setdefault(r["failed"][0], []).append(r["ticker"])
        head += ("One question short: " + "; ".join(f"{', '.join(v)} (held back by {k.lower()})" for k, v in held.items()) + ". ")
    head += (f"The Weather reads {(word or 'not read').title()} ({wo.get('passed', '?')} of {wo.get('known', '?')} market "
             f"signals good){': only setups at the buy point, or on the scan Main list, count' if word == 'NEUTRAL' else ''}.")
    layers = []
    for k, lbl, ask in GATES:
        c = sum(1 for r in rows if r["gates"][k]["ok"])
        ans = wl if k == "weather" else f"{c:,} of the {len(rows):,} names on today's scan clear it"
        layers.append({"key": k, "name": lbl, "asks": ask, "answer": ans})
    missing = [k for k, v in inputs.items() if v["status"] != "OK"]
    return {"status": "PARTIAL" if missing else "OK",
            "reason": "; ".join(f"{k}: {inputs[k]['reason']}" for k in missing) or None,
            "session": session, "headline": head, "weather": {"word": word, "line": wl, "passed": wo.get("passed"),
                                                              "known": wo.get("known"), "headline": wo.get("headline")},
            "layers": layers, "funnel": steps, "shortlist": short, "rows": rows, "one_r_usd": one_r,
            "inputs": inputs, "gates": [{"key": k, "name": n, "asks": a} for k, n, a in GATES],
            "rules": {"max_risk_pct": MAX_RISK_PCT, "max_past_pivot_pct": MAX_PAST_PIVOT_PCT, "earnings_days": EARN_DAYS},
            "note": ("The funnel counts in order (each line keeps only the names that passed the lines above); the six "
                     "question boxes count each question on its own over all names on today's scan. Every name on today's scan shows how many of the six questions it clears; the shortlist is the names "
                     "that clear all six. Strength of sector and theme is shown as the PM asked; over 3 years it did "
                     "not improve the Daily Scan set-ups on its own. Shares at 1R are arithmetic on your own "
                     f"${(one_r or 0):,.0f}, not a size.")}
