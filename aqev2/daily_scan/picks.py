"""AQEv2 Top picks: the Daily Scan read through the Market read, Where the money is and the Playbook.

Called by scan.py; writes doc["picks"]. Readings only: no decision, no size (PM rule).

How a pick is chosen (all of it evidence the PM has seen, or desk research saved in daily_scan/pack/):
1. Market read -> backdrop. Breadth across the AQEv2 universe on the scan day sets one of three backdrops
   (washout / mixed / constructive; rules in daily_scan/pack/backdrop_odds.json). Each set-up group's odds move with
   the backdrop. A move is applied to the frozen ladder odds ONLY when it went the same way in every year
   tested; otherwise the ladder odds stand.
2. Playbook -> the bar. A name is a pick when, after step 1, its chance of a 15% rise is higher than its chance
   of a 10% drop (the PM's ordering rule: highest rise, lowest drop). Picks are ordered by that gap, then by
   ladder rank, then by the number of bullish divergences.
3. Where the money is -> context, not ranking. Each pick shows its theme basket and whether it is on the
   EV Finder list. Over the same 3 years a leading industry did not improve these set-ups, so it does not
   move a name up or down.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BACKDROP = HERE / "pack" / "backdrop_odds.json"
DATA = HERE.parent / "dist" / "data.json"
EV = HERE.parent / "dist" / "ev_finder.js"
ARCH = HERE / "archive"
WORD = {"washout": "Washout", "mixed": "Mixed", "constructive": "Constructive"}


def breadth_states(ind: pd.DataFrame, spy: pd.Series) -> pd.DataFrame:
    """Per date: share of stocks above their 40/50-day line, SPY vs its 200-day line, and the backdrop."""
    g = ind.groupby("ticker", sort=False)["close"]
    s40 = g.transform(lambda x: x.rolling(40).mean())
    s50 = g.transform(lambda x: x.rolling(50).mean())
    ok = s50.notna()
    b = pd.DataFrame({"date": ind["date"], "a40": (ind["close"] > s40) & ok, "a50": (ind["close"] > s50) & ok, "ok": ok})
    b = b[b["ok"]].groupby("date").agg(n=("ok", "size"), b40=("a40", "mean"), b50=("a50", "mean"))
    b[["b40", "b50"]] *= 100
    b = b[b["n"] >= 500]
    spy = spy.sort_index()
    b["spy"] = spy.reindex(b.index)
    b["spy200"] = spy.rolling(200).mean().reindex(b.index)
    b["wash_recent"] = b["b50"].rolling(10, min_periods=1).min() < 25
    b["state"] = np.where((b["b40"] < 30) | b["wash_recent"], "washout",
                          np.where((b["spy"] > b["spy200"]) & (b["b50"] >= 50), "constructive", "mixed"))
    return b


def _ev_list() -> dict:
    try:
        t = EV.read_text(encoding="utf-8")
        d = json.loads(t[t.index("=") + 1:].rstrip().rstrip(";"))
        out = {}
        for src, key in (("ours", "AQEv2 run"), ("peer", "peer list")):
            for it in (d.get(src) or {}).get("items") or []:
                out.setdefault(it.get("ticker"), f"{key}: {it.get('label', '').lower()}")
        return out
    except Exception:
        return {}


def _themes() -> dict:
    try:
        d = json.loads(DATA.read_text(encoding="utf-8"))
        out = {}
        for b in (d.get("themes") or {}).get("baskets") or []:
            for t in b.get("members") or []:
                out.setdefault(t, []).append({"name": b.get("display_name") or b.get("name"),
                                              "bullish": bool(b.get("bullish")), "leading": bool(b.get("leading"))})
        return out, (d.get("weather_one") or {}).get("word")
    except Exception:
        return {}, None, None


def _previous(session: str) -> dict:
    """Ticker -> rank on the previous archived scan (only if it is the previous trading session)."""
    files = sorted(f for f in ARCH.glob("*.json") if re.match(r"\d{4}-\d{2}-\d{2}\.json", f.name) and f.stem < session)
    if not files:
        return None
    prev = files[-1].stem
    if np.busday_count(prev, session) > 2:  # the previous trading session (one market holiday allowed)
        return None
    d = json.loads(files[-1].read_text(encoding="utf-8"))
    return {"session": prev, "ranks": {r["ticker"]: r["rank"] for r in d.get("rows", [])}}


def _shift(groups: dict, rank: int, state: str):
    for name, gdat in groups.items():
        if rank in gdat.get("ranks", []):
            s = gdat["by_backdrop"].get(state)
            if s and s["years"] >= 2 and s["years_same_way"] == s["years"]:
                return name, s["rise_shift"], s["drop_shift"], s
            return name, 0, 0, s
    return None, 0, 0, None


def build(rows: list, ind: pd.DataFrame, spy: pd.Series, session: str) -> dict:
    if not BACKDROP.exists():
        return {"status": "UNAVAILABLE", "reason": "Backdrop research file missing (aqev2/daily_scan/pack/backdrop_odds.json): run aqev2/daily_scan/research/backdrop_odds.py"}
    B = json.loads(BACKDROP.read_text(encoding="utf-8"))
    groups = B["groups"]
    br = breadth_states(ind[["ticker", "date", "close"]], spy)
    D = pd.Timestamp(session)
    if D not in br.index:
        return {"status": "UNAVAILABLE", "reason": f"Breadth could not be read for {session}"}
    m = br.loc[D]
    state = m["state"]
    spy_gap = (m["spy"] / m["spy200"] - 1) * 100 if pd.notna(m["spy200"]) else None
    themes, weather_word = _themes()
    ev = _ev_list()
    prev = _previous(session)
    out = []
    for r in rows:
        gname, ds, dd, s = _shift(groups, r["rank"], state)
        rise, drop = r["rise15"] + ds, r["drop10"] + dd
        th = themes.get(r["ticker"]) or []
        rec = {"ticker": r["ticker"], "name": r.get("name"), "rank": r["rank"], "list": r["list"], "setup": r["setup"],
               "industry": r.get("industry"), "close": r.get("close"), "group": gname, "reason": r.get("reason"),
               "ladder_rise15": r["rise15"], "ladder_drop10": r["drop10"], "rise15": rise, "drop10": drop, "gap": rise - drop,
               "best": r.get("best"), "bull_div_count": r.get("bull_div_count"),
               "backdrop_applied": bool(ds or dd),
               "backdrop_read": (f"{gname} set-ups in a {state} market: {s['rise15']}% rise / {s['drop10']}% drop "
                                 f"({s['cases']:,} cases, {s['years_same_way']} of {s['years']} years the same way)") if s else None,
               "themes": th, "ev_finder": ev.get(r["ticker"]),
               "on_scan_before": None if prev is None else prev["ranks"].get(r["ticker"])}
        out.append(rec)
    out.sort(key=lambda x: (-x["gap"], x["rank"], -(x["bull_div_count"] or 0)))
    picks = [x for x in out if x["rise15"] > x["drop10"]]
    nxt = [x for x in out if x["rise15"] <= x["drop10"]][:5]
    # plain-English read of the backdrop
    b40, b50 = round(float(m["b40"])), round(float(m["b50"]))
    spy_txt = (f"SPY is {abs(spy_gap):.1f}% {'above' if spy_gap >= 0 else 'below'} its 200-day line") if spy_gap is not None else "SPY's 200-day line is not available"
    if state == "washout":
        read = (f"{b40}% of stocks are above their 40-day line. This is the backdrop where flushes and retraces "
                f"have worked best and momentum highs and coils worst.")
    elif state == "constructive":
        read = (f"{spy_txt[0].upper() + spy_txt[1:]} and {b50}% of stocks are above their 50-day line. Momentum highs and coils "
                f"get their best backdrop; flushes and retraces hold their ladder odds.")
    else:
        read = (f"{spy_txt[0].upper() + spy_txt[1:]}, {b50}% of stocks are above their 50-day line and {b40}% above their 40-day. "
                f"No washout and no confirmed uptrend. Flushes have done clearly worse in this backdrop.")
    turn = []
    if state != "constructive" and spy_gap is not None:
        turn.append("constructive if SPY closes back above its 200-day line" + (f" ({abs(spy_gap):.1f}% away)" if spy_gap < 0 else "")
                    + (f" with at least 50% of stocks above their 50-day (now {b50}%)" if b50 < 50 else f" while 50%+ of stocks stay above their 50-day (now {b50}%)"))
    if state != "washout":
        turn.append(f"washout if fewer than 30% of stocks are above their 40-day line (now {b40}%)")
    n = len(picks)
    if n == 0:
        summary = (f"No top picks today. In a {state} market none of the {len(rows)} names on the scan has a better chance "
                   f"of a 15% rise than of a 10% drop.")
    else:
        lead = picks[0]
        summary = (f"{n} top pick{'s' if n != 1 else ''} today out of {len(rows)} names on the scan. "
                   f"The best is {lead['ticker']} ({lead['setup']}): {lead['rise15']}% chance of a 15% rise against "
                   f"{lead['drop10']}% chance of a 10% drop within 20 trading days.")
    return {"status": "OK", "reason": None, "session": session, "summary": summary,
            "backdrop": {"state": state, "word": WORD[state], "read": read, "turns": turn, "b40": b40, "b50": b50,
                         "spy_vs_200_pct": None if spy_gap is None else round(spy_gap, 1),
                         "weather_word": weather_word,
                         "rules": B["backdrop_rules"], "window": B["window"], "days": B["days"]},
            "rule": ("A pick is a name on today's scan whose chance of a 15% rise beats its chance of a 10% drop once the "
                     "market backdrop is allowed for. The backdrop moves a set-up's odds only where it went the same way "
                     "in every year tested. Themes and the EV Finder are shown as context; they do not move a name."),
            "picks": picks, "next_in_line": nxt,
            "previous_session": None if prev is None else prev["session"],
            "groups": {k: {"all": v["all"], "now": v["by_backdrop"].get(state)} for k, v in groups.items()},
            "limits": ["The backdrop study covers about 3 years (" + B["window"] + ") on today's stock list, so it is "
                       "flattered a little and rests on fewer years than the ladder.",
                       "The ladder odds are averages for a set-up, not a forecast for one stock.",
                       "Entry is the next open. A gap up of 2% or more at the open has made the 10% drop more likely; "
                       "a lower open has helped."]}
