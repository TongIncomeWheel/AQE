"""The PM's paper book (PM, 8 Dec 2026: "put the paper trades on the desk" and "Update paper book along with every trigger refresh").

PAPER trades are NOT orders. Nothing here places, sizes or suggests an order: the shares, entry, stop and target are the PM's own,
and every number below is arithmetic on them and on his 1R ($620, aegis_fund.md -> one_r_usd).

One file, `paper.json`, on the branch `triggers-data` (the monitor's data branch, the same pattern as ARM ALERTS' armed.json):

    {version: 1, updated_at (SGT words), updated_at_iso, note,
     trades: [{id, ticker, shares, entry, entered_at (SGT words), entered_at_iso, stop, initial_stop (when the stop was raised), stop_on: "trade" | "close", buy_point,
               target (number or null), first_overhead (number or null), size_note, status: "open" | "closed",
               exit, exit_at, exit_at_iso, exit_reason, from}]}

The desk's "Add paper trade" and "Close" buttons write it through the PM's GitHub connector. The 5-minute monitor (monitor.py) only
READS it, except once: when the file is not on the branch yet, the workflow's run creates it from `paper_seed.json` (committed here).
It marks every trade on every check (`mark_trade`) and writes the marks into triggers_status.json as `paper`; book.py marks the same
trades on the last close (`book_block`), so the page has marks before the first check. The monitor never closes a trade: it flags.

The page's JS port (ppMark in dist/index.html) is checked against this file by tests/ui_paper.js (+ tests/paper_gen.py).

    python aqev2/triggers/paper.py --book    # re-mark the paper trades inside dist/triggers.json/js without rebuilding the book
"""
from __future__ import annotations

import json
import math
import re
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import NY, SGT, add_sessions, is_session, sgt_stamp  # noqa: E402
import tier as T  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SEED = HERE / "paper_seed.json"
FILE = "paper.json"
RAW_URL = "https://raw.githubusercontent.com/tongincomewheel/aqe/triggers-data/paper.json"
FUND = ROOT / "aegis" / "plugin" / "aegis-core" / "config" / "aegis_fund.md"
ONE_R_FALLBACK = 620.0
# FUNNEL.md row 16: there is no cap on the stop's distance (the 8% figure was never the PM's): the stop's distance from the entry is REPORTED on every trade.
# The trail rule (PM, 11 Dec 2026: agreed). Once a trade CLOSES at +1R or better (R = its own risk a share, entry minus the first stop), the
# stop goes to breakeven with the fees of both sides; from a close at +2R it trails under the 21-day average, acting on a close under it.
# Raise only. A SUGGESTION on the row: the PM decides, nothing here or in the routine moves a stop.
TRAIL_BE_R, TRAIL_MA_R, TRAIL_MA_DAYS = 1.0, 2.0, 21
FEE_PER_SHARE, FEE_MIN = 0.0145, 1.99   # an estimate a side from Tiger's own BB fills (9 Dec: ~$10 a side on 700 shares), with Tiger's minimum
# The stop ladder (PM, 14 Dec 2026: "improve our SL triggers and notifications", no hard caps). Every open trade says how far its stop is
# (NEAR within 1.5%, CLOSE within 0.5%, HIT through it), how many R are left to the stop, and once HIT and still open, for how many
# sessions and how many R it has given up beyond the plan's exit. Readings only: the monitor never closes a paper trade.
STOP_NEAR_PCT, STOP_CLOSE_PCT = 1.5, 0.5


def _sgt_words_session(at: str | None, ref_iso: str | None) -> str | None:
    """'Sat 12 Dec 03:49 SGT' (a check's time) -> the US session it fell in or after (2026-12-11). None when unreadable."""
    try:
        y = int((ref_iso or "")[:4])
        t = datetime.strptime(f"{y} {at.replace(' SGT', '')}", "%Y %a %d %b %H:%M").replace(tzinfo=SGT).astimezone(NY)
    except Exception:  # noqa: BLE001
        return None
    d = t.date()
    while not is_session(d):
        d -= timedelta(days=1)
    return d.isoformat()


def sessions_through(first: str | None, last: str | None) -> int | None:
    """Trading sessions from first to last, both counted (11 Dec Fri to 14 Dec Mon = 2)."""
    if not first or not last or first[:2] != "20" or last[:2] != "20" or last < first:
        return None
    n, d = 0, date.fromisoformat(first)
    while d.isoformat() <= last:
        n += is_session(d)
        d += timedelta(days=1)
    return n


def one_r() -> float:
    """The PM's 1R in dollars, from aegis_fund.md (one_r_usd); $620 when the file cannot be read."""
    try:
        m = re.search(r"^one_r_usd:\s*([0-9.]+)", FUND.read_text(encoding="utf-8"), re.M)
        if m:
            return float(m.group(1))
    except Exception:  # noqa: BLE001
        pass
    return ONE_R_FALLBACK


def rnd(x, d: int = 2):
    """Round half away from zero (the page's ppRnd does exactly the same, so both print the same numbers)."""
    if x is None:
        return None
    m = 10 ** d
    s = -1 if x < 0 else 1
    return s * math.floor(abs(x) * m + 0.5 + 1e-9) / m + 0.0


def _f(x):
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return None


def day_words(iso: str | None) -> str:
    if not iso:
        return ""
    d = date.fromisoformat(str(iso)[:10])
    return f"{d.day} {d.strftime('%b')}"


def usd(v) -> str:
    """Dollars with the sign of the value itself: "+$21", "-$3"."""
    return f"{'-' if v < 0 else '+'}${abs(rnd(v, 0)):,.0f}"


def rwords(r, v) -> str:
    """R with the sign of the dollars it comes from (so -$3 never reads +0.00R): "-0.00R", "+0.18R"."""
    return f"{'-' if v < 0 else '+'}{abs(rnd(r, 2)):.2f}R"


def entry_session(iso: str | None) -> str | None:
    """The US session a trade was entered in: the New York date, or the next session when it was entered after the 16:00 close or on a day the market is shut."""
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=SGT)
    et = dt.astimezone(NY)
    d = et.date()
    if (et.hour, et.minute) >= (16, 0) or not is_session(d):
        while True:
            d += timedelta(days=1)
            if is_session(d):
                break
    return d.isoformat()


def risk_label(r) -> str | None:
    if r is None:
        return None
    if abs(r - 0.5) <= 0.06:
        return "½R"
    if abs(r - 1) <= 0.08:
        return "1R"
    return f"{rnd(r, 2):.2f}R"


# ---------------------------------------------------------------- reading the file
def seed() -> dict:
    return json.loads(SEED.read_text(encoding="utf-8"))


def valid(d) -> bool:
    return isinstance(d, dict) and isinstance(d.get("trades"), list)


def load(path: Path, create: bool = False) -> tuple[dict | None, dict]:
    """The paper book from the monitor's checkout of triggers-data. -> (doc or None, info {status, reason, source, created}).
    Absent: with `create` (the workflow) the seed is written there, so the first run works without anyone pressing anything;
    without it (a dry run on a laptop) the seed's trades are marked and the block is LOUD. Unreadable: LOUD, nothing marked
    (an older seed could show trades the PM has already closed)."""
    path = Path(path)
    if not path.exists():
        if create:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(SEED.read_text(encoding="utf-8"), encoding="utf-8")
            return seed(), {"status": "OK", "reason": None, "source": "seed", "created": True,
                            "note": "The paper book was not on GitHub yet: this check created it from the seed trades."}
        return seed(), {"status": "MISSING", "source": "seed", "created": False,
                        "reason": "The paper book is not on GitHub yet: the seed trades are shown; the monitor's first run writes the file."}
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return None, {"status": "MISSING", "source": "file", "created": False,
                      "reason": f"The paper book could not be read ({type(exc).__name__}): nothing is marked until it is fixed."}
    if not valid(d):
        return None, {"status": "MISSING", "source": "file", "created": False,
                      "reason": "The paper book is not in the expected shape (no list of trades): nothing is marked until it is fixed."}
    return d, {"status": "OK", "reason": None, "source": "file", "created": False}


def read_remote(timeout: float = 10.0) -> tuple[dict | None, dict]:
    """For book.py: the paper book as it is on triggers-data now (the repo is public). Not there yet: the seed, said so.
    Cannot be reached: the seed, LOUD (the seed may hold trades the PM has closed since)."""
    try:
        req = urllib.request.Request(RAW_URL, headers={"User-Agent": "aqev2-desk/1.0", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read().decode())
        if valid(d):
            return d, {"status": "OK", "reason": None, "source": "triggers-data", "created": False}
        return None, {"status": "MISSING", "source": "triggers-data", "created": False,
                      "reason": "The paper book on GitHub is not in the expected shape: nothing is marked until it is fixed."}
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return seed(), {"status": "MISSING", "source": "seed", "created": False,
                            "reason": "The paper book is not on GitHub yet: the seed trades are shown; the monitor's first run writes the file."}
        why = f"HTTP {exc.code}"
    except Exception as exc:  # noqa: BLE001
        why = type(exc).__name__
    return seed(), {"status": "MISSING", "source": "seed", "created": False,
                    "reason": f"The paper book on GitHub could not be read at the data refresh ({why}): the seed trades are shown and may be out of date."}


def open_tickers(doc: dict | None) -> list:
    return sorted({str(t["ticker"]).upper() for t in (doc or {}).get("trades", []) if t.get("status", "open") == "open" and t.get("ticker")})


# ---------------------------------------------------------------- marking one trade
_RAISE = re.compile(r"stop raised from [0-9.]+ to ([0-9.]+)[^;]*?(\w{3} \d{1,2} \w{3} \d{2}:\d{2}) SGT")
_MONS = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def stop_session(t: dict, es: str | None) -> str | None:
    """The first US session the CURRENT stop applies to (PM, 18 Dec: a raised stop must not be 'hit' by bars from before the raise).
    The first stop: the entry session. A raised stop (stop above initial_stop): `stop_set_at_iso` when the raise wrote it, else the time in the raise
    note in levels_from ("stop raised from A to B ... Thu 17 Dec 22:38 SGT"), as a session the same way as an entry; None = not known (the caller
    then tests only the current quote's own session)."""
    st, ist = _f(t.get("stop")), _f(t.get("initial_stop"))
    if ist is None or st is None or st <= ist + 0.005:
        return es
    if t.get("stop_set_at_iso"):
        return entry_session(t["stop_set_at_iso"])
    hit = None
    for m in _RAISE.finditer(str(t.get("levels_from") or "")):
        if abs(float(m.group(1).rstrip(".")) - st) < 0.005:
            hit = m
    if not hit:
        return None
    try:
        _, dd, mon, hm = hit.group(2).split(" ")
        y = int(str(t.get("entered_at_iso") or "")[:4] or datetime.now(SGT).year)
        mi = _MONS[mon]
        if t.get("entered_at_iso") and mi < int(str(t["entered_at_iso"])[5:7]):
            y += 1   # raised in the new year
        return entry_session(f"{y:04d}-{mi:02d}-{int(dd):02d}T{hm}:00+08:00")
    except (ValueError, KeyError):
        return None


def counts_from(t: dict, voids: dict | None = None, session: str | None = None) -> datetime | None:
    """The time the current stop starts to count (PM, 24 Dec 2026: FOX's stop was called hit on a low made three hours before the entry): the
    entry, the raise when it wrote its time, or the correction of a false stop hit, whichever is latest. None when that is not inside a session's
    regular hours (then whole sessions count, stop_session). session = only when it falls in that session."""
    st, ist = _f(t.get("stop")), _f(t.get("initial_stop"))
    v = (voids or {}).get(f"stop-{t.get('id')}-{st:.2f}") if st is not None else None
    at = []
    for iso in (t.get("entered_at_iso"), t.get("stop_set_at_iso") if None not in (st, ist) and st > ist + 0.005 else None, (v or {}).get("at_iso")):
        try:
            d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        except ValueError:
            continue
        at.append(d if d.tzinfo else d.replace(tzinfo=SGT))
    if not at:
        return None
    et = max(at).astimezone(NY)
    if not is_session(et.date()) or not (9, 30) <= (et.hour, et.minute) < (16, 0) or (session and et.date().isoformat() != session):
        return None
    return et


def hit_seen(m: dict) -> datetime | None:
    """When a mark's stop hit was FIRST seen (its "at" words, kept as the hit is carried from check to check; to the minute), else the mark's own
    time. A correction takes away every hit first seen before it, also one a check carried on after the correction was written (VNT, 25 Dec)."""
    try:
        mk = datetime.fromisoformat(str(m.get("marked_at_iso")).replace("Z", "+00:00"))
    except ValueError:
        return None
    try:
        _, dd, mon, hm = str((m.get("stop_hit") or {}).get("at")).replace(" SGT", "").split(" ")
        loc = mk.astimezone(SGT)
        d = datetime.fromisoformat(f"{loc.year - (_MONS[mon] > loc.month):04d}-{_MONS[mon]:02d}-{int(dd):02d}T{hm}:00+08:00")
        return min(d, mk)
    except (ValueError, KeyError):
        return mk


def _prior(priors, pred):
    for p in priors or []:
        if p and pred(p):
            return p
    return None


def mark_trade(t: dict, q: dict | None, ctx: dict, priors=None, r1: float | None = None, voids: dict | None = None) -> dict:
    """One trade's mark. q = {price, high, low, date, prev_close, bars?} (bars = finished daily bars [{d, h, l, c}], oldest first, when the
    caller has them: book.py). ctx = {phase: open | premarket | closed, at (SGT words), at_iso}. priors = earlier marks of this trade
    (the last check's, then the book's): a stop hit, a confirmed close and a reached target are carried, on the same levels only.
    On the day the stop starts to count (counts_from) only the 5-minute candles that began after it are read (q["m5"], [{t, h, l}]) and the price
    now; without them, the price now alone: never the whole day's high and low."""
    r1 = float(r1 or ONE_R_FALLBACK)
    tk = str(t.get("ticker", "")).upper()
    sh, en, stop = _f(t.get("shares")), _f(t.get("entry")), _f(t.get("stop"))
    bp, tg, fo = _f(t.get("buy_point")), _f(t.get("target")), _f(t.get("first_overhead"))
    on = "close" if t.get("stop_on") == "close" else "trade"
    es = entry_session(t.get("entered_at_iso"))
    risk = (en - stop) * sh if None not in (en, stop, sh) else None
    rr = risk / r1 if risk is not None else None
    sfe = (en - stop) / en * 100 if None not in (en, stop) and en else None
    m = {"id": t.get("id"), "ticker": tk, "one_r": r1, "stop": stop, "stop_on": on, "buy_point": bp, "entry_session": es,
         "risk_usd": rnd(risk), "risk_r": rnd(rr), "risk_label": risk_label(rr), "stop_from_entry_pct": rnd(sfe, 1),
         "marked_at": ctx.get("at"), "marked_at_iso": ctx.get("at_iso"), "phase": ctx.get("phase")}
    if t.get("status") == "closed":
        ex = _f(t.get("exit"))
        pnl = (ex - en) * sh if None not in (ex, en, sh) else None
        m.update({"state": "closed", "exit": ex, "exit_at": t.get("exit_at"), "exit_reason": t.get("exit_reason"),
                  "pnl_usd": rnd(pnl), "pnl_r": rnd(pnl / r1 if pnl is not None else None), "pnl_pct": rnd((ex / en - 1) * 100 if ex and en else None, 1)})
        m["sentence"] = (f"{tk} closed at {rnd(ex):.2f}" + (f" ({t.get('exit_at')})" if t.get("exit_at") else "") + f": {usd(pnl)}, {rwords(pnl / r1, pnl)}"
                         + (f" ({t['exit_reason']})" if t.get("exit_reason") else "") + ".") if pnl is not None else f"{tk} closed; the exit price is missing."
        return m
    same_stop = lambda p: p.get("stop") == stop and p.get("stop_on") == on   # noqa: E731
    px = _f((q or {}).get("price"))
    qd = (q or {}).get("date")
    if px is None:
        p = _prior(priors, lambda p: same_stop(p) and p.get("state") == "open")
        if p:   # no price at this check: the last mark is shown, with its time
            return {**p, "stale": True, "note": f"no price at this check; this is the mark of {p.get('marked_at')}"}
        m.update({"state": "no_price", "sentence": f"{tk}: no price at this check, so it is not marked."})
        return m
    if es and qd and qd < es:
        m.update({"state": "before_entry", "price_date": qd,
                  "sentence": f"{tk} was entered in the {day_words(es)} session; the last price in hand is from {day_words(qd)}, so it is not marked yet."})
        return m
    hi, lo, pc = _f(q.get("high")), _f(q.get("low")), _f(q.get("prev_close"))
    bars = [b for b in (q.get("bars") or []) if not es or b["d"] >= es]
    cf = counts_from(t, voids)
    cd = cf.date().isoformat() if cf else None
    if cd and qd == cd:
        after = [b for b in q.get("m5") or [] if b["t"] >= cf]
        hi, lo = max([b["h"] for b in after] + [px]), min([b["l"] for b in after] + [px])
    ss = stop_session(t, es) or qd   # the stop is tested only on sessions since it was set (a raised stop of unknown date: this quote's own session)
    sbars = [b for b in bars if (not ss or b["d"] >= ss) and (not cd or (b["d"] >= cd if on == "close" else b["d"] > cd))]
    vd = (voids or {}).get(f"stop-{t.get('id')}-{stop:.2f}") if stop is not None else None
    if vd:   # a stop hit that was corrected is not carried
        priors = [p for p in priors or [] if not (p and p.get("stop_hit") and hit_seen(p) and hit_seen(p) <= datetime.fromisoformat(vd["at_iso"]))]
    ok_on = lambda h: not ss or not isinstance(h.get("on"), str) or h["on"][:2] != "20" or h["on"] >= ss   # noqa: E731
    pnl = (px - en) * sh
    m.update({"state": "open", "price": rnd(px), "price_date": qd, "basis": {"open": "live", "premarket": "last close"}.get(ctx.get("phase"), "close"),
              "pnl_usd": rnd(pnl), "pnl_r": rnd(pnl / r1), "pnl_pct": rnd((px / en - 1) * 100, 1),
              "stop_dist_pct": rnd((px - stop) / px * 100, 1)})
    # the stop: a TRADE under it (stop_on "trade"), or a CLOSE under it (stop_on "close": under it during the session only warns)
    hit = None
    if on == "trade":
        b = next((b for b in sbars if b.get("l") is not None and b["l"] < stop), None)
        if b:
            hit = {"state": "HIT", "on": b["d"], "price": b["l"]}
        elif lo is not None and lo < stop:
            hit = {"state": "HIT", "on": qd, "price": lo}
        elif px < stop:
            hit = {"state": "HIT", "on": qd, "price": px}
    else:
        b = next((b for b in sbars if b.get("c") is not None and b["c"] < stop), None)
        if b:
            hit = {"state": "HIT_CLOSE", "on": b["d"], "price": b["c"]}
        elif ctx.get("phase") in ("closed", "premarket") and px < stop:
            hit = {"state": "HIT_CLOSE", "on": qd, "price": px}
        elif ctx.get("phase") == "open" and pc is not None and qd and es and qd > es and pc < stop:
            hit = {"state": "HIT_CLOSE", "on": "the previous session", "price": pc}
    if hit is None:
        p = _prior(priors, lambda p: same_stop(p) and p.get("stop_state") in ("HIT", "HIT_CLOSE") and ok_on(p.get("stop_hit") or {}))
        if p:
            hit = dict(p.get("stop_hit") or {})
            hit["state"] = p["stop_state"]
    if hit and vd:
        m["stop_again"] = True   # a new hit after a corrected one: its alert needs its own id
    if hit:
        p = _prior(priors, lambda p: same_stop(p) and p.get("stop_state") == hit["state"] and p.get("stop_hit"))
        m["stop_state"] = hit["state"]
        ph_ = (p or {}).get("stop_hit") or {}
        at = ph_.get("at") or ctx.get("at")
        # the FIRST breach is kept (its session, price and time); the low since then is carried beside it
        ons = [x for x in (ph_.get("on"), hit.get("on"), _sgt_words_session(ph_.get("at"), ctx.get("at_iso"))) if x and str(x)[:2] == "20"]
        first_on = min(ons) if ons else (ph_.get("on") or hit.get("on"))
        keep = ph_.get("price") is not None and ph_.get("on") and (not hit.get("on") or str(ph_["on"]) <= str(hit["on"]))
        first_px = _f(ph_.get("price")) if keep else _f(hit.get("price"))
        lows = [x for x in (_f(ph_.get("low_since")), _f(ph_.get("price")), _f(hit.get("price")), lo if on == "trade" else None, px) if x is not None]
        m["stop_hit"] = {"on": first_on, "price": rnd(first_px), "at": at, "low_since": rnd(min(lows)) if lows else None}
    elif on == "close" and ctx.get("phase") == "open" and px < stop:
        m["stop_state"] = "UNDER"
    else:
        m["stop_state"] = "OK"
    # the stop ladder: R at the stop (the plan's exit), R left to it from here, the zone, and the cost of a hit stop still open
    m["r_at_stop"] = rnd((stop - en) * sh / r1)
    m["r_to_stop"] = rnd((px - stop) * sh / r1)
    d_ = m["stop_dist_pct"]
    if m["stop_state"] in ("HIT", "HIT_CLOSE"):
        m["stop_zone"] = "HIT"
        m["hit_sessions"] = sessions_through(m["stop_hit"].get("on"), qd)
        m["beyond_plan_r"] = rnd(min(0.0, (px - stop) * sh / r1))
        m["beyond_plan_usd"] = rnd(min(0.0, (px - stop) * sh))
    else:
        m["stop_zone"] = "UNDER" if m["stop_state"] == "UNDER" else "CLOSE" if d_ <= STOP_CLOSE_PCT else "NEAR" if d_ <= STOP_NEAR_PCT else "OK"
    # confirmed on the close: the entry session's close at or above the buy point, once that session has closed
    conf = {"state": "none"} if bp is None else {"state": "unknown", "session": es}
    if bp is not None and es:
        b = next((b for b in bars if b["d"] == es), None)
        close = None
        if b and b.get("c") is not None:
            close = b["c"]
        elif qd == es and ctx.get("phase") in ("closed", "premarket"):
            close = px
        elif qd and qd > es and pc is not None and add_sessions(es, 1) == qd:
            close = pc
        if close is not None:
            conf = {"state": "yes" if close >= bp else "no", "session": es, "close": rnd(close)}
        elif qd == es and ctx.get("phase") == "open":
            conf = {"state": "pending", "session": es}
        else:
            p = _prior(priors, lambda p: p.get("buy_point") == bp and (p.get("confirm") or {}).get("state") in ("yes", "no"))
            if p:
                conf = dict(p["confirm"])
    m["confirm"] = conf
    # the target (or the first overhead when there is no target)
    if tg is not None:
        m["target"] = tg
        m["target_dist_pct"] = rnd((tg / px - 1) * 100, 1)
        bh = next((b for b in bars if b.get("h") is not None and b["h"] >= tg and b["d"] != cd), None)
        if bh or (hi is not None and hi >= tg) or px >= tg:
            m["target_hit"] = {"on": bh["d"] if bh else qd, "price": rnd(bh["h"] if bh else max(hi or px, px))}
        else:
            p = _prior(priors, lambda p: p.get("target") == tg and p.get("target_hit"))
            if p:
                m["target_hit"] = p["target_hit"]
    if fo is not None:
        m["first_overhead"] = fo
        m["overhead_dist_pct"] = rnd((fo / px - 1) * 100, 1)
    allbars = q.get("hist") or q.get("bars") or []   # hist = the monitor's daily bars for a held name (the 21-day average needs 21 closes)
    closes = [b["c"] for b in bars]
    if q.get("hist"):   # finished closes since the entry that the check's own bars do not carry (the trail rule's best close)
        have = {b["d"] for b in bars}
        closes = sorted([(b["d"], b["c"]) for b in q["hist"] if b.get("c") is not None and (not es or b["d"] >= es) and b["d"] not in have] + [(b["d"], b["c"]) for b in bars])
        closes = [c for _, c in closes]
    if ctx.get("phase") in ("closed", "premarket") and qd and (not es or qd >= es) and not any(b["d"] == qd for b in bars + list(q.get("hist") or [])):
        closes.append(px)   # the session is over: its close counts
    cs = [b["c"] for b in allbars if b.get("c") is not None]
    ma21 = sum(cs[-TRAIL_MA_DAYS:]) / TRAIL_MA_DAYS if len(cs) >= TRAIL_MA_DAYS else None
    m["trail"] = trail(t, m, closes, ma21, priors)
    m["sentence"] = sentence(tk, m, stop, on, tg, fo)
    return m


def ceil_cent(x: float) -> float:
    return math.ceil(x * 100 - 1e-9) / 100


def trail(t: dict, m: dict, closes: list, ma21, priors=None) -> dict:
    """The trail rule's reading for one open trade. closes = the closes since the entry session (finished days; the day's close once the
    session is over); ma21 = the 21-day average on the last close (None when not in hand). Earlier marks of the same trade (same entry and
    first stop) give the best close and the average when this check has no daily bars (the monitor)."""
    sh, en, stop = _f(t.get("shares")), _f(t.get("entry")), _f(t.get("stop"))
    ist = _f(t.get("initial_stop")) or stop
    if None in (sh, en, ist) or not sh or en <= ist:
        return {"step": "none", "suggest": None, "text": None}
    rps = en - ist
    fee = max(FEE_MIN, FEE_PER_SHARE * sh)
    be = ceil_cent(en + 2 * fee / sh)
    p = _prior(priors, lambda p: (p.get("trail") or {}).get("entry") == en and (p.get("trail") or {}).get("risk_per_share") == rnd(rps, 4))
    pt = (p or {}).get("trail") or {}
    best = max([c for c in closes if c is not None] + ([pt["best_close"]] if pt.get("best_close") is not None else []), default=None)
    if ma21 is None and pt.get("ma21") is not None:
        ma21 = pt["ma21"]
    out = {"entry": en, "risk_per_share": rnd(rps, 4), "best_close": rnd(best), "best_close_r": rnd((best - en) / rps) if best is not None else None,
           "breakeven": be, "fees_est": rnd(2 * fee), "ma21": rnd(ma21), "step": "none", "suggest": None, "acts_on": None, "text": None}
    if best is None or (best - en) / rps < TRAIL_BE_R:
        return out
    r = (best - en) / rps
    if r >= TRAIL_MA_R and ma21 is not None:
        lvl, on = (rnd(ma21), "close") if rnd(ma21) > be else (be, "trade")
        out.update({"step": "trail21", "level": lvl})
        why = f"its best close {best:.2f} is +{r:.1f}R on the trade's own risk ({rps:.2f} a share), so the rule trails the stop under the 21-day average ({rnd(ma21):.2f})" + (
            f", not below breakeven with fees ({be:.2f})" if on == "trade" else ", acting on a close under it")
    else:
        lvl, on = be, "trade"
        out.update({"step": "breakeven", "level": lvl})
        why = f"its best close {best:.2f} is +{r:.1f}R on the trade's own risk ({rps:.2f} a share), so the rule raises the stop to breakeven with fees of both sides ({be:.2f}, fees about ${2 * fee:.0f})" + (
            "; the 21-day average is not in hand for the +2R step" if r >= TRAIL_MA_R else "")
    if stop is not None and lvl > stop + 0.005:
        out.update({"suggest": lvl, "acts_on": on, "text": f"Trail rule: {why}. Suggested stop {lvl:.2f} (now {stop:.2f}); your call, nothing moves it"})
    else:
        out["text"] = f"Trail rule: {why}; the stop at {stop:.2f} is already at or above it"
    return out


def sentence(tk: str, m: dict, stop, on, tg, fo) -> str:
    pct = m["pnl_pct"]
    s = f"{tk} is {abs(pct):.1f}% {'above' if m['pnl_usd'] >= 0 else 'below'} entry, {rwords(m['pnl_r'], m['pnl_usd'])} ({usd(m['pnl_usd'])})"
    st, d = m["stop_state"], m["stop_dist_pct"]
    if st == "HIT":
        h = m["stop_hit"]
        low = h.get("low_since") if h.get("low_since") is not None else h["price"]
        s += f"; STOP HIT: it traded under the {stop:.2f} stop" + (f" on {day_words(h['on'])}" if h.get("on") and h["on"][:2] == "20" else "") + f" (lowest since {low:.2f})"
        s += _hit_cost(m) + ". The monitor flags it and never closes a paper trade"
    elif st == "HIT_CLOSE":
        h = m["stop_hit"]
        s += f"; STOP HIT ON THE CLOSE: it closed at {h['price']:.2f}" + (f" on {day_words(h['on'])}" if h.get("on") and h["on"][:2] == "20" else f" in {h.get('on')}" if h.get("on") else "") + f", under the {stop:.2f} stop" + _hit_cost(m) + ". The monitor flags it and never closes a paper trade"
    elif st == "UNDER":
        s += f"; it is under the {stop:.2f} stop now ({abs(d):.1f}% under), which acts only on the close"
    else:
        z = {"CLOSE": "VERY CLOSE TO THE STOP: ", "NEAR": "NEAR THE STOP: "}.get(m.get("stop_zone"), "")
        s += f"; {z}the stop at {stop:.2f} is {d:.1f}% below ({abs(m['r_to_stop']):.2f}R left before the plan's exit at {m['r_at_stop']:+.2f}R)" + (
            ", and acts only on a close under it" if on == "close" else "")
    if m.get("stop_from_entry_pct") is not None:   # the distance, reported (FUNNEL.md row 16: no cap)
        s += f" (the stop was {m['stop_from_entry_pct']:.1f}% under the entry)"
    if tg is not None:
        if m.get("target_hit"):
            s += f"; the {tg:.2f} target was reached (high {m['target_hit']['price']:.2f})"
        else:
            s += f"; the {tg:.2f} target is {m['target_dist_pct']:.1f}% above"
    elif fo is not None:
        od = m["overhead_dist_pct"]
        s += f"; the first overhead at {fo:.2f} is {od:.1f}% above" if od > 0 else f"; it is through the first overhead at {fo:.2f}"
    tr = (m.get("trail") or {}).get("text")
    return s + "." + (f" {tr}." if tr else "")


def _hit_cost(m: dict) -> str:
    """', through it for 2 sessions; the plan's exit was -0.49R, now -0.76R: 0.27R given up beyond the plan'"""
    n, bp, ras = m.get("hit_sessions"), m.get("beyond_plan_r"), m.get("r_at_stop")
    out = f", through it for {n} session{'' if n == 1 else 's'}" if n else ""
    if bp is not None and ras is not None:
        out += f"; the plan's exit was {ras:+.2f}R, it is {m['pnl_r']:+.2f}R now" + (f": {abs(bp):.2f}R given up beyond the plan" if bp < 0 else "")
    return out


# ---------------------------------------------------------------- the whole book
def summarise(trades: list, marks: dict) -> dict:
    op = [t for t in trades if t.get("status", "open") == "open"]
    cl = [t for t in trades if t.get("status") == "closed"]
    om = [marks.get(t.get("id")) or {} for t in op]
    priced = [x for x in om if x.get("state") == "open"]
    o_usd = sum(x["pnl_usd"] for x in priced)
    c_usd = sum((marks.get(t.get("id")) or {}).get("pnl_usd") or 0 for t in cl)
    r1 = next((x.get("one_r") for x in om if x.get("one_r")), None) or ONE_R_FALLBACK
    out = {"open": len(op), "closed": len(cl), "marked": len(priced), "open_pnl_usd": rnd(o_usd), "open_pnl_r": rnd(o_usd / r1),
           "closed_pnl_usd": rnd(c_usd), "closed_pnl_r": rnd(c_usd / r1),
           "stop_hit": sorted(x["ticker"] for x in om if x.get("stop_state") in ("HIT", "HIT_CLOSE")),
           "under_stop": sorted(x["ticker"] for x in om if x.get("stop_state") == "UNDER"),
           "target_hit": sorted(x["ticker"] for x in om if x.get("target_hit")),
           "not_marked": sorted(x.get("ticker") or "" for x in om if x.get("state") != "open"),
           "trail": sorted(f"{x['ticker']} to {x['trail']['suggest']:.2f}" for x in om if (x.get("trail") or {}).get("suggest") is not None)}
    hits = [x for x in om if x.get("stop_zone") == "HIT"]
    out["hit_open"] = [{"id": x.get("id"), "ticker": x.get("ticker"), "sessions": x.get("hit_sessions"), "pnl_r": x.get("pnl_r"),
                        "r_at_stop": x.get("r_at_stop"), "beyond_plan_r": x.get("beyond_plan_r")} for x in hits]
    out["beyond_plan_r"] = rnd(sum(x.get("beyond_plan_r") or 0 for x in hits))
    out["beyond_plan_usd"] = rnd(sum(x.get("beyond_plan_usd") or 0 for x in hits))
    out["near_stop"] = [{"id": x.get("id"), "ticker": x.get("ticker"), "zone": x["stop_zone"], "dist_pct": x.get("stop_dist_pct"),
                         "r_to_stop": x.get("r_to_stop")} for x in priced if x.get("stop_zone") in ("NEAR", "CLOSE", "UNDER")]
    left = [x for x in priced if x.get("stop_zone") != "HIT" and x.get("r_to_stop") is not None]
    out["r_left_to_stops"] = rnd(sum(x["r_to_stop"] for x in left))   # if every stop not yet hit is hit from here, the book loses this much more
    risk = sum(x.get("risk_usd") or 0 for x in om)   # open risk: every open trade's shares times entry minus stop (PM, 9 Dec: "the total open risk in R")
    out["open_risk_usd"], out["open_risk_r"] = rnd(risk), rnd(risk / r1)
    h = f"{len(op)} paper trade{'' if len(op) == 1 else 's'} open"
    if priced:
        h += f", together {rwords(o_usd / r1, o_usd)} ({usd(o_usd)})" + (f" on the {len(priced)} marked" if len(priced) < len(op) else "")
    if op:
        h += f"; open risk {abs(rnd(risk / r1, 2)):.2f}R (${abs(rnd(risk, 0)):,.0f}) from the entries to the stops"
    if out["not_marked"]:
        h += f"; not marked yet: {', '.join(out['not_marked'])}"
    if hits:
        def _w(x):
            bits = [f"{x['sessions']} session{'' if x['sessions'] == 1 else 's'}"] if x.get("sessions") else []
            if (x.get("beyond_plan_r") or 0) < 0:
                bits.append(f"{abs(x['beyond_plan_r']):.2f}R beyond its plan")
            return x["ticker"] + (f" ({', '.join(bits)})" if bits else "")
        h += f"; STOP HIT and still open: {', '.join(_w(x) for x in out['hit_open'])}"
        if out["beyond_plan_r"] < 0:
            h += f": {abs(out['beyond_plan_r']):.2f}R (${abs(out['beyond_plan_usd']):,.0f}) given up beyond the plan's exits so far, and closing is your call"
    if out["near_stop"]:
        h += "; near the stop: " + ", ".join(f"{x['ticker']} {x['dist_pct']:.1f}% away ({abs(x['r_to_stop']):.2f}R left)" for x in out["near_stop"])
    if left:
        h += f"; if every stop not yet hit is hit from here, the book gives up another {abs(out['r_left_to_stops']):.2f}R"
    if out["under_stop"]:
        h += f"; under the stop now (acts on the close): {', '.join(out['under_stop'])}"
    if out["target_hit"]:
        h += f"; target reached: {', '.join(out['target_hit'])}"
    if out["trail"]:
        h += f"; the trail rule suggests raising the stop: {', '.join(out['trail'])}"
    if cl:
        h += f". {len(cl)} closed, together {rwords(c_usd / r1, c_usd)} ({usd(c_usd)})"
    out["headline"] = h + "."
    return out


def block(doc: dict | None, info: dict, quotes: dict, ctx: dict, prev_block: dict | None = None, book_block_: dict | None = None, r1: float | None = None, voids: dict | None = None) -> dict:
    """The `paper` block of the status file (and of the book): the trades as read, one mark per trade, the summary. LOUD when the file is missing."""
    r1 = r1 or one_r()
    out = {"status": info.get("status", "OK"), "reason": info.get("reason"), "source": info.get("source"), "created": bool(info.get("created")),
           "note": info.get("note"), "one_r": r1, "phase": ctx.get("phase"), "marked_at": ctx.get("at"), "marked_at_iso": ctx.get("at_iso"),
           "updated_at": (doc or {}).get("updated_at"), "updated_at_iso": (doc or {}).get("updated_at_iso"), "trades": (doc or {}).get("trades") if doc else None,
           "marks": {}, "summary": None, "headline": None}
    if doc is None:
        return out
    pm = (prev_block or {}).get("marks") or {}
    bm = (book_block_ or {}).get("marks") or {}
    for t in doc.get("trades", []):
        tk = str(t.get("ticker", "")).upper()
        out["marks"][t.get("id")] = mark_trade(t, quotes.get(tk), ctx, [pm.get(t.get("id")), bm.get(t.get("id"))], r1, voids)
    out["summary"] = summarise(doc.get("trades", []), out["marks"])
    out["headline"] = out["summary"]["headline"]
    no_px = [x["ticker"] for t in doc.get("trades", []) if t.get("status", "open") == "open" for x in [out["marks"][t.get("id")]] if x.get("state") == "no_price" or x.get("stale")]
    if no_px and out["status"] == "OK":
        out["status"] = "PARTIAL"
        out["reason"] = f"No price for {', '.join(sorted(no_px))} at this check: {'its row shows' if len(no_px) == 1 else 'their rows show'} the last mark, or none."
    return out


def bars_of(chart: dict | None) -> list:
    if not chart or not chart.get("d"):
        return []
    return [{"d": d, "h": h, "l": lo, "c": c} for d, h, lo, c in zip(chart["d"], chart.get("h") or [], chart.get("l") or [], chart.get("c") or []) if c is not None]


def quotes_from_charts(tickers, charts: dict, stocks: dict) -> dict:
    """book.py: the last finished bar of each paper name (its chart's bars, so a stop hit or a confirmed close since the entry is seen),
    or the stock's last close in the book when no chart is in hand."""
    out = {}
    for tk in tickers:
        b = bars_of(charts.get(tk))
        if b:
            out[tk] = {"price": b[-1]["c"], "high": b[-1]["h"], "low": b[-1]["l"], "date": b[-1]["d"], "prev_close": b[-2]["c"] if len(b) > 1 else None, "bars": b}
            continue
        r = (stocks.get(tk) or {}).get("ref") or {}
        if r.get("close") is not None:
            out[tk] = {"price": r["close"], "high": r.get("high"), "low": r.get("low"), "date": r.get("close_date"), "prev_close": r.get("prev_close")}
    return out


def book_block(charts: dict, stocks: dict, built_at: str, built_at_iso: str, doc_info=None) -> dict:
    """The paper marks on the last close, for the book (the page shows them until the first monitor check)."""
    doc, info = doc_info or read_remote()
    tks = open_tickers(doc)
    missing = [tk for tk in tks if tk not in charts and tk not in stocks]
    if missing:   # a paper name no module charts: its daily chart from the AQEv2 price file, when this machine has it
        try:
            import candidates as CD
            charts = {**charts, **CD.panel_charts(missing, datetime.now(NY).date().isoformat())}
        except Exception:  # noqa: BLE001
            pass
    q = quotes_from_charts(tks, charts, stocks)
    return block(doc, info, q, {"phase": "closed", "at": built_at, "at_iso": built_at_iso})


def patch_book(book_path: Path | None = None) -> dict:
    """Re-mark the paper trades inside the existing dist/triggers.json and triggers.js, without rebuilding the book
    (a full rebuild needs the price file, which only the build machine has)."""
    import book as BK
    bp = Path(book_path) if book_path else BK.DIST / "triggers.json"
    book = json.loads(bp.read_text(encoding="utf-8"))
    charts = {**BK._ref_charts(), **(book.get("charts") or {})}
    stocks = {s["ticker"]: s for s in book.get("stocks", [])}
    now = datetime.now(SGT)
    di = read_remote()
    book["paper"] = book_block(charts, stocks, sgt_stamp(now), now.isoformat(timespec="seconds"), doc_info=di)
    try:   # the held book reads the same marks (held.py, PM 18 Dec)
        import held as HB
        import candidates as CD
        book["held_book"] = HB.book_block(charts, book["paper"], di[0], di[1], HB.read_journal(), book.get("session"), sgt_stamp(now),
                                          now.isoformat(timespec="seconds"), panel_charts=CD.panel_charts)
    except Exception as exc:  # noqa: BLE001
        book["held_book"] = {"status": "MISSING", "reason": f"The held book could not be read ({type(exc).__name__}: {exc}).", "names": [], "alerts": [], "real_positions": None}
    bp.write_text(json.dumps(book, indent=1, default=str), encoding="utf-8")
    bp.with_suffix(".js").write_text("window.AQE_TRIGGERS=" + json.dumps({k: v for k, v in book.items() if k != "live_ref"}, default=str).replace("</", "<\\/") + ";\n", encoding="utf-8")
    return book["paper"]


if __name__ == "__main__":
    if "--book" in sys.argv:
        p = patch_book()
        print(f"{p['status']} · {p.get('reason') or ''} · {p.get('headline')}")
        for t in p.get("trades") or []:
            print("  ", p["marks"][t["id"]]["sentence"])
    else:
        print(__doc__)
