"""THE EXECUTION LIST AND HIS 5-MINUTE TACTICS (19 Dec 2026, conductor phases 2-4; PM rulings 19 Dec: news is out; notify on every signal, no
time-of-day filter; "One push per stock is not right"; "wtf is a night list"). Every rule cites his text (PB = his Playbook v2, by line; MB =
the Model Book add form); a measurement his text does not fix is labelled "ours".

THE EXECUTION LIST (his own name, PB 22, 220, 658 Execution Table; built by book.py at the close, `book["execution_list"]`): ONE list, the
only one the tactics read and the pushes come from. Two parts:
  1 his Momentum Breakout READY names (daily_scan/execution_list.py; READY but for the stretch at the close is on it too, labelled, a preview)
  2 "also able to GO in the trigger book": every name the trigger book reads able to GO at the close (the arm's list)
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
Every signal is its own signal: one level, one tactic (id sig-<ticker>-<session>-<tactic>-<level>, a re-cross -2, -3), carrying the tactic, the
level, the stop, the stop's distance in % and in daily ranges, and the time. A GO pushes at once; a held signal is never pushed on its own: it
goes in the hourly held digest (PM 19 Dec, "Same as alerts!"; whether the digest is pushed is the PM's call). AQE makes no decision and sets no size."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import stages as SG

NY = ZoneInfo("America/New_York")
SGT = ZoneInfo("Asia/Singapore")
STOP_RANGES = 1.0        # PB 985: skip if the stop is more than one daily range away (a FLAG here, PM 19 Dec)
STRETCH_RANGES = 4.0     # PB 979: 4+ daily ranges above the 50-day
PAST_LINE_PCT = 5.0      # PB 979: more than 5% past the buy point
VOL_GATE = ((5, 20.0), (30, 40.0))   # PB 345, 654: 20% of a normal day by 09:35, 40% by 10:00 (minutes after 09:30) - reported only
GAP_LOOKBACK = 20        # ours: the gap is the latest unfilled up-gap in the last 20 sessions
PAST_PIVOT_SESSIONS = 10   # the grader reads a crossed line PAST_PIVOT for 10 sessions
RULE = ("The Execution List (his, PB 22, 220, 658): his Momentum Breakout READY names, and also every name the trigger book reads able to GO "
        "at the close. Levels: the base top or flag trendline and yesterday's high (break, PB 407, 478, 658); yesterday's low, the gap, the "
        "swing low, the EMA 9 and 21 (support, PB 411, 519, 548). Tactics on 5-minute bars from 09:30 to the close: a break of a break level; "
        "a close back above a support it undercut and above VWAP (PB 517-536). Stop: the day's low so far (PB 901). One signal per level and "
        "tactic. A GO is pushed at once; a held signal goes in the hourly held digest. A stop over one daily range is a flag (PB 985).")
PART_MB = "his Momentum Breakout READY"
PART_GO = "also able to GO in the trigger book"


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


def list_entry(tk: str, rows: list, es_row: dict | None, on_list: bool) -> dict | None:
    """One name on the Execution List: its break levels (the Momentum Breakout line, the base top, yesterday's high) and its support levels."""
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
            "no_buy": [x for x in r.get("no_buy") or [] if not SG.is_weather_hold(x)]}   # the Weather never blocks (PM ruled 19 Dec)


def stretch_ref(rows: list, es_row: dict | None) -> dict | None:
    """{ema50, range} for the stretch at a cross (PB 979, 986: read at the entry, on the EMA 50 of his charts, PB 387): the same range the
    Execution List uses (the Momentum Breakout's daily range, else the Wilder ATR 14)."""
    if not rows or len(rows) < 50:
        return None
    e = ema([r["c"] for r in rows], 50)
    rng = _f(((es_row or {}).get("momentum_breakout") or {}).get("atr")) or atr(rows)
    return {"ema50": round(e, 4), "range": round(rng, 4), "session": rows[-1]["d"], "limit": STRETCH_RANGES} if e and rng else None


def feed_tickers(es_doc: dict | None, exec_doc: dict | None, extra=()) -> tuple[list, list]:
    """-> (every Execution List ticker, part 1: his Momentum Breakout READY names). `extra` = part 2, able to GO in the trigger book."""
    ex = ([n["ticker"] for n in (exec_doc or {}).get("names") or []]
          if es_doc and (exec_doc or {}).get("session") == es_doc.get("session") else [])
    return list(dict.fromkeys(ex + sorted(extra))), ex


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


def execution_feed(es_doc: dict | None, exec_doc: dict | None, bars_of, extra=()) -> dict:
    """-> the trigger book's `execution_list` block: ONE list, two parts (his Momentum Breakout READY names; also able to GO in the trigger
    book). bars_of(ticker) -> daily bars [{d, o, h, l, c, v}] up to the close. `extra` = able to GO at the close."""
    rows = {r["ticker"]: r for r in (es_doc or {}).get("rows") or []}
    want, ex = feed_tickers(es_doc, exec_doc, extra)
    names, missing = [], []
    for tk in want:
        e = list_entry(tk, bars_of(tk) or [], rows.get(tk), tk in ex)
        if e is None:
            missing.append(tk)
            continue
        e["part"] = PART_MB if tk in ex else PART_GO
        e["listed_for"] = e["part"]
        e["push"] = True
        e["push_why"] = "on the Execution List (" + e["part"] + ")"
        names.append(e)
    probs = [x for x in (
        None if es_doc and es_doc.get("status") in ("OK", "PARTIAL") else "the Entry Scanner file is not on the desk, so his Momentum Breakout part is empty",
        None if not es_doc or (exec_doc or {}).get("session") == es_doc.get("session") else
        "his Momentum Breakout list is not from the same close, so that part is empty",
        f"no daily bars to draw levels for {', '.join(missing)}" if missing else None) if x]
    return {"status": "OK" if not probs else ("PARTIAL" if names else "MISSING"), "reason": "; ".join(probs) or None,
            "session": (es_doc or {}).get("session"), "rule": RULE, "count": len(names),
            "parts": {PART_MB: [e["ticker"] for e in names if e["part"] == PART_MB], PART_GO: [e["ticker"] for e in names if e["part"] == PART_GO]},
            "names": names}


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


SHORT_NAME = {"the flag trendline": "the flag line"}


def _nm(name: str) -> str:
    return SHORT_NAME.get(name, name)


def _join(xs: list) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def read(entry: dict, bars: list, session: str, seen: set | None = None) -> list:
    """The signals an Execution List name gives on the session's finished regular bars, oldest first. `seen` = ids already given (not repeated).
    ONE SIGNAL PER LEVEL AND TACTIC (PM 19 Dec: "One push per stock is not right"): id sig-<ticker>-<session>-<tactic>-<level>, a re-cross
    -2, -3. The signal's own price is the level it cleared (a break: the level, or the open when the bar opened above it; a take-back: the
    candle's close, "a close, not a touch", PB 527). The stretch, the stop distance and the 5%-past limit are DECIDED at that price (desk
    reading of PB 986, PM to confirm: "orders wise it's the same"); where the price is at the push is stated, and a limit passed only there is
    a flag. Holds: closed back under the level; no usable stop yet (the day's low is not under the line it crossed: a gap open; the level is
    read again each bar until the low comes under it); no room for a stop; stretched or past the line at the signal's price."""
    seen = set(seen or ())
    out = []
    if not bars:
        return out
    tk, rng = entry["ticker"], entry.get("range")
    lvl_b = list(entry.get("breaks") or [])
    sup = list(entry.get("supports") or [])
    if bars[0]["o"] > (entry.get("yc") or 1e18):   # today's opening gap: its lower edge is yesterday's close (PB 519 "a gap"; the edge: ours)
        sup.append({"name": "today's opening gap (yesterday's close)", "level": entry["yc"], "cite": "PB 519; the gap's edge: ours"})
    now = bars[-1]["c"]                         # where the price is at the push: the close of the last finished bar
    pv = vv = 0.0
    low = math.inf
    undercut = set()
    fired = set()                               # take-backs: once per level
    st_b = {lv["level"]: {"n": 1, "mode": "armed"} for lv in lvl_b}   # breaks: armed / wait_low (no usable stop yet) / done
    ema50, line = entry.get("ema50"), entry.get("line")
    for i, b in enumerate(bars):
        pv += (b["h"] + b["l"] + b["c"]) / 3 * b["v"]
        vv += b["v"]
        vwap = pv / vv if vv else b["c"]
        low = min(low, b["l"])
        mins = int((b["t"] + timedelta(minutes=5) - b["t"].replace(hour=9, minute=30)).total_seconds() // 60)
        hits = []
        for lv in lvl_b:
            L, S = lv["level"], st_b[lv["level"]]
            if S["mode"] == "armed" and b["h"] > L:
                opened = b["o"] > L and (i == 0 or bars[i - 1]["c"] <= L)
                hits.append({"tactic": "break", "lv": lv, "price": b["o"] if opened else L, "opened": opened, "attempt": S["n"]})
            elif S["mode"] == "wait_low" and b["l"] < L:   # the low came under the line: the stop is usable now
                if b["c"] >= L:
                    hits.append({"tactic": "break", "lv": lv, "price": L, "opened": False, "attempt": S["n"], "back": True})
                else:
                    S["mode"], S["n"] = "armed", S["n"]   # under it at the close: a later re-cross is the signal
        for s_ in sup:
            if b["l"] < s_["level"]:
                undercut.add(s_["level"])
            if ("reclaim", s_["level"]) in fired or s_["level"] not in undercut:
                continue
            if b["c"] > s_["level"] and b["c"] > vwap:
                hits.append({"tactic": "undercut-reclaim", "lv": s_, "price": b["c"], "opened": False, "attempt": 1})
                fired.add(("reclaim", s_["level"]))
        if not hits:
            continue
        for h in hits:   # the state of each break level after this bar (bars only: the same at every check)
            if h["tactic"] != "break":
                continue
            S, L = st_b[h["lv"]["level"]], h["lv"]["level"]
            if low >= L:
                S["mode"], S["n"] = "wait_low", S["n"] + 1
            elif b["c"] < L:
                S["mode"], S["n"] = "armed", S["n"] + 1
            else:
                S["mode"] = "done"
        # ONE SIGNAL PER LEVEL AND TACTIC (PM 19 Dec: "One push per stock is not right"): PANW through three levels in one candle is three
        # signals. The same level and tactic twice in one bar (two names for one price) is one signal naming both.
        uniq: dict = {}
        for h in hits:
            key = (h["tactic"], round(h["lv"]["level"], 2))
            if key in uniq:
                uniq[key]["also"].append(h["lv"]["name"])
            else:
                uniq[key] = dict(h, also=[])
        bar_end = b["t"] + timedelta(minutes=5)
        for (tactic, L), h in uniq.items():
            k = h["attempt"]
            sid = f"sig-{tk}-{session}-{tactic}-{L:.2f}" + (f"-{k}" if k > 1 else "")
            if sid in seen:
                continue
            px = h["price"]
            no_stop = tactic == "break" and low >= L   # a gap open: the day's low is not under the line it crossed
            stop = low
            pct = (px - stop) / px * 100 if px else None
            rr = (px - stop) / rng if rng else None
            flags, holds = [], []
            if now < L:
                holds.append(f"closed back under {L:.2f}")
            if no_stop:
                holds.append(f"no usable stop yet: the day's low {stop:.2f} is not under {L:.2f} (read again each bar)")
            elif stop >= px:
                holds.append("no room for a stop under the price")
            if rr is not None and rr > STOP_RANGES and not no_stop:
                flags.append(f"stop {rr:.2f} ranges away: wider than his one-range rule (PB 985; PB 388)")
            stc = None
            if ema50 and rng:
                stc = {"at_signal": round((px - ema50) / rng, 2), "now": round((now - ema50) / rng, 2)}
                if stc["at_signal"] >= STRETCH_RANGES:
                    holds.append(f"stretched {stc['at_signal']:.1f} daily ranges above the EMA 50 at {px:.2f} (limit 4, PB 979; the EMA 50: our reading of his chart)")
                elif stc["now"] >= STRETCH_RANGES:
                    flags.append(f"now {now:.2f}: {stc['now']:.1f} stretched, past his limit at this price")
            if line and px > line * (1 + PAST_LINE_PCT / 100):
                holds.append(f"{(px / line - 1) * 100:.1f}% past the buy line {line:.2f} at {px:.2f} (limit 5%, PB 979)")
            elif line and now > line * (1 + PAST_LINE_PCT / 100):
                flags.append(f"now {now:.2f}: {(now / line - 1) * 100:.1f}% past the buy line {line:.2f}, past his limit at this price")
            notes = []
            if h["opened"]:
                notes.append(f"opened above {L:.2f}")
            if h.get("back"):
                notes.append("the low came back under the line, so the stop is usable now")
            if h["also"]:
                notes.append("the same price is also " + _join([_nm(x) for x in h["also"]]))
            out.append({"id": sid, "kind": "signal", "ticker": tk, "tactic": tactic,
                        "levels": [{"tactic": tactic, "level": L, "name": h["lv"]["name"], "cite": h["lv"].get("cite"), "price": round(px, 2),
                                    "attempt": k, "opened": h["opened"]}],
                        "level": L, "level_name": h["lv"]["name"], "level_cite": h["lv"].get("cite"), "attempt": k,
                        "price": round(px, 2), "price_now": round(now, 2), "stop": round(stop, 2), "stop_pct": _r(pct, 1), "stop_ranges": _r(rr),
                        "usable_stop": not no_stop, "stretch": stc, "bar": b["t"].strftime("%H:%M"), "bar_end_iso": bar_end.isoformat(timespec="minutes"),
                        "vwap": round(vwap, 2), "note": "; ".join(notes) or None, "flags": flags, "holds": holds,
                        "volume": _vol_line(vv, entry.get("avg_vol"), mins), "setup": entry.get("setup"),
                        "on_execution_list": entry.get("on_execution_list"), "pushable": bool(entry.get("push")), "push_why": entry.get("push_why")})
    return out


def _what(sig: dict) -> str:
    lv = sig.get("levels") or [{"tactic": sig["tactic"], "level": sig["level"], "name": sig["level_name"]}]
    br = [f"{_nm(x['name'])} {x['level']:.2f}" for x in lv if x["tactic"] == "break"]
    tb = [f"{_nm(x['name'])} {x['level']:.2f}" for x in lv if x["tactic"] != "break"]
    return " and ".join(([f"through {_join(br)}"] if br else []) + ([f"took back {_join(tb)}"] if tb else []))


def text(sig: dict) -> str:
    """The push: ONE line under 200 characters. Decided at the signal's own price; where the price is now is said."""
    head = f"{sig['ticker']} {_what(sig)} at {sig['bar_end_iso'][11:16]} ET."
    st = sig.get("stretch") or {}
    word = "GO" if sig.get("go") else f"Held ({sig.get('held_word') or 'see the line'})"
    rr = f", {sig['stop_ranges']:.2f} ranges" if sig.get("stop_ranges") is not None else ""
    dec = f" {word} at {sig['price']:.2f} (" + (f"stretch {st['at_signal']:.1f}, " if st.get("at_signal") is not None else "") + \
          f"stop {sig['stop']:.2f}, {sig['stop_pct']:.1f}%{rr})."
    pn = sig.get("price_now")
    nowx = ""
    if pn is not None and abs(pn - sig["price"]) >= 0.005:
        past = [f for f in sig.get("flags") or [] if f.startswith("now ")]
        nowx = f" Now {pn:.2f}" + (": " + past[0].split(": ", 1)[1] if past else "") + "."
    wide = " Stop wider than 1 range." if any("wider than his one-range" in f for f in sig.get("flags") or []) else ""
    wx = f" Weather: {sig['weather_word']}." if sig.get("weather_word") else ""   # context only (PM ruled 19 Dec)
    for t in (head + dec + nowx + wide + wx, head + dec + nowx + wide, head + dec + nowx, head + dec, (head + dec)[:199]):
        if len(t) < 200:
            return t
    return t[:199]


STAGE_WORD = {"data": "Data", "weather": "Weather", "money": "Money", "setup": "Set-up", "committee": "Committee", "trigger": "Trigger"}


def close_read(funnel: dict | None) -> dict:
    """THE close's read before the trigger (phase 4, ONE FUNNEL): data, money, set-up and committee from the trigger book's funnel for the name,
    with its holds (the Weather's never: PM ruled 19 Dec; the night stretch and past-the-buy-point no-buys are a preview, PB 986). The signal
    (judge), the Execution List's clean read (execution_list.status_block) and the book's own stopping stage read the same stages and holds.
    -> {rows [(stage, ok, line)], holds {stage: [text]}, preview [text], ok, why [line of each failing stage]}."""
    hd: dict = {}
    preview = []
    for k, x in (funnel or {}).get("holds") or []:
        if SG.is_weather_hold(x):   # PM ruled 19 Dec: the Weather never blocks (an old book or archive may still carry the no-buy)
            continue
        if k == "setup" and is_preview(x):   # the night stretch / past the buy point: a preview; the check at the Trigger stage decides
            preview.append(re.sub(r"^blocked:\s*", "", str(x)))
            continue
        hd.setdefault(k, []).append(x)
    preview += [x for x in (funnel or {}).get("preview") or [] if x not in preview]
    st = {x["stage"]: x for x in (funnel or {}).get("stages") or []}
    rows = []
    if not funnel:
        rows.append(("data", False, "Data: the name is not in the trigger book, so its funnel was not read"))
    elif "data" in st:
        rows.append(("data", False, st["data"]["line"]))
    for k in ("money", "setup", "committee"):
        if k in st:
            rows.append((k, bool(st[k]["ok"]) and k not in hd, st[k]["line"] + ("; held: " + "; ".join(hd[k]) if k in hd else "")))
    return {"rows": rows, "holds": hd, "preview": preview, "ok": all(ok for _, ok, _ in rows), "why": [x for _, ok, x in rows if not ok]}


def judge(sig: dict, funnel: dict | None, weather_line: str | None = None) -> dict:
    """The funnel at the signal (item F): the close's stages (data, money, set-up, committee) and their holds, with the TACTIC as the Trigger
    stage (its live holds: stretched or past the line). The close's trigger-stage holds are about the set-up's own buy point and stop, which the
    tactic replaces. -> sig with go, stopped_at, held_word, line, text."""
    cr = close_read(funnel)
    rows, hd, preview = [r for r in cr["rows"] if r[0] == "data"], cr["holds"], cr["preview"]
    wl = (weather_line or "read on the Monitor").strip()
    wl = wl[len("Weather:"):].strip() if wl.startswith("Weather:") else wl
    wl = re.sub(r";?\s*context only.*$", "", wl)
    rows.append(("weather", True, "Weather: " + wl + " (context only, never a hold: PM ruled 19 Dec, FUNNEL.md row 1)"))
    ww = re.match(r"(risk[- ]o(?:n|ff)|neutral)", wl, re.I)
    rows += [r for r in cr["rows"] if r[0] != "data"]
    stl = sig.get("stretch") or {}
    lv_txt = "; ".join(f"{x['tactic'].replace('undercut-reclaim', 'take-back')} {x['name']} {x['level']:.2f} ({x.get('cite')}) at {x['price']:.2f}"
                       + (f", attempt {x['attempt']}" if x.get("attempt", 1) > 1 else "") for x in sig.get("levels") or [])
    trig = (f"Trigger: in the {sig['bar']} candle: {lv_txt or sig['level_name']}. Decided at {sig['price']:.2f} (the signal's own price; desk reading "
            f"of PB 986, PM to confirm): stop {sig['stop']:.2f}, the day's low ({sig['stop_pct']}%, {sig['stop_ranges']} daily ranges)"
            + (f", stretch {stl['at_signal']:.1f} daily ranges above the EMA 50" if stl.get("at_signal") is not None else "")
            + f"; now {sig['price_now']:.2f}" + (f" (stretch {stl['now']:.1f})" if stl.get("now") is not None else "")
            + (f"; {sig['note']}" if sig.get("note") else "") + (f"; flag: {'; '.join(sig['flags'])}" if sig["flags"] else "")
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
            hw += f": {_short(sig['holds'][0])}"
        elif stop in hd:
            hw += f": {_short(hd[stop][0])}"
        if stop == "money" and "gate" in why:
            hw = "money: the RS gate"
    out = dict(sig, go=stop is None, stopped_at=stop, held_word=hw, line=head + " " + " · ".join(keep), also=also, preview=preview,
               weather_word=ww.group(1).lower().replace("-", " ") if ww else None)
    # PUSHED or LOGGED (phase 4): a push only for the Execution List and the names able to GO at the close, and never one held at Money
    # PUSHED, DIGEST or LOGGED (phase 4). Only an Execution List name (his Momentum Breakout READY names, and the names able to GO in the trigger
    # book) is pushed or digested; anything else is logged. A GO pushes at once, one push per ticker per bar. A HELD signal is never pushed on its own (PM 19 Dec,
    # "Same as alerts!"): it goes in the hourly held digest (held_digest); whether the digest is ever pushed is the PM's call.
    on_list = bool(sig.get("pushable"))
    out["pushed"] = on_list and stop is None
    out["digest"] = on_list and stop is not None
    out["push_why"] = (("pushed: GO, " + (sig.get("push_why") or "on the Execution List")) if out["pushed"] else
                       ("in the hourly held digest: " + (sig.get("push_why") or "on the Execution List")) if out["digest"] else
                       (sig.get("push_why") or "logged only: not on the Execution List"))
    out["text"] = text(out)
    return out


HOLD_WORD = {"no usable stop yet": "no-stop", "closed back under": "fell-back", "no room for a stop": "no-room", "stretched": "stretched",
             "% past the buy line": "extended", "the RS gate": "RS-gate"}


def one_word(sig: dict) -> str:
    """The held signal's reason in one word for the digest."""
    hw = str(sig.get("held_word") or "")
    for k, w in HOLD_WORD.items():
        if k in hw:
            return w
    return {"data": "stale", "money": "money", "setup": "no-buy", "committee": "skip", "trigger": "trigger"}.get(sig.get("stopped_at"), "held")


def held_digest(items: list, now: datetime, new_ids=()) -> dict:
    """The hourly HELD digest (PM 19 Dec, "Same as alerts!": held signals are not pushed one by one). The Execution List signals held this SGT hour:
    {hour, items [{ticker, levels, stage, reason, bar}], text (< 200 characters, "+N more" when it overflows), new_count}. Built every check;
    whether it is ever pushed is the PM's call (the alerts dispatcher decides)."""
    t = now.astimezone(SGT)
    hour = t.strftime("%Y-%m-%d %H:00 SGT")
    key = t.strftime("%Y-%m-%dT%H")
    rows = [x for x in items if x.get("digest") and str(x.get("at", ""))[:13] == key]
    its = [{"ticker": x["ticker"], "levels": [lv["level"] for lv in x.get("levels") or []] or [x.get("level")], "stage": x.get("stopped_at"),
            "reason": one_word(x), "bar": x.get("bar"), "id": x.get("id")} for x in rows]
    head = f"Held {t:%H}:00 SGT: "
    parts = [f"{i['ticker']} {'/'.join(f'{v:.2f}' for v in i['levels'] if v is not None)} {i['stage']} {i['reason']}" for i in its]
    text = head + ("none" if not parts else "")
    for n, ptxt in enumerate(parts):
        more = len(parts) - n - 1
        cand = text + ("; " if n else "") + ptxt
        tail = f"; +{more} more" if more else ""
        if len(cand + tail) >= 200:
            text += f"{'; ' if n else ''}+{len(parts) - n} more"
            break
        text = cand
    return {"hour": hour, "items": its, "text": text[:199], "new_count": sum(1 for i in its if i["id"] in set(new_ids))}


def _short(x: str, n: int = 56) -> str:
    """A hold reason cut to a few words for the push (the full reason stays on the line)."""
    x = re.sub(r"^blocked:\s*", "", str(x)).split(" (")[0].split(";")[0].strip()
    if x.startswith("no usable stop yet"):
        return "no usable stop yet"
    if len(x) <= n:
        return x
    return x[:n].rsplit(" ", 1)[0]


def sgt_iso(now: datetime) -> str:
    return now.astimezone(SGT).isoformat(timespec="minutes")
