"""THE COCKPIT'S ENGINE: every rule of the AQEv2 Cockpit, as pure functions. No web code, no broker, no network.

The law (PM, 21 Dec 2026): every rule lives here, not on the page. The page can be wrong or out of date; this still refuses.
The page's live ticket is a JavaScript mirror of the functions marked MIRRORED below, checked against them by
tests/ui_cockpit.js. AQE makes no decision: the only size is arithmetic on the PM's own 1R, and every order is the PM's click.

  sizing        size(): risk is the WHOLE loss at the stop (distance, spread, both fees); the largest whole share count inside
                the budget; rounded down; refused when one share is over.                                         MIRRORED
  fees          fee(): one function, the schedule chosen in config.json and labelled.                             MIRRORED
  stop choices  stop_choices(): the day's low, the last FINISHED 5, 15 or 30-minute candle, the last finished candle that
                closed under VWAP, the pre-market low, a typed price. Never a forming candle; says which candle.
  sessions      session_at(): rules on New York time, shown in Singapore time; holidays and early closes from
                triggers/common.py; refuses when the calendar has run out.
  R             lots_view(), position_row(): R from the ORIGINAL stop stored with the trade; share-weighted after an add;
                None (a dash on the page) when the original stop is unknown.                                      MIRRORED
  suggestions   suggestion(): one line under a position from the configured rule set. Never an action.
  risk          risk_mode(): normal or reduced from the closed-trade R curve against its 10-point average.        MIRRORED
  totals        totals(), reminders(): never a partial total; "No limit" when a share has no stop.                 MIRRORED
  the entry     review_entry(): the numbers the PM saw against fresh ones; refuses with ONE plain reason.         MIRRORED
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "triggers"))
import common as CAL  # noqa: E402  (the sessions calendar: HOLIDAYS, EARLY_CLOSES, CALENDAR_UNTIL)

NY = ZoneInfo("America/New_York")
SGT = ZoneInfo("Asia/Singapore")
CONFIG = HERE / "config.json"
EPS = 1e-9


class Refuse(Exception):
    """The engine will not do it. str(exc) is ONE plain sentence for the PM."""


def rnd(x, d: int = 2):
    """Round half away from zero (the page's tcRnd does exactly the same, so both print the same numbers)."""
    if x is None:
        return None
    m = 10 ** d
    s = -1 if x < 0 else 1
    return s * math.floor(abs(x) * m + 0.5 + 1e-9) / m + 0.0


def num(x, what: str) -> float:
    """A positive, finite number or a refusal that names what was wrong (missing, text, zero, negative)."""
    if x is None or x == "" or isinstance(x, bool):
        raise Refuse(f"{what} is missing.")
    if isinstance(x, str):
        try:
            x = float(x.replace(",", "").strip())
        except ValueError:
            raise Refuse(f"{what} is not a number.") from None
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise Refuse(f"{what} is not a number.") from None
    if not math.isfinite(v):
        raise Refuse(f"{what} is not a number.")
    if v <= 0:
        raise Refuse(f"{what} must be above zero.")
    return v


# ---------------------------------------------------------------- config and the fund file (read only)
def load_config(path: Path | None = None) -> dict:
    cfg = json.loads(Path(path or CONFIG).read_text(encoding="utf-8"))
    check_config(cfg)
    return cfg


def check_config(cfg: dict) -> None:
    """Refuse to start on a risk setting that is missing, zero, negative or above the ceiling."""
    r = cfg.get("risk") or {}
    for k in ("normal_r", "reduced_r"):
        v = r.get(k)
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v) or v <= 0:
            raise Refuse(f"The cockpit will not start: the risk setting {k} is missing, zero or negative.")
        if r.get("max_r") is not None and v > r["max_r"] + EPS:
            raise Refuse(f"The cockpit will not start: the risk setting {k} ({v:g}R) is above the ceiling of {r['max_r']:g}R.")
    if (cfg.get("fees") or {}).get("default") not in ((cfg.get("fees") or {}).get("schedules") or {}):
        raise Refuse("The cockpit will not start: the fee schedule named in the settings is not in the settings.")
    if cfg.get("rule_set") not in (cfg.get("rule_sets") or {}):
        raise Refuse("The cockpit will not start: the rule set named in the settings is not in the settings.")


def schedule(cfg: dict, key: str | None = None) -> dict:
    f = cfg["fees"]
    k = key or f["default"]
    return {"key": k, **f["schedules"][k]}


def fund(cfg: dict, root: Path | None = None) -> dict:
    """The PM's 1R in dollars and the account value, READ ONLY from the fund file. Nothing under aegis/ is ever written.
    -> {status, reason, one_r, account, account_basis}. A 1R that cannot be read is MISSING: the ticket then refuses to size."""
    p = Path(root or ROOT) / cfg["fund_file"]
    try:
        text = p.read_text(encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return {"status": "MISSING", "reason": f"the fund file could not be read ({type(exc).__name__}), so there is no 1R to size from",
                "one_r": None, "account": None, "account_basis": None}

    def field(k):
        m = re.search(rf"^{k}:\s*([0-9][0-9.,]*)\s*$", text, re.M)
        try:
            return float(m.group(1).replace(",", "")) if m else None
        except ValueError:
            return None
    r1 = field("one_r_usd")
    acct, basis = None, None
    for k in cfg.get("account_fields") or []:
        acct = field(k)
        if acct:
            basis = k
            break
    if not r1 or r1 <= 0:
        return {"status": "MISSING", "reason": "one_r_usd is not set in the fund file, so there is no 1R to size from",
                "one_r": None, "account": acct, "account_basis": basis}
    return {"status": "OK" if acct else "PARTIAL", "reason": None if acct else "no account value in the fund file: percentages of the account are not shown",
            "one_r": r1, "account": acct, "account_basis": basis}


# ---------------------------------------------------------------- fees and sizing (MIRRORED: tcFee, tcLoss, tcSize)
def fee(sched: dict, qty: float, px: float, selling: bool = False) -> float:
    """One side's fee under a schedule: a rate a share with a minimum, an optional cap as a percent of the trade's value, and
    optional sell-side charges."""
    if qty <= 0:
        return 0.0
    value = qty * px
    c = max(float(sched.get("minimum") or 0.0), float(sched.get("per_share") or 0.0) * qty)
    if sched.get("max_pct_of_value") is not None:
        c = min(c, float(sched["max_pct_of_value"]) / 100.0 * value)
    if selling:
        c += float(sched.get("sell_value_rate") or 0.0) * value + float(sched.get("sell_per_share") or 0.0) * qty
    return c


def loss_at_stop(side: str, n: float, entry: float, stop: float, spread: float, sched: dict) -> float:
    """The whole loss if n shares are stopped out: the distance, the spread once (for getting out) and the fee of each side."""
    long = side == "long"
    dist = (entry - stop) if long else (stop - entry)
    return n * (dist + spread) + fee(sched, n, entry, not long) + fee(sched, n, stop, long)


def size(side, entry, stop, budget=None, account=None, risk_pct=None, spread=0.0, sched: dict | None = None, max_budget=None) -> dict:
    """The largest whole share count whose whole loss at the stop is inside the budget. Rounded DOWN; never rounded up.
    The budget is dollars (the PM's 1R, or half of it), or account x risk_pct / 100 (the guide's worked examples).
    -> {ok, reason, side, entry, stop, distance, spread, budget, shares, loss, fees, position_usd, position_pct, stop_pct,
        next_loss}. ok False carries the ONE plain reason and shares 0."""
    out = {"ok": False, "reason": None, "side": side, "shares": 0}
    try:
        if side not in ("long", "short"):
            raise Refuse("The side must be long or short.")
        entry, stop = num(entry, "The entry price"), num(stop, "The stop price")
        if budget is None:
            budget = num(account, "The account value") * num(risk_pct, "The risk percent") / 100.0
        else:
            budget = num(budget, "The risk budget")
        if account is not None:
            account = num(account, "The account value")
        if spread in (None, ""):
            spread = 0.0
        if isinstance(spread, (str, bool)):
            raise Refuse("The spread is not a number.")
        spread = float(spread)
        if not math.isfinite(spread) or spread < 0:
            raise Refuse("The spread cannot be negative.")
        if max_budget is not None and budget > float(max_budget) + EPS:
            raise Refuse(f"The risk of ${budget:,.2f} is above the ceiling of ${float(max_budget):,.2f}.")
    except Refuse as exc:
        out["reason"] = str(exc)
        return out
    sched = sched or {}
    long = side == "long"
    dist = (entry - stop) if long else (stop - entry)
    out.update({"entry": entry, "stop": stop, "spread": spread, "budget": rnd(budget), "distance": rnd(dist, 4),
                "stop_pct": rnd(abs(dist) / entry * 100, 2), "fee_schedule": sched.get("key")})
    if dist <= 0:
        out["reason"] = ("The stop is on the wrong side of the price: a long needs its stop under the entry." if long
                         else "The stop is on the wrong side of the price: a short needs its stop above the entry.")
        return out
    lo, hi = 0, int(budget // (dist + spread)) + 1          # lo always fits (0 shares lose nothing); hi never does
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if loss_at_stop(side, mid, entry, stop, spread, sched) <= budget + EPS:
            lo = mid
        else:
            hi = mid
    n = lo
    one = loss_at_stop(side, 1, entry, stop, spread, sched)
    if n < 1:
        out["reason"] = f"Even one share would lose ${one:,.2f} at the stop, more than the ${budget:,.2f} budget."
        out["next_loss"] = rnd(one)
        return out
    loss = loss_at_stop(side, n, entry, stop, spread, sched)
    fees = fee(sched, n, entry, not long) + fee(sched, n, stop, long)
    out.update({"ok": True, "shares": n, "loss": rnd(loss), "fees": rnd(fees), "position_usd": rnd(n * entry),
                "position_pct": rnd(n * entry / account * 100, 1) if account else None,
                "next_loss": rnd(loss_at_stop(side, n + 1, entry, stop, spread, sched))})
    return out


def breakeven(side: str, entry: float, shares: float, sched: dict, spread: float = 0.0) -> float:
    """The stop price at which a stopped trade comes out near zero: the entry, the spread and the fees of both sides, to the cent
    on the safe side (a long rounds up, a short rounds down)."""
    f = fee(sched, shares, entry, side != "long") + fee(sched, shares, entry, side == "long")
    per = spread + f / shares
    return math.ceil((entry + per) * 100 - 1e-9) / 100 if side == "long" else math.floor((entry - per) * 100 + 1e-9) / 100


def stop_distance(side: str, entry: float, stop: float, adr_pct: float | None) -> dict:
    """The stop's distance two ways: percent from the entry, and a multiple of the 20-day average daily range."""
    pct = abs(entry - stop) / entry * 100
    return {"pct": rnd(pct, 2), "adr_x": rnd(pct / adr_pct, 2) if adr_pct else None}


def adr_pct(daily: list, n: int = 20) -> float | None:
    """The average daily range in percent over the last n FINISHED days: the mean of (high / low - 1) x 100. None under n days."""
    rows = [b for b in daily or [] if b.get("h") and b.get("l")]
    if len(rows) < n:
        return None
    return rnd(sum((b["h"] / b["l"] - 1) * 100 for b in rows[-n:]) / n, 2)


def ema(vals: list, n: int) -> float | None:
    if len(vals) < n:
        return None
    k, e = 2.0 / (n + 1), vals[0]
    for v in vals[1:]:
        e = v * k + e * (1 - k)
    return e


# ---------------------------------------------------------------- sessions and the clock
SESSIONS = {"premarket": {"label": "pre-market", "orders": ["limit"]},
            "regular": {"label": "the regular session", "orders": ["market", "limit", "stop"]},
            "after": {"label": "after-hours", "orders": ["limit"]},
            "closed": {"label": "closed", "orders": []}}


def hm_sgt(dt: datetime) -> str:
    return dt.astimezone(SGT).strftime("%H:%M")


def session_at(now: datetime, holidays=None, early=None, until: str | None = None) -> dict:
    """Which US session `now` is in. Every rule runs on New York time; Singapore time is for display only.
    -> {session, label, orders (the entry kinds allowed), date (New York), ny, sgt, close (HH:MM New York), early_close,
        calendar_ok, reason}. Past the calendar's last day: calendar_ok False and no order kind is allowed."""
    if now.tzinfo is None:
        raise Refuse("The time has no zone: every time must carry its zone.")
    holidays = CAL.HOLIDAYS if holidays is None else holidays
    early = CAL.EARLY_CLOSES if early is None else early
    until = until or CAL.CALENDAR_UNTIL
    et = now.astimezone(NY)
    d = et.date().isoformat()
    out = {"date": d, "ny": et.isoformat(timespec="minutes"), "sgt": now.astimezone(SGT).isoformat(timespec="minutes"),
           "sgt_words": now.astimezone(SGT).strftime("%a %d %b %H:%M SGT"), "close": None, "early_close": False, "calendar_ok": True, "reason": None}
    if d > until:
        out.update({"session": "closed", "label": "not known", "orders": [], "calendar_ok": False,
                    "reason": f"The market calendar on file ends on {until}: the cockpit refuses until it is extended."})
        return out
    if et.weekday() >= 5 or d in holidays:
        out.update({"session": "closed", "label": "closed", "orders": [],
                    "reason": "The US market is closed today (a weekend)." if et.weekday() >= 5 else "The US market is closed today (a holiday)."})
        return out
    close = early.get(d, "16:00") if isinstance(early, dict) else "16:00"
    ch, cm = (int(x) for x in close.split(":"))
    mins = et.hour * 60 + et.minute
    if 4 * 60 <= mins < 9 * 60 + 30:
        s = "premarket"
    elif 9 * 60 + 30 <= mins < ch * 60 + cm:
        s = "regular"
    elif ch * 60 + cm <= mins < 20 * 60:
        s = "after"
    else:
        s = "closed"
    close_dt = et.replace(hour=ch, minute=cm, second=0, microsecond=0)
    out.update({"session": s, "label": SESSIONS[s]["label"], "orders": list(SESSIONS[s]["orders"]), "close": close, "early_close": close != "16:00",
                "close_sgt": hm_sgt(close_dt), "open_sgt": hm_sgt(et.replace(hour=9, minute=30, second=0, microsecond=0)),
                "reason": None if s != "closed" else "The US market is closed (outside 04:00 to 20:00 New York)."})
    return out


def entry_kind_allowed(ses: dict, kind: str) -> str | None:
    """None when this kind of entry (market, limit, stop) may go in this session; otherwise the ONE plain reason."""
    if not ses.get("calendar_ok", True):
        return ses.get("reason")
    if kind in (ses.get("orders") or []):
        return None
    if not ses.get("orders"):
        return "The US market is closed: this is a planning size only and cannot be sent."
    return f"In {ses.get('label')} only a limit order may go: {'a stop entry' if kind == 'stop' else 'a market order'} is refused."


def typed_price_ok(kind: str, typed: float, price: float, cfg: dict) -> str | None:
    """A typed limit more than 5% from the price, or a trigger more than 15%, is a typing mistake: refused with the reason."""
    lim = cfg["entry"]["limit_max_pct"] if kind == "limit" else cfg["entry"]["trigger_max_pct"]
    off = abs(typed / price - 1) * 100
    if off > lim + EPS:
        return f"The typed {'limit' if kind == 'limit' else 'trigger'} {typed:.2f} is {off:.1f}% from the price {price:.2f} (more than {lim:g}%): check for a typing mistake."
    return None


# ---------------------------------------------------------------- 5-minute bars and the stop choices
def bars_5m(rows, session: str, now: datetime, start=(9, 30), end=(16, 0)) -> list:
    """FMP 5-minute rows ({date 'YYYY-MM-DD HH:MM:SS' New York, open, high, low, close, volume}) -> the FINISHED bars of `session` whose
    start is inside [start, end), oldest first: [{t (New York), o, h, l, c, v}]. A bar still forming at `now` is never returned."""
    out = []
    for r in rows or []:
        try:
            t = datetime.strptime(str(r["date"]), "%Y-%m-%d %H:%M:%S").replace(tzinfo=NY)
            vals = [float(r[k]) for k in ("open", "high", "low", "close")]
        except (KeyError, ValueError, TypeError):
            continue
        if t.date().isoformat() != session or not (start <= (t.hour, t.minute) < end):
            continue
        if t + timedelta(minutes=5) > now or any(not math.isfinite(v) for v in vals):
            continue
        out.append({"t": t, "o": vals[0], "h": vals[1], "l": vals[2], "c": vals[3], "v": float(r.get("volume") or 0.0)})
    out.sort(key=lambda b: b["t"])
    return out


def candles(bars: list, minutes: int, now: datetime) -> list:
    """Finished 5-minute bars -> FINISHED candles of `minutes`, counted from 09:30 New York. A candle whose end is after `now` is
    still forming and is left out, even when some of its 5-minute bars are already in hand."""
    out: dict = {}
    for b in bars:
        open_t = b["t"].replace(hour=9, minute=30, second=0, microsecond=0)
        k = int((b["t"] - open_t).total_seconds() // 60) // minutes
        t0 = open_t + timedelta(minutes=k * minutes)
        if t0 + timedelta(minutes=minutes) > now:
            continue
        c = out.setdefault(t0, {"t": t0, "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "v": 0.0, "mins": minutes})
        c["h"], c["l"], c["c"], c["v"] = max(c["h"], b["h"]), min(c["l"], b["l"]), b["c"], c["v"] + b["v"]
    return [out[k] for k in sorted(out)]


def candle_words(t0: datetime, minutes: int) -> str:
    t1 = t0 + timedelta(minutes=minutes)
    return f"the {t0.strftime('%H:%M')} to {t1.strftime('%H:%M')} New York candle ({hm_sgt(t0)} to {hm_sgt(t1)} SGT)"


STOP_KEYS = ("day", "c5", "c15", "c30", "vwap5", "premarket", "typed")
STOP_LABELS = {"day": "Day's {x}", "c5": "5-minute {x}", "c15": "15-minute {x}", "c30": "30-minute {x}", "vwap5": "VWAP 5-minute",
               "premarket": "Pre-market {x}", "typed": "Type my own"}


def stop_choices(side: str, ses: dict, now: datetime, regular: list | None = None, premarket: list | None = None, last_regular: list | None = None,
                 price: float | None = None, typed=None, adr: float | None = None) -> list:
    """Every stop choice for one name at `now`. regular / premarket = this session's FINISHED 5-minute bars (bars_5m); last_regular =
    the last finished regular session's bars, used only while the market is closed (planning). A long takes lows, a short highs.
    -> [{key, label, ok, price, source, reason, pct, adr_x}] in STOP_KEYS order. A choice that cannot be given says why (it is never
    quietly swapped for another), and a stop the price is already through is refused."""
    long = side == "long"
    ext = (lambda bs: min(b["l"] for b in bs)) if long else (lambda bs: max(b["h"] for b in bs))
    word = "low" if long else "high"
    s = ses.get("session")
    regular, premarket = list(regular or []), list(premarket or [])
    if s == "regular":
        src, where, none = regular, "today's regular session", "The first 5-minute candle of the session has not finished: no stop from a candle yet."
    elif s == "premarket":
        src, where, none = premarket, "today's pre-market (from 04:00 New York)", "No finished pre-market candle is in hand yet."
    else:
        src = list(last_regular or [])
        where = f"the last finished session ({src[-1]['t'].strftime('%-d %b')})" if src else "the last finished session"
        none = "The last finished session's candles are not in hand."
    out = []

    def add(key, px=None, source=None, reason=None):
        out.append({"key": key, "label": STOP_LABELS[key].format(x=word), "ok": px is not None and reason is None,
                    "price": rnd(px) if px is not None else None, "source": source, "reason": reason, "pct": None, "adr_x": None})

    if src:
        add("day", ext(src), f"the {word} of {where}, {src[0]['t'].strftime('%H:%M')} to {(src[-1]['t'] + timedelta(minutes=5)).strftime('%H:%M')} New York")
    else:
        add("day", reason=none)
    for key, mins in (("c5", 5), ("c15", 15), ("c30", 30)):
        cs = candles(src, mins, now if s in ("regular", "premarket") else src[-1]["t"] + timedelta(days=1)) if src else []
        if cs:
            c = cs[-1]
            add(key, c["l"] if long else c["h"], f"the {word} of {candle_words(c['t'], mins)}" + ("" if s in ("regular", "premarket") else f" of {where}"))
        else:
            add(key, reason=none if not src else f"No {mins}-minute candle has finished yet.")
    # VWAP restarts at 09:30 and uses (high + low + close) / 3, weighted by volume: the regular session only
    vsrc = regular if s == "regular" else (list(last_regular or []) if s in ("after", "closed") else [])
    hit, pv, vv = None, 0.0, 0.0
    for b in vsrc:
        pv += (b["h"] + b["l"] + b["c"]) / 3 * b["v"]
        vv += b["v"]
        vw = pv / vv if vv else b["c"]
        if (b["c"] < vw) if long else (b["c"] > vw):
            hit = (b, vw)
    if hit:
        add("vwap5", hit[0]["l"] if long else hit[0]["h"],
            f"the {word} of {candle_words(hit[0]['t'], 5)}, the last finished candle that closed {'under' if long else 'above'} VWAP ({hit[1]:.2f})")
    elif s == "premarket":
        add("vwap5", reason="VWAP starts at the 09:30 open: there is none in pre-market.")
    else:
        add("vwap5", reason=none if not vsrc else f"No finished candle has closed {'under' if long else 'above'} VWAP today.")
    if premarket:
        add("premarket", ext(premarket), f"the {word} of today's pre-market, {premarket[0]['t'].strftime('%H:%M')} to {(premarket[-1]['t'] + timedelta(minutes=5)).strftime('%H:%M')} New York")
    else:
        add("premarket", reason="No finished pre-market candle is in hand for today.")
    if typed in (None, ""):
        add("typed", reason="Type a stop price.")
    else:
        try:
            add("typed", num(typed, "The typed stop"), "your typed price")
        except Refuse as exc:
            add("typed", reason=str(exc))
    for c in out:
        if not c["ok"]:
            continue
        if price is not None and ((price <= c["price"]) if long else (price >= c["price"])):
            c["ok"] = False
            c["reason"] = f"The price {price:.2f} is already {'at or under' if long else 'at or above'} this stop ({c['price']:.2f})."
            continue
        if price is not None:
            c.update(stop_distance(side, price, c["price"], adr))
    return out


# ---------------------------------------------------------------- lots, R and one position's row (MIRRORED: tcLots, tcRow)
def side_of(t: dict) -> str:
    return "short" if t.get("side") == "short" else "long"


def original_stop(t: dict):
    """The stop a trade was opened with: `initial_stop` when it is on the record, else its stop when the stop was never moved
    (a paper trade from before the Cockpit keeps only `stop` until the stop is raised)."""
    v = t.get("initial_stop")
    if v in (None, ""):
        v = t.get("stop")
    try:
        return float(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


def lots_view(lots: list) -> dict:
    """One ticker's open lots as one position. After an add: the share-weighted average entry and average ORIGINAL stop.
    r_per_share is None when any lot's original stop is unknown (R then shows as a dash)."""
    sh = sum(float(t["shares"]) for t in lots)
    side = side_of(lots[0]) if lots else "long"
    entry = sum(float(t["shares"]) * float(t["entry"]) for t in lots) / sh if sh else None
    os_ = [original_stop(t) for t in lots]
    orig = sum(float(t["shares"]) * o for t, o in zip(lots, os_)) / sh if sh and all(o is not None for o in os_) else None
    rps = None
    if entry is not None and orig is not None:
        rps = (entry - orig) if side == "long" else (orig - entry)
        if rps <= 0:
            rps = None
    stops = [float(t["stop"]) if t.get("stop") not in (None, "") else None for t in lots]
    cover = sum(float(t.get("stop_shares") if t.get("stop_shares") is not None else t["shares"]) for t, s in zip(lots, stops) if s is not None)
    init = sum(float(t.get("initial_shares") or t["shares"]) for t in lots)
    return {"side": side, "shares": sh, "entry": entry, "original_stop": orig, "r_per_share": rps, "stops": stops,
            "stop": stops[0] if stops and all(s is not None and abs(s - stops[0]) < 0.005 for s in stops) else None,
            "stop_shares": cover, "initial_shares": init, "trimmed_pct": (1 - sh / init) * 100 if init else 0.0}


def position_row(ticker: str, lots: list, px, ctx: dict) -> dict:
    """One open position's row. ctx = {account, one_r, sched, spread, price_at_iso, prev_close, sessions_held}. px None = no price:
    every price-based cell is None (a dash on the page) and the row says so; nothing is guessed."""
    v = lots_view(lots)
    side, sh, en = v["side"], v["shares"], v["entry"]
    sgn = 1 if side == "long" else -1
    acct, r1 = ctx.get("account"), ctx.get("one_r")
    pct = (lambda usd: rnd(usd / acct * 100, 2) if acct and usd is not None else None)
    be = breakeven(side, en, sh, ctx.get("sched") or {}, ctx.get("spread") or 0.0) if sh else None
    stops = v["stops"]
    no_stop = any(s is None for s in stops) or v["stop_shares"] + EPS < sh
    at_stop = None if no_stop else sum(sgn * (s - float(t["entry"])) * float(t["shares"]) for t, s in zip(lots, stops))
    covered_be = (not no_stop) and all((s >= be - 0.005) if side == "long" else (s <= be + 0.005) for s in stops)
    row = {"ticker": ticker, "side": side, "lots": [t.get("id") for t in lots], "days": ctx.get("sessions_held"), "shares": sh,
           "entry": rnd(en, 4), "stop": v["stop"], "stops": stops, "stop_shares": v["stop_shares"], "no_stop": no_stop,
           "original_stop": rnd(v["original_stop"], 4) if v["original_stop"] is not None else None,
           "r_per_share": rnd(v["r_per_share"], 4) if v["r_per_share"] is not None else None, "breakeven": be,
           "price": None, "price_at_iso": ctx.get("price_at_iso"), "to_stop_pct": None, "change_pct": None, "pnl_usd": None, "pnl_pct": None,
           "r": None, "give_back_usd": None, "give_back_pct": None,
           "at_stop_usd": rnd(at_stop) if at_stop is not None else None, "at_stop_pct": pct(at_stop),
           "risk_usd": None if at_stop is None else rnd(max(0.0, -at_stop)), "risk_pct": None if at_stop is None else pct(max(0.0, -at_stop)),
           "risk_r": None if at_stop is None or not r1 else rnd(max(0.0, -at_stop) / r1, 2),
           "exposure_usd": None, "exposure_pct": None, "trimmed_pct": rnd(v["trimmed_pct"], 0),
           "at_risk": not (v["trimmed_pct"] > 0.5 or covered_be)}
    if px is None:
        return row
    px = float(px)
    pnl = sgn * (px - en) * sh
    row.update({"price": rnd(px), "pnl_usd": rnd(pnl), "pnl_pct": pct(pnl), "exposure_usd": rnd(px * sh), "exposure_pct": pct(px * sh),
                "change_pct": rnd((px / ctx["prev_close"] - 1) * 100, 2) if ctx.get("prev_close") else None,
                "r": rnd(sgn * (px - en) / v["r_per_share"], 2) if v["r_per_share"] else None})
    if v["stop"] is not None:
        row["to_stop_pct"] = rnd(sgn * (px - v["stop"]) / px * 100, 2)
    if at_stop is not None:
        row["give_back_usd"] = rnd(pnl - at_stop)
        row["give_back_pct"] = pct(pnl - at_stop)
    return row


# ---------------------------------------------------------------- totals and reminders (MIRRORED: tcTotals, tcReminders)
def totals(rows: list, account, one_r) -> dict:
    """The book's totals. A total that needs a price is None, with the tickers that have none (`missing`), whenever one is
    missing: never a partial total. If any share has no stop, the open risk has no limit."""
    missing = sorted(r["ticker"] for r in rows if r.get("price") is None)
    unstopped = sorted(r["ticker"] for r in rows if r.get("no_stop"))
    pct = (lambda usd: rnd(usd / account * 100, 2) if account and usd is not None else None)
    pnl = None if missing else sum(r["pnl_usd"] for r in rows)
    expo = None if missing else sum(r["exposure_usd"] for r in rows)
    at_stop = None if unstopped else sum(r["at_stop_usd"] for r in rows)
    risk = None if unstopped else sum(r["risk_usd"] for r in rows)
    return {"positions": len(rows), "missing": missing, "unstopped": unstopped,
            "open_pnl_usd": rnd(pnl) if pnl is not None else None, "open_pnl_pct": pct(pnl),
            "exposure_usd": rnd(expo) if expo is not None else None, "exposure_pct": pct(expo),
            "open_risk_usd": rnd(risk) if risk is not None else None, "open_risk_pct": pct(risk),
            "open_risk_r": rnd(risk / one_r, 2) if risk is not None and one_r else None, "no_limit": bool(unstopped),
            "at_stop_usd": rnd(at_stop) if at_stop is not None else None, "at_stop_pct": pct(at_stop),
            "give_back_usd": rnd(pnl - at_stop) if pnl is not None and at_stop is not None else None,
            "give_back_pct": pct(pnl - at_stop) if pnl is not None and at_stop is not None else None}


def reminders(trades: list, rows: list, session_date: str, entry_session, limits: dict) -> dict:
    """Reminders, never blocks. Trades today: new positions opened in this US session (an add to a position is not a new trade, and a
    trim's record is not a trade). Still at risk: positions not yet trimmed and without stops at breakeven or better on every share."""
    today = [t for t in trades if not t.get("add_to") and not t.get("trim_of") and entry_session(t.get("entered_at_iso")) == session_date]
    at_risk = [r["ticker"] for r in rows if r.get("at_risk")]
    mt, mr = limits.get("max_trades_per_day"), limits.get("max_at_risk")
    return {"trades_today": len(today), "max_trades_per_day": mt, "today": [t.get("ticker") for t in today],
            "at_risk": len(at_risk), "max_at_risk": mr, "at_risk_tickers": at_risk,
            "over_trades": bool(mt and len(today) >= mt), "over_at_risk": bool(mr and len(at_risk) >= mr)}


# ---------------------------------------------------------------- closed-trade R and the risk that follows results (MIRRORED: tcClosedR, tcRiskMode)
def closed_r(trades: list) -> list:
    """One R per CLOSED trade, oldest exit first: the realised dollars of the trade and of its trims over its original risk
    (original shares x the distance from the entry to the ORIGINAL stop). A trade whose original stop is unknown or not on the losing
    side of the entry has r None and is named, never dropped silently.
    -> [{id, ticker, exit_at_iso, r, pnl_usd, risk_usd}]"""
    parts: dict = {}
    for t in trades:
        if t.get("trim_of"):
            parts.setdefault(t["trim_of"], []).append(t)
    out = []
    for t in trades:
        if t.get("status") != "closed" or t.get("trim_of"):
            continue
        sgn = 1 if side_of(t) == "long" else -1
        legs = [t] + [p for p in parts.get(t.get("id"), []) if p.get("status") == "closed"]
        try:
            pnl = sum(sgn * (float(x["exit"]) - float(x["entry"])) * float(x["shares"]) for x in legs)
            sh0 = sum(float(x["shares"]) for x in legs)
            o = original_stop(t)
            rps = sgn * (float(t["entry"]) - o) if o is not None else None
        except (TypeError, ValueError, KeyError):
            pnl, sh0, rps = None, None, None
        ok = pnl is not None and rps is not None and rps > 0 and sh0
        out.append({"id": t.get("id"), "ticker": t.get("ticker"), "exit_at_iso": t.get("exit_at_iso"),
                    "pnl_usd": rnd(pnl) if pnl is not None else None, "risk_usd": rnd(rps * sh0) if ok else None,
                    "r": rnd(pnl / (rps * sh0), 2) if ok else None})
    out.sort(key=lambda x: str(x.get("exit_at_iso") or ""))
    return out


def risk_mode(rs: list, one_r, risk_cfg: dict, lock: str | None = None) -> dict:
    """Normal or reduced risk from the closed-trade R curve. curve = the running total of R; average = the mean of its last
    `curve_points` points; normal when the curve is at or above its average, reduced when below, and reduced while there are fewer
    than `curve_points` closed trades. lock = "normal" | "reduced": the PM's own choice instead.
    -> {mode, budget, why, locked, curve, average, points, counted}"""
    vals = [float(x) for x in rs if x is not None]
    n = int(risk_cfg.get("curve_points") or 10)
    curve, tot = [], 0.0
    for v in vals:
        tot += v
        curve.append(rnd(tot, 2))
    avg = rnd(sum(curve[-n:]) / n, 2) if len(curve) >= n else None
    if lock in ("normal", "reduced"):
        mode, why, locked = lock, f"locked by you at {'normal' if lock == 'normal' else 'reduced'} risk", True
    elif len(curve) < n:
        mode, why, locked = "reduced", f"only {len(curve)} closed trade{'' if len(curve) == 1 else 's'} so far (the rule needs {n})", False
    elif curve[-1] >= avg:
        mode, why, locked = "normal", f"the closed-trade curve ({curve[-1]:+.2f}R) is at or above its {n}-point average ({avg:+.2f}R)", False
    else:
        mode, why, locked = "reduced", f"the closed-trade curve ({curve[-1]:+.2f}R) is under its {n}-point average ({avg:+.2f}R)", False
    mult = float(risk_cfg["normal_r"] if mode == "normal" else risk_cfg["reduced_r"])
    return {"mode": mode, "budget": rnd(one_r * mult) if one_r else None, "r": mult, "why": why, "locked": locked,
            "curve": curve, "average": avg, "points": n, "counted": len(curve)}


# ---------------------------------------------------------------- the entry, checked again (MIRRORED: tcReviewEntry)
def review_entry(seen: dict, fresh: dict, cfg: dict) -> dict:
    """The numbers the PM was looking at (`seen`) against the same numbers worked out again (`fresh`). The first thing wrong refuses,
    with ONE plain reason; otherwise the shares to send, never more than the PM saw.
    seen  = {ticker, side, entry, stop, shares, session, at (epoch seconds)}
    fresh = {orders_on, entry, stop, shares (a fresh size(), or 0), size_reason, session, now (epoch seconds), price_at (epoch seconds),
             max_price_age (seconds), kind_reason (entry_kind_allowed), block (any other hard block's reason)}
    -> {ok, reason, shares}"""
    def no(why):
        return {"ok": False, "reason": why, "shares": 0}
    e = cfg["entry"]
    if not fresh.get("orders_on"):
        return no("Orders are switched off: nothing was sent.")
    if fresh.get("block"):
        return no(fresh["block"])
    if seen.get("at") is None or fresh["now"] - seen["at"] > e["review_seconds"] + EPS:
        return no("That review has expired: look at the ticket again.")
    if fresh.get("session") != seen.get("session"):
        return no("The session changed since you looked: look at the ticket again.")
    if fresh.get("kind_reason"):
        return no(fresh["kind_reason"])
    max_age = fresh.get("max_price_age") if fresh.get("max_price_age") is not None else e["max_price_age_seconds"]
    if fresh.get("price_at") is None or fresh["now"] - fresh["price_at"] > max_age + EPS:
        return no("The price is too old to send on: wait for a fresh one.")
    if fresh.get("stop") is None or abs(float(fresh["stop"]) - float(seen["stop"])) > 0.005:
        return no("The stop level moved since you looked: look again.")
    dist = abs(float(seen["entry"]) - float(seen["stop"]))
    if abs(float(fresh["entry"]) - float(seen["entry"])) > e["price_jump_fraction"] * dist + EPS:
        return no("The price jumped since you looked (more than a quarter of the stop distance): look again.")
    if not fresh.get("shares") or fresh["shares"] < 1:
        return no(fresh.get("size_reason") or "At the fresh price not even one share fits the risk budget.")
    return {"ok": True, "reason": None, "shares": int(min(int(seen["shares"]), int(fresh["shares"])))}


# ---------------------------------------------------------------- the suggestion line under a position (never an action)
def suggestion(cfg: dict, row: dict, trail: dict | None = None, ema_now: float | None = None, last_close: float | None = None) -> dict:
    """ONE line under a position from the configured rule set. A suggestion: the PM clicks, nothing here acts.
    pm_trail      the PM's own agreed rule (11 Dec 2026), read by the held book from paper.trail: `trail` is that reading
                  ({step, suggest, acts_on, next_text, breakeven, ma21}).
    guide_example trim a third at 3R, then the stop to breakeven, then trail the daily 9-day line; a daily close through the line after
                  the trim: sell the rest. ema_now = that line on FINISHED daily closes; last_close = the last finished close.
    -> {rule_set, label, text, alert}"""
    key = cfg["rule_set"]
    rs = cfg["rule_sets"][key]
    out = {"rule_set": key, "label": rs["label"], "text": None, "alert": False}
    if key == "pm_trail":
        tr = trail or {}
        if tr.get("suggest") is not None:
            out["text"] = (f"{rs['label']}: move the stop to {tr['suggest']:.2f}" + (" (acting on a close under it)" if tr.get("acts_on") == "close" else "")
                           + (f", now {row['stop']:.2f}" if row.get("stop") is not None else "") + ". Your click; nothing moves it.")
            out["alert"] = True
        elif tr.get("next_text"):
            out["text"] = f"{rs['label']}: no change now; {tr['next_text']}."
        else:
            out["text"] = f"{rs['label']}: not read for this position (the trade's own risk or its daily closes are not in hand)."
        return out
    r, long = row.get("r"), row.get("side") == "long"
    tp, at = rs["trim_pct"], rs["trim_at_r"]
    trimmed = (row.get("trimmed_pct") or 0) > 0.5
    be, stop = row.get("breakeven"), row.get("stop")
    if row.get("r_per_share") is None:
        out["text"] = f"{rs['label']}: R is not known for this position (no original stop on file), so there is no trim level."
    elif not trimmed and r is not None and r >= at:
        out["text"], out["alert"] = f"{rs['label']}: {at:g}R reached. Trim {tp}%.", True
    elif not trimmed:
        lvl = row["entry"] + (1 if long else -1) * at * row["r_per_share"]
        out["text"] = f"{rs['label']}: trim {tp}% at {at:g}R ({lvl:.2f})."
    elif stop is None or be is None or ((stop < be - 0.005) if long else (stop > be + 0.005)):
        out["text"], out["alert"] = f"{rs['label']}: move the stop to breakeven" + (f" ({be:.2f})" if be is not None else "") + ".", True
    elif ema_now is not None and last_close is not None and ((last_close < ema_now) if long else (last_close > ema_now)):
        out["text"], out["alert"] = f"{rs['label']}: the last daily close ({last_close:.2f}) is through the {rs['trail_ema_days']}-day line ({ema_now:.2f}). Sell the rest.", True
    else:
        out["text"] = f"{rs['label']}: trail with the daily {rs['trail_ema_days']}-day line" + (f" (now {ema_now:.2f})" if ema_now is not None else " (not in hand at this check)") + "."
    return out
