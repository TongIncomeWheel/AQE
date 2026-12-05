"""AQEv2 Playbook: the entry overlay on the AQEv2 scan (PM, 30 Nov 2026).

The scan says WHICH stocks and what their set-up has done. The playbook says HOW to enter and WHERE each stock
stands: entry rules, levels, the set-up check after the signal, and whether its sector and themes are strong or
weak. Readings and levels only. The one piece of arithmetic is on the PM's own 1R ($620, aegis_fund.md).

Entry rules (all measured by the AQE Backtest and Scoring Review, 2022-2026, daily bars):
  1. Buy at the next open. No confirmation trigger beat it: waiting for an up day, a strong close or a
     reclaim paid 1-15% more and lowered the odds.
  2. The opening gap is the tell. An open 2% or more ABOVE the signal close made the 10% drop 6-12 points more
     likely (skip it); an open 1% or more BELOW it improved both odds.
  3. Optional limit: a resting buy 1 daily range (ATR) below the signal close, for 5 days, gave better odds per
     trade but filled only 30-45% of the time and missed the fastest winners.
  4. Stop = 1.2 daily ranges (ATR) below entry: the PM's 1R.
  5. Set-up check: no close above the signal day's high within 5 sessions = the set-up has probably failed
     (Retrace Ready 33/69, Flush Ready 42/65 on that subset). Not yet tested as an exit rule.
Sector and theme strength is a VIEW: over 3 years a leading sector did not improve these set-ups (desk research,
daily_scan/pack/backdrop_odds.json era), so it never moves a name; it shows where the stock sits.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
AQ = HERE.parent
DATA = AQ / "dist" / "data.json"
ARCH = HERE / "archive"
GAP_SKIP, GAP_GOOD, STOP_ATR, LIMIT_ATR, CHECK_DAYS = 0.02, 0.01, 1.2, 1.0, 5

RULES = [
    "Buy at the next open. Nothing that waits for a sign of strength has beaten it; waiting paid 1-15% more for worse odds.",
    "Skip it if it opens 2% or more above the signal close: that gap made the 10% drop 6 to 12 points more likely.",
    "An open 1% or more below the signal close is the better entry: both odds improved.",
    "Optional: a resting limit 1 daily range below the signal close, for 5 days. Better odds per fill, but it fills 30-45% of the time and misses the fastest winners.",
    "Stop 1.2 daily ranges below your entry: your 1R.",
    "Set-up check: if it has not closed above the signal day's high within 5 sessions, the set-up has probably failed.",
]


def _r(x, nd=2):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), nd)


def _context():
    try:
        d = json.loads(DATA.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}, {}, None
    sect = {}
    for r in ((d.get("brief") or {}).get("sectors") or {}).get("rows") or []:
        a, st = r.get("assessment"), r.get("stage")
        strong = bool((r.get("strength") or {}).get("strong"))   # the desk's ONE strong-sector test (market_v2.sector_funnel)
        word = ("Strong" if strong else
                "Weak" if a == "WEAK" or st == "Falling trend" else "Mixed")
        a50 = (r.get("breadth") or {}).get("above_50")
        sect[r["etf"]] = {"name": r["name"], "word": word, "breadth": a, "stage": st, "above_50": a50,
                          "plain": f"{r['name']}: {('%.0f%%' % a50) if a50 is not None else '–'} of its stocks above the 50-day, "
                                   f"{(st or 'stage not read').lower()}"}
    themes = {}
    for b in ((d.get("themes") or {}).get("baskets") or []):
        for t in b.get("members") or []:
            themes.setdefault(t, []).append({"name": b.get("display_name") or b.get("name"),
                                             "bullish": bool(b.get("bullish")), "leading": bool(b.get("leading"))})
    one_r = (d.get("journal") or {}).get("one_r_usd")
    return sect, themes, one_r


def _theme_word(ts):
    if not ts:
        return "No theme", "not in any of the 96 theme baskets"
    lead = [t["name"] for t in ts if t["leading"]]
    on = [t["name"] for t in ts if t["bullish"]]
    if lead:
        return "Strong", f"in {len(lead)} leading theme{'s' if len(lead) > 1 else ''}: {', '.join(lead)}"
    if on:
        return "Mixed", f"in {len(on)} theme{'s' if len(on) > 1 else ''} trending up, none leading: {', '.join(on)}"
    return "Weak", f"its theme{'s are' if len(ts) > 1 else ' is'} trending down: {', '.join(t['name'] for t in ts)}"


def _open_signals(bars: pd.DataFrame, session: str) -> list:
    """Main-list names from the last 5 archived scans before today: where each stands on the set-up check."""
    files = sorted(f for f in ARCH.glob("*.json") if f.stem < session)[-CHECK_DAYS:]
    out, seen = [], set()
    for f in reversed(files):  # newest signal first; one row per ticker
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        for r in doc.get("rows") or []:
            if r.get("list") != "Main" or r["ticker"] in seen:
                continue
            seen.add(r["ticker"])
            b = bars[bars["ticker"] == r["ticker"]].set_index("date").sort_index()
            sig = pd.Timestamp(f.stem)
            if sig not in b.index:
                continue
            hi, cl, atr = float(b.loc[sig, "high"]), float(b.loc[sig, "close"]), (r.get("atr_pct") or 0) / 100 * float(b.loc[sig, "close"])
            after = b[b.index > sig].head(CHECK_DAYS)
            n = len(after)
            if n == 0:
                continue
            nxt_open = float(after["open"].iloc[0])
            gap = nxt_open / cl - 1
            above = after[after["close"] > hi]
            last = float(after["close"].iloc[-1])
            stop = nxt_open - STOP_ATR * atr
            if (after["low"] <= stop).any():
                state, why = "Stopped", f"traded through the 1R stop ({stop:.2f}, 1.2 daily ranges under the {nxt_open:.2f} open)"
            elif len(above):
                state, why = "Confirmed", f"closed above the signal-day high ({hi:.2f}) on {above.index[0]:%a %d %b}"
            elif n >= CHECK_DAYS:
                state, why = "Failed", f"no close above the signal-day high ({hi:.2f}) in 5 sessions"
            else:
                state, why = "Waiting", f"needs a close above {hi:.2f} within {CHECK_DAYS - n} more session{'s' if CHECK_DAYS - n != 1 else ''}"
            skipped = gap >= GAP_SKIP
            if skipped:  # the rules say skip it: show what happened after, as information, never as a trade
                why = f"not taken: opened {gap * 100:.1f}% above the signal close. Had it been bought: {state.lower()}, {why}"
                state = "Skipped"
            out.append({"ticker": r["ticker"], "signal": f.stem, "setup": r.get("setup"), "rank": r.get("rank"),
                        "signal_close": _r(cl), "signal_high": _r(hi), "next_open": _r(nxt_open), "gap_pct": _r(gap * 100, 1),
                        "gap_read": "skip (opened 2%+ higher)" if gap >= GAP_SKIP else "better entry (opened 1%+ lower)" if gap <= -GAP_GOOD else "normal open",
                        "last_close": _r(last), "from_open_pct": _r((last / nxt_open - 1) * 100, 1), "sessions": n,
                        "state": state, "why": why})
    order = {"Waiting": 0, "Confirmed": 1, "Failed": 2, "Stopped": 3, "Skipped": 4}
    return sorted(out, key=lambda x: (order[x["state"]], x["rank"] or 99))


def _history(rows: list, session: str) -> dict:
    """Each name on today's scan: its list and rank on each of the last 5 archived scans, and what changed.
    PM 30 Nov: the lookback matters most for Watch names (how long a name has been building, and whether it is
    moving up the ladder towards the Main list)."""
    files = sorted(f for f in ARCH.glob("*.json") if f.stem < session)[-CHECK_DAYS:]
    past = []
    for f in files:
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
            past.append((f.stem, {r["ticker"]: (r.get("rank"), r.get("list")) for r in d.get("rows") or []}))
        except Exception:  # noqa: BLE001
            continue
    out = {}
    for r in rows:
        t, rk, ls = r["ticker"], r["rank"], r["list"]
        path = [{"date": d, "rank": (m.get(t) or (None, None))[0], "list": (m.get(t) or (None, None))[1]} for d, m in past]
        path.append({"date": session, "rank": rk, "list": ls})
        seen = [p for p in path[:-1] if p["rank"] is not None]
        days = 1  # consecutive scans on the list, ending today
        for p in reversed(path[:-1]):
            if p["rank"] is None:
                break
            days += 1
        streak = 1  # consecutive scans at the same list AND rank, ending today
        for p in reversed(path[:-1]):
            if (p["rank"], p["list"]) != (rk, ls):
                break
            streak += 1
        was_main = [p["date"] for p in path[:-1] if p["list"] == "Main"] if ls == "Watch" else []
        if not seen:
            change, word = "new", "New today"
        else:
            prev = seen[-1]
            if prev["list"] == "Watch" and ls == "Main":
                change, word = "promoted", f"Moved up to the Main list (was Watch rank {prev['rank']})"
            elif prev["list"] == "Main" and ls == "Watch":
                change, word = "demoted", f"Dropped to the Watch list (was Main rank {prev['rank']})"
            elif rk < prev["rank"]:
                change, word = "up", f"Moved up from rank {prev['rank']}"
            elif rk > prev["rank"]:
                change, word = "down", f"Moved down from rank {prev['rank']}"
            else:
                change, word = "same", (f"Same rank {streak} scan{'s' if streak != 1 else ''}"
                                        + (f" (on the scan {days})" if days > streak else ""))
            if path[-2]["rank"] is None:
                word += " (back after a gap)"
            if was_main and change != "demoted":
                word += f"; was on the Main list on {pd.Timestamp(was_main[-1]):%a %d %b}"
        out[t] = {"path": path, "change": change, "change_read": word, "scans_running": days, "same_rank_streak": streak}
    return out


def build(rows: list, bars: pd.DataFrame, session: str) -> dict:
    sect, themes, one_r = _context()
    if not sect:
        return {"status": "UNAVAILABLE", "reason": "sector readings missing (dist/data.json): run the full build first"}
    day = bars[bars["date"] == pd.Timestamp(session)].set_index("ticker")
    plans = []
    for r in rows:
        t = r["ticker"]
        if t not in day.index:
            continue
        cl, hi = float(day.loc[t, "close"]), float(day.loc[t, "high"])
        atr = (r.get("atr_pct") or 0) / 100 * cl
        one_r_ps = STOP_ATR * atr
        etf = r.get("sector_etf")
        s = sect.get(etf) or {}
        tw, tplain = _theme_word(themes.get(t))
        ir = r.get("industry_rank")
        plans.append({
            "ticker": t, "rank": r["rank"], "list": r["list"], "setup": r["setup"],
            "signal_close": _r(cl), "signal_high": _r(hi), "atr": _r(atr),
            "skip_above": _r(cl * (1 + GAP_SKIP)), "better_below": _r(cl * (1 - GAP_GOOD)),
            "limit": _r(cl - LIMIT_ATR * atr),
            "stop_if_open_at_close": _r(cl - one_r_ps), "one_r_per_share": _r(one_r_ps),
            "shares_at_1r": int(one_r // one_r_ps) if one_r and one_r_ps > 0 else None,
            "plus15": _r(cl * 1.15), "two_r": _r(cl + 2 * one_r_ps),
            "check_by": "a close above %.2f within 5 sessions" % hi,
            "sector": s.get("name") or r.get("sector"), "sector_word": s.get("word", "Not read"), "sector_read": s.get("plain"),
            "theme_word": tw, "theme_read": tplain,
            "industry_read": None if ir is None else (f"its industry ranks in the top {max(1, round((1 - ir) * 100))}% by 6-month return" if ir >= 0.5
                                                     else f"its industry ranks in the bottom {max(1, round(ir * 100))}% by 6-month return"),
            "strength": ("Strong" if s.get("word") == "Strong" and tw == "Strong" else
                         "Weak" if s.get("word") == "Weak" and tw in ("Weak", "No theme") else "Mixed"),
        })
    opened = _open_signals(bars, session)
    hist = _history(rows, session)
    for p in plans:
        p.update(hist.get(p["ticker"]) or {})
    moved_up = [p["ticker"] for p in plans if p.get("change") in ("up", "promoted")]
    n_s = sum(1 for p in plans if p["strength"] == "Strong")
    n_w = sum(1 for p in plans if p["strength"] == "Weak")
    st_s = [v["name"] for v in sect.values() if v["word"] == "Strong"]
    st_w = [v["name"] for v in sect.values() if v["word"] == "Weak"]
    summary = (f"Entry plan for the {sum(1 for p in plans if p['list'] == 'Main')} Main-list names: buy at the next open, skip any that "
               f"open 2% or more higher, stop 1.2 daily ranges under entry. Strong sectors today: {', '.join(st_s) or 'none'}; "
               f"weak: {', '.join(st_w) or 'none'}. {n_s} name{'s' if n_s != 1 else ''} on the scan sit in a strong sector and a "
               f"leading theme; {n_w} in a weak sector with weak themes.")
    if opened:
        c = {k: sum(1 for o in opened if o["state"] == k) for k in ("Waiting", "Confirmed", "Failed", "Stopped", "Skipped")}
        taken = len(opened) - c["Skipped"]
        summary += (f" From the last 5 scans, {len(opened)} signals: the rules skipped {c['Skipped']} that opened 2%+ higher. "
                    f"Of the {taken} taken at the open, {c['Confirmed']} confirmed, {c['Waiting']} are still waiting for their check, "
                    f"{c['Failed']} failed the 5-day check and {c['Stopped']} hit the 1R stop.")
    return {"status": "OK", "session": session, "summary": summary, "rules": RULES, "one_r_usd": one_r,
            "plans": plans, "open_signals": opened, "moved_up": moved_up,
            "sectors": [dict(etf=k, **v) for k, v in sect.items()],
            "strength_rule": ("Sector: strong = passes the desk's strong-sector test (at least half its stocks above the 50-day; "
                              "the sector fund in a rising trend with strength against the S&P 500 rising; top 5 of those on "
                              "breadth); weak = under 30% above the 50-day, or the fund in a falling trend; otherwise mixed. Theme: strong = in a leading theme basket; mixed = "
                              "in a basket trending up; weak = baskets trending down. Overall strong = strong sector AND strong "
                              "theme; weak = weak sector AND weak or no theme."),
            "note": ("A view, not a filter: over 3 years a leading sector did not improve these set-ups, so strength never "
                     "moves a name. Shares at your 1R are arithmetic on your own $%s, not a size." % (f"{one_r:,.0f}" if one_r else "1R")),
            "limits": ["Entry rules are from daily bars; intraday timing (e.g. 15-minute triggers) is untested.",
                       "The 5-day set-up check is a warning, not a tested exit rule.",
                       "Stop and targets are shown from the signal close; recompute from your actual fill."]}
