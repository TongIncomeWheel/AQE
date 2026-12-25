"""THE CHECK: his 5-minute tactics on the Execution List, and the three tests at the level (aqev2/PROCESS.md sections 2-4).

The Execution List (daily_scan/execution_list.py) is the only list. Each name carries the levels written at the close (levels_for):
  break levels   his set-up's buy point (the Momentum Breakout line across the flag highs, PB 478; or the graded set-up's buy point),
                 the base top (PB 407), yesterday's high (PB 658)
  support levels yesterday's low (PB 650), the gap's lower edge (PB 411, 519; the edge: ours), the swing low (PB 411, 519; a 2-bar pivot
                 low: ours), the 9- and 21-day lines (PB 548, 585)
A signal is one of two things (PB 420-431, 517-536):
  break      a 5-minute candle closes above a break level (PROCESS.md section 2)
  take-back  the day's low went under a support level, then a 5-minute candle closes back above it AND above VWAP ("A close, not a
             touch", PB 527). VWAP = the regular session's 5-minute bars so far.
A candle that closes back under its level is not a signal; a later cross can still be the level's first GO. Once a level has given its GO it is
done for the session: a later re-cross (id -2, -3) is given with repeat true, not pushed (PROCESS.md section 3, 19 Dec). One level, one tactic, one push.
THE THREE TESTS, at the price an order would fill (his check runs before the order, PB 986: desk reading, PM to confirm): a break at
its level (a stop order there fills there), a take-back at the close of the take-back candle ("Buy the close above VWAP", PB 585):
  1 stop      the day's low so far, no more than one daily range under the level (PB 477, 901, 985). If the day's low is not yet under
              the level (a gap open), "no usable stop yet": read again each bar; when a candle's low goes under the level and it closes
              back over it, that is the signal
              ROOM (PM, 23 Dec 2026, "Do you want GOs held until the stop is at least a quarter of a day's range away?" "Yes"): the day's low
              must be at least 0.25 of a daily range under the price. Closer than that is "no usable stop yet": the level is read again on
              each candle that closes over it (a take-back: and over VWAP), at that candle's close; the first with room is the signal
  2 stretch   under 4 daily ranges above the 50-day line (PB 979; the EMA 50 of his chart, PB 387: our reading)
  3 chase     no more than 5% past the buy point (PB 979)
All three pass: GO, pushed at once. Any fails: held with the ONE reason, not pushed. Where the price is now is said; a limit passed only at the
price now is said in the push. Volume is reported, never a test (PM 18 Dec). The Weather is two words of context (PM ruled 19 Dec).
COMMITTEE PICKS (PM, 21 Dec 2026: "Bring in committees advance picks"): a list name whose source is "Committee pick" is read by the same check
and the same three tests. Its levels are the "acts" levels its writers gave (execution_list.pick_levels): each carries its own `buy`, so
the chase test measures the fill against the level that traded (a voice's or a module's own acting price), not against one buy point for the
name. Both tactics can GO on it. The signal, the push and the record carry the source and the committee's count.
AQE makes no decision and sets no size."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
SGT = ZoneInfo("Asia/Singapore")
STOP_RANGES = 1.0        # PB 985: "The stop is more than one daily range away" is a no-buy (test 1)
STRETCH_RANGES = 4.0     # PB 979: 4 or more daily ranges above the 50-day (test 2)
PAST_LINE_PCT = 5.0      # PB 979: more than 5% past the buy point (test 3)
VOL_GATE = ((5, 20.0), (30, 40.0))   # PB 345, 654: 20% of a normal day by 09:35, 40% by 10:00 (minutes after 09:30): reported only
GAP_LOOKBACK = 20        # ours: the gap is the latest unfilled up-gap in the last 20 sessions
MIN_STOP_RANGES = 0.25   # test 1, the PM's rule (23 Dec 2026): a stop closer than a quarter of a day's range is not usable yet. His text gives
                         # no minimum (PB 871-886 favour a tight stop: "A tight stop comes at a price: it gets hit more often")
FROZEN_MIN = 5            # a candle is still a draft at the check seconds after it ends (SAIL, 23 Dec: 27.81, then 28.00 five minutes later); from its second read it is frozen
FRESH_MIN = 10            # a GO is given only on a candle that ended at most this long before the check: the newest candle and the one just settled
LATE_MIN = 15            # ours, WORDING ONLY: a GO first seen more than this long after its candle says so (the price feed corrects old candles)
OFF_SETUP = "not his entry for this set-up (PB 431)"
GAP_EDGE = "the opening gap's edge (yesterday's close)"
RULE = ("The check (aqev2/PROCESS.md): for each Execution List name, every 5 minutes from 09:35 New York to the close. A break: a 5-minute "
        "candle closes above a break level (his buy point, the base top, yesterday's high). A take-back: the day's low undercuts a support "
        "(yesterday's low, the gap, the swing low, the 9- and 21-day lines) and a candle closes back above it and above VWAP (PB 517-536). "
        "Three tests at the level: the stop (the day's low) at least a quarter of a daily range away (PM, 23 Dec) and no more than one (PB 985); under 4 daily ranges above the 50-day; no more "
        "than 5% past the buy point (PB 979). All pass: GO, pushed. Any fails: held with the reason, not pushed. A signal found in a candle that ended more than 10 minutes before the check is for review only.")
SHORT_NAME = {"the flag trendline": "the flag line", "the Entry Scanner's buy point": "the scanner's buy point"}   # the push's shorter words
PREVIEW_RE = re.compile(r"daily ranges stretched above its 50-day|% past the buy point \d")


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


def is_preview(text: str) -> bool:
    """The Entry Scanner's stretch and "past the buy point" no-buys read at the close: checked at the entry instead (tests 2 and 3, PB 986)."""
    return bool(PREVIEW_RE.search(str(text or "")))


def levels(rows: list) -> dict | None:
    """rows = daily bars [{d, o, h, l, c, v}] oldest first, up to the close. -> the support levels and the close's numbers of one name."""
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
            sup.append({"name": f"the {n}-day line", "level": e, "cite": "PB 548, 585"})
    sup = [dict(s, level=round(s["level"], 2)) for s in sup if s["level"] < c0]
    vols = [_f(r.get("v")) or 0.0 for r in rows[-50:]]
    return {"session": y["d"], "close": round(c0, 2), "yh": round(y["h"], 2), "yl": round(y["l"], 2), "yc": round(c0, 2),
            "supports": sup, "atr": _r(atr(rows)), "ema50": _r(ema(closes, 50)), "avg_vol": round(sum(vols) / len(vols)) if vols else None}


def levels_for(tk: str, rows: list, es_row: dict | None, buy: float | None = None) -> dict | None:
    """The levels one Execution List name carries, written at the close: break levels (his set-up's buy point, the base top, yesterday's
    high) and support levels; the daily range (the Momentum Breakout's, else the Wilder ATR 14) and the EMA 50. None = no daily bars."""
    lv = levels(rows)
    if lv is None:
        return None
    r = es_row or {}
    mb = r.get("momentum_breakout") or {}
    brk = []
    if buy:
        is_mb = _f(mb.get("pivot")) is not None and abs(float(mb["pivot"]) - buy) < 0.005
        brk.append({"name": "the flag line" if is_mb else "the buy point", "level": round(buy, 2),
                    "cite": "PB 478" if is_mb else f"his {r.get('setup') or 'set-up'} (Entry Scanner grader)"})
    top = _f(mb.get("top_of_base"))
    if top and all(abs(top - b["level"]) > 0.005 for b in brk):
        brk.append({"name": "the base top", "level": round(top, 2), "cite": "PB 407"})
    if all(abs(lv["yh"] - b["level"]) > 0.005 for b in brk):
        brk.append({"name": "yesterday's high", "level": lv["yh"], "cite": "PB 658"})
    rng = _f(mb.get("atr")) or lv["atr"]
    sup = list(lv["supports"])
    if all(abs(lv["yc"] - x["level"]) > 0.005 for x in sup):
        # a gap open's edge is yesterday's close, known the night before (PB 411: "a gap"); it is a support only on a day that opens above it
        sup.insert(1, {"name": GAP_EDGE, "level": lv["yc"], "cite": "PB 411, 519 (a gap); the edge at yesterday's close: ours", "if_opens_above": True})
    return {"session": lv["session"], "close": lv["close"], "breaks": brk, "supports": sup, "yc": lv["yc"],
            "range": _r(rng), "ema50": lv["ema50"], "avg_vol": lv["avg_vol"]}


def stretch_ref(rows: list, es_row: dict | None) -> dict | None:
    """{ema50, range} for the stretch at a level (PB 979, 986; the EMA 50 of his charts, PB 387). Used by the reference board."""
    if not rows or len(rows) < 50:
        return None
    e = ema([r["c"] for r in rows], 50)
    rng = _f(((es_row or {}).get("momentum_breakout") or {}).get("atr")) or atr(rows)
    return {"ema50": round(e, 4), "range": round(rng, 4), "session": rows[-1]["d"], "limit": STRETCH_RANGES} if e and rng else None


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


def freeze(store: dict, tk: str, bars: list, now: datetime) -> list:
    """THE CANDLES AS FIRST SETTLED (PM, 24 Dec 2026: a later rewrite by the price feed must not change a finished candle). store = this
    session's {"by": {ticker: {"HH:MM": "o,h,l,c,v"}}, "rewritten": {ticker: [HH:MM]}}, changed in place. A candle is taken as the feed gives it
    until it has been finished for FROZEN_MIN minutes (the first copy, seconds after it ends, is a draft); that copy is then kept for the
    session. A candle older than the newest frozen one that turns up later is not let in. -> the bars every rule reads."""
    fz = store.setdefault("by", {}).setdefault(tk, {})
    rw = store.setdefault("rewritten", {})
    last = max(fz) if fz else ""
    out, seen = [], set()
    for b in bars:
        k = b["t"].strftime("%H:%M")
        line = ",".join(f"{b[x]:g}" if x == "v" else repr(round(b[x], 4)) for x in ("o", "h", "l", "c", "v"))
        if k in fz:
            old = [float(x) for x in fz[k].split(",")]
            if any(abs(o - b[x]) >= 0.005 for o, x in zip(old, ("o", "h", "l", "c"))) and k not in rw.get(tk, []):
                rw.setdefault(tk, []).append(k)
        elif k < last:
            if k not in rw.get(tk, []):
                rw.setdefault(tk, []).append(k)
            continue
        elif (now - b["t"] - timedelta(minutes=5)).total_seconds() >= FROZEN_MIN * 60:
            fz[k] = line
        else:
            out.append(b)
        seen.add(k)
    if bars or fz:
        day = (bars[0]["t"] if bars else now.astimezone(NY)).replace(second=0, microsecond=0)
        for k, v in fz.items():
            o, h, lo, c, vol = (float(x) for x in v.split(","))
            out.append({"t": day.replace(hour=int(k[:2]), minute=int(k[3:])), "o": o, "h": h, "l": lo, "c": c, "v": vol})
    out.sort(key=lambda b: b["t"])
    return out


def _vol_line(vol: float, avg: float | None, mins: int) -> dict:
    if not avg:
        return {"pct_of_day": None, "text": "volume: no 50-day average in hand (reported only)"}
    pct = vol / avg * 100
    gate = next((g for m, g in VOL_GATE if mins <= m), None)
    return {"pct_of_day": round(pct, 1), "text": f"{pct:.0f}% of a normal day's volume by now" + (
        f" (his text gates at {gate:.0f}% by {'09:35' if gate == 20.0 else '10:00'}, PB 345, 654: reported only)" if gate else
        " (reported only)")}


def has_room(px: float, low: float, rng: float | None) -> bool:
    """The PM's minimum (23 Dec 2026): the day's low at least a quarter of a daily range under the price."""
    return bool(rng) and (px - low) / rng >= MIN_STOP_RANGES - 1e-9


def tests(px: float, stop: float, low_under: bool, rng: float | None, ema50: float | None, line: float | None) -> list:
    """The three tests at the entry price (a break: its level; a take-back: the candle close). -> [{test, ok, text}] in order (stop, stretch, chase)."""
    out = []
    if not low_under:
        out.append({"test": "stop", "ok": False, "text": f"no usable stop yet: the day's low {stop:.2f} is not under the level (read again each bar)"})
    elif not rng:
        out.append({"test": "stop", "ok": False, "text": "no daily range in hand, so the stop cannot be measured"})
    else:
        rr = (px - stop) / rng
        if rr < MIN_STOP_RANGES - 1e-9:
            out.append({"test": "stop", "ok": False, "room": True, "value": round(rr, 2),
                        "text": f"no usable stop yet: the day's low {stop:.2f} is only {rr:.2f} of a day's range under {px:.2f} (it needs {MIN_STOP_RANGES}, PM 23 Dec; read again each bar)"})
        else:
            out.append({"test": "stop", "ok": rr <= STOP_RANGES, "value": round(rr, 2),
                        "text": f"stop {stop:.2f}, {rr:.2f} daily ranges under {px:.2f}" + ("" if rr <= STOP_RANGES else " (more than one, PB 985)")})
    if ema50 and rng:
        st = (px - ema50) / rng
        out.append({"test": "stretch", "ok": st < STRETCH_RANGES, "value": round(st, 2),
                    "text": f"{st:.1f} daily ranges above the 50-day at {px:.2f}" + ("" if st < STRETCH_RANGES else " (4 or more, PB 979)")})
    else:
        out.append({"test": "stretch", "ok": False, "text": "no 50-day line in hand, so the stretch cannot be read"})
    if line:
        pp = (px / line - 1) * 100
        out.append({"test": "chase", "ok": pp <= PAST_LINE_PCT, "value": round(pp, 2),
                    "text": f"{max(pp, 0):.1f}% past the buy point {line:.2f}" + ("" if pp <= PAST_LINE_PCT else " (more than 5%, PB 979)")})
    else:
        out.append({"test": "chase", "ok": True, "text": "no buy point on the list for this name (an Undercut and rally: its level is the support): nothing to chase"})
    return out


def read(entry: dict, bars: list, session: str, seen: set | None = None, weather: str | None = None,
         open_px: float | None = None, given: dict | None = None, now_t: datetime | None = None, live_px: float | None = None,
         fell: dict | None = None) -> list:
    """The signals one Execution List name gives on the session's finished regular bars, oldest first. `seen` = ids already given (each id
    is given once). id = sig-<ticker>-<session>-<tactic>-<level>[-n]. weather = the Weather's word, context only.
    THE LIVE CHECK (PM, 24 Dec 2026) also passes open_px = the session's official open (it decides the opening gap; the first candle's open when
    absent), given = {id: time} of the GOs really sent (such a level is spent, even when the settled candle
    no longer shows that GO: CVLT, 23 Dec), and now_t = the time of the check. A GO is then given only on a candle that ended at
    most FRESH_MIN minutes before now_t; one found in an older candle goes on the review list (`review`: True, go False), is never sent, and does
    not use up its level. Without `given` (tests, back-tests) every candle counts, as before.
    live_px = the live price at the check (the newest candle's close when absent). A GO whose price is already back under its level is not given
    (CACI, 24 Dec 2026: "back above 712.57 ... Now 708.40"): it is noted in fell = {id: price} and read again at the next check while its candle
    is fresh; after that it is on the review list with that reason."""
    seen = set(seen or ())
    out = []
    if not bars:
        return out
    tk, rng, ema50 = entry["ticker"], _f(entry.get("range")), _f(entry.get("ema50"))
    line = _f(entry["buy"]) if "buy" in entry else _f(entry.get("line"))   # his buy point (the chase test); an Undercut and rally waiting has none
    brk = list(entry.get("breaks") or [])
    sup = [x for x in entry.get("supports") or [] if not x.get("if_opens_above") or (open_px or bars[0]["o"]) > x["level"]]
    allowed = set(entry.get("tactics") or ("break", "take-back"))   # PB 431: the tactic follows the set-up
    src = entry.get("source") or "His rules"            # "Committee pick" for a name the committee advanced that is not on the list by his rules
    cp = entry.get("committee_pick") or None            # {text 'Committee pick, 3 of 7', desk_short [...]}: also on a his-rules name the committee advanced
    pick = ({"text": cp.get("text"), "reads": list(cp.get("desk_short") or []), "also": src != "Committee pick"} if cp and cp.get("text") else None)
    now = live_px or bars[-1]["c"]            # the price now: the live price, else the close of the last finished bar
    st = {("break", b["level"]): {"n": 1, "mode": "armed"} for b in brk}
    st.update({("take-back", s["level"]): {"n": 1, "mode": "armed", "under": False} for s in sup})
    for (tactic, L), S in st.items():
        k = f"sig-{tk}-{session}-{tactic}-{L:.2f}"
        at = next((v for g, v in (given or {}).items() if g == k or g.startswith(k + "-")), None)
        if at:
            S["go_at"] = at
    pv = vv = 0.0
    low = math.inf
    for i, b in enumerate(bars):
        pv += (b["h"] + b["l"] + b["c"]) / 3 * b["v"]
        vv += b["v"]
        vwap = pv / vv if vv else b["c"]
        low = min(low, b["l"])
        mins = int((b["t"] + timedelta(minutes=5) - b["t"].replace(hour=9, minute=30)).total_seconds() // 60)
        hits = []
        for lv in brk:
            L, S = lv["level"], st[("break", lv["level"])]
            if S["mode"] == "armed" and b["c"] > L:
                opened = b["o"] > L and (i == 0 or bars[i - 1]["c"] <= L)
                hits.append((lv, "break", L, S, opened, False))   # tested at the level's own price, even when the candle opened above it
            elif S["mode"] == "wait" and b["l"] < L:
                if b["c"] > L:
                    hits.append((lv, "break", L, S, False, True))
                else:
                    S["mode"] = "armed"
            elif S["mode"] == "room":   # crossed, but the stop was too close: read again at each candle's close
                if b["c"] < L:
                    S["mode"] = "armed"
                elif b["c"] > L and has_room(b["c"], low, rng):
                    hits.append((lv, "break", b["c"], S, False, "room"))
            elif S["mode"] == "held":   # a GO held back because the price dipped under the level at the check: the next candle that closes above it is the next attempt
                if b["c"] < L:
                    S["mode"] = "armed"
                elif b["c"] > L:
                    hits.append((lv, "break", b["c"], S, False, "held"))
            elif S["mode"] == "done" and b["c"] < L:   # closed back under after a signal: a later re-cross is the next attempt (pushed only if the level has not given its GO)
                S["mode"], S["n"] = "armed", S["n"] + 1
        for lv in sup:
            L, S = lv["level"], st[("take-back", lv["level"])]
            if b["l"] < L:
                S["under"] = True
            if S["mode"] == "armed" and S["under"] and b["c"] > L and b["c"] > vwap:
                hits.append((lv, "take-back", b["c"], S, False, False))   # tested at the take-back candle's close, where "Buy the close above VWAP" fills (PB 585; PROCESS.md section 3)
            elif S["mode"] == "room":
                if b["c"] < L:
                    S["mode"] = "armed"
                elif b["c"] > L and b["c"] > vwap and has_room(b["c"], low, rng):
                    hits.append((lv, "take-back", b["c"], S, False, "room"))
            elif S["mode"] == "held":
                if b["c"] < L:
                    S["mode"] = "armed"
                elif b["c"] > L and b["c"] > vwap:
                    hits.append((lv, "take-back", b["c"], S, False, "held"))
            elif S["mode"] == "done" and b["c"] < L:
                S["mode"], S["n"] = "armed", S["n"] + 1
        bar_end = b["t"] + timedelta(minutes=5)
        for lv, tactic, px, S, opened, back in hits:
            L = lv["level"]
            low_under = tactic == "take-back" or low < L
            if tactic == "break" and low_under and not S.get("go_at") and not has_room(px, low, rng) and has_room(b["c"], low, rng):
                px, back = b["c"], "room"   # too close at the level itself, with room at this candle's close: priced there
            sid = f"sig-{tk}-{session}-{tactic}-{L:.2f}" + (f"-{S['n']}" if S["n"] > 1 else "")
            n_now = S["n"]
            if tactic == "break" and not low_under:
                S["mode"], S["n"] = "wait", S["n"] + 1   # no usable stop yet: the wait is resolved as the next attempt
            else:
                S["mode"] = "done"
            lbuy = _f(lv["buy"]) if "buy" in lv else line   # a committee pick's level is its own buy point; his names have one buy point
            t3 = tests(px, low, low_under, rng, ema50, lbuy)
            fail = next((x for x in t3 if not x["ok"]), None)
            if (fail or {}).get("room") and tactic in allowed and not S.get("go_at"):
                S["mode"], S["n"] = "room", S["n"] + 1   # held once; the first candle with room is the next attempt
            off = tactic not in allowed                # PB 431: a tactic his set-up does not go in on is shown, never pushed
            spent = S.get("go_at")                     # PROCESS.md section 3: once a level has given its GO, it is done for the session
            if spent and (fail or {}).get("room"):
                fail = None                            # the level has given its GO: a re-cross is a repeat, whatever its stop
            ok = fail is None and not spent and not off
            old = given is not None and sid not in given and (sid in seen or (now_t - bar_end).total_seconds() > FRESH_MIN * 60)
            if ok and not old and given is not None and sid not in given and now < L:   # already back under its level: not a GO the PM can act on
                if fell is not None:
                    fell[sid] = round(now, 2)
                S["mode"], S["n"] = "held", n_now + 1
                continue
            if ok and old and sid in (fell or {}):   # held back on a dip and now too old itself: a newer candle above the level still gives the GO (RBRK 142.78, 24 Dec 2026)
                S["mode"], S["n"] = "held", n_now + 1
            if ok and not old:
                S["go_at"] = sgt_hm(bar_end)
            if sid in seen:
                continue
            seen.add(sid)
            at_now = tests(now, low, True, rng, ema50, lbuy) if not fail else []
            now_flag = next((x for x in at_now[1:] if not x["ok"]), None)
            notes = ([f"opened above {L:.2f}"] if opened else []) + (["the stop has room now: priced at this candle's close"] if back == "room" else
                                                                       ["held above the level on the next candle: priced at its close"] if back == "held" else
                                                                       ["the low came back under the level, so the stop is usable now"] if back else [])
            go = ok and not old
            review = ok and old
            sr = _r((px - low) / rng) if rng else None
            sig = {"id": sid, "ticker": tk, "session": session, "tactic": tactic, "level": L, "level_name": lv["name"], "level_cite": lv.get("cite"),
                   "attempt": n_now, "bar": b["t"].strftime("%H:%M"), "bar_end_iso": bar_end.isoformat(timespec="minutes"),
                   "price": round(px, 2), "price_now": round(now, 2), "price_bar": round(b["c"], 2), "stop": round(low, 2), "stop_pct": _r((px - low) / px * 100, 1),
                   "stop_ranges": sr, "vwap": round(vwap, 2), "tests": t3,
                   "go": go,
                   "reason": (f"a {tactic}, {OFF_SETUP}" if off else fail["text"] if fail is not None
                              else f"already signalled at {spent} SGT: this level gave its GO today" if spent
                              else f"not sent: it was already back under {L:.2f} at the check ({fell[sid]:.2f})" if review and sid in (fell or {})
                              else f"for review only: found at {sgt_hm(now_t)} SGT in a candle that ended at {sgt_hm(bar_end)} SGT" if review else None),
                   "now_limit": now_flag["test"] if now_flag else None,
                   "now_flag": (f"now {now:.2f}: " + now_flag["text"].split(" at ")[0] + ", past his limit at this price") if now_flag else None,
                   "note": "; ".join(notes) or None, "volume": _vol_line(vv, entry.get("avg_vol"), mins),
                   "weather": weather, "pushed": go, "repeat": bool(spent) and not off and fail is None, "off_setup": off}
            if review:
                sig["review"] = True
            if "source" in entry:   # a list built since the committee picks came in: the source is kept on the signal, the push and the record
                sig["source"], sig["pick"] = src, pick
            sig["text"] = text(sig)
            out.append(sig)
    return out


def mark_late(sig: dict, bars: list, now: datetime) -> dict:
    """A GO first seen long after its candle: the price feed corrected an old candle (ZS, 22 Dec 2026: the day's low moved a few cents under the
    level 1h 41m later) or checks were missed. It is still pushed (the PM is told of every signal), but the push says how late and the record scores
    it from the price at this check, the first one the PM could act on. (Live, from 24 Dec: such a GO is for review only, FRESH_MIN; this wording
    is for replays of the older rule.)"""
    mins = int((now - datetime.fromisoformat(sig["bar_end_iso"])).total_seconds() // 60)
    if sig.get("go") and mins > LATE_MIN and bars:
        sig["late_min"] = mins
        sig["seen_bar_end_iso"] = (bars[-1]["t"] + timedelta(minutes=5)).isoformat(timespec="minutes")
        sig["text"] = text(sig)
    return sig


def text(sig: dict) -> str:
    """The push, under 200 characters, for the phone: the ticker and the level first, the candle's time, GO at the entry price, the stop with
    its distance (one decimal of a day's range), where it is now when that differs (and a limit passed only
    there), the Weather. No advice: AQE makes no decision. A signal that is not pushed has the same head and its one reason.
    A committee pick says so after the stop: "Committee pick, 3 of 7: money is not in its group; no set-up by his rules." (PM, 21 Dec). When
    the push runs long the desk's reasons shorten first (the first one and how many more), then the Weather goes; the pick and its count stay."""
    nm = SHORT_NAME.get(sig["level_name"], sig["level_name"])
    lm = sig.get("late_min")
    late = f", seen {f'{lm // 60}h {lm % 60}m' if lm >= 60 else f'{lm} min'} late" if lm else ""
    head = f"{sig['ticker']} {'through' if sig['tactic'] == 'break' else 'back above'} {nm} {sig['level']:.2f} ({sig['bar_end_iso'][11:16]} ET{late})."
    if sig["go"]:
        dist = f" ({sig['stop_pct']:.1f}%, {sig['stop_ranges']:.1f} of a day's range)" if sig.get("stop_ranges") is not None else ""
        body = f" GO {'was ' if lm else ''}at {sig['price']:.2f}, stop {sig['stop']:.2f}{dist}."
        moved = bool(lm) or abs(sig["price_now"] - sig["price"]) >= 0.005
        lims = {"stretch": ("already past his stretch limit at this price", "past his stretch limit"),
                "chase": ("already more than 5% past his buy point at this price", "over 5% past his buy point")}.get(sig.get("now_limit"), ("", ""))
        now, now2 = ((f" Now {sig['price_now']:.2f}" + (f", {x}" if x else "") + ".") if moved else "" for x in lims)
    else:
        why = sig["reason"] if sig.get("off_setup") else sig["reason"].split(" (")[0]
        body, now = (f" Not pushed: {why}." if sig.get("off_setup") or sig.get("repeat") or sig.get("review") else f" Held: {why}."), ""
        now2 = now
    w = sig.get("weather")
    wx = f" Weather {w}." if w else ""
    wx2 = (f" Weather {str(w).split(' at the ')[0]} at the close." if " at the " in str(w) else wx) if w else ""   # the date drops first, never the word
    pk = sig.get("pick")
    if not pk:
        tries = (head + body + now + wx, head + body + now2 + wx, head + body + now2 + wx2, head + body + now2, head + body, (head + body)[:199])
    else:
        rd = pk.get("reads") or []
        short = f" {'Also a c' + pk['text'][1:] if pk.get('also') else pk['text']}."
        full = f" {pk['text']}: {'; '.join(rd)}." if rd else short
        forms = [full] + ([f" {pk['text']}: {rd[0]}, {len(rd) - 1} more on the desk.", f" {pk['text']}: {rd[0]}, {len(rd) - 1} more."] if len(rd) > 1 else [])
        forms = [f for i, f in enumerate(forms) if i == 0 or len(f) < len(forms[i - 1])]   # each next form is shorter
        hb = head + body
        limit = bool(sig["go"] and sig.get("now_limit") and now2)   # a limit passed at the price now is kept; a plain "Now X." goes early
        # what gives way, in order: the Weather's date, the desk's reasons down to the first one, a plain "Now X.", the Weather, the reasons.
        # The pick and its count never go.
        seq = [(full, now, wx), (full, now2, wx), (full, now2, wx2)] + [(f, now2, wx2) for f in forms[1:]]
        if not limit:
            seq += [(f, "", wx2) for f in forms] + [(f, "", "") for f in forms] + [(short, "", wx2), (short, "", "")]
        else:
            seq += [(f, now2, "") for f in forms] + [(short, now2, wx2), (short, now2, ""), (short, "", "")]
        tries = tuple(hb + c + n + w for c, n, w in seq) + (hb[:199 - len(short)] + short,)
    for t in tries:
        if len(t) < 200:
            return t
    return t[:199]


def sgt_hm(t: datetime) -> str:
    return t.astimezone(SGT).strftime("%H:%M")


def sgt_iso(now: datetime) -> str:
    return now.astimezone(SGT).isoformat(timespec="minutes")
