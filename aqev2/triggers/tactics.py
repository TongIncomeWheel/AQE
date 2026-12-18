"""THE NIGHT LIST AND HIS 5-MINUTE TACTICS (19 Dec 2026, conductor phase 2; PM rulings 19 Dec 00:38 SGT: news is out; notify on every signal,
no time-of-day filter). Every rule cites his text (PB = his Playbook v2, by line; MB = the Model Book add form); a measurement his text does not fix
is labelled "ours".

THE NIGHT LIST (built by book.py at the close, `book["night_list"]`): the names whose set-up he would write a trigger for the night before
(PB 22, 220, 994): every Execution List name (Momentum Breakout READY), and every Entry Scanner name whose Momentum Breakout reads WATCH or
broke out in the last 10 sessions (PAST_PIVOT), or whose best set-up is an Undercut and rally, that clears the strong-group and leader layers;
and every name the trigger book reads able to GO at the close (the arm's list), so no armed name goes unwatched by the tactics (desk default).
Each name carries:
  break levels   the base top or the flag trendline (PB 407, 478: "The buy line is the trendline drawn across the flag highs"); yesterday's high
                 (PB 658, a cell of his Execution Table)
  support levels yesterday's low (PB 650), the gap (PB 411, 519: the lower edge of the latest unfilled up-gap in 20 sessions: ours), the swing
                 low (PB 411, 519: the latest 2-bar pivot low: ours), the EMA 9 and the EMA 21 (PB 548, 585); only levels under the close
  the daily range (Wilder ATR 14, the house formula: his text does not fix it), the EMA 50 and the 50-day average volume

THE TACTICS (read by the monitor on each 5-minute check, from the first finished bar 09:30-09:35 New York through the close; no time filter):
  break               a 5-minute high crosses a break level (PB 420: "Price breaks above the high ..."); the price is the level (or the open
                      when it opened above it, said so)
  undercut-reclaim    the day's low went under a support level and a 5-minute candle closes back above it AND above VWAP (PB 517-536:
                      "I buy the take-back, not the dip"; "A 5-minute candle closes back above VWAP ... A close, not a touch", PB 526-527).
                      VWAP = the regular session's 5-minute bars so far (typical price x volume / volume)
  The stop is the day's low so far (PB 419-428, 901). The 620 MACD and the 30-minute pivot (PB 425-430) are not built.
  Flags, never a withhold: the stop more than one daily range away (PB 985), which is the same reading as the price 100% of a range above the
  day's low (PB 388). Holds (PB 979, kept): the entry price 4+ daily ranges above the EMA 50 (our reading of his chart: his only 50-day line is
  the EMA 50, PB 387), or more than 5% past the buy line. Volume is REPORTED only: his text gates on it (20% of a normal day by 09:35, 40% by
  10:00: PB 345, 654).
Every signal is ONE push (id sig-<ticker>-<session>-<tactic>-<level>), carrying the tactic, the level, the stop, the stop's distance in % and in
daily ranges, and the time. AQE makes no decision and sets no size."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
SGT = ZoneInfo("Asia/Singapore")
STOP_RANGES = 1.0        # PB 985: skip if the stop is more than one daily range away (a FLAG here, PM 19 Dec)
STRETCH_RANGES = 4.0     # PB 979: 4+ daily ranges above the 50-day
PAST_LINE_PCT = 5.0      # PB 979: more than 5% past the buy point
VOL_GATE = ((5, 20.0), (30, 40.0))   # PB 345, 654: 20% of a normal day by 09:35, 40% by 10:00 (minutes after 09:30) - reported only
GAP_LOOKBACK = 20        # ours: the gap is the latest unfilled up-gap in the last 20 sessions
PAST_PIVOT_SESSIONS = 10   # the grader reads a crossed line PAST_PIVOT for 10 sessions
RULE = ("Night list: every Execution List name, and every Entry Scanner name with a Momentum Breakout forming (WATCH) or broken out in the "
        "last 10 sessions, or an Undercut and rally set-up, in a strong group and a leader; and every name the trigger book reads able to GO at "
        "the close (so the tactics watch every armed name). Levels: the base top or flag trendline and "
        "yesterday's high (break, PB 407, 478, 658); yesterday's low, the gap, the swing low, the EMA 9 and 21 (support, PB 411, 519, 548). "
        "Tactics on 5-minute bars from 09:30 to the close: a break of a break level; a close back above a support it undercut and above VWAP "
        "(PB 517-536). Stop: the day's low so far (PB 901). Every signal is pushed; a stop over one daily range is a flag (PB 985).")


def _f(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _r(x, d=2):
    return None if x is None else round(x, d)


def ema(vals: list, n: int) -> float | None:
    if len(vals) < n:
        return None
    k, e = 2.0 / (n + 1), vals[0]
    for v in vals[1:]:
        e = v * k + e * (1 - k)
    return e


def atr(rows: list, n: int = 14) -> float | None:
    """Wilder ATR, the house formula (daily_scan/setups._atr)."""
    if len(rows) < n:
        return None
    tr = []
    for i, r in enumerate(rows):
        pc = rows[i - 1]["c"] if i else r["c"]
        tr.append(max(r["h"] - r["l"], abs(r["h"] - pc), abs(r["l"] - pc)))
    a = sum(tr[:n]) / n
    for x in tr[n:]:
        a = (a * (n - 1) + x) / n
    return a


def levels(rows: list) -> dict | None:
    """rows = daily bars [{d, o, h, l, c, v}] oldest first, up to the night's close. -> the night levels of one name."""
    rows = [r for r in rows if all(_f(r.get(k)) is not None for k in ("h", "l", "c"))]
    if len(rows) < 25:
        return None
    y = rows[-1]
    c0 = y["c"]
    closes = [r["c"] for r in rows]
    sup = [{"name": "yesterday's low", "level": y["l"], "cite": "PB 650"}]
    for i in range(len(rows) - 1, max(0, len(rows) - 1 - GAP_LOOKBACK), -1):
        if rows[i]["l"] > rows[i - 1]["h"] and min(r["l"] for r in rows[i:]) > rows[i - 1]["h"]:
            sup.append({"name": f"the gap of {rows[i]['d'][5:]}", "level": rows[i - 1]["h"], "cite": "PB 411, 519; the gap's lower edge: ours"})
            break
    for i in range(len(rows) - 3, 1, -1):
        lo = rows[i]["l"]
        if lo < rows[i - 1]["l"] and lo < rows[i - 2]["l"] and lo < rows[i + 1]["l"] and lo < rows[i + 2]["l"]:
            sup.append({"name": f"the swing low of {rows[i]['d'][5:]}", "level": lo, "cite": "PB 411, 519; a 2-bar pivot low: ours"})
            break
    for n in (9, 21):
        e = ema(closes, n)
        if e is not None:
            sup.append({"name": f"the EMA {n}", "level": e, "cite": "PB 548, 585"})
    sup = [dict(s, level=round(s["level"], 2)) for s in sup if s["level"] < c0]
    vols = [_f(r.get("v")) or 0.0 for r in rows[-50:]]
    return {"session": y["d"], "close": round(c0, 2), "yh": round(y["h"], 2), "yl": round(y["l"], 2), "yc": round(c0, 2),
            "supports": sup, "atr": _r(atr(rows)), "ema50": _r(ema(closes, 50)), "avg_vol": round(sum(vols) / len(vols)) if vols else None}


def night_entry(tk: str, rows: list, es_row: dict | None, on_list: bool) -> dict | None:
    """One name on the night list: its break levels (the Momentum Breakout line, the base top, yesterday's high) and its support levels."""
    lv = levels(rows)
    if lv is None:
        return None
    r = es_row or {}
    mb = r.get("momentum_breakout") or {}
    brk = []
    if mb.get("status") in ("READY", "WATCH") and _f(mb.get("pivot")):
        brk.append({"name": "the flag trendline", "level": round(float(mb["pivot"]), 2), "cite": "PB 478"})
    if _f(mb.get("top_of_base")) and (not brk or abs(float(mb["top_of_base"]) - brk[0]["level"]) > 0.005) and mb.get("status") in ("READY", "WATCH"):
        brk.append({"name": "the base top", "level": round(float(mb["top_of_base"]), 2), "cite": "PB 407"})
    brk.append({"name": "yesterday's high", "level": lv["yh"], "cite": "PB 658"})
    rng = _f(mb.get("atr")) or lv["atr"]
    return {"ticker": tk, "name": r.get("name"), "sector": r.get("sector"), "session": lv["session"], "close": lv["close"],
            "setup": ("Momentum breakout " + mb["status"]) if mb.get("status") else r.get("setup"), "on_execution_list": on_list,
            "line": brk[0]["level"] if brk and brk[0]["name"] != "yesterday's high" else None,
            "breaks": brk, "supports": lv["supports"], "yc": lv["yc"], "range": _r(rng), "ema50": lv["ema50"], "avg_vol": lv["avg_vol"],
            "layers": {k: bool((r.get("layers", {}).get(k) or {}).get("ok")) for k in ("groups", "leader")},
            "no_buy": list(r.get("no_buy") or [])}


def stretch_ref(rows: list, es_row: dict | None) -> dict | None:
    """{ema50, range} for the stretch at a cross (PB 979, 986: read at the entry, on the EMA 50 of his charts, PB 387): the same range the
    night list uses (the Momentum Breakout's daily range, else the Wilder ATR 14)."""
    if not rows or len(rows) < 50:
        return None
    e = ema([r["c"] for r in rows], 50)
    rng = _f(((es_row or {}).get("momentum_breakout") or {}).get("atr")) or atr(rows)
    return {"ema50": round(e, 4), "range": round(rng, 4), "session": rows[-1]["d"], "limit": STRETCH_RANGES} if e and rng else None


def wanted(r: dict) -> bool:
    """Is an Entry Scanner row on the night list (besides the Execution List)?"""
    mb = r.get("momentum_breakout") or {}
    lay = r.get("layers") or {}
    if not all((lay.get(k) or {}).get("ok") for k in ("groups", "leader")):
        return False
    if mb.get("status") in ("READY", "WATCH"):
        return True
    if mb.get("status") == "PAST_PIVOT":
        return True
    return str(r.get("setup") or "").startswith("Undercut and rally")


def night_tickers(es_doc: dict | None, exec_doc: dict | None, extra=()) -> tuple[list, list]:
    """-> (every night-list ticker, the Execution List's tickers). `extra` = the names the book reads able to GO at the close."""
    if not es_doc:
        return list(dict.fromkeys(extra)), []
    rows = {r["ticker"]: r for r in es_doc.get("rows") or []}
    ex = [n["ticker"] for n in (exec_doc or {}).get("names") or []] if (exec_doc or {}).get("session") == es_doc.get("session") else []
    return list(dict.fromkeys(ex + sorted(t for t, r in rows.items() if wanted(r)) + sorted(extra))), ex


def panel_bars(tickers, session: str, panel_path=None, n: int = 260) -> dict:
    """{ticker: daily bars [{d, o, h, l, c, v}] up to and including `session`} from the AQEv2 price file ({} when it is not on this machine)."""
    from pathlib import Path
    path = Path(panel_path) if panel_path else Path(__file__).resolve().parents[1] / "data" / "panel_daily.parquet"
    tickers = sorted(set(t for t in tickers if t))
    if not tickers or not session or not path.exists():
        return {}
    import pandas as pd
    df = pd.read_parquet(path, columns=["date", "ticker", "open", "high", "low", "close", "volume"], filters=[("ticker", "in", tickers)])
    df = df[df["date"] <= pd.Timestamp(session)].sort_values(["ticker", "date"])
    out = {}
    for t, g in df.groupby("ticker"):
        g = g.tail(n)
        out[t] = [{"d": str(d)[:10], "o": float(o), "h": float(h), "l": float(lo), "c": float(c), "v": float(v)}
                  for d, o, h, lo, c, v in zip(g["date"], g["open"], g["high"], g["low"], g["close"], g["volume"])]
    return out


def night_list(es_doc: dict | None, exec_doc: dict | None, bars_of, extra=()) -> dict:
    """-> the `night_list` block. bars_of(ticker) -> daily bars [{d, o, h, l, c, v}] up to the night's close. `extra` = able to GO at the close."""
    if not es_doc or es_doc.get("status") not in ("OK", "PARTIAL"):
        return {"status": "MISSING", "reason": "the Entry Scanner file is not on the desk, so there is no night list", "names": [], "rule": RULE}
    rows = {r["ticker"]: r for r in es_doc.get("rows") or []}
    want, ex = night_tickers(es_doc, exec_doc, extra)
    names, missing = [], []
    for tk in want:
        e = night_entry(tk, bars_of(tk) or [], rows.get(tk), tk in ex)
        if e is None:
            missing.append(tk)
        else:
            r = rows.get(tk)
            e["listed_for"] = ("the Execution List" if tk in ex else "an Entry Scanner set-up in a strong group and a leader" if r and wanted(r)
                               else "able to GO at the close (the trigger book's funnel)")
            names.append(e)
    out = {"status": "OK" if not missing else "PARTIAL", "reason": None if not missing else f"no daily bars to draw levels for {', '.join(missing)}",
           "session": es_doc.get("session"), "rule": RULE, "count": len(names), "execution_list": ex, "names": names}
    if not exec_doc or exec_doc.get("session") != es_doc.get("session"):
        out["status"] = "PARTIAL"
        out["reason"] = "; ".join(x for x in (out["reason"], "the Execution List is not from the same close, so it is not on the night list") if x)
    return out


# ---------------------------------------------------------------- the 5-minute read
def bars_regular(rows, session: str, now_ts: float | None = None) -> list:
    """FMP historical-chart/5min rows -> the session's FINISHED regular-hours bars, oldest first: [{t (NY), o, h, l, c, v}]."""
    out = []
    for r in rows or []:
        try:
            t = datetime.strptime(str(r["date"]), "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY)
        except (KeyError, ValueError, TypeError):
            continue
        if t.date().isoformat() != session or (t.hour, t.minute) < (9, 30) or t.hour >= 16:
            continue
        if now_ts is not None and (t + timedelta(minutes=5)).timestamp() > now_ts:
            continue
        vals = [_f(r.get(k)) for k in ("open", "high", "low", "close")]
        if None in vals:
            continue
        out.append({"t": t, "o": vals[0], "h": vals[1], "l": vals[2], "c": vals[3], "v": _f(r.get("volume")) or 0.0})
    out.sort(key=lambda b: b["t"])
    return out


def _vol_line(vol: float, avg: float | None, mins: int) -> dict:
    if not avg:
        return {"pct_of_day": None, "text": "volume: no 50-day average in hand (reported only)"}
    pct = vol / avg * 100
    gate = next((g for m, g in VOL_GATE if mins <= m), None)
    return {"pct_of_day": round(pct, 1), "text": f"{pct:.0f}% of a normal day's volume by now" + (
        f" (his text gates at {gate:.0f}% by {'09:35' if gate == 20.0 else '10:00'}, PB 345, 654: reported only)" if gate else
        " (his gate is read by 10:00, PB 345: reported only)")}


PREVIEW_RE = re.compile(r"daily ranges stretched above its 50-day|% past the buy point \d")


def is_preview(text: str) -> bool:
    """The Entry Scanner's night stretch and "past the buy point" no-buys: read at the close, they are a PREVIEW for a tactic signal and a
    level cross (coordinator 19 Dec, PB 986: the stretch is run "before the order exists, not after the fill"); the check at the entry decides."""
    return bool(PREVIEW_RE.search(str(text or "")))


def read(entry: dict, bars: list, session: str, seen: set | None = None) -> list:
    """The signals a night-list name gives on the session's finished regular bars, oldest first. `seen` = ids already pushed (not repeated).
    The push price is the close of the LAST finished bar (what the PM can get when the push goes out); the stop is the day's low through it.
    A break whose candle closed back under the level is pushed held ("closed back under"), and a later re-cross is a new signal (id ...-2)."""
    seen = set(seen or ())
    out = []
    if not bars:
        return out
    tk, rng = entry["ticker"], entry.get("range")
    lvl_b = list(entry.get("breaks") or [])
    sup = list(entry.get("supports") or [])
    if bars[0]["o"] > (entry.get("yc") or 1e18):   # today's opening gap: its lower edge is yesterday's close (PB 519 "a gap"; the edge: ours)
        sup.append({"name": "today's opening gap (yesterday's close)", "level": entry["yc"], "cite": "PB 519; the gap's edge: ours"})
    now = bars[-1]["c"]                         # the push price
    stop = min(x["l"] for x in bars)            # the day's low so far, at the push
    pv = vv = 0.0
    undercut = set()
    fired = set()                               # reclaims: once per level
    armed = {lv["level"]: 1 for lv in lvl_b}    # breaks: the attempt number that is armed (0 = done: a break that held its level)
    for i, b in enumerate(bars):
        pv += (b["h"] + b["l"] + b["c"]) / 3 * b["v"]
        vv += b["v"]
        vwap = pv / vv if vv else b["c"]
        vol_day = vv
        mins = int((b["t"] + timedelta(minutes=5) - b["t"].replace(hour=9, minute=30)).total_seconds() // 60)
        hits = []
        for lv in lvl_b:
            n = armed.get(lv["level"]) or 0
            if n and b["h"] > lv["level"]:
                opened = b["o"] > lv["level"] and (i == 0 or bars[i - 1]["c"] <= lv["level"])
                hits.append(("break", lv, b["o"] if opened else lv["level"], ("opened above it" if opened else None), n))
                armed[lv["level"]] = n + 1 if b["c"] < lv["level"] else 0   # closed back under: a later re-cross is a new signal
        for s_ in sup:
            if b["l"] < s_["level"]:
                undercut.add(s_["level"])
            key = ("reclaim", s_["level"])
            if key in fired or s_["level"] not in undercut:
                continue
            if b["c"] > s_["level"] and b["c"] > vwap:
                hits.append(("undercut-reclaim", s_, b["c"], None, 1))
                fired.add(key)
        for tactic, lv, px, note, n in hits:
            sid = f"sig-{tk}-{session}-{tactic}-{lv['level']:.2f}" + (f"-{n}" if n > 1 else "")
            if sid in seen:
                continue
            pct = (now - stop) / now * 100 if now else None
            rr = (now - stop) / rng if rng else None   # PB 388 reads the price against the day's low: measured at the push price
            flags, holds = [], []
            if rr is not None and rr > STOP_RANGES:
                flags.append(f"stop {rr:.1f} ranges away: wider than his one-range rule (PB 985; at 100% of a range above the day's low he skips, PB 388)")
            if now < lv["level"]:   # a break (or a take-back) the price is back under at the push is not a break (bug fix, 19 Dec)
                holds.append(f"closed back under {lv['level']:.2f}")
            if stop >= now:
                holds.append("no room for a stop under the price")
            word = "the break" if tactic == "break" else "the take-back"
            st = None
            if entry.get("ema50") and rng:   # the stretch at the signal's own price and at the push price; the push price decides (PB 979, 986)
                st = {"at_signal": round((px - entry["ema50"]) / rng, 2), "now": round((now - entry["ema50"]) / rng, 2), "word": word}
                if st["now"] >= STRETCH_RANGES:
                    holds.append(f"stretched {st['now']:.1f} daily ranges above the EMA 50 now ({st['at_signal']:.1f} at {word}; at {now:.2f}; limit 4, "
                                 "PB 979; the EMA 50 is our reading of his chart)")
            if entry.get("line") and now > entry["line"] * (1 + PAST_LINE_PCT / 100):
                holds.append(f"{(now / entry['line'] - 1) * 100:.1f}% past the buy line {entry['line']:.2f} (at {now:.2f}; limit 5%, PB 979)")
            bar_end = b["t"] + timedelta(minutes=5)
            out.append({"id": sid, "kind": "signal", "ticker": tk, "tactic": tactic, "level": lv["level"], "level_name": lv["name"],
                        "level_cite": lv.get("cite"), "attempt": n, "price": round(px, 2), "price_now": round(now, 2), "stop": round(stop, 2),
                        "stop_pct": _r(pct, 1), "stop_ranges": _r(rr), "stretch": st,
                        "bar": b["t"].strftime("%H:%M"), "bar_end_iso": bar_end.isoformat(timespec="minutes"), "vwap": round(vwap, 2),
                        "note": note, "flags": flags, "holds": holds, "volume": _vol_line(vol_day, entry.get("avg_vol"), mins),
                        "setup": entry.get("setup"), "on_execution_list": entry.get("on_execution_list")})
    return out


def text(sig: dict) -> str:
    """The push: ONE line under 200 characters."""
    tac = {"break": "break", "undercut-reclaim": "reclaim"}.get(sig["tactic"], sig["tactic"])
    pn = sig.get("price_now")
    head = (f"{sig['ticker']} {tac} {sig['level_name']} {sig['level']:.2f} at {sig['bar_end_iso'][11:16]} ET: {sig['price']:.2f}"
            + (f", now {pn:.2f}" if pn is not None and abs(pn - sig["price"]) >= 0.005 else ""))
    stop = f", stop {sig['stop']:.2f}" + (f" ({sig['stop_pct']:.1f}%, {sig['stop_ranges']:.2f} ranges)" if sig.get("stop_ranges") is not None
                                           else f" ({sig['stop_pct']:.1f}%)" if sig.get("stop_pct") is not None else "")
    wide = "; wider than 1 range" if sig.get("flags") else ""
    st = sig.get("stretch") or {}
    two = (st.get("at_signal") is not None and st.get("now") is not None
           and (st["at_signal"] >= STRETCH_RANGES) != (st["now"] >= STRETCH_RANGES))   # the two prices disagree on the 4-range limit
    stx = f"; stretch {st['at_signal']:.1f} at {'the break' if sig['tactic'] == 'break' else 'the take-back'}, {st['now']:.1f} now" if two else ""
    hw = sig.get("held_word") or "see the line"
    if two and hw.startswith("trigger (stretched"):
        hw = "trigger (stretched)"   # the two numbers are already in the line
    tail = ". " + ("GO" if sig.get("go") else f"Held: {hw}")
    for t in (head + stop + wide + stx + tail, head + stop + stx + tail, head + stop + wide + tail, head + stop + tail):
        if len(t) < 200:
            return t
    return (head + stop + tail)[:199]


STAGE_WORD = {"data": "Data", "weather": "Weather", "money": "Money", "setup": "Set-up", "committee": "Committee", "trigger": "Trigger"}


def judge(sig: dict, funnel: dict | None, weather_line: str | None = None) -> dict:
    """The funnel at the signal (item F): the close's stages (data, money, set-up, committee) and their holds, with the TACTIC as the Trigger
    stage (its live holds: stretched or past the line). The close's trigger-stage holds are about the set-up's own buy point and stop, which the
    tactic replaces. -> sig with go, stopped_at, held_word, line, text."""
    rows = []
    hd: dict = {}
    preview = []
    for k, x in (funnel or {}).get("holds") or []:
        if k == "setup" and is_preview(x):   # the night stretch / past the buy point: a preview; the check at the Trigger stage decides
            preview.append(re.sub(r"^blocked:\s*", "", str(x)))
            continue
        hd.setdefault(k, []).append(x)
    preview += [x for x in (funnel or {}).get("preview") or [] if x not in preview]
    st = {x["stage"]: x for x in (funnel or {}).get("stages") or []}
    if not funnel:
        rows.append(("data", False, "Data: the name is not in the trigger book, so its funnel was not read"))
    elif "data" in st:
        rows.append(("data", False, st["data"]["line"]))
    wl = (weather_line or "read on the Monitor").strip()
    rows.append(("weather", True, "Weather: " + (wl[len("Weather:"):].strip() if wl.startswith("Weather:") else wl) + " (narrows, never blocks: FUNNEL.md row 1)"))
    for k in ("money", "setup", "committee"):
        if k in st:
            rows.append((k, bool(st[k]["ok"]) and k not in hd, st[k]["line"] + ("; held: " + "; ".join(hd[k]) if k in hd else "")))
    stl = sig.get("stretch") or {}
    trig = (f"Trigger: {sig['tactic'].replace('-', ' and ')} on {sig['level_name']} {sig['level']:.2f} ({sig.get('level_cite')}) in the "
            f"{sig['bar']} candle: {sig['price']:.2f}" + (f", {sig['price_now']:.2f} at the candle's close (the push)" if sig.get("price_now") is not None
            and abs(sig["price_now"] - sig["price"]) >= 0.005 else "") + f"; stop {sig['stop']:.2f}, the day's low ({sig['stop_pct']}%, "
            f"{sig['stop_ranges']} daily ranges from the push price)"
            + (f"; {sig['note']}" if sig.get("note") else "") + (f"; flag: {'; '.join(sig['flags'])}" if sig["flags"] else "")
            + (f"; stretch above the EMA 50: {stl['at_signal']:.1f} daily ranges at {stl.get('word') or 'the signal'}, {stl['now']:.1f} at the push "
               "(the push price decides; limit 4, PB 979)" if stl.get("now") is not None else "")
            + (f"; at the close, a preview: {'; '.join(preview)}" if preview else "")
            + f"; {sig['volume']['text']}" + (f"; held: {'; '.join(sig['holds'])}" if sig["holds"] else ""))
    rows.append(("trigger", not sig["holds"], trig))
    stop = next((k for k, ok, _ in rows if not ok), None)
    head = "GO: every stage passes." if stop is None else f"Stopped at {STAGE_WORD[stop]}."
    i = next((n for n, (k, _, _) in enumerate(rows) if k == stop), len(rows))
    keep = [x for n, (_, ok, x) in enumerate(rows) if n <= i or ok]
    also = [x for n, (_, ok, x) in enumerate(rows) if n > i and not ok]
    hw = None
    if stop is not None:
        why = next(x for k, ok, x in rows if k == stop)
        hw = STAGE_WORD[stop].lower()
        if stop == "trigger" and sig["holds"]:
            hw += f" ({_short(sig['holds'][0])})"
        elif stop in hd:
            hw += f" ({_short(hd[stop][0])})"
        if stop == "money" and "gate" in why:
            hw = "money (RS gate)"
    out = dict(sig, go=stop is None, stopped_at=stop, held_word=hw, line=head + " " + " · ".join(keep), also=also, preview=preview)
    out["text"] = text(out)
    return out


def _short(x: str, n: int = 56) -> str:
    """A hold reason cut to a few words for the push (the full reason stays on the line)."""
    x = re.sub(r"^blocked:\s*", "", str(x)).split(" (")[0].split(";")[0].strip()
    if len(x) <= n:
        return x
    return x[:n].rsplit(" ", 1)[0]


def sgt_iso(now: datetime) -> str:
    return now.astimezone(SGT).isoformat(timespec="minutes")
