"""The held book (PM, 18 Dec 2026: "Yes send the held-book build"; CLAUDE.md Next builds #3).

WHY: paper HAS rose to a +0.44R book gain (best close 120.20, +0.89R on its own $5 risk) and rode back to its stop with no warning, while the desk
read it "At pullback, GO on a bounce" because a held name was only ever read as an entry. The PM: getting whipped out is the cost of swing trading;
losing a gain because nobody managed the trade is not.

ONE RULE: a held name is NEVER scored as an entry. Held = every open trade in paper.json (branch triggers-data) plus the real stock positions of the
PM's trade journal that the desk already reads (data.json -> journal.open_positions; read only, nothing under aegis/ is written). Its tile, its row
on the Trigger terminal and its line in the status file carry the MANAGEMENT read below instead of GO / READY / "At pullback".

The read, for every held name, after each close (book.py, inside the daily build) and at each live check (monitor.py). Readings only: AQE makes no
decision, sets no size and never moves a stop; 1R = $620 (aegis_fund.md -> one_r_usd).
  - best close since the entry against now, and the R given back: book R (dollars over 1R) and R on the trade's own risk (entry minus its FIRST
    stop, `initial_stop` when the PM has raised it; paper.py counts R the same way);
  - the last close against its 10-day and 21-day simple averages (a close under either is flagged);
  - sessions held against progress: after STALL_SESSIONS finished sessions, a best close that never reached +STALL_R on its own risk is "gone nowhere";
  - the stop's distance (within NEAR_STOP_PCT is flagged);
  - the EXISTING trail rule (paper.trail, PM 11 Dec): whether it has moved the stop, what it proposes now, and the next level at which it would.
One plain sentence per name, answer first.

Alerts (the alerts session's dispatcher reads `held_book.alerts` in triggers_status.json and sends the pushes; ids are stable across checks):
  giveback  a trade that reached +GIVEBACK_FROM_R on its own risk (best close) is back at or under its entry.  id "giveback-<trade id>"
  ma21      a held name CLOSED under its 21-day average.  id "ma21-<trade id>-<first session of this run of closes under it>": the same id
            while the closes stay under, a new one after a close back above and a new close under.
  stop      the stop is hit (the paper mark's stop state, or a real position's price under its stop).  id "stop-<trade id>-<stop>": pushed once
            per stop; a raised stop that is hit again is a new id. The monitor flags it and NEVER closes a trade (19 Dec).
Every alert carries `at`: the check time (ISO, Singapore time) when it first fired, kept across checks. "Stalled" (+STALL_R, a desk default, no PM
ruling) is shown on the page and in the cards, labelled, and is never an alert or in the push text until the PM rules.

Premarket confirm cards (PM, 18 Dec 22:41 SGT: "make sure it's implemented on our daily process and we have premarket alerts for me to confirm"):
`premarket_cards` turns the held book into one card per open trade (the last close, the stop, the stop the trail rule proposes and why, the flags,
and the ask "Confirm stop X for TICKER?"), written by the monitor's premarket checks (08:00 to 09:30 New York) as `premarket_confirm`.
Nothing changes until the PM confirms; the conductor or the alerts session writes a confirmed stop to paper.json after checking his words.
This code never writes a stop, and there is no order code here or anywhere in the module.
"""
from __future__ import annotations

import re
from datetime import datetime
from zoneinfo import ZoneInfo

import paper as P

SGT = ZoneInfo("Asia/Singapore")


def sgt_iso(iso: str | None) -> str | None:
    """An ISO time (any zone) as ISO in Singapore time; None stays None."""
    if not iso:
        return None
    try:
        d = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (d if d.tzinfo else d.replace(tzinfo=ZoneInfo("UTC"))).astimezone(SGT).isoformat(timespec="seconds")

# Sources (conductor, 18 Dec 22:56 SGT: cite every number's source; an unsourced number says "desk default, no PM ruling"):
GIVEBACK_FROM_R = 0.5     # PM's held-book spec, 18 Dec: "a trade that was at or above +0.5R on its own risk falls back to entry"
STALL_SESSIONS = 5        # PM's held-book spec, 18 Dec: "a breakout that has gone nowhere after about 5 sessions is flagged"
STALL_R = 0.5             # desk default, no PM ruling: "gone nowhere" = its best close since the entry never reached +0.5R on its own risk
NEAR_STOP_PCT = 1.5       # PM's premarket-card spec, 18 Dec 22:41 SGT: "the stop within 1.5%" (the GO review's STOP_NEAR_PCT is the same number)
MA_FAST, MA_SLOW = 10, 21 # PM's held-book spec, 18 Dec: "above or below its 10-day and 21-day averages"
STALL_SOURCE = "desk default, no PM ruling"
TRAIL_SOURCE = "the existing trail rule (paper.py, agreed 11 Dec; not changed here)"
HIST_DAYS = 60            # calendar days of daily bars the monitor fetches for a held name (about 40 sessions: the 21-day average and its run)

RULES_TEXT = (f"A held name is never read as an entry: it gets this management read instead. Best close since the entry against now, in book R "
              f"(dollars over 1R) and in R on the trade's own risk (entry minus its first stop). The last close against its {MA_FAST}-day and "
              f"{MA_SLOW}-day averages. After {STALL_SESSIONS} sessions, a best close that never reached +{STALL_R}R on its own risk has gone nowhere "
              f"(the +{STALL_R}R is a {STALL_SOURCE}). "
              f"A stop within {NEAR_STOP_PCT}% is flagged. The trail rule is the existing one in paper.py, agreed on 11 Dec (+1R close: breakeven with fees; +2R close: "
              f"trail under the 21-day average); it is a suggestion and nothing here moves a stop. Alerts: giveback (a trade that reached "
              f"+{GIVEBACK_FROM_R}R on its own risk is back at its entry) and ma21 (a close under the 21-day average).")


def _f(x):
    try:
        return None if x is None or x == "" else float(x)
    except (TypeError, ValueError):
        return None


def _r(x, d=2):
    return P.rnd(x, d)


def day_words(iso) -> str:
    return P.day_words(iso)


def sgn(x, d=2, unit="R") -> str:
    return f"{'-' if x < 0 else '+'}{abs(_r(x, d)):.{d}f}{unit}"


# ---------------------------------------------------------------- who is held
def positions(paper_doc: dict | None, journal: dict | None) -> list:
    """Every open position: paper trades (paper.json) and the journal's real stock positions. -> [{id, ticker, book, shares, entry, stop, stop_on,
    initial_stop, entry_session, entered_at_iso, buy_point, trade}] (trade = the raw record, for paper.trail)."""
    out = []
    for t in (paper_doc or {}).get("trades") or []:
        if t.get("status", "open") != "open" or not t.get("ticker"):
            continue
        out.append({"id": t.get("id"), "ticker": str(t["ticker"]).upper(), "book": "paper", "shares": _f(t.get("shares")), "entry": _f(t.get("entry")),
                    "stop": _f(t.get("stop")), "stop_on": "close" if t.get("stop_on") == "close" else "trade", "initial_stop": _f(t.get("initial_stop")),
                    "entry_session": P.entry_session(t.get("entered_at_iso")), "entered_at_iso": t.get("entered_at_iso"), "buy_point": _f(t.get("buy_point")),
                    "trade": t})
    for p in (journal or {}).get("open_positions") or []:
        if not isinstance(p, dict):
            continue
        tk = str(p.get("ticker") or p.get("symbol") or "").upper()
        if not tk:
            continue
        stop = _f(p.get("stop_live_broker"))
        if stop is None:
            stop = _f((p.get("stop_order") or {}).get("stop")) if isinstance(p.get("stop_order"), dict) else None
        if stop is None:
            stop = _f(p.get("stop_reference")) or _f(p.get("stop"))
        ed = str(p.get("entry_date") or "")[:10] or None
        rec = {"id": f"real-{tk}-{ed or 'undated'}", "ticker": tk, "book": "real", "shares": _f(p.get("qty") if p.get("qty") is not None else p.get("shares")),
               "entry": _f(p.get("entry") if p.get("entry") is not None else p.get("avg_cost")), "stop": stop, "stop_on": "trade", "initial_stop": None,
               "entry_session": ed, "entered_at_iso": None, "buy_point": None}
        rec["trade"] = {"id": rec["id"], "ticker": tk, "shares": rec["shares"], "entry": rec["entry"], "stop": stop, "initial_stop": None}
        out.append(rec)
    return out


def tickers(pos: list) -> list:
    return sorted({p["ticker"] for p in pos})


# ---------------------------------------------------------------- one name
def _ma(closes, n):
    return sum(closes[-n:]) / n if len(closes) >= n else None


def _ma21_run(bars) -> str | None:
    """The first session of the current run of closes under the 21-day average (bars oldest first, finished), or None when the last close is not under it."""
    cs = [b["c"] for b in bars]
    start = None
    for i in range(len(cs) - 1, MA_SLOW - 2, -1):
        m = sum(cs[i - MA_SLOW + 1:i + 1]) / MA_SLOW
        if cs[i] < m:
            start = bars[i]["d"]
        else:
            break
    return start


def next_step(tr: dict, entry, rps, stop) -> tuple[float | None, str]:
    """The next level at which the EXISTING trail rule would move the stop, in words."""
    step = (tr or {}).get("step") or "none"
    be = (tr or {}).get("breakeven")
    if rps is None or rps <= 0 or entry is None:
        return None, "the trail rule needs the trade's own risk (entry above its first stop), which is not in hand"
    if step == "none":
        lv = P.ceil_cent(entry + P.TRAIL_BE_R * rps)
        return lv, f"a close at or above {lv:.2f} (+1R on its own risk) would move the stop to breakeven with fees ({be:.2f})" if be else f"a close at or above {lv:.2f} (+1R) would move the stop to breakeven"
    if step == "breakeven":
        lv = P.ceil_cent(entry + P.TRAIL_MA_R * rps)
        ma = tr.get("ma21")
        return lv, f"a close at or above {lv:.2f} (+2R) would start trailing the stop under the 21-day average" + (f" (now {ma:.2f})" if ma is not None else "")
    ma = tr.get("ma21")
    if ma is None:
        return None, "the rule trails the stop under the 21-day average from here, but the average is not in hand at this check"
    if stop is not None and ma <= stop + 0.005:
        return None, (f"the rule now trails under the 21-day average, which is {ma:.2f}, still under the {stop:.2f} stop (never below breakeven), "
                                          f"so the stop stays until the 21-day average rises above {stop:.2f}; from then it acts on a close under the average")
    return None, f"the stop trails the 21-day average (now {ma:.2f}), acting on a close under it; it moves up each day the average rises"


def read(pos: dict, bars: list, px=None, px_date=None, phase: str = "closed", mark: dict | None = None, r1: float | None = None) -> dict:
    """The management read of one held position.
    bars = FINISHED daily bars [{d, h, l, c}] oldest first (the 21-day average needs 21). px = the price now (the live quote while the market is open;
    otherwise the last close, which is bars[-1]). mark = the paper mark of this trade at this check (stop state, trail with its carried best close)."""
    r1 = float(r1 or P.ONE_R_FALLBACK)
    tk, book = pos["ticker"], pos["book"]
    sh, en, stop = pos.get("shares"), pos.get("entry"), pos.get("stop")
    ist = pos.get("initial_stop") or stop
    es = pos.get("entry_session")
    bars = [b for b in (bars or []) if b.get("c") is not None]
    out = {"id": pos.get("id"), "ticker": tk, "book": book, "shares": sh, "entry": en, "stop": stop, "stop_on": pos.get("stop_on"),
           "initial_stop": pos.get("initial_stop"), "entry_session": es, "phase": phase, "bars_in_hand": len(bars), "flags": [], "alerts": []}
    if None in (sh, en) or not sh:
        out.update({"status": "MISSING", "reason": "the position has no shares or entry price", "state": "not read",
                    "sentence": f"{tk}: not read, the {book} position has no shares or entry price."})
        return out
    if sh < 0:
        out.update({"status": "MISSING", "reason": "a short position: the held-book read covers long trades only", "state": "not read",
                    "sentence": f"{tk}: a short position ({abs(sh):g} shares); the held-book read covers long trades only, so it is not read."})
        return out
    if not bars and px is None:
        out.update({"status": "MISSING", "reason": "no daily bars and no price for this name at this check", "state": "not read",
                    "sentence": f"{tk}: not read at this check, no daily bars and no price came back for it."})
        return out
    last = bars[-1] if bars else None
    live = phase == "open" and px is not None
    if px is None:
        px, px_date = last["c"], last["d"]
    closes = [b["c"] for b in bars]
    since = [b for b in bars if not es or b["d"] >= es]
    if es and px_date and px_date < es:
        out.update({"status": "OK", "reason": None, "state": "not started", "price": _r(px), "price_date": px_date,
                    "sentence": f"{tk}: entered in the {day_words(es)} session; the last price in hand is from {day_words(px_date)}, so there is nothing to manage yet."})
        return out
    rps = (en - ist) if ist is not None and en > ist else None
    out["r_per_share"] = _r(rps, 4) if rps is not None else None
    out["own_risk_basis"] = ("its first stop" if pos.get("initial_stop") else "its stop") if rps is not None else None
    pnl_book = (px - en) * sh / r1
    pnl_own = (px - en) / rps if rps else None
    ma10, ma21 = _ma(closes, MA_FAST), _ma(closes, MA_SLOW)
    lc = last["c"] if last else None
    # best close since the entry: finished closes since the entry session, and the trail rule's carried best (a trade older than the bars in hand)
    tr_prev = (mark or {}).get("trail") or {}
    best = max([b["c"] for b in since] + ([tr_prev["best_close"]] if tr_prev.get("best_close") is not None and tr_prev.get("entry") == en else []), default=None)
    best_d = next((b["d"] for b in reversed(since) if best is not None and abs(b["c"] - best) < 0.005), None)
    if best is not None and best < en:
        best_r_book, best_r_own = (best - en) * sh / r1, ((best - en) / rps if rps else None)
    else:
        best_r_book = (best - en) * sh / r1 if best is not None else None
        best_r_own = (best - en) / rps if (best is not None and rps) else None
    gb_book = max(0.0, (best - px) * sh / r1) if best is not None and best > en else 0.0
    gb_own = (max(0.0, (best - px) / rps) if best is not None and best > en else 0.0) if rps else None
    n_done = len(since) if es else None
    in_session = bool(live and es and px_date and (not last or px_date > last["d"]))
    stop_dist = (px - stop) / px * 100 if stop is not None and px else None
    stop_state = (mark or {}).get("stop_state") if book == "paper" else (("HIT" if stop is not None and px < stop else "OK") if stop is not None else None)
    # the trail rule, as it is (paper.trail): the paper mark's own reading when there is one, else read here on the same closes
    if book == "paper" and (mark or {}).get("trail") and (mark["trail"].get("ma21") is not None or ma21 is None):
        tr = dict(mark["trail"])
    else:
        cl = [b["c"] for b in since]
        tr = P.trail(pos.get("trade") or {}, {}, cl, ma21, [mark] if mark else None) if rps else {"step": "none", "suggest": None, "text": None}
    moved = bool(pos.get("initial_stop") and stop is not None and stop > pos["initial_stop"] + 0.005)
    nlv, ntxt = next_step(tr, en, rps, stop)
    trail = {"step": tr.get("step") or "none", "moved": moved, "moved_from": pos.get("initial_stop") if moved else None, "suggest": tr.get("suggest"),
             "acts_on": tr.get("acts_on"), "level": tr.get("level"), "breakeven": tr.get("breakeven"), "ma21": tr.get("ma21"),
             "best_close": tr.get("best_close"), "next_level": nlv, "next_text": ntxt, "text": tr.get("text")}
    out.update({"status": "OK" if ma21 is not None else "PARTIAL",
                "reason": None if ma21 is not None else f"only {len(closes)} daily closes in hand, so the {MA_SLOW}-day average is not read",
                "price": _r(px), "price_date": px_date, "price_basis": "live" if live else "close", "last_close": _r(lc), "last_close_date": last["d"] if last else None,
                "pnl_r_book": _r(pnl_book), "pnl_r_own": _r(pnl_own) if pnl_own is not None else None, "pnl_usd": _r((px - en) * sh),
                "best_close": _r(best), "best_close_date": best_d, "best_r_book": _r(best_r_book) if best_r_book is not None else None,
                "best_r_own": _r(best_r_own) if best_r_own is not None else None,
                "given_back_r_book": _r(gb_book), "given_back_r_own": _r(gb_own) if gb_own is not None else None,
                "ma10": _r(ma10), "ma21": _r(ma21),
                "close_vs_ma10": None if ma10 is None or lc is None else ("below" if lc < ma10 else "above"),
                "close_vs_ma21": None if ma21 is None or lc is None else ("below" if lc < ma21 else "above"),
                "under_ma10_now": bool(live and ma10 is not None and px < ma10), "under_ma21_now": bool(live and ma21 is not None and px < ma21),
                "sessions_held": n_done, "in_session": in_session, "stop_dist_pct": _r(stop_dist, 1) if stop_dist is not None else None,
                "stop_state": stop_state, "stop_low": _r(((mark or {}).get("stop_hit") or {}).get("price")) if ((mark or {}).get("stop_hit") or {}).get("price") is not None else None,
                "trail": trail})
    # the flags (readings)
    fl = out["flags"]
    hit = stop_state in ("HIT", "HIT_CLOSE")
    if hit:
        fl.append("stop_hit")
    giveback = best_r_own is not None and best_r_own >= GIVEBACK_FROM_R and px <= en
    if giveback:
        fl.append("giveback")
    if out["close_vs_ma21"] == "below":
        fl.append("ma21")
    if out["close_vs_ma10"] == "below":
        fl.append("ma10")
    # gone nowhere: STALL_SESSIONS finished sessions in, and the best close never reached +STALL_R on its own risk (a trade that got there and came
    # back is a giveback, not a stall)
    stalled = bool(n_done is not None and n_done >= STALL_SESSIONS and best_r_own is not None and best_r_own < STALL_R)
    out["stalled"] = stalled
    if stalled:
        fl.append("stalled")
    near = stop_dist is not None and 0 <= stop_dist <= NEAR_STOP_PCT and not hit
    out["near_stop"] = bool(near)
    if near:
        fl.append("near_stop")
    if stop is None:
        fl.append("no_stop")
    # the alerts (stable ids)
    if giveback:
        out["alerts"].append({"id": f"giveback-{pos['id']}", "kind": "giveback", "ticker": tk, "trade_id": pos["id"], "book": book,
                              "price": _r(px), "level": en, "best_close": _r(best), "best_r_own": _r(best_r_own), "best_r_book": _r(best_r_book),
                              "text": f"{tk} gave back its gain: its best close {best:.2f} was {sgn(best_r_own)} on its own risk ({sgn(best_r_book)} book), "
                                      f"and it is back at or under its {en:.2f} entry ({px:.2f}{' now' if live else ' at the close'})."})
    if out["close_vs_ma21"] == "below":
        run = _ma21_run(bars) or (last["d"] if last else None)
        ent = P.entry_session((pos.get("trade") or {}).get("entered_at_iso"))
        out["alerts"].append({"id": f"ma21-{pos['id']}-{run}", "kind": "ma21", "ticker": tk, "trade_id": pos["id"], "book": book, "since": run,
                              "price": _r(lc), "level": _r(ma21), "close_date": last["d"] if last else None,
                              "before_entry": bool(ent and run and run < ent),   # this run of closes began before the entry: nothing new
                              "text": f"{tk} closed under its 21-day average: {lc:.2f} against {ma21:.2f} on {day_words(last['d'])}"
                                      + (f" (closing under it since {day_words(run)})" if run and last and run != last["d"] else "") + "."})
    if hit and stop is not None:   # STOP HIT (19 Dec): pushed once per stop; the monitor never closes a trade
        h = (mark or {}).get("stop_hit") or {}
        lo = h.get("price") if h.get("price") is not None else px
        out["alerts"].append({"id": f"stop-{pos['id']}-{stop:.2f}" + ("-again" if (mark or {}).get("stop_again") else ""), "kind": "stop", "ticker": tk, "trade_id": pos["id"], "book": book,
                              "price": _r(px), "level": stop, "traded": _r(lo),
                              "text": f"{tk} stop {stop:.2f} hit: it traded {lo:.2f}, {(stop - lo) / stop * 100:.1f}% under it"
                                      + (f"; {px:.2f} {'now' if live else 'at the close'}" if abs(px - lo) >= 0.005 else "")
                                      + ". The monitor flags it and never closes a trade."})
    # the state word, answer first
    if hit:
        h = (mark or {}).get("stop_hit") or {}
        state, head = "stop hit", f"the stop is hit" + (f" (it traded to {h['price']:.2f}, under {stop:.2f})" if h.get("price") is not None and stop is not None else "") + "; the monitor flags it and never closes a trade"
    elif giveback or (out["close_vs_ma21"] == "below" and px < en):
        state, head = "failing", "the trade is failing; the stop is the exit"
    elif near:
        state, head = "near the stop", f"the trade is {stop_dist:.1f}% above its stop"
    elif out["close_vs_ma21"] == "below":
        state, head = "losing its trend", "the trade is losing its trend"
    elif stalled:
        state, head = "stalled", f"the trade has gone nowhere after {n_done} sessions"
    elif out["close_vs_ma10"] == "below":
        state, head = "softening", "the trade is softening"
    elif n_done is not None and n_done < 2 and (pnl_own or 0) < P.TRAIL_BE_R:
        state, head = "early", f"too early to judge, {n_done} session{'' if n_done == 1 else 's'} in"
    elif pnl_book >= 0:
        state, head = "working", "the trade is working"
    else:
        state, head = "under water", "the trade is under water but above its averages"
    out["state"] = state
    out["sentence"] = sentence(out, head, live)
    return out


def sentence(x: dict, head: str, live: bool) -> str:
    """One plain sentence, answer first."""
    tk, en, px = x["ticker"], x["entry"], x["price"]
    bits = []
    now = "now" if live else "at the close"
    gb_own, gb_book = x.get("given_back_r_own"), x.get("given_back_r_book") or 0
    if x.get("best_close") is not None and x["best_close"] > en and ((gb_own if gb_own is not None else gb_book * 2) >= 0.1):
        own = f" ({sgn(x['best_r_own'])} on its own risk, best close {x['best_close']:.2f})" if x.get("best_r_own") is not None else f" (best close {x['best_close']:.2f})"
        part = "all of" if x["pnl_r_book"] <= 0 else f"{gb_book:.2f}R of"
        bits.append(f"it gave back {part} its {sgn(x['best_r_book'])} book gain{own} and stands at {sgn(x['pnl_r_book'])} {now}"
                    + (f" ({sgn(x['pnl_r_own'])} on its own risk)" if x.get("pnl_r_own") is not None else ""))
    else:
        bits.append(f"{sgn(x['pnl_r_book'])} book {now}" + (f" ({sgn(x['pnl_r_own'])} on its own risk)" if x.get("pnl_r_own") is not None else "")
                    + ((", at its best close" if abs((x.get("last_close") or 0) - x["best_close"]) < 0.005 else f", near its best close {x['best_close']:.2f}")
                       if x.get("best_close") is not None and x["best_close"] > en else ""))
    m10, m21, c10, c21 = x.get("ma10"), x.get("ma21"), x.get("close_vs_ma10"), x.get("close_vs_ma21")
    if m21 is not None:
        if c10 == c21:
            bits.append(f"closed {'under' if c21 == 'below' else 'above'} its 10-day ({m10:.2f}) and 21-day ({m21:.2f}) averages")
        else:
            bits.append(f"closed {'under' if c10 == 'below' else 'above'} its 10-day average ({m10:.2f}) but {'under' if c21 == 'below' else 'above'} its 21-day ({m21:.2f})")
        if live and x.get("under_ma21_now") and c21 != "below":
            bits.append(f"trading under its 21-day average now (the close decides)")
    else:
        bits.append(f"its averages are not read (only {x['bars_in_hand']} closes in hand)")
    if x.get("sessions_held") is not None:
        bits.append(f"{x['sessions_held']} session{'' if x['sessions_held'] == 1 else 's'} held" + (" plus today" if x.get("in_session") else ""))
    if x.get("stop") is not None and x.get("stop_state") in ("HIT", "HIT_CLOSE"):   # (19 Dec: a hit stop is never described as "above" it)
        st_, lo = x["stop"], x.get("stop_low")
        if px < st_:
            bits.append(f"{(st_ - px) / st_ * 100:.1f}% under the {st_:.2f} stop {now}")
        elif lo is not None and lo < st_:
            bits.append(f"it traded {lo:.2f}, {(st_ - lo) / st_ * 100:.1f}% under the {st_:.2f} stop")
        else:
            bits.append(f"the {st_:.2f} stop is hit")
    elif x.get("stop") is not None and x.get("stop_dist_pct") is not None:
        bits.append(f"{abs(x['stop_dist_pct']):.1f}% {'above' if x['stop_dist_pct'] >= 0 else 'under'} the {x['stop']:.2f} stop" + (" (acts on a close)" if x.get("stop_on") == "close" else ""))
    elif x.get("stop") is None:
        bits.append("no stop on file")
    tr = x.get("trail") or {}
    if tr.get("suggest") is not None:
        bits.append(f"the existing trail rule now proposes {tr['suggest']:.2f}" + (" on a close" if tr.get("acts_on") == "close" else "") + " (your call; nothing moves it)")
    elif tr.get("moved"):
        bits.append(f"the stop was raised from {tr['moved_from']:.2f}; {tr['next_text']}")
    else:
        bits.append(f"the existing trail rule has not moved the stop: {tr.get('next_text')}")
    return f"{tk}: {head}; " + ", ".join(bits) + "."


# ---------------------------------------------------------------- the block
def block(pos: list, bars_by_tk: dict, quotes: dict, ctx: dict, marks: dict | None = None, sources: dict | None = None, prev: dict | None = None,
          r1: float | None = None) -> dict:
    """The `held_book` block (triggers_status.json and the book). quotes[tk] = {price, date} (the live quote while open; None = use the last close).
    marks = paper marks by trade id. sources = {paper: {status, reason}, journal: {status, reason, as_of}}. prev = the previous held_book block
    (alerts keep their first-seen time)."""
    r1 = r1 or P.one_r()
    sources = sources or {}
    out = {"status": "OK", "reason": None, "phase": ctx.get("phase"), "read_at": ctx.get("at"), "read_at_iso": ctx.get("at_iso"), "one_r": r1,
           "sources": sources, "tickers": tickers(pos), "names": [], "alerts": [], "headline": None,
           "rules": {"giveback_from_r": GIVEBACK_FROM_R, "stall_sessions": STALL_SESSIONS, "stall_r": STALL_R, "near_stop_pct": NEAR_STOP_PCT,
                     "ma_fast": MA_FAST, "ma_slow": MA_SLOW, "text": RULES_TEXT}}
    loud = [f"{k}: {v.get('reason')}" for k, v in sources.items() if (v or {}).get("status") not in (None, "OK")]
    seen = {a["id"]: a.get("first_seen_at") for a in ((prev or {}).get("alerts") or []) if a.get("id")}
    seen_at = {a["id"]: a.get("at") for a in ((prev or {}).get("alerts") or []) if a.get("id")}
    for p in pos:
        q = (quotes or {}).get(p["ticker"]) or {}
        x = read(p, bars_by_tk.get(p["ticker"]) or [], q.get("price"), q.get("date"), ctx.get("phase") or "closed", (marks or {}).get(p["id"]), r1)
        for a in x.pop("alerts"):
            a["first_seen_at"] = seen.get(a["id"]) or ctx.get("at")
            a["at"] = seen_at.get(a["id"]) or sgt_iso(ctx.get("at_iso"))   # the check time it first fired (ISO, SGT), kept across checks
            a["first_seen"] = a["id"] not in seen
            out["alerts"].append(a)
        out["names"].append(x)
    bad = [x["ticker"] for x in out["names"] if x.get("status") == "MISSING"]
    part = [x["ticker"] for x in out["names"] if x.get("status") == "PARTIAL"]
    if bad or part:
        loud.append("; ".join(([f"not read: {', '.join(bad)}"] if bad else []) + ([f"averages not in hand: {', '.join(part)}"] if part else [])))
    if loud:
        out["status"] = "PARTIAL" if out["names"] else "MISSING"
        out["reason"] = "; ".join(loud)
    if not out["names"]:
        out["headline"] = ("No held position: no open paper trade and no real stock position in the journal." if out["status"] == "OK"
                           else f"The held book is not read: {out['reason']}.")
        return out
    by = {}
    for x in out["names"]:
        by.setdefault(x.get("state") or "not read", []).append(x["ticker"])
    order = ["stop hit", "failing", "near the stop", "losing its trend", "stalled", "softening", "under water", "early", "working", "not started", "not read"]
    n = len(out["names"])
    h = f"{n} held position{'' if n == 1 else 's'}: " + "; ".join(f"{s} {', '.join(by[s])}" for s in order if s in by)
    if out["alerts"]:
        h += f". Alerts: {', '.join(a['ticker'] + ' ' + a['kind'] for a in out['alerts'])}"
    out["headline"] = h + "."
    return out


# ---------------------------------------------------------------- bars
def bars_from_chart(ch: dict | None, upto: str | None = None) -> list:
    if not ch or not ch.get("d"):
        return []
    out = [{"d": d, "h": h, "l": lo, "c": c} for d, h, lo, c in zip(ch["d"], ch.get("h") or [], ch.get("l") or [], ch.get("c") or []) if c is not None]
    return [b for b in out if not upto or b["d"] <= upto]


def bars_from_fmp(rows, before: str | None = None) -> list:
    """FMP historical-price-eod/full rows (newest first) -> finished bars oldest first; `before` drops that session and later (a part-day bar)."""
    out = [{"d": r["date"], "h": r.get("high"), "l": r.get("low"), "c": r.get("close")} for r in (rows or []) if isinstance(r, dict) and r.get("date") and r.get("close") is not None]
    out.sort(key=lambda b: b["d"])
    return [b for b in out if not before or b["d"] < before]


# ---------------------------------------------------------------- premarket confirm cards
def premarket_cards(hb: dict | None, session_date: str, at: str, at_iso: str) -> dict:
    """One card per open position for the PM to confirm before the open (written as `premarket_confirm` by the monitor's premarket checks).
    Built from the held book read on the last close. A position that could not be read gets no card: it is listed in `not_carded` with the reason
    (LOUD), never an empty card."""
    out = {"status": "OK", "reason": None, "session_date": session_date, "written_at": at, "written_at_iso": at_iso, "push_id": f"premarket-{session_date}",
           "cards": [], "not_carded": [], "headline": None,
           "note": "Nothing changes until you confirm. A confirmed stop is written to paper.json by the conductor or the alerts session after checking "
                   "your words; AQE never writes a stop and places no order."}
    if not hb or hb.get("status") == "MISSING" and not hb.get("names"):
        out.update({"status": "MISSING", "reason": f"the held book is not read: {(hb or {}).get('reason') or 'no held-book block at this check'}",
                    "headline": "No premarket confirm cards: the held book is not read."})
        return out
    alerts = {}
    for a in hb.get("alerts") or []:
        alerts.setdefault(a["trade_id"], []).append(a)
    for x in hb.get("names") or []:
        if x.get("status") == "MISSING" or x.get("state") in ("not read", "not started") or x.get("stop") is None:
            out["not_carded"].append({"ticker": x["ticker"], "trade_id": x.get("id"),
                                      "reason": x.get("reason") or ("no stop on file" if x.get("stop") is None else x.get("sentence")),
                                      "first_session": x.get("state") == "not started" and x.get("stop") is not None})
            continue
        tk, stop, tr = x["ticker"], x["stop"], x.get("trail") or {}
        prop = tr.get("suggest")
        on = tr.get("acts_on") if prop is not None else x.get("stop_on")
        new = prop if prop is not None else stop
        if prop is not None:
            why = f"{tk}: {TRAIL_SOURCE} proposes raising the stop from {stop:.2f} to {prop:.2f}" + (" (acting on a close under it)" if on == "close" else "") + "; " + \
                  re.sub(r"^Trail rule: ", "", (tr.get("text") or "").split(". Suggested stop")[0])
        else:
            why = f"{tk}: stop {stop:.2f} stays under {TRAIL_SOURCE}; {tr.get('next_text')}"
        flags = []
        for a in alerts.get(x.get("id"), []):
            flags.append({"kind": a["kind"], "text": a["text"]})
        if "stalled" in x.get("flags", []):
            flags.append({"kind": "stalled", "text": f"{tk} has gone nowhere after {x['sessions_held']} sessions (its best close never reached +{STALL_R}R on its own risk; that +{STALL_R}R is a {STALL_SOURCE})."})
        if "near_stop" in x.get("flags", []):
            flags.append({"kind": "near_stop", "text": f"{tk} closed {x['stop_dist_pct']:.1f}% above its {stop:.2f} stop (within {NEAR_STOP_PCT}%)."})
        if "stop_hit" in x.get("flags", []):
            flags.append({"kind": "stop_hit", "text": f"{tk}'s stop {stop:.2f} is hit; the monitor never closes a trade."})
        ask = f"Confirm stop {new:.2f}" + (" on a close" if on == "close" else "") + f" for {tk}?"
        card = {"id": f"confirm-{x.get('id')}-{session_date}", "trade_id": x.get("id"), "ticker": tk, "book": x["book"],
                "last_close": x.get("last_close"), "last_close_date": x.get("last_close_date"), "stop": stop, "stop_on": x.get("stop_on"),
                "proposed_stop": new, "proposed_on": on, "change": prop is not None, "reason": why, "flags": flags, "read": x.get("sentence"), "ask": ask}
        card["text"] = (f"{tk} ({x['book']}): last close {x['last_close']:.2f} on {day_words(x['last_close_date'])}; stop {stop:.2f}. {why}. "
                        + (("Flags: " + " ".join(f["text"] for f in flags) + " ") if flags else "No flag. ") + ask)
        out["cards"].append(card)
    if not out["cards"] and not out["not_carded"]:
        out["headline"] = "No held position, so no card to confirm this morning."
        return out
    if out["not_carded"]:
        out["status"] = "PARTIAL"
        out["reason"] = "no card for " + "; ".join(f"{n['ticker']} ({n['reason']})" for n in out["not_carded"])
    ch = [c for c in out["cards"] if c["change"]]
    fl = [c for c in out["cards"] if c["flags"]]
    out["headline"] = (f"{len(out['cards'])} held trade{'' if len(out['cards']) == 1 else 's'} to confirm before the open: "
                       + (f"the trail rule proposes a new stop on {', '.join(c['ticker'] for c in ch)}" if ch else "no stop change proposed")
                       + (f"; flagged: {', '.join(c['ticker'] + ' (' + ', '.join(f['kind'] for f in c['flags']) + ')' for c in fl)}" if fl else "")
                       + (f"; {len(out['not_carded'])} not carded (LOUD)" if out["not_carded"] else "") + ".")
    out["push_text"] = push_text(out)
    return out


PUSH_WORDS = {"giveback": "gave back its gain", "ma21": "under its 21-day", "near_stop": "within 1.5% of its stop", "stop_hit": "stop hit", "stop": "stop hit"}


def push_text(pc: dict) -> str:
    """The premarket push: ONE line under 200 characters that says what the cards say (19 Dec). "Stalled" is a desk default with no PM ruling:
    it stays on the cards, labelled, and is never in the push."""
    cards = pc.get("cards") or []
    by: dict[str, list] = {}
    for c in cards:
        for f in c.get("flags") or []:
            w = PUSH_WORDS.get(f["kind"])
            if w and c["ticker"] not in by.setdefault(w, []):
                by[w].append(c["ticker"])
    parts = [f"{', '.join(t)} {w}" for w, t in by.items()]
    ch = [c for c in cards if c.get("change")]
    tail = ("trail proposes " + ", ".join(f"{c['ticker']} {c['proposed_stop']:.2f}" for c in ch)) if ch else "no change proposed"
    n = len(cards)
    txt = f"{n} stop{'' if n == 1 else 's'} to confirm: " + "; ".join(parts + [tail]) + "."
    if pc.get("not_carded"):
        txt = txt[:-1] + f"; {len(pc['not_carded'])} not carded."
    while len(txt) >= 200 and parts:
        parts.pop()
        txt = f"{n} stop{'' if n == 1 else 's'} to confirm: " + "; ".join(parts + ["more on the cards", tail]) + "."
    return txt[:199]


def journal_info(journal: dict | None) -> dict:
    """The journal source line: OK with its date, or LOUD."""
    if not journal:
        return {"status": "MISSING", "reason": "the trade journal is not in data.json, so real positions are not read"}
    if journal.get("status") != "OK":
        return {"status": "MISSING", "reason": f"the trade journal did not load ({journal.get('reason') or 'no reason given'}), so real positions are not read"}
    return {"status": "OK", "reason": None, "as_of": journal.get("latest_date"), "positions": len(journal.get("open_positions") or [])}


def real_from_book(book: dict) -> tuple[list, dict]:
    """The monitor's real positions: carried in the book's held_book block (the build reads the journal; the monitor has no data.json)."""
    hb = book.get("held_book") or {}
    rp = hb.get("real_positions")
    if rp is None:
        return [], {"status": "MISSING", "reason": "the nightly data refresh ran before the held book existed, so real positions are read from the next refresh"}
    return rp, (hb.get("sources") or {}).get("journal") or {"status": "OK", "reason": None}


def read_journal(path=None) -> dict | None:
    """The trade journal block the desk already reads (dist/data.json -> journal, built by build.py from the Aegis files). Read only."""
    import json
    from pathlib import Path
    p = Path(path) if path else Path(__file__).resolve().parents[1] / "dist" / "data.json"
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("journal")
    except Exception:  # noqa: BLE001
        return None


def book_block(charts: dict, paper_block: dict | None, doc: dict | None, paper_info: dict, journal: dict | None, session: str | None,
               at: str, at_iso: str, panel_charts=None) -> dict:
    """The held book read on the last close, for the trigger book (book.py, inside the daily build; paper.patch_book). Carries the real positions
    (`real_positions`) so the monitor, which has no data.json, reads them too. panel_charts(tickers, session) fills in a name no module charts."""
    jinfo = journal_info(journal)
    pos = positions(doc, None) + positions(None, journal if jinfo["status"] == "OK" else None)
    tks = tickers(pos)
    need = [tk for tk in tks if len(bars_from_chart(charts.get(tk), session)) < MA_SLOW]
    if need and panel_charts:
        try:
            got = panel_charts(need, session) or {}
            charts = {**charts, **{k: v for k, v in got.items() if len(bars_from_chart(v, session)) >= len(bars_from_chart(charts.get(k), session))}}
        except Exception:  # noqa: BLE001
            pass
    bars = {tk: bars_from_chart(charts.get(tk), session) for tk in tks}
    out = block(pos, bars, {}, {"phase": "closed", "at": at, "at_iso": at_iso}, (paper_block or {}).get("marks"),
                {"paper": {"status": paper_info.get("status"), "reason": paper_info.get("reason")}, "journal": jinfo})
    out["session_date"] = session
    out["real_positions"] = [p for p in pos if p["book"] == "real"]
    out["charts"] = {tk: c for tk in tks for c in [chart_of(charts.get(tk), session)] if c}   # the page draws one chart per held name (book only)
    return out


def chart_of(ch: dict | None, session: str | None, n: int = 60) -> dict | None:
    """A held name's daily chart for the page: the last n sessions with its 10-day and 21-day averages (s21), computed on its own closes."""
    if not ch or not ch.get("d"):
        return None
    d = list(ch["d"])
    keep = [i for i, x in enumerate(d) if not session or x <= session]
    if not keep:
        return None
    c = [ch["c"][i] for i in keep]
    col = lambda k, fb: [((ch.get(k) or [None] * len(d))[i] if (ch.get(k) and i < len(ch[k])) else fb[j]) for j, i in enumerate(keep)]   # noqa: E731
    o, h, lo = col("o", c), col("h", c), col("l", c)
    v = [x or 0 for x in col("v", [0] * len(keep))]

    def sma(k):
        return [None if j + 1 < k or any(x is None for x in c[j + 1 - k:j + 1]) else _r(sum(c[j + 1 - k:j + 1]) / k) for j in range(len(c))]
    s10, s21 = sma(MA_FAST), sma(MA_SLOW)
    t = slice(-n, None)
    return {"d": [d[i] for i in keep][t], "o": o[t], "h": h[t], "l": lo[t], "c": c[t], "v": v[t], "s10": s10[t], "s21": s21[t]}


def _print(hb: dict) -> None:
    print(f"{hb.get('status')} · {hb.get('reason') or ''} · {hb.get('headline')}")
    for x in hb.get("names") or []:
        print("  ", x.get("sentence"))
    for a in hb.get("alerts") or []:
        print(f"   ALERT {a['id']}: {a['text']}")


if __name__ == "__main__":   # the morning routine (RUNBOOK 8): print the held book from the book, or from a status file
    import json
    import sys
    from pathlib import Path
    if "--status" in sys.argv:
        st = json.loads(Path(sys.argv[sys.argv.index("--status") + 1]).read_text(encoding="utf-8"))
        _print(st.get("held_book") or {"status": "MISSING", "reason": "no held_book block in this status file (a monitor from before the held book)"})
        pc = st.get("premarket_confirm")
        if pc:
            print(f"premarket confirm ({pc.get('session_date')}): {pc.get('headline')}")
            for c in pc.get("cards") or []:
                print("   CARD", c["id"], ":", c["text"])
    else:
        bk = json.loads((Path(__file__).resolve().parents[1] / "dist" / "triggers.json").read_text(encoding="utf-8"))
        _print(bk.get("held_book") or {"status": "MISSING", "reason": "the trigger book has no held_book block (built before the held book)"})
