"""The monitor (every 5 minutes while the market is open): reads the trigger book, fetches a live quote for each name, marks every trigger and writes
dist/triggers_status.json. Python only: no AI is involved, so it can run on a plain scheduler.

    python aqev2/triggers/monitor.py            # only acts when the US market is open (or in the 45 minutes after the close)
    python aqev2/triggers/monitor.py --force    # check now whatever the clock says (dry run; labelled as last close)

Prices: FMP /stable/quote while the market is open, the official end-of-day bar after it (one call per symbol: the batch quote is not on the plan). one call per name, 8 at a time, paced at 4 a second in all (~280 names: about 75 seconds)
inside the shared 300-a-minute limit. Live weather (PM, 17 Dec): 17 more calls a check while open (one stock-screener call for breadth, 16 fund quotes:
live_market.py). Held book (PM, 18 Dec): a held name's end-of-day call asks for ~60 days instead of 7 (no extra call); while open, one
history call per held name (about 6-8 a check). Key: FMP_API_KEY from the environment (a GitHub secret); on the desk's cloud sessions the
proxy supplies it, so the placeholder works there. Never printed.
"""
from __future__ import annotations

import argparse
import json
import re
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import tier as T  # noqa: E402
import weather as W  # noqa: E402
import flag as F  # noqa: E402
import armed as AR  # noqa: E402
import paper as P  # noqa: E402
import review as RV  # noqa: E402
import radius as RD  # noqa: E402
import live_market as LM  # noqa: E402
import stages as SG  # noqa: E402
import held as H  # noqa: E402
import tactics as TC  # noqa: E402
from common import NY, SGT, sgt_stamp  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "daily_scan"))
import execution_list as EXL  # noqa: E402  (the night-before Execution List: its premarket read, 19 Dec)

DIST = Path(__file__).resolve().parents[1] / "dist"
BASE = "https://financialmodelingprep.com/stable"
SETTLE_MIN = 45  # one settling run is allowed this long after the close
PREMARKET_FROM = (8, 0)  # ET: the first sync of the day reads the premarket (08:00 to 09:30)
MAX_SPREAD_PCT = 2.0     # a premarket quote wider than this is not a reliable price


# Speed (PM, 11 Dec: a check of ~280 names took ~7 minutes, longer than the 5-minute cycle). The plan has no batch quote, so the names are
# fetched by WORKERS threads at once; one shared pacer keeps every call (retries included) at most RATE_PER_SEC a second, under the plan's limit.
WORKERS = 8
RATE_PER_SEC = 4.0
_pace_lock = threading.Lock()
_next_slot = [0.0]


def _pace() -> None:
    with _pace_lock:
        now = time.monotonic()
        slot = max(now, _next_slot[0])
        _next_slot[0] = slot + 1.0 / RATE_PER_SEC
    if slot > now:
        time.sleep(slot - now)


def _get_many(paths: dict) -> dict:
    """{key: path} -> {key: answer}, fetched WORKERS at a time through _get (paced there). Same answers as one call after another."""
    if not paths:
        return {}
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futs = {k: ex.submit(_get, p) for k, p in paths.items()}
        return {k: f.result() for k, f in futs.items()}


def _get(path: str, tries: int = 3):
    req = urllib.request.Request(f"{BASE}/{path}", headers={"apikey": os.environ.get("FMP_API_KEY") or "proxy-injected", "User-Agent": "aqev2-triggers/1.0"})
    for i in range(tries):
        _pace()
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read().decode())
        except Exception:  # noqa: BLE001
            if i == tries - 1:
                return None
            time.sleep(1.5 * (i + 1))


def market_phase(now: datetime, holidays: dict[str, dict]) -> dict:
    """phase: premarket | open | settle | closed. holidays = {date: {closed: bool, close: 'HH:MM' or None}} (FMP holidays-by-exchange)."""
    et = now.astimezone(NY)
    day = et.date().isoformat()
    h = holidays.get(day, {})
    if et.weekday() >= 5 or h.get("closed"):
        return {"phase": "closed", "session_date": day, "minutes": None, "why": "weekend or US market holiday"}
    open_t = et.replace(hour=9, minute=30, second=0, microsecond=0)
    ch, cm = (int(x) for x in (h.get("close") or "16:00").split(":"))
    close_t = et.replace(hour=ch, minute=cm, second=0, microsecond=0)
    pre_t = et.replace(hour=PREMARKET_FROM[0], minute=PREMARKET_FROM[1], second=0, microsecond=0)
    if pre_t <= et < open_t:
        return {"phase": "premarket", "session_date": day, "minutes": None}
    if open_t <= et < close_t:
        return {"phase": "open", "session_date": day, "minutes": (et - open_t).total_seconds() / 60, "close_minutes": (close_t - open_t).total_seconds() / 60}
    if close_t <= et < close_t + timedelta(minutes=SETTLE_MIN):
        return {"phase": "settle", "session_date": day, "minutes": None}
    return {"phase": "closed", "session_date": day, "minutes": None, "why": "outside US market hours"}


def premarket_price(q: dict | None, now: datetime) -> dict:
    """The premarket price from FMP's aftermarket-quote (bid and ask): the mid. Not reliable (and not used) when there is no bid or ask,
    the spread is over MAX_SPREAD_PCT of the mid, or the quote is from before today's premarket (yesterday's after-hours)."""
    q = q or {}
    bid, ask = q.get("bidPrice"), q.get("askPrice")
    if not bid or not ask or bid <= 0 or ask <= 0:
        return {"reliable": False, "reason": "no reliable premarket price: no bid or ask"}
    if ask < bid:
        return {"reliable": False, "reason": "no reliable premarket price: the bid is above the ask"}
    mid = (float(bid) + float(ask)) / 2
    spread = (float(ask) - float(bid)) / mid * 100
    if spread > MAX_SPREAD_PCT:
        return {"reliable": False, "reason": f"no reliable premarket price: bid and ask are {spread:.1f}% apart (over {MAX_SPREAD_PCT:.0f}%)"}
    ts = q.get("timestamp")
    at = None
    if ts:
        ts = float(ts) / (1000.0 if float(ts) > 1e11 else 1.0)
        at = datetime.fromtimestamp(ts, timezone.utc)
        ny = at.astimezone(NY)
        if ny.date() < now.astimezone(NY).date() or (ny.date() == now.astimezone(NY).date() and ny.hour < 4):
            return {"reliable": False, "reason": "no reliable premarket price: the last quote is from before today's premarket"}
    return {"reliable": True, "mid": round(mid, 2), "bid": round(float(bid), 2), "ask": round(float(ask), 2), "spread_pct": round(spread, 2), "volume": q.get("volume"),
            "at_iso": at.isoformat(timespec="seconds") if at else None, "at": sgt_stamp(at) if at else None}


LAST_TRADE_MAX_MIN = 15  # a last premarket trade older than this is not shown


def last_premarket_trade(rows, now: datetime) -> dict | None:
    """FMP aftermarket-trade (price, size, timestamp): shown, labelled "last premarket trade", only when it is from the last 15 minutes. Never used for the skip test."""
    r = rows[0] if isinstance(rows, list) and rows else None
    if not r or not r.get("price") or not r.get("timestamp"):
        return None
    ts = float(r["timestamp"]) / (1000.0 if float(r["timestamp"]) > 1e11 else 1.0)
    at = datetime.fromtimestamp(ts, timezone.utc)
    if not (timedelta(0) <= now - at <= timedelta(minutes=LAST_TRADE_MAX_MIN)):
        return None
    return {"price": round(float(r["price"]), 2), "size": r.get("size"), "at_iso": at.isoformat(timespec="seconds"), "at": sgt_stamp(at)}


def premarket_block(book: dict, quotes: dict, pm_q: dict, now: datetime, pm_trade: dict | None = None) -> dict:
    """Per name: premarket mid, gap against the last close, distance to each buy level, and for the open-rebounds lane whether it would skip at this price.
    It never marks a level MET and never turns anything GO: the open and the close decide. summary feeds the page and the phone alert watcher."""
    names: dict = {}
    for tk in sorted({t["ticker"] for t in book["triggers"] if t["scope"] != "market" and t["kind"] not in ("manual", "static", "relative_return")}):
        r = premarket_price(pm_q.get(tk), now)
        lc = (quotes.get(tk) or {}).get("price")
        rec = {**r, "last_close": lc}
        if r["reliable"] and lc:
            rec["gap_pct"] = round((r["mid"] / float(lc) - 1) * 100, 1)
        lv = []
        for t in book["triggers"]:
            if t["ticker"] != tk or t["scope"] == "market" or t.get("level") is None:
                continue
            if t["kind"] == "open_gap":
                lv.append({"id": t["id"], "kind": "open_gap", "level": t["level"], "would_skip": (r["mid"] >= float(t["level"])) if r["reliable"] else None})
            elif t["role"] == "acts" and t["kind"] in ("close_above", "price_above"):
                e = {"id": t["id"], "kind": t["kind"], "level": t["level"], "above": None, "dist_pct": None, **({"already_through": True} if t.get("through_at_build") else {})}
                if r["reliable"]:
                    e["above"] = r["mid"] > float(t["level"])
                    e["dist_pct"] = round((float(t["level"]) / r["mid"] - 1) * 100, 1)   # + = still has to rise this far; - = already indicated above
                lv.append(e)
        rec["levels"] = lv
        lt = last_premarket_trade((pm_trade or {}).get(tk), now) if (not r["reliable"] and any(l["kind"] == "open_gap" for l in lv)) else None
        if lt:
            rec["last_trade"] = lt   # open-rebounds lane only, when the mid is not reliable: shown, never used for would_skip
        names[tk] = rec
    good = {k: v for k, v in names.items() if v["reliable"] and v.get("gap_pct") is not None}
    watched = {s["ticker"] for s in book["stocks"]}
    summary = {"read": len(good), "of": len(names), "unreliable": sorted(k for k, v in names.items() if not v["reliable"]),
               "gaps": [{"ticker": k, "gap_pct": v["gap_pct"], "mid": v["mid"]} for k, v in sorted(good.items(), key=lambda kv: -abs(kv[1]["gap_pct"])) if k in watched][:5],
               "over_skip": sorted(k for k, v in good.items() if any(l["kind"] == "open_gap" and l.get("would_skip") for l in v["levels"])),
               "above_buy": sorted(k for k, v in good.items() if any(l["kind"] != "open_gap" and l.get("above") and not l.get("already_through") for l in v["levels"]))}
    return {"names": names, "summary": summary}


def gate_block(book: dict, wx_items: dict, lmb: dict | None, checked: str, live: bool) -> dict:
    """The funnel's live read for this check (stages.gate_ctx). An old book with no funnel is LOUD: every cross is held as WATCH until a rebuild."""
    if not book.get("funnel_gate"):
        return {"status": "MISSING", "reason": "the trigger book was built before the funnel rule (PM, 18 Dec): no GO until the next build",
                "live": live, "at": checked, "weather": SG.weather_read(None, None), "sectors": {}, "money_status": "MISSING",
                "money_reason": "no funnel in the book"}
    try:
        if wx_items:
            met = sum(1 for v in wx_items.values() if v.get("state") == "MET")
            nread = sum(1 for v in wx_items.values() if v.get("state") != "NO_QUOTE")
            wr = SG.weather_read(met, len(wx_items) if nread else None, None, live=live and any(v.get("live") for v in wx_items.values()), at=checked)
        else:
            w = book.get("weather") or {}
            wr = SG.weather_read(w.get("passed"), w.get("known"), w.get("word"))
        sr = RV.sector_read(lmb, RV.load_leadership())
        return SG.gate_ctx(wr, SG.live_sectors(sr), checked, live, (book.get("funnel_gate") or {}).get("money"))
    except Exception as exc:  # noqa: BLE001
        return {**SG.close_ctx(book), "status": "PARTIAL", "reason": f"the live funnel read failed at this check ({type(exc).__name__}: {exc}); the close's read is used"}


def load_holidays() -> dict:
    rows = _get("holidays-by-exchange?exchange=NASDAQ") or []
    return {r["date"]: {"closed": bool(r.get("isFullyClosed")), "close": r.get("adjCloseTime")} for r in rows if r.get("date")}


def expired_log(triggers: list, pitems: dict, items: dict, session_date: str, checked: str) -> list:
    """One Log line per stock whose levels passed their valid-until date since the last check: they drop off the board, and the PM can read why."""
    gone: dict[str, list] = {}
    for t in triggers:
        a, b = (pitems.get(t["id"]) or {}).get("state"), (items.get(t["id"]) or {}).get("state")
        if b == "EXPIRED" and a is not None and a != "EXPIRED" and t["scope"] != "market":
            gone.setdefault(t["ticker"], []).append(t)
    out = []
    for tk, L in sorted(gone.items()):
        words = "; ".join(f"{t['role']} {t['level']:.2f} (valid until {t['valid_until']})" if t.get("level") is not None else f"{t['role']} (valid until {t['valid_until']})" for t in L[:4])
        out.append({"session_date": session_date, "at": checked, "ticker": tk, "role": "expired", "level": L[0].get("level"), "from": "live", "to": "EXPIRED", "label": "Expired",
                    "plain": f"{len(L)} level{'s' if len(L) != 1 else ''} passed {'its' if len(L) == 1 else 'their'} valid-until date and dropped off the board: {words}" + (f" and {len(L) - 4} more" if len(L) > 4 else "") + ".",
                    "price": None})
    return out


def execution_block(session_date: str, pre: bool, now: datetime, prev_block: dict | None, book: dict | None = None) -> dict:
    """The `execution_list` block: {status, reason, session_date, names[{ticker, line, top, stop, skip_floor, ranges_under_line, clean,
    why_not_clean, premarket {at, price, state}}]}. A missing list is LOUD."""
    p = DIST / "execution_list.json"
    try:
        el = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
    except Exception as exc:  # noqa: BLE001
        return EXL.status_block(None, session_date, why_missing=f"dist/execution_list.json could not be read ({type(exc).__name__})")
    if el and el.get("session") and el["session"] >= session_date:
        return EXL.status_block(None, session_date, why_missing=f"the list is for the {el['session']} close, not a night before {session_date}")
    pm = None
    if pre:
        pm = {}
        for x in (el or {}).get("names") or []:
            sym = urllib.parse.quote(x["ticker"])
            rows = _get(f"historical-chart/5min?symbol={sym}&from={session_date}&to={session_date}&extended=true")
            b = EXL.premarket_bar(rows if isinstance(rows, list) else [], session_date, now.timestamp())
            pm[x["ticker"]] = None if b is None else {"at": b["at"], "price": b["price"]}
    elif (prev_block or {}).get("session_date") == session_date:
        pm = {n["ticker"]: ({"at": n["premarket"].get("at"), "price": n["premarket"].get("price")} if (n.get("premarket") or {}).get("price") is not None else None)
              for n in prev_block.get("names") or []}
    reads = None
    if book is not None:   # ONE FUNNEL (phase 4): clean = the trigger book's funnel, the read the signals use (tactics.close_read)
        reads = {s_["ticker"]: TC.close_read(s_["funnel"]) for s_ in book.get("stocks") or [] if s_.get("funnel")}
    also = [e for e in ((book or {}).get("execution_list") or {}).get("names") or [] if e.get("part") == TC.PART_GO]
    return EXL.status_block(el, session_date, pm, reads=reads, also=also)


def signals_block(book: dict, ph: dict, now: datetime, prev_block: dict | None, held: set, weather_line: str | None) -> dict:
    """HIS 5-MINUTE TACTICS on the Execution List (tactics.py; PM 19 Dec: notify on every signal, no time-of-day filter). One
    historical-chart/5min call per listed name per check while the market is open (and at the settle, for the last bars). Signals already
    fired today are carried (their ids are given once). A GO is pushed; a held signal goes in the hourly held digest.
    -> {status, reason, session_date, list_session, rule, watching, items[], pushed, digest, logged, held_digest}."""
    nl = book.get("execution_list") or {}
    ses = ph["session_date"]
    keep = [x for x in ((prev_block or {}).get("items") or []) if (prev_block or {}).get("session_date") == ses]
    base = {"session_date": ses, "list_session": nl.get("session"), "rule": nl.get("rule") or TC.RULE, "items": keep}
    if nl.get("status") not in ("OK", "PARTIAL") or not nl.get("names"):
        return {**base, "status": "MISSING", "reason": nl.get("reason") or "the trigger book carries no Execution List", "watching": 0}
    if nl.get("session") and nl["session"] >= ses:
        return {**base, "status": "STALE", "reason": f"the Execution List is for the {nl['session']} close, not a night before {ses}", "watching": 0}
    if ph["phase"] not in ("open", "settle"):
        return {**base, "status": "OK", "reason": "read from the first 5-minute bar after the open", "watching": len(nl["names"])}
    names = [e for e in nl["names"] if e["ticker"] not in held]
    got = _get_many({e["ticker"]: f"historical-chart/5min?symbol={urllib.parse.quote(e['ticker'])}&from={ses}&to={ses}" for e in names})
    seen = {x["id"] for x in keep}
    funnels = {s_["ticker"]: (dict(s_["funnel"], preview=[re.sub(r"^Entry Scanner: |\.$", "", b["text"]) for b in s_.get("preview") or []])
                              if s_.get("funnel") else None) for s_ in book.get("stocks") or []}   # the night stretch: a preview (PB 986)
    new, missing = [], []
    for e in names:
        rows = got.get(e["ticker"])
        if not isinstance(rows, list):
            missing.append(e["ticker"])
            continue
        for sig in TC.read(e, TC.bars_regular(rows, ses, now.timestamp()), ses, seen):
            sig = TC.judge(sig, funnels.get(e["ticker"]), weather_line)
            sig["at"] = TC.sgt_iso(now)
            new.append(sig)
            seen.add(sig["id"])
    allx = keep + new
    out = {**base, "items": allx, "watching": len(names), "status": "OK" if not missing else "PARTIAL",
           "reason": None if not missing else f"no 5-minute bars for {', '.join(missing)} at this check",
           # PUSHED or LOGGED (phase 4): a push only for the Execution List and the names able to GO at the close, never one held at Money
           "pushed": sum(1 for x in allx if x.get("pushed")), "digest": sum(1 for x in allx if x.get("digest")),
           "logged": sum(1 for x in allx if not x.get("pushed") and not x.get("digest"))}
    out["held_digest"] = TC.held_digest(allx, now, [x["id"] for x in new])   # (PM 19 Dec "Same as alerts!": pushed or not is the PM's call)
    if held & {e["ticker"] for e in nl["names"]}:
        out["held_skipped"] = sorted(held & {e["ticker"] for e in nl["names"]})
    return out


def run(book_path: Path, prev_path: Path, out_path: Path, force: bool, now: datetime | None = None, armed_path: Path | None = None,
        paper_path: Path | None = None, create_paper: bool = False) -> dict | None:
    now = now or datetime.now(timezone.utc)
    # the PM's paper book (PM, 8 Dec): paper.json on triggers-data, written by the desk's buttons. The workflow's run creates it from the
    # committed seed when it is not there yet (create_paper), before any skip, so the first run works without anyone pressing anything.
    pdoc, pinfo = P.load(paper_path or (prev_path.parent / P.FILE), create=create_paper)
    book = json.loads(book_path.read_text(encoding="utf-8"))
    # ARM ALERTS (PM, 7 Dec): the names the PM armed on the Monitor, with their own modules' levels, written by the page to triggers-data/armed.json.
    # Watched on top of the book's own lanes; a missing or stale armed set is LOUD in the status file.
    aset, awhy = AR.load(armed_path or (prev_path.parent / "armed.json"))
    armed_info = AR.apply(book, aset, awhy)
    book.pop("candidates", None)   # (every module's levels for every name: only the page needs them, to arm)
    prev = json.loads(prev_path.read_text(encoding="utf-8")) if prev_path.exists() else {}
    hols = load_holidays()
    ph = market_phase(now, hols)
    if ph["phase"] == "closed" and not force:
        print(f"skip: {ph.get('why')}")
        return None
    if ph["phase"] == "settle" and prev.get("settled_session") == ph["session_date"] and not force:
        print("skip: this session is already settled")
        return None
    live = ph["phase"] == "open"
    pre = ph["phase"] == "premarket"
    frac = check.volume_fraction(ph["minutes"]) if live else 1.0
    if live and ph.get("close_minutes") and ph["close_minutes"] < 390:  # early close: stretch the curve
        frac = check.volume_fraction(ph["minutes"] * 390 / ph["close_minutes"])
    syms = sorted({t["ticker"] for t in book["triggers"] if t["kind"] not in ("manual", "static", "relative_return")}
                  | {x for t in book["triggers"] if t["kind"] == "relative_return" for x in t["symbols"]})
    ptk = P.open_tickers(pdoc)   # the open paper trades are priced on every check too (one quote each, unless the name is watched already)
    # THE HELD BOOK (PM, 18 Dec): every open paper trade plus the journal's real stock positions (carried in the book by the build)
    real_pos, jinfo = H.real_from_book(book)
    hpos = H.positions(pdoc, None) + real_pos
    htk = H.tickers(hpos)
    quotes, missing = {}, []
    day0 = (now.astimezone(NY) - timedelta(days=7)).date().isoformat()
    dayh = (now.astimezone(NY) - timedelta(days=H.HIST_DAYS)).date().isoformat()   # held names: ~40 sessions, so the 21-day average and its run are in hand
    day1 = now.astimezone(NY).date().isoformat()
    allsyms = sorted(set(syms) | set(ptk) | set(htk))
    # after the close a held name's one end-of-day call simply asks for a longer window (no extra call); the rest keep 7 days (the FMP budget)
    path_of = lambda s: ("quote?symbol=" + urllib.parse.quote(s)) if live else \
        f"historical-price-eod/full?symbol={urllib.parse.quote(s)}&from={dayh if s in htk else day0}&to={day1}"   # noqa: E731
    got = _get_many({s: path_of(s) for s in allsyms})
    retry = [s for s in allsyms if not got.get(s)]   # a name with no answer gets one more try inside the run (PM, 12 Dec: no glitches)
    if retry:
        got.update({k: v for k, v in _get_many({s: path_of(s) for s in retry}).items() if v})
    # held names' daily bars: from the end-of-day answer after the close; while the market is open, one more call each (about 6-8 a check)
    hist_raw = {s: got.get(s) for s in htk} if not live else _get_many({s: f"historical-price-eod/full?symbol={urllib.parse.quote(s)}&from={dayh}&to={day1}" for s in htk})
    hbars = {s: H.bars_from_fmp(hist_raw.get(s), before=ph["session_date"] if live else None) for s in htk}
    for s in allsyms:
        if live:  # regular-hours quote
            r = got[s]
            if not r:
                missing.append(s)
                continue
            q = r[0]
            qdate = datetime.fromtimestamp(q["timestamp"], NY).date().isoformat() if q.get("timestamp") else None
            quotes[s] = {"price": q.get("price"), "high": q.get("dayHigh"), "low": q.get("dayLow"), "volume": q.get("volume"), "date": qdate,
                         "open": q.get("open"), "prev_close": q.get("previousClose")}
            if qdate and qdate != ph["session_date"]:
                quotes[s]["stale"] = True
        else:  # after the close the official end-of-day bar settles every close-based level (a quote can carry after-hours prices)
            r = got[s]
            if not r:
                missing.append(s)
                continue
            b = r[0]  # newest first
            quotes[s] = {"price": b["close"], "high": b["high"], "low": b["low"], "volume": b["volume"], "date": b["date"], "open": b.get("open"),
                         "prev_close": r[1]["close"] if len(r) > 1 else None}
            if ph["phase"] == "settle" and b["date"] != ph["session_date"]:
                quotes[s]["stale"] = True  # the day's bar is not published yet: do not settle on it
    pm_q: dict = {}
    pm_trade: dict = {}
    if pre:  # premarket: FMP's aftermarket-quote has bid and ask; the last close above is what the gap is measured against
        pm_syms = [s for s in syms if not s.startswith("^")]
        got = _get_many({s: "aftermarket-quote?symbol=" + urllib.parse.quote(s) for s in pm_syms})
        gaps = {t["ticker"] for t in book["triggers"] if t["kind"] == "open_gap"}
        for s in pm_syms:
            r = got[s]
            pm_q[s] = r[0] if isinstance(r, list) and r else None
        # the open-rebounds lane: fall back to the last trade, for display only
        pm_trade.update(_get_many({s: "aftermarket-trade?symbol=" + urllib.parse.quote(s) for s in pm_syms
                                   if s in gaps and not premarket_price(pm_q[s], now)["reliable"]}))
    pquotes = {s: (None if (quotes.get(s) or {}).get("stale") else ({**quotes[s], "hist": hbars[s]} if quotes.get(s) and hbars.get(s) else quotes.get(s))) for s in ptk}
    hquotes = {s: (None if (quotes.get(s) or {}).get("stale") else quotes.get(s)) for s in htk}
    for s in (set(ptk) | set(htk)) - set(syms):   # a paper-only or held-only name never counts in the trigger checks' price tally
        quotes.pop(s, None)
    missing = [s for s in missing if s in syms]
    stale = [s for s, q in quotes.items() if q.get("stale")]
    for s in stale:
        quotes[s] = None
    # volume pace for every name (PM, 4 Dec): volume so far against its 30-day average stretched to this time of day (the U-curve; on an early close the curve is stretched)
    vols = {}
    for st in book["stocks"]:
        q = quotes.get(st["ticker"]) or {}
        a = (st.get("ref") or {}).get("avg30_vol")
        if not q and not a:
            continue
        vols[st["ticker"]] = {"phase": ph["phase"] if ph["phase"] in ("open", "premarket") else "closed", "volume": q.get("volume"), "avg30": a,
                              "frac": round(frac, 4), "pace": None if pre else check.vol_pace(q.get("volume"), a, frac), "price": q.get("price"), "open": q.get("open"),
                              "prev_close": q.get("prev_close")}
    rel = {}
    for t in book["triggers"]:
        if t["kind"] != "relative_return":
            continue
        rets = []
        for sym in t["symbols"]:
            h = _get(f"historical-price-eod/light?symbol={sym}&from={(now.astimezone(NY) - timedelta(days=60)).date().isoformat()}&to={day1}")
            last = (quotes.get(sym) or {}).get("price") if live else None
            if not h or len(h) <= t["days"]:
                rets = None
                break
            base_px = h[t["days"] - (1 if live else 0)]["price"]  # newest first: live compares today with the close `days` sessions back (h[0] is yesterday); closed, h[0] is the latest close
            rets.append((last if last is not None else h[0]["price"]) / base_px - 1)
        rel[t["id"]] = None if not rets else (rets[0] - rets[1]) * 100
    checked = sgt_stamp(now)
    # LIVE WEATHER (PM, 17 Dec: 13 of 16 weather signals were frozen at the last close while SPY was +2.3% and SMH +5.9%): breadth, equal weight
    # against the index, 52-week highs and lows and the 11 sector funds read again on every check (live_market.py; 17 FMP calls). Open and the
    # settling run only; a catch-up settle of an older session is not read live (today's prices would be the wrong day).
    lm_phase = "open" if live else "settle" if (ph["phase"] == "settle" and not ph.get("catch_up")) else None
    if lm_phase:
        try:
            scr = _get(LM.SCREENER)
            fq = _get_many({f: "quote?symbol=" + urllib.parse.quote(f) for f in LM.FUNDS})
            fq = {k: (v[0] if isinstance(v, list) and v else None) for k, v in fq.items()}
            fq = {k: v for k, v in fq.items() if v and (not v.get("timestamp") or datetime.fromtimestamp(v["timestamp"], NY).date().isoformat() == ph["session_date"])}
            lmb = LM.evaluate(book.get("live_ref"), scr if isinstance(scr, list) else None, fq, checked, now.isoformat(timespec="seconds"), ph["session_date"], hols,
                              phase=lm_phase, at_of=lambda q: sgt_stamp(datetime.fromtimestamp(q["timestamp"], timezone.utc)) if q.get("timestamp") else None)
        except Exception as exc:  # noqa: BLE001
            lmb = {"status": "MISSING", "reason": f"the live market read failed at this check ({type(exc).__name__}: {exc})", "phase": lm_phase, "at": checked}
    else:
        why = ("premarket: the live market read starts with the first check after the open" if pre else
               "the market is closed: the readings are the last close's, from the last data refresh")
        lmb = {"status": "NOT_OPEN", "reason": why, "phase": ph["phase"], "at": checked}
    wx_items = {}
    wx = book.get("weather") or {}
    hist_cache = {}
    for rec in wx.get("checks", []):
        if rec["cadence"] != "live" and rec["key"] in LM.INTRADAY and lmb.get("status") in ("OK", "PARTIAL"):
            got = LM.weather_item(rec["key"], lmb, checked)
            if got:
                wx_items[rec["id"]] = got
                continue
        if rec["cadence"] == "live":
            sym = rec["symbols"][0]
            if sym not in hist_cache:
                h = _get(f"historical-price-eod/light?symbol={urllib.parse.quote(sym)}&from={(now.astimezone(NY) - timedelta(days=130)).date().isoformat()}&to={day1}")
                px = None
                if live:
                    r = _get("quote?symbol=" + urllib.parse.quote(sym))
                    px = r[0].get("price") if r else None
                closes = [x["price"] for x in (h or [])]
                hist_cache[sym] = ([px] + closes if (live and px is not None) else None if live else closes) if closes else None
            fresh_ = bool(lm_phase and hist_cache[sym])   # read at this check: a live price while open, the day's closes at the settling run
            wx_items[rec["id"]] = {**W.evaluate_live(rec, hist_cache[sym], live, checked), "live": fresh_, "read_at": checked if fresh_ else None}
            if fresh_:
                wx_items[rec["id"]]["note"] = f"live: read at {checked}" if live else f"read after the close at {checked}"
            elif hist_cache[sym]:
                wx_items[rec["id"]]["not_refreshed"] = lmb.get("reason") or "the market is not open"
                wx_items[rec["id"]]["note"] = f"not refreshed at this check: {wx_items[rec['id']]['not_refreshed']}"
        else:  # a once-a-day number: carried from the build, and said so with the reason it is not refreshed (LOUD, never silently stale)
            base = ((book.get("at_build") or {}).get("items") or {}).get(rec["id"]) or {"state": "MANUAL", "label": "Manual check"}
            if rec["key"] in LM.NOT_LIVE:
                why = LM.NOT_LIVE[rec["key"]]
            elif lmb.get("status") == "NOT_OPEN":
                why = lmb["reason"]
            else:
                why = "the live read failed at this check: " + (((lmb.get("breadth") or {}).get("reason") if rec["key"] not in ("rsp", "smh", "hyg") else None)
                                                               or lmb.get("reason") or "no live number")
            wx_items[rec["id"]] = {**base, "last_checked": checked, "live": False, "not_refreshed": why,
                                   "note": f"not refreshed at this check: {why} (as of {rec.get('as_of')})"}
    ctx = {"phase": "open" if live else "closed", "session_date": ph["session_date"], "frac": frac, "checked_at": checked}
    pitems = prev.get("items", {})
    items = {}
    for t in book["triggers"]:
        q = {"value": rel.get(t["id"])} if t["kind"] == "relative_return" else quotes.get(t["ticker"])
        items[t["id"]] = check.evaluate({**t}, q, ctx, pitems.get(t["id"]))
    log = [e for e in prev.get("log", []) if e.get("session_date") == ph["session_date"]]
    for t in book["triggers"]:
        a, b = (pitems.get(t["id"]) or {}).get("state"), items[t["id"]]["state"]
        if a != b and not (a is None and b in ("NOT_YET", "MANUAL", "STATIC")) and b not in ("EXPIRED",):  # (expiries are logged below, one line per stock)
            log.append({"session_date": ph["session_date"], "at": checked, "ticker": t["ticker"], "role": t["role"], "level": t.get("level"),
                        "from": a or "first check", "to": b, "label": items[t["id"]]["label"], "plain": t["plain"], "price": items[t["id"]].get("price")})
    log += expired_log(book["triggers"], pitems, items, ph["session_date"], checked)
        # yesterday's macro labels, kept so the page can say "N of M macro checks changed since yesterday"
    mac = [t["id"] for t in book["triggers"] if t.get("cls") == "macro"]
    yest = prev.get("macro_yesterday") or {}
    if prev.get("session_date") and prev["session_date"] != ph["session_date"]:
        yest = {i: (pitems.get(i) or {}).get("label") for i in mac}
    # the market flag: live S&P 500 (quote while open, last close after) + the daily numbers + live VIX
    mflag = None
    bf = book.get("flag") or {}
    if bf.get("status") == "OK":
        try:
            hv = json.loads((DIST / "house_view.json").read_text(encoding="utf-8"))
            closes = F.fmp_closes()
            sp = None
            if live:
                r = _get("quote?symbol=%5EGSPC")
                sp = r[0].get("price") if r else None
            if sp is None and closes:
                sp = closes[-1][1]
            nums = dict((book.get("weather") or {}).get("nums") or {})
            vx = wx_items.get("wx15") or {}
            nums.update(vx.get("nums") or {})
            pb = (prev.get("flag") or {}).get("baseline")
            base = pb if (pb and pb.get("call_for") == bf.get("call_for")) else bf.get("baseline")
            mflag = F.compute(hv["days"], closes, sp, nums, baseline=base, now_label=checked, fallback_mas=bf.get("mas"))
            if not closes:
                mflag["sp_missing"] = "the S&P 500 price history could not be read, so U-turns are not checked this time"
        except Exception as exc:  # noqa: BLE001
            mflag = {"status": "MISSING", "reason": f"the market card could not be computed: {type(exc).__name__}: {exc}"}
    status = {"flag": mflag, "macro_yesterday": yest, "status": "OK", "reason": None, "checked_at": checked, "checked_at_iso": now.isoformat(timespec="seconds"), "phase": ph["phase"],
              "session_date": ph["session_date"], "forced": bool(force and ph["phase"] == "closed"), "book_built_at": book.get("built_at"),
              "quotes_ok": len(quotes) - len(stale), "quotes_wanted": len(syms), "quotes_missing": missing, "quotes_stale": stale,
              "settled_session": ph["session_date"] if (ph["phase"] == "settle" and not (missing or stale)) else prev.get("settled_session"), "items": items, "log": log[-400:]}
    if missing or stale:
        status["status"] = "PARTIAL"
        status["reason"] = f"{len(missing)} stocks had no price and {len(stale)} had a price from an earlier day: {', '.join(missing + stale)[:300]}. Their levels show 'No price'."
    if len(missing) + len(stale) > 0.5 * max(1, len(syms)):
        status["status"] = "FAILED"
    status["summary"] = check.summarise(book, status)
    # THE FUNNEL (PM, 18 Dec): the live part (weather now, each sector fund today against the short-term read), said once per check; every cross
    # is judged on it (tier.stock_state -> stages.hold). The page reads the same block (`gate`), so both judge a cross on the same numbers.
    status["gate"] = gate_block(book, wx_items, lmb, checked, live)
    # the paper book, marked on this check (the monitor flags a stop or a target; it never closes a trade)
    pctx = {"phase": "open" if live else "premarket" if pre else "closed", "at": checked, "at_iso": now.isoformat(timespec="seconds")}
    status["paper"] = P.block(pdoc, pinfo, pquotes, pctx, prev.get("paper"), book.get("paper"))
    # THE HELD BOOK (PM, 18 Dec): a management read per held name at every check; a held name is never read as an entry (tier.compute_names)
    try:
        status["held_book"] = H.block(hpos, hbars, {s: ({"price": q["price"], "date": q.get("date")} if live and q else None) for s, q in hquotes.items()},
                                      {**pctx, "phase": "open" if live else "closed"}, (status["paper"] or {}).get("marks"),
                                      {"paper": {"status": pinfo.get("status"), "reason": pinfo.get("reason")}, "journal": jinfo}, prev.get("held_book"))
        status["held_book"]["session_date"] = ph["session_date"]
    except Exception as exc:  # noqa: BLE001
        status["held_book"] = {"status": "MISSING", "reason": f"the held book could not be read at this check ({type(exc).__name__}: {exc})",
                               "tickers": htk, "names": [], "alerts": []}
    hb = status["held_book"]
    held_reads = {x["ticker"]: x for x in hb.get("names") or []}
    for tk in htk:
        held_reads.setdefault(tk, {"ticker": tk, "state": "not read", "sentence": f"{tk}: held; the management read failed at this check ({hb.get('reason')})."})
    # PREMARKET CONFIRM CARDS (PM, 18 Dec 22:41 SGT): one card per open trade for the PM to confirm before the open; kept through the day
    if pre:
        status["premarket_confirm"] = H.premarket_cards(hb, ph["session_date"], checked, now.isoformat(timespec="seconds"))
    elif (prev.get("premarket_confirm") or {}).get("session_date") == ph["session_date"]:
        status["premarket_confirm"] = prev["premarket_confirm"]
    # THE EXECUTION LIST (19 Dec): the night-before list with its premarket read, from FMP's extended-hours 5-minute bars (one call per listed
    # name at each premarket check, about 10; the last premarket read is kept through the day)
    status["execution_list"] = execution_block(ph["session_date"], pre, now, prev.get("execution_list"), book)
    try:
        status["signals"] = signals_block(book, ph, now, prev.get("signals"), set(htk), ((status.get("gate") or {}).get("weather") or {}).get("line"))
    except Exception as exc:  # noqa: BLE001
        status["signals"] = {"status": "MISSING", "reason": f"the tactics could not be read at this check ({type(exc).__name__}: {exc})",
                             "session_date": ph["session_date"], "items": [x for x in ((prev.get("signals") or {}).get("items") or [])
                                                                          if (prev.get("signals") or {}).get("session_date") == ph["session_date"]]}
    # when and why each name changed tier (the monitor is the only one that sees every check): carried from the previous status file
    if pre and prev.get("names"):
        status["names"] = prev["names"]   # premarket is not a tier change: the history only records the open and the close
    else:
        status["names"] = T.compute_names(book, status["items"], prev.get("names") or {}, checked, now.isoformat(timespec="seconds"), ph["session_date"], live=status["status"] != "FAILED", vols=vols,
                                         call=((mflag or {}).get("call") if (mflag or {}).get("status") == "OK" else (book.get("flag") or {}).get("call")),
                                         no_price=set(missing) | set(stale), phase=ph["phase"], gate=status["gate"], held=held_reads)
    # ONE FUNNEL LINE PER NAME (FUNNEL.md: consistency): how many names each stage stopped at this check, and who is GO (names[tk].funnel_read)
    fc: dict = {}
    for tk_, v_ in (status.get("names") or {}).items():
        fr = (v_ or {}).get("funnel_read")
        if fr:
            fc.setdefault(fr.get("stopped_at") or "go", []).append(tk_)
    # held = every open trade of the held book (19 Dec: names not on the watch list, e.g. KNSA, MDLN, RYTM, count too), said plainly
    fc["held"] = sorted(set(fc.get("held", [])) | {x["ticker"] for x in hb.get("names") or []} | set(htk))
    for k in [k for k in fc if k != "held"]:
        fc[k] = [t for t in fc[k] if t not in fc["held"]]
    n_open = len(hb.get("names") or []) or len(fc["held"])
    status["funnel_counts"] = {"at": checked, "spec": "aqev2/triggers/FUNNEL.md",
                               "by_stage": {k: sorted(fc.get(k, [])) for k in ("go",) + SG.STAGE_ORDER + ("held",) if fc.get(k)},
                               "labels": {"go": "GO", **{k: f"stopped at {SG.STAGE_WORD[k]}" for k in SG.STAGE_ORDER},
                                          "held": f"held ({n_open} open trade{'' if n_open == 1 else 's'})"}}
    status["vol"] = vols
    status["armed"] = {**armed_info, "set": aset}   # the set itself, so the page on any device shows and watches what the monitor watches
    # the headline leads with the same tiers the tiles show (a live cross or a reclaim is GO without a MET item)
    by = {k: sorted(n for n, v in (status.get("names") or {}).items() if (v or {}).get("tier") == k) for k in ("go", "ready", "broken", "held")}
    lead = (f"GO {len(by['go'])}" + (f" ({', '.join(by['go'])})" if by["go"] else "") + f", READY {len(by['ready'])}, BROKEN {len(by['broken'])}"
            + (f" ({', '.join(by['broken'])})" if by["broken"] else "") + ". ")
    if htk:   # held names are managed, never entered (PM, 18 Dec)
        lead += f"Held, read for management only: {', '.join(htk)}. "
    held = {w: sorted(n for n, v in (status.get("names") or {}).items() if (v or {}).get("word") == w) for w in ("Testing", "Watch")}
    if held["Testing"] or held["Watch"]:   # crosses the funnel holds (PM, 18 Dec): on the board, never pushed as a GO
        lead += (f"Held by the funnel: TESTING {len(held['Testing'])}" + (f" ({', '.join(held['Testing'])})" if held["Testing"] else "")
                 + f", WATCH {len(held['Watch'])}" + (f" ({', '.join(held['Watch'])})" if held["Watch"] else "") + ". ")
    status["summary"]["headline"] = lead + status["summary"]["headline"]
    status["summary"]["held"] = held
    status["summary"]["tiers"] = {k: v for k, v in by.items()}
    if pre:
        status["premarket"] = premarket_block(book, quotes, pm_q, now, pm_trade)
    for k, v in wx_items.items():
        status["items"][k] = v
    if wx and any(v["state"] == "NO_QUOTE" for v in wx_items.values()):
        status["status"] = "PARTIAL" if status["status"] == "OK" else status["status"]
        status["reason"] = ((status["reason"] + " ") if status.get("reason") else "") + "Some live Weather checks had no price history and read 'No price'."
    status["live_market"] = lmb
    if wx:
        lab = {r["id"]: r["label"] for r in wx.get("checks", [])}
        fresh = [k for k, v in wx_items.items() if v.get("live")]
        stale_wx = [{"id": k, "label": lab.get(k), "why": v.get("not_refreshed") or v.get("note")} for k, v in wx_items.items() if not v.get("live")]
        met = sum(1 for v in wx_items.values() if v["state"] == "MET")
        status["weather"] = {"met": met, "of": len(wx_items), "no_price": [k for k, v in wx_items.items() if v["state"] == "NO_QUOTE"],
                             "live": len(fresh), "not_refreshed": stale_wx,
                             "line": (f"Weather {met} of {len(wx_items)} signals good: {len(fresh)} read live at {checked}"
                                      + (f"; {len(stale_wx)} not refreshed at this check (" + "; ".join(f"{x['label']}: {x['why']}" for x in stale_wx) + ")" if stale_wx else "") + ".")}
    # the GO review (PM, 12 Dec: "Trigger is push to review for action"): every GO in the desk's context, graded ACTION-READY or REVIEW
    try:
        lpath = prev_path.parent / "aic_live.json"   # the live committee sittings on GOs (PM, 12 Dec), when one has been written
        live = json.loads(lpath.read_text(encoding="utf-8")) if lpath.exists() else None
        status["review"] = RV.block(book, status.get("names") or {}, vols, status.get("paper"), status.get("weather"), status.get("flag"), ph["session_date"],
                                    live=live, quotes={"ok": status.get("quotes_ok"), "wanted": status.get("quotes_wanted"),
                                                       "missing": status.get("quotes_missing"), "stale": status.get("quotes_stale")},
                                    live_market=lmb, leadership=RV.load_leadership())
    except Exception as exc:  # noqa: BLE001
        status["review"] = {"status": "MISSING", "reason": f"The GO review could not be built at this check ({type(exc).__name__}: {exc}).", "names": {}}
    # the impact radius (PM, 12 Dec: "a trading terminal with triggers, impact radius on market and weather ..."): the desk's S&P lines against
    # the paper book on beta, the sector-fund radius, and each GO, READY and held name's beta (radius.py; dist/betas.json from the build)
    try:
        nm = status.get("names") or {}
        status["radius"] = RD.impact(status.get("paper"), status.get("flag"), status.get("weather"), RD.load_betas(),
                                     [t for t, v in nm.items() if (v or {}).get("tier") in ("go", "ready")])
    except Exception as exc:  # noqa: BLE001
        status["radius"] = {"status": "MISSING", "reason": f"The impact radius could not be built at this check ({type(exc).__name__}: {exc})."}
    out_path.write_text(json.dumps(status, indent=1), encoding="utf-8")
    return status


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--book", default=str(DIST / "triggers.json"))
    ap.add_argument("--prev", default=str(DIST / "triggers_status.json"))
    ap.add_argument("--out", default=str(DIST / "triggers_status.json"))
    ap.add_argument("--armed", default=None, help="the armed set written by ARM ALERTS (default: armed.json next to --prev)")
    ap.add_argument("--paper", default=None, help="the PM's paper book (default: paper.json next to --prev)")
    ap.add_argument("--create-paper", action="store_true", help="write the committed seed there when the paper book is absent (the workflow passes it)")
    a = ap.parse_args()
    s = run(Path(a.book), Path(a.prev), Path(a.out), a.force, armed_path=Path(a.armed) if a.armed else None,
            paper_path=Path(a.paper) if a.paper else None, create_paper=a.create_paper)
    if s:
        print(f"{s['status']} · {s['checked_at']} · {s['phase']} · quotes {s['quotes_ok']}/{s['quotes_wanted']} · {s['summary']['headline']}")
        print(f"paper: {s['paper']['status']} · {s['paper'].get('reason') or ''} {s['paper'].get('headline') or ''}")
        hb = s.get("held_book") or {}
        print(f"held book: {hb.get('status')} · {hb.get('reason') or ''} {hb.get('headline') or ''}")
        for x in hb.get("names") or []:
            print("  ", x.get("sentence"))
        if s.get("premarket_confirm"):
            print(f"premarket confirm: {s['premarket_confirm'].get('headline')}")
        if s["status"] == "FAILED":
            sys.exit(1)
