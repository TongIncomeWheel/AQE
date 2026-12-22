"""THE GO RECORD (aqev2/PROCESS.md section 5): every GO is scored after the close and again at 5, 10 and 20 sessions.

For each GO: entry = the price at the level (the signal's price), stop = the signal's stop (the day's low at the signal), 1R = entry - stop.
  at the close   the session's 5-minute bars after the signal: stop hit when a later bar's low goes under the stop; R at the session close
  5, 10, 20      the daily bars after the GO session: stop hit when a session's low goes under the stop within that many sessions
                 (the GO day's later bars count too); R at that session's close. A hit stop is scored -1R (out at the stop: no slippage)
LOUD: a GO that cannot be scored (no bars, no stop under the entry) is named with the reason, never left out of the count.
THE SOURCE IS KEPT (PM, 21 Dec 2026: "Bring in committees advance picks"): every entry carries `source` ("His rules" or "Committee pick") and
`committee` (the count, e.g. "Committee pick, 3 of 7", also on a his-rules name the committee advanced). A committee pick is scored exactly
like any GO; `summary.by_source` gives the same counts and averages per source so the two can be compared later.
AQE makes no decision and sets no size: R is arithmetic on the signal's own entry and stop."""
from __future__ import annotations

HORIZONS = (5, 10, 20)
HIS, PICK = "His rules", "Committee pick"   # an entry written before 21 Dec 2026 has no `source`: every GO then was on his rules


def _r(x, d=2):
    return None if x is None else round(x, d)


def entry_of(sig: dict) -> dict:
    """A new record entry from a GO signal (tactics.read). The tests ran at the level; the record is scored from the price the PM could act
    on: the close of the signal's candle (the push), so a candle that closed well past the level is not scored from the level."""
    late = sig.get("late_min")   # seen long after its candle: scored from the check that first gave it
    return {"id": sig["id"], "ticker": sig["ticker"], "session": sig["session"], "bar_end_iso": sig["seen_bar_end_iso"] if late else sig.get("bar_end_iso"), "tactic": sig["tactic"],
            "level_name": sig.get("level_name"), "level": sig["level"], "entry": sig["price_now"] if late else sig.get("price_bar", sig["price"]), "stop": sig["stop"],
            "source": sig.get("source") or HIS, "committee": (sig.get("pick") or {}).get("text"), **({"late_min": late} if late else {}),
            "close": None, **{f"s{n}": None for n in HORIZONS}}


def score_close(e: dict, bars: list) -> dict | None:
    """bars = the GO session's finished regular 5-minute bars [{t, o, h, l, c}] (tactics.bars_regular). None = not scoreable yet."""
    risk = e["entry"] - e["stop"]
    if risk <= 0:
        return {"status": "MISSING", "reason": f"the stop {e['stop']:.2f} is not under the entry {e['entry']:.2f}"}
    if not bars:
        return None
    after = [b for b in bars if b["t"].isoformat(timespec="minutes") >= (e.get("bar_end_iso") or "")]
    hit = any(b["l"] < e["stop"] for b in after)
    last = bars[-1]["c"]
    return {"status": "OK", "price": _r(last), "stop_hit": hit, "r": -1.0 if hit else _r((last - e["entry"]) / risk)}


def score_days(e: dict, daily: list, n: int) -> dict | None:
    """daily = daily bars [{d, l, c}] oldest first, the GO session included. None = fewer than n sessions after the GO yet."""
    risk = e["entry"] - e["stop"]
    if risk <= 0:
        return {"status": "MISSING", "reason": f"the stop {e['stop']:.2f} is not under the entry {e['entry']:.2f}"}
    later = [b for b in daily if b["d"] > e["session"]]
    if len(later) < n:
        return None
    win = later[:n]
    hit = bool((e.get("close") or {}).get("stop_hit")) or any(b["l"] < e["stop"] for b in win)
    return {"status": "OK", "as_of": win[-1]["d"], "price": _r(win[-1]["c"]), "stop_hit": hit,
            "r": -1.0 if hit else _r((win[-1]["c"] - e["entry"]) / risk)}


def pending(rec: dict | None) -> list:
    """Entries still to be scored at some horizon."""
    return [e for e in ((rec or {}).get("entries") or []) if any(e.get(k) is None for k in ("close",) + tuple(f"s{n}" for n in HORIZONS))]


def update(rec: dict | None, go_sigs: list, intraday: dict, daily: dict, session: str, at: str, settled: bool) -> dict:
    """rec = the record so far; go_sigs = today's GO signals; intraday = {ticker: today's 5-minute bars}; daily = {ticker: daily bars};
    settled = the session is over (the close score is written only then). -> the new record with its summary line."""
    entries = {e["id"]: e for e in ((rec or {}).get("entries") or [])}
    for s in go_sigs:
        if s.get("go") and s["id"] not in entries:
            entries[s["id"]] = entry_of(s)
    unscored = []
    for e in entries.values():
        if e["close"] is None and e["session"] == session and settled:
            got = score_close(e, intraday.get(e["ticker"]) or [])
            if got is None:
                unscored.append(f"{e['ticker']} ({e['id']}): no 5-minute bars after the signal")
            else:
                e["close"] = got
        elif e["close"] is None and e["session"] < session:
            dl = [b for b in daily.get(e["ticker"]) or [] if b["d"] == e["session"]]
            if dl:   # missed on its own day: the session's own close and low stand in
                b = dl[0]
                risk = e["entry"] - e["stop"]
                e["close"] = ({"status": "MISSING", "reason": "the stop is not under the entry"} if risk <= 0 else
                              {"status": "OK", "price": _r(b["c"]), "stop_hit": None, "r": _r((b["c"] - e["entry"]) / risk),
                               "note": "scored on the daily bar (the 5-minute bars were not read after the close)"})
            elif e["ticker"] in daily:
                unscored.append(f"{e['ticker']} ({e['id']}): no daily bar for {e['session']}")
        for n in HORIZONS:
            k = f"s{n}"
            if e[k] is None and e["ticker"] in daily:
                e[k] = score_days(e, daily[e["ticker"]], n)
        if any(e.get(k) is None for k in tuple(f"s{n}" for n in HORIZONS)) and e["session"] < session and e["ticker"] not in daily:
            unscored.append(f"{e['ticker']} ({e['id']}): no daily bars read at this check")
    out = {"status": "OK" if not unscored else "PARTIAL", "reason": ("not scored: " + "; ".join(unscored)) if unscored else None,
           "at": at, "rule": "Every GO scored at the session close and at 5, 10 and 20 sessions: stop hit (a low under the signal's stop) "
                             "scores -1R; otherwise R = (close - entry) / (entry - stop). aqev2/PROCESS.md section 5.",
           "entries": sorted(entries.values(), key=lambda e: (e["session"], e.get("bar_end_iso") or "", e["ticker"]))}
    out["summary"] = summary(out["entries"])
    out["line"] = out["summary"]["line"]
    return out


def summary(entries: list) -> dict:
    """One line: how many GOs, how many hit the stop, the average R at each horizon scored so far."""
    def agg(k, es=None):
        sc = [e[k] for e in (entries if es is None else es) if (e.get(k) or {}).get("status") == "OK"]
        if not sc:
            return {"scored": 0}
        rs = [x["r"] for x in sc if x.get("r") is not None]
        return {"scored": len(sc), "stop_hit": sum(1 for x in sc if x.get("stop_hit")), "avg_r": _r(sum(rs) / len(rs)) if rs else None,
                "wins": sum(1 for r in rs if r > 0)}
    keys = ("close",) + tuple(f"s{n}" for n in HORIZONS)
    by = {k: agg(k) for k in keys}
    n = len(entries)
    by_source = {}
    for src in (HIS, PICK):
        es = [e for e in entries if (e.get("source") or HIS) == src]
        by_source[src] = {"count": len(es), **{k: agg(k, es) for k in keys}}
    by["by_source"] = by_source
    if not n:
        return {"count": 0, **by, "line": "No GO yet: the record starts with the first GO."}
    c = by["close"]
    parts = [f"{n} GO{'s' if n != 1 else ''} so far"]
    if c["scored"]:
        parts.append(f"at the close {c['stop_hit']} of {c['scored']} hit the stop, {c['wins']} were up, average {c['avg_r']:+.2f}R")
    else:
        parts.append("none scored at the close yet")
    for h in HORIZONS:
        x = by[f"s{h}"]
        if x["scored"]:
            parts.append(f"after {h} sessions {x['stop_hit']} of {x['scored']} hit the stop, average {x['avg_r']:+.2f}R")
    line = "; ".join(parts) + "."
    pk = by_source[PICK]
    if pk["count"]:   # said only once a committee pick has given a GO: the same counts for the picks alone, beside his rules
        c2, h2 = pk["close"], by_source[HIS]["close"]
        line += (f" Committee picks: {pk['count']} of the {n}"
                 + (f"; at the close {c2['stop_hit']} of {c2['scored']} hit the stop, average {c2['avg_r']:+.2f}R" if c2["scored"] and c2.get("avg_r") is not None else "; none scored at the close yet")
                 + (f" (his rules: {h2['avg_r']:+.2f}R on {h2['scored']})" if h2["scored"] and h2.get("avg_r") is not None else "") + ".")
    return {"count": n, **by, "line": line}
