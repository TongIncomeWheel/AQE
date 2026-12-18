"""Moving-average set-ups for the Entry Scanner's layer 5 (PM decision via the conductor, 4 Dec 2026: ONE Entry Scanner;
the weekly-lines work is folded into the funnel as set-up types, not a separate panel).

Three set-up types, graded like the archived set-ups (status TRIGGERED / READY / WATCH, a buy point, a stop, a checklist with
its own volume test), so they pass through the same layers (groups, leader, catalyst, entry and risk) as the others:

1. Lines bunched: the 10, 21 and 30-week lines within 1.5% of each other (and, separately, the daily 10, 20 and 50-day lines
   within 1.5%). Buy point: a close above the top of the bunch; stop: the bottom of the bunch.
   TRIGGERED = closed above the top today (yesterday at or under it); READY = within 2% under the top; WATCH = further under.
   Already above the top before today = past the buy point (not live).
2. Crossing soon (PROJECTED crosses only, PM 4 Dec): the 10-week line under the 21- or 30-week line by less than 1%, the gap
   closing, and both lines' last 4-week slopes projecting a cross within 3 weeks. Buy point: a close above that slower line;
   stop: the lowest low of the last two weekly bars. TRIGGERED = closed above the slower line today; READY = cross projected
   within 1 week; WATCH = within 3 weeks. An ACTUAL cross (up or down) in the last 2 weekly bars is not a set-up: it is a badge
   on the stock ("10-week just crossed above the 30-week (this week)").
3. Undercut and rally on a weekly line: an undercut-and-rally set-up whose undercut low is within 1% of the 10, 21 or 30-week
   line, or dipped under it and closed back above. Buy point: the undercut-and-rally's own; stop: that weekly line.

Lines: 10-week and 30-week are simple averages of weekly closes, the 21-week is exponential; weeks end Friday and the forming
week counts with its latest close. Daily lines are simple averages. Readings only: no odds, no decisions, no size.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

def weekly(df: pd.DataFrame) -> pd.DataFrame:
    """Daily bars -> weekly bars ending Friday (the last one may be a partial week), with the three weekly lines."""
    g = df.set_index("date")
    w = pd.DataFrame({"o": g["open"].resample("W-FRI").first(), "h": g["high"].resample("W-FRI").max(),
                      "l": g["low"].resample("W-FRI").min(), "c": g["close"].resample("W-FRI").last(),
                      "v": g["volume"].resample("W-FRI").sum(), "last": g.index.to_series().resample("W-FRI").last()}).dropna(subset=["c"])
    c = w["c"].astype(float)
    w["10w"] = c.rolling(10).mean()
    w["21w"] = c.ewm(span=21, adjust=False, min_periods=21).mean()
    w["30w"] = c.rolling(30).mean()
    return w


def _r2(s):
    return [None if x is None or (isinstance(x, float) and not np.isfinite(x)) or pd.isna(x) else round(float(x), 2) for x in s]


def week_chart(w: pd.DataFrame) -> dict:
    g = w.tail(WEEK_BARS)
    # compact (the page fills the dates in between and draws no volume): first and last date only
    return {"tf": "W", "d": [str(pd.Timestamp(g["last"].iloc[0]).date()), str(pd.Timestamp(g["last"].iloc[-1]).date())],
            "o": _r2(g["o"]), "h": _r2(g["h"]), "l": _r2(g["l"]), "c": _r2(g["c"]),
            "s20": _r2(g["10w"]), "s50": _r2(g["21w"]), "s200": _r2(g["30w"])}


def day_chart(df: pd.DataFrame) -> dict:
    g = df.tail(DAY_BARS)
    c = df["close"].astype(float)
    return {"tf": "D", "d": [str(pd.Timestamp(g["date"].iloc[0]).date()), str(pd.Timestamp(g["date"].iloc[-1]).date())],
            "o": _r2(g["open"]), "h": _r2(g["high"]), "l": _r2(g["low"]), "c": _r2(g["close"]),
            "s20": _r2(c.rolling(10).mean().tail(DAY_BARS)), "s50": _r2(c.rolling(20).mean().tail(DAY_BARS)),
            "s200": _r2(c.rolling(50).mean().tail(DAY_BARS))}




NEAR_PCT = 1.0        # undercut low within 1% of a weekly line
BUNCH_PCT = 1.5       # lines within 1.5% of each other (PM 4 Dec)
READY_PCT = 2.0       # within 2% under the buy point = ready
CROSS_GAP_PCT = 1.0   # 10-week under the other line by less than 1%
CROSS_WEEKS = 3       # projected to cross within 3 weeks
CROSS_BARS = 2        # actual up-crosses in the last 2 weekly bars
SLOPE_WEEKS = 4       # slope over the last 4 weekly bars
BUNCH_VOL = 1.5       # trigger-day volume at least 1.5x its 50-day average
WEEK_BARS = 40
DAY_BARS = 60
LINES = {"10w": "10-week", "21w": "21-week", "30w": "30-week"}
RULES = {"near_pct": NEAR_PCT, "bunch_pct": BUNCH_PCT, "ready_pct": READY_PCT, "cross_gap_pct": CROSS_GAP_PCT,
         "cross_weeks": CROSS_WEEKS, "cross_bars": CROSS_BARS, "slope_weeks": SLOPE_WEEKS, "bunch_vol": BUNCH_VOL,
         "method": "10-week and 30-week lines are simple averages of weekly closes; the 21-week line is exponential. "
                   "Weeks end on Friday; the current week is still forming and counts with its latest close. "
                   "Daily lines (10, 20, 50-day) are simple averages."}
FAMILIES = ("Lines bunched", "Crossing soon", "UnR on a weekly line")
ENTRY_RULES = {
    "Lines bunched": {"trigger": "a close above the top of the bunched lines", "volume": f"volume at least {BUNCH_VOL:g} times its 50-day average on the trigger day",
                      "stop": "the bottom of the bunched lines"},
    "Crossing soon": {"trigger": "a close above the 21- or 30-week line the 10-week is about to cross",
                      "volume": f"volume at least {BUNCH_VOL:g} times its 50-day average on the trigger day", "stop": "the lowest low of the last two weekly bars"},
    "UnR on a weekly line": {"trigger": "the undercut-and-rally's own reclaim", "volume": "volume above the day before on the reclaim day (his volume expansion)",
                             "stop": "the weekly line the undercut sat on"},
}
VOL_RULE = {"Lines bunched": "Volume on the break", "Crossing soon": "Volume on the break", "UnR on a weekly line": "Volume expansion on the reclaim day"}
STOP_LIMITS = {"Lines bunched": 1.0, "Crossing soon": 1.0, "UnR on a weekly line": 1.0}   # no-buy: stop more than one daily range away (PB 985)
PATTERNS = {
    "Lines bunched": f"Lines bunched: the 10, 21 and 30-week lines (or the 10, 20 and 50-day lines) within {BUNCH_PCT:g}% of each other, "
                     "a coil in the trend. Buy point: a close above the top line; stop: the bottom line.",
    "Crossing soon": f"Crossing soon: the 10-week line within {CROSS_GAP_PCT:g}% under the 21- or 30-week line and closing in "
                     f"(their {SLOPE_WEEKS}-week slopes meet within {CROSS_WEEKS} weeks): a cross still to come. Buy point: a close above "
                     "the slower line; stop: the lowest low of the last two weeks. A cross that has already happened shows as a badge instead.",
    "UnR on a weekly line": f"Undercut and rally on a weekly line: the undercut low sits within {NEAR_PCT:g}% of the 10, 21 or 30-week line "
                            "(or dipped under it and closed back above). Buy point: the undercut and rally's own; stop: that weekly line.",
}


def _spread(vals):
    v = [float(x) for x in vals if x is not None and np.isfinite(x)]
    if len(v) < 3 or min(v) <= 0:
        return None
    return (max(v) / min(v) - 1) * 100


def _chk(rule, ok, value=None):
    return {"rule": rule, "result": "PASS" if ok is True else "FAIL" if ok is False else "NOT_YET", "value": value}


def _bunch(tf, lines, C, V, tag):
    """One 'Lines bunched' grade (tf 'weekly' or 'daily') or None."""
    sp = _spread(lines.values())
    if sp is None or sp > BUNCH_PCT:
        return None
    top, bot = max(lines.values()), min(lines.values())
    close, prev = float(C[-1]), float(C[-2])
    if close > top and prev <= top:
        st = "TRIGGERED"
    elif close > top:
        st = "PAST_PIVOT"
    elif close >= top * (1 - READY_PCT / 100):
        st = "READY"
    else:
        st = "WATCH"
    v50 = float(np.mean(V[-51:-1])) if len(V) > 51 else None
    vx = float(V[-1]) / v50 if v50 else None
    vol_ok = (vx is not None and vx >= BUNCH_VOL) if st == "TRIGGERED" else None
    names = " / ".join(lines)
    return {"setup": f"Lines bunched ({tf}: {names})", "family": "Lines bunched", "status": st, "pivot": round(top, 2), "stop": round(bot, 2),
            "checks": [_chk(f"Lines within {BUNCH_PCT:g}% of each other", True, f"{sp:.2f}%"),
                       _chk("Close above the top line (the buy point)", close > top if st != "WATCH" else None, f"close {close:.2f}, top {top:.2f}"),
                       _chk(f"Volume on the break: at least {BUNCH_VOL:g}x its 50-day average", vol_ok, None if vx is None else f"{vx:.1f}x")],
            "note": f"The {tf} lines sit within {sp:.2f}% of each other ({bot:.2f} to {top:.2f}).",
            "ma": {"kind": "bunch", "tf": tag, "spread": round(sp, 2), "top": round(top, 2), "bottom": round(bot, 2),
                   "lines": {k: round(v, 2) for k, v in lines.items()}}}


def ma_grades(df: pd.DataFrame, unr: dict | None) -> tuple[list[dict], dict | None, list[str]]:
    """All moving-average grades for one stock (df: daily bars up to the session, oldest first).
    unr: the stock's live undercut-and-rally grade, if any.
    -> (grades, charts {wchart, dchart} or None, badges: the 10-week's actual crosses in the last 2 weekly bars)."""
    if len(df) < 160:
        return [], None, []
    w = weekly(df)
    if len(w) < 32 or not np.isfinite(w["30w"].iloc[-1]):
        return [], None, []
    C, V, L = (df[k].to_numpy(float) for k in ("close", "volume", "low"))
    close = float(C[-1])
    lw = {k: float(w[k].iloc[-1]) for k in LINES}
    out, want_d = [], False

    # 1 lines bunched: weekly, then daily
    g = _bunch("weekly", {"10-week": lw["10w"], "21-week": lw["21w"], "30-week": lw["30w"]}, C, V, "W")
    if g:
        out.append(g)
    ld = {"10-day": float(np.mean(C[-10:])), "20-day": float(np.mean(C[-20:])), "50-day": float(np.mean(C[-50:]))}
    g = _bunch("daily", ld, C, V, "D")
    if g:
        out.append(g)
        want_d = True

    # 2 crossing soon = PROJECTED crosses only (PM 4 Dec); an actual cross in the last 2 weekly bars is a badge, not a set-up
    best, badges = None, []
    for other in ("21w", "30w"):
        a, b = w["10w"].to_numpy(float), w[other].to_numpy(float)
        if len(a) < SLOPE_WEEKS + 2 or not (np.isfinite(a[-1]) and np.isfinite(b[-1])):
            continue
        diff = a - b
        crossed = False
        for back in range(CROSS_BARS):
            j = len(diff) - 1 - back
            if np.isfinite(diff[j - 1]) and np.isfinite(diff[j]) and (diff[j - 1] <= 0 < diff[j] or diff[j - 1] >= 0 > diff[j]):
                up = diff[j] > 0
                badges.append(f"10-week just crossed {'above' if up else 'below'} the {LINES[other]} "
                              f"({'this week' if back == 0 else 'last week'})")
                crossed = True
                break
        if crossed or diff[-1] >= 0:
            continue
        gap = -diff[-1] / b[-1] * 100
        sa = (a[-1] - a[-1 - SLOPE_WEEKS]) / SLOPE_WEEKS
        sb = (b[-1] - b[-1 - SLOPE_WEEKS]) / SLOPE_WEEKS
        closing = sa - sb
        if not (gap < CROSS_GAP_PCT and closing > 0):
            continue
        weeks = float(-diff[-1] / closing)
        if weeks > CROSS_WEEKS:
            continue
        if best is None or weeks < best[1]:
            best = (other, weeks, gap)
    if best:
        other, weeks, gap = best
        line = float(w[other].iloc[-1])
        close, prev = float(C[-1]), float(C[-2])
        st = "TRIGGERED" if close > line >= prev else ("READY" if weeks <= 1 else "WATCH")
        stop = float(np.nanmin(w["l"].to_numpy(float)[-2:]))
        v50 = float(np.mean(V[-51:-1])) if len(V) > 51 else None
        vx = float(V[-1]) / v50 if v50 else None
        vol_ok = (vx is not None and vx >= BUNCH_VOL) if st == "TRIGGERED" else None
        word = (f"the 10-week line is {gap:.2f}% under the {LINES[other]} line and closing; at the last {SLOPE_WEEKS} weeks' pace "
                f"they cross in about {weeks:.1f} week{'s' if round(weeks, 1) != 1 else ''}")
        out.append({"setup": f"Crossing soon (10-week and {LINES[other]})", "family": "Crossing soon", "status": st,
                    "pivot": round(line, 2), "stop": round(stop, 2),
                    "checks": [_chk(f"10-week within {CROSS_GAP_PCT:g}% under the {LINES[other]} and closing within {CROSS_WEEKS} weeks", True, word),
                               _chk(f"Close above the {LINES[other]} line (the buy point)", close > line if st == "TRIGGERED" else None, f"close {close:.2f}, line {line:.2f}"),
                               _chk(f"Volume on the break: at least {BUNCH_VOL:g}x its 50-day average", vol_ok, None if vx is None else f"{vx:.1f}x")],
                    "note": word[0].upper() + word[1:] + ".",
                    "ma": {"kind": "cross", "tf": "W", "with": other, "gap_pct": round(gap, 2), "weeks_to_cross": round(weeks, 1),
                           "lines": {"10-week": round(lw["10w"], 2), LINES[other]: round(line, 2)}}})

    # 3 undercut and rally on a weekly line
    if unr and unr.get("stop"):
        low = float(unr["stop"])
        tail = df.tail(15)
        lows = tail["low"].to_numpy(float)
        at = np.where(np.abs(lows - low) < 0.006)[0]
        i = int(at[-1]) if len(at) else int(np.argmin(lows))
        ldate = pd.Timestamp(tail["date"].iloc[i])
        wk = w[w.index >= ldate].iloc[0] if (w.index >= ldate).any() else w.iloc[-1]
        hit = None
        for k in LINES:
            ma = float(wk[k])
            if not np.isfinite(ma) or ma <= 0:
                continue
            pct = (low / ma - 1) * 100
            how = "near" if abs(pct) <= NEAR_PCT else "reclaimed" if (low < ma and close > ma) else None
            if how and (hit is None or abs(pct) < abs(hit[2])):
                hit = (k, ma, pct, how)
        if hit:
            k, ma, pct, how = hit
            word = (f"its undercut low {low:.2f} ({ldate:%a %d %b}) is {abs(pct):.2f}% {'above' if pct >= 0 else 'below'} the {LINES[k]} line ({ma:.2f}): "
                    + ("within 1% of it" if how == "near" else "it dipped under the line and closed back above"))
            out.append({"setup": f"UnR on the {LINES[k]} line", "family": "UnR on a weekly line", "status": unr["status"],
                        "pivot": unr.get("pivot"), "stop": round(ma, 2), "checks": list(unr.get("checks") or []) +
                        [_chk(f"Undercut low within {NEAR_PCT:g}% of a weekly line, or reclaimed", True, f"{LINES[k]} {pct:+.2f}%")],
                        "note": word[0].upper() + word[1:] + ".",
                        "ma": {"kind": "unr", "tf": "W", "line": k, "ma": round(ma, 2), "pct": round(pct, 2), "how": how,
                               "low": round(low, 2), "low_date": str(ldate.date())}})
    if not out:
        return [], None, badges
    ch = {"wchart": week_chart(w)}
    if want_d:
        ch["dchart"] = day_chart(df)
    return out, ch, badges
