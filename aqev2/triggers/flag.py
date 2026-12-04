"""The market flag (PM 4 Dec 2026): ONE card instead of the Weather band and the Macro band.

    big word   the Market read's current call (Bullish / Mildly bullish / Neutral / Bearish)
    flag line  No change / Turned bullish / Turned bearish / U-turn, with the date it changed
    third line the nearest level to flipping the call, in plain words
    Level hit  a watched level crossed since the call was written: "Market read to re-rate"

Pure functions (no network): book.py calls them with the build's numbers, monitor.py with live ones, tests with made-up ones.
Mechanical only: no judgment text. Levels are only the ones the Market read and the Weather checks already carry
(see LEVELS; a test checks that every threshold appears in the Market read's wrong-if lines or the Weather rules).
Colours: blue bullish, gold neutral, red bearish; never green. AQEv2 makes no decision: the Market read session writes the new call.
"""
from __future__ import annotations

import json
import os
import time
import urllib.request
from datetime import date

RANK = {"BEARISH": -2, "MILDLY BEARISH": -1, "NEUTRAL": 0, "MILDLY BULLISH": 1, "BULLISH": 2}
WORD = {"BEARISH": "Bearish", "MILDLY BEARISH": "Mildly bearish", "NEUTRAL": "Neutral", "MILDLY BULLISH": "Mildly bullish", "BULLISH": "Bullish"}
TONE = {-2: "red", -1: "red", 0: "gold", 1: "blue", 2: "blue"}
TURN_WINDOW = 10   # sessions a "Turned ..." flag stays up after the call changes
UTURN_GAP = 3      # PM: a level broken then recovered within 3 sessions (or the reverse)


def dayname(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.strftime('%a')} {d.day} {d.strftime('%b')}"


# id, plain level, what crossing it would mean, reading key, direction (hit when reading is above/below thr), threshold, source of the number
LEVELS = [
    # the two moving-average lines MOVE every day: their number is computed from the S&P 500 closes at each build and each check (ma_levels), never typed in
    {"id": "sp50d", "plain": "S&P 500 closes above its 50-day average", "means": "more bullish", "read": "sp", "dir": "above", "thr": None, "ma": "ma50", "src": "Market read (the 50-day average, computed daily)"},
    {"id": "sp200d", "plain": "S&P 500 closes under its 200-day average", "means": "back to neutral", "read": "sp", "dir": "below", "thr": None, "ma": "ma200", "src": "Market read (the 200-day average, computed daily)"},
    {"id": "sp7183", "plain": "S&P 500 closes under 7,183 with fewer than 45% of stocks above their 50-day", "means": "bearish", "read": "sp", "dir": "below", "thr": 7183.0, "and": ("a50", "below", 45.0), "src": "Market read, 2 Dec"},
    {"id": "sp7000", "plain": "S&P 500 closes under 7,000 (the bounce has failed)", "means": "the bounce has failed", "read": "sp", "dir": "below", "thr": 7000.0, "src": "Market read, 2 Dec"},
    {"id": "sp7354", "plain": "S&P 500 closes above 7,354 while the junk-bond spread narrows", "means": "turns bullish", "read": "sp", "dir": "above", "thr": 7354.0, "and": ("spread_chg", "at_most", 0.0), "src": "Market read, 30 Nov"},
    {"id": "spread360", "plain": "the junk-bond spread is back above 360bp", "means": "back to neutral", "read": "spread", "dir": "above", "thr": 360.0, "src": "Market read, 2 Dec"},
    {"id": "y2jump", "plain": "the 2-year yield rises 10bp or more over the week", "means": "rates cap the upside", "read": "y2_chg", "dir": "at_least", "thr": 10.0, "src": "Market read, 2 Dec; Weather check"},
    {"id": "a50under50", "plain": "fewer than 50% of stocks are above their 50-day average", "means": "weaker breadth", "read": "a50", "dir": "below", "thr": 50.0, "src": "Weather check"},
    {"id": "a50under45", "plain": "fewer than 45% of stocks are above their 50-day average", "means": "bearish breadth", "read": "a50", "dir": "below", "thr": 45.0, "src": "Market read, 2 Dec"},
    {"id": "vix20", "plain": "the VIX closes above its 20-day average", "means": "volatility turning up", "read": "vix_gap", "dir": "above", "thr": 0.0, "src": "Weather check"},
    {"id": "qqqwk", "plain": "QQQ's weekly close is above its 30-week average", "means": "the index trend improves", "read": "qqq_gap", "dir": "above", "thr": 0.0, "src": "Weather check"},
]


def ma_levels(closes):
    """The S&P 500's 50-day and 200-day averages as of the last close. closes = [(date, close)] oldest first.
    -> {"ma50", "ma200"}; a value is None when there is not enough history (said, not guessed)."""
    v = [c for _, c in closes] if closes else []
    return {"ma50": sum(v[-50:]) / 50 if len(v) >= 50 else None, "ma200": sum(v[-200:]) / 200 if len(v) >= 200 else None}


def resolve_levels(mas=None, nums=None):
    """LEVELS with the moving numbers filled in: the two S&P averages from `mas`, the QQQ average from the weather numbers.
    A moving level whose number is missing keeps thr None, so it reads 'not read' instead of a stale figure."""
    out = []
    for L in LEVELS:
        L = dict(L)
        if L.get("ma"):
            L["thr"] = (mas or {}).get(L["ma"])
            if L["thr"] is not None:
                L["plain"] = L["plain"].replace("closes above its", f"closes above {L['thr']:,.0f}, its").replace("closes under its", f"closes under {L['thr']:,.0f}, its")
        if L["id"] == "qqqwk" and (nums or {}).get("qqq_ma30"):
            L["plain"] += f" ({nums['qqq_ma30']:,.0f})"
        out.append(L)
    return out


def _cmp(v, d, thr):
    return v > thr if d == "above" else v < thr if d == "below" else v >= thr if d == "at_least" else v <= thr


def readings_from(sp, nums):
    """Flatten the numbers the levels read. sp = latest S&P 500 close or live price; nums = weather numbers."""
    n = dict(nums or {})
    r = {"sp": sp, "spread": n.get("spread_bp"), "spread_chg": n.get("spread_chg_bp"), "y2_chg": n.get("y2_chg_bp"), "a50": n.get("a50")}
    r["vix_gap"] = None if n.get("vix") is None or n.get("vix_ma20") is None else n["vix"] - n["vix_ma20"]
    r["qqq_gap"] = None if n.get("qqq_week_close") is None or n.get("qqq_ma30") is None else n["qqq_week_close"] - n["qqq_ma30"]
    return r


def level_states(r, levels=None):
    """-> list of {id, plain, means, hit(bool|None), value, thr, dist_pct}. hit None = a number it needs is missing (said, not guessed)."""
    out = []
    for L in (levels or LEVELS):
        v = r.get(L["read"])
        hit = None if (v is None or L["thr"] is None) else _cmp(v, L["dir"], L["thr"])
        if hit and L.get("and"):
            k, d, t = L["and"]
            w = r.get(k)
            hit = None if w is None else _cmp(w, d, t)
        # distance as a share of the threshold (the two gap-type readings, VIX and QQQ, are measured in compute())
        dist = None if (v is None or L["thr"] is None or L["read"] in ("vix_gap", "qqq_gap")) else (abs(v - L["thr"]) / abs(L["thr"]) * 100 if L["thr"] else abs(v))
        out.append({"id": L["id"], "plain": L["plain"], "means": L["means"], "hit": hit, "value": v, "thr": L["thr"], "dist_pct": None if dist is None else round(dist, 1), "src": L["src"]})
    return out


def call_info(days: dict):
    """days = house_view['days'] -> (call key, written for session, flag kind, changed date)."""
    ks = sorted(days)
    if not ks:
        return None
    cur = days[ks[-1]]["outlook"]
    changed = None
    for i in range(len(ks) - 1, 0, -1):
        if days[ks[i]]["outlook"] != days[ks[i - 1]]["outlook"]:
            changed = (ks[i], days[ks[i - 1]]["outlook"])
            break
    return {"call": cur, "word": WORD.get(cur, cur.title()), "tone": TONE.get(RANK.get(cur, 0), "gold"), "for_session": ks[-1], "changed": changed, "sessions": ks}


def u_turn(closes, levels=None):
    """closes = [(date, close)] oldest first. A watched S&P level broken then recovered (or the reverse) within UTURN_GAP sessions,
    the recovery in the last UTURN_GAP sessions. -> text or None."""
    if not closes or len(closes) < 4:
        return None
    best = None
    for L in (levels or [x for x in LEVELS if x["read"] == "sp"]):
        if L.get("thr") is None:
            continue
        side = [c > L["thr"] for _, c in closes]
        cross = [i for i in range(1, len(side)) if side[i] != side[i - 1]]
        if len(cross) >= 2 and cross[-1] - cross[-2] <= UTURN_GAP and cross[-1] >= len(closes) - 1 - UTURN_GAP + 1:
            a, b = cross[-2], cross[-1]
            under_first = not side[a]
            txt = (f"the S&P 500 closed {'under' if under_first else 'above'} {L['thr']:,.0f} on {dayname(closes[a][0])} "
                   f"and back {'above' if under_first else 'under'} it on {dayname(closes[b][0])}")
            if best is None or b > best[0]:
                best = (b, txt, closes[b][0])
    return None if best is None else {"text": best[1], "date": best[2]}


def compute(days, closes, sp_now, nums, baseline=None, now_label=None, fallback_mas=None):
    """The whole card. baseline = {call_for, hit_ids}: the levels already hit when the current call was written.
    The S&P 50-day and 200-day lines are computed from `closes` every time; `fallback_mas` (the last build's numbers) is used only if the closes could not be read."""
    ci = call_info(days)
    if ci is None:
        return {"status": "MISSING", "reason": "The Market read has not written a call yet."}
    rd = readings_from(sp_now, nums)
    mas = ma_levels(closes)
    for k in ("ma50", "ma200"):
        if mas[k] is None and (fallback_mas or {}).get(k) is not None:
            mas[k] = fallback_mas[k]
    lv = resolve_levels(mas, nums)
    st = level_states(rd, lv)
    hit_now = [s["id"] for s in st if s["hit"]]
    base_ids = set((baseline or {}).get("hit_ids", hit_now)) if (baseline or {}).get("call_for") == ci["for_session"] else set(hit_now)
    new_hits = [s for s in st if s["hit"] and s["id"] not in base_ids]
    ut = u_turn(closes, [x for x in lv if x["read"] == "sp"]) if closes else None
    sess_after = [k for k in ci["sessions"] if ci["changed"] and k >= ci["changed"][0]]
    if ut:
        kind, since, line = "U-turn", ut["date"], f"{ut['text'][0].upper()}{ut['text'][1:]}."
    elif ci["changed"] and len(sess_after) <= TURN_WINDOW:
        up = RANK.get(ci["call"], 0) > RANK.get(ci["changed"][1], 0)
        kind, since = ("Turned bullish" if up else "Turned bearish"), ci["changed"][0]
        line = f"on {dayname(since)} the call moved from {WORD.get(ci['changed'][1], ci['changed'][1].title()).lower()} to {ci['word'].lower()}."
    else:
        kind, since = "No change", (ci["changed"][0] if ci["changed"] else ci["for_session"])
        line = f"the call has been {ci['word'].lower()} since {dayname(since)}."
    notyet = [s for s in st if s["hit"] is False]
    # distance for the two gap-type levels is measured against the price scale: VIX gap over its average, QQQ gap over the 30-week average
    def pct(s):
        if s["id"] == "vix20" and nums.get("vix_ma20"):
            return abs(s["value"]) / nums["vix_ma20"] * 100
        if s["id"] == "qqqwk" and nums.get("qqq_ma30"):
            return abs(s["value"]) / nums["qqq_ma30"] * 100
        return s["dist_pct"]
    for s_ in st:
        s_["dist_pct"] = None if pct(s_) is None else round(pct(s_), 1)
    cand = sorted([(pct(s), s) for s in notyet if pct(s) is not None], key=lambda x: x[0])
    nearest = None
    if cand:
        d, s = cand[0]
        nearest = {"id": s["id"], "plain": s["plain"], "means": s["means"], "dist_pct": round(d, 1),
                   "text": f"{s['plain']}: {d:.1f}% away, which would mean {s['means']}."}
    return {"status": "OK", "reason": None, "call": ci["call"], "word": ci["word"], "tone": ci["tone"], "call_for": ci["for_session"],
            "flag": kind, "flag_since": since, "flag_line": line, "uturn": ut,
            "level_hit": bool(new_hits), "hits": [{"id": s["id"], "plain": s["plain"], "means": s["means"]} for s in new_hits],
            "nearest": nearest, "levels": st, "readings": rd,
            "baseline": {"call_for": ci["for_session"], "hit_ids": sorted(base_ids)},
            "sp_now": sp_now, "asof": now_label, "mas": mas,
            "sp_missing": None if all(v is not None for v in mas.values()) else "the S&P 500's 50-day or 200-day average could not be worked out (not enough price history), so those levels are not read"}


def fmp_closes(symbol="^GSPC", days_back=330, tries=2):
    """S&P 500 closes oldest first, or None (said, not guessed). Uses the proxy-injected key or FMP_API_KEY."""
    from datetime import datetime, timedelta, timezone
    to = datetime.now(timezone.utc).date()
    frm = to - timedelta(days=days_back)
    url = f"https://financialmodelingprep.com/stable/historical-price-eod/light?symbol={symbol.replace('^', '%5E')}&from={frm}&to={to}"
    req = urllib.request.Request(url, headers={"apikey": os.environ.get("FMP_API_KEY") or "proxy-injected", "User-Agent": "aqev2-triggers/1.0"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                rows = json.loads(r.read().decode())
            return [(x["date"], x["price"]) for x in sorted(rows, key=lambda x: x["date"])]
        except Exception:  # noqa: BLE001
            time.sleep(1.5)
    return None
