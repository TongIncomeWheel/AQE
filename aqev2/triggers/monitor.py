"""THE MONITOR (aqev2/PROCESS.md: one list, one check, one push). A GitHub job runs it every 5 minutes; it writes triggers_status.json to the
branch triggers-data, never to main. Python only, no AI. At each check (see the block above run() for the order):
  the list       dist/execution_list.json from the close before (missing or stale: an alarm push, never an empty list); it carries the
                 committee's ADVANCE picks as their own source (PM, 21 Dec), or says why none was added (`committee`: status + reason)
  premarket      each list name's extended-hours 5-minute bars (at most every 30 minutes, 08:00 to 09:30 New York)
  the check      while open and at the settle: one historical-chart/5min call per list name -> tactics.read (GO or held)
  held book      every open paper trade and journal position (quote while open, end-of-day bars after)
  the record     at the settle run: every GO scored (go_record.py)
  the pushes     ONE feed, `pushes`: GO signals, held-book alerts, the premarket push, alarms; each id once, ever
  reference      the old trigger book's board, priced once a day at the settle run, for the desk's Levels (reference) tab; never pushed

    python aqev2/triggers/monitor.py            # only acts when the US market is open, in the premarket, or in the 45 minutes after the close
    python aqev2/triggers/monitor.py --force    # check now whatever the clock says (and price the reference board)

About 88 FMP calls an open check with 77 list names and 7 held names (aqev2/triggers/README.md), paced at 4 a second inside the shared
300-a-minute limit. Key: FMP_API_KEY from the environment (a GitHub secret); on the desk's cloud sessions the proxy supplies it. Never printed.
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
import paper as P  # noqa: E402
import review as RV  # noqa: E402
import radius as RD  # noqa: E402
import live_market as LM  # noqa: E402
import stages as SG  # noqa: E402
import held as H  # noqa: E402
import tactics as TC  # noqa: E402
import go_record as GR  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import weather_one as WX1  # noqa: E402  (the desk's one Weather rule: the word's thresholds)
from common import NY, SGT, sgt_stamp  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "daily_scan"))
import execution_list as EXL  # noqa: E402  (the Execution List built at the last close, and its premarket read)

DIST = Path(__file__).resolve().parents[1] / "dist"
BASE = "https://financialmodelingprep.com/stable"
SETTLE_MIN = 45  # one settling run is allowed this long after the close
PREMARKET_FROM = (8, 0)  # ET: the first sync of the day reads the premarket (08:00 to 09:30)
MAX_SPREAD_PCT = 2.0     # a premarket quote wider than this is not a reliable price (premarket_price, money_live.py)


# Speed (PM, 11 Dec: a check of ~280 names took ~7 minutes, longer than the 5-minute cycle). The plan has no batch quote, so the names are
# fetched by WORKERS threads at once; one shared pacer keeps every call (retries included) at most RATE_PER_SEC a second, under the plan's limit.
WORKERS = 8
RATE_PER_SEC = 4.0
_pace_lock = threading.Lock()
_next_slot = [0.0]
CALLS = {"n": 0}   # FMP requests made in this run (retries included), said per stage in the status file


def _pace() -> None:
    with _pace_lock:
        now = time.monotonic()
        slot = max(now, _next_slot[0])
        _next_slot[0] = slot + 1.0 / RATE_PER_SEC
        CALLS["n"] += 1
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


# (kept for money_live.py, Where the money is: its premarket read uses this mid)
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
    """FMP's exchange holidays, with the desk's own calendar (common.py) under them: FMP's table ended on 27 Nov 2026 when this was
    written (21 Dec 2026), so a day FMP does not list is read from common.HOLIDAYS and common.EARLY_CLOSES. FMP adds closed days and early
    closes; it never opens a day the desk's calendar has closed (25 Dec 2026: FMP renamed its field, isFullyClosed to isClosed, on Christmas
    alone, so the check ran as if the market were open and Monday's list would have read as a day old)."""
    import common as CM
    out = {d: {"closed": True, "close": None} for d in CM.HOLIDAYS}
    out.update({d: {"closed": False, "close": c} for d, c in CM.EARLY_CLOSES.items()})
    rows = _get("holidays-by-exchange?exchange=NASDAQ") or []
    for r in rows:
        if r.get("date"):
            own = out.get(r["date"]) or {}
            out[r["date"]] = {"closed": bool(own.get("closed") or r.get("isFullyClosed") or r.get("isClosed")), "close": r.get("adjCloseTime") or own.get("close")}
    return out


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


# ======================================================================================================================================
# THE DAILY PROCESS (aqev2/PROCESS.md, PM 19 Dec: one list, one check, one push). Each check:
#   1 the list      dist/execution_list.json, written at the night-before close by the build (daily_scan/execution_list.py). Missing or not
#                   from the session before: an alarm push, never an empty list
#   2 premarket     each list name read on FMP's extended-hours 5-minute bars (one call per name, at most every PREMARKET_EVERY_MIN)
#   3 the check     while open and at the settle: one historical-chart/5min call per list name; tactics.read gives the signals; a GO is pushed
#   4 held book     every open paper trade and journal position: quote (open) or end-of-day bars; its alerts are pushed once each
#   5 the record    every GO scored at the close and at 5, 10 and 20 sessions (go_record.py; at the settle run)
#   6 the pushes    ONE feed: GO signals, held-book alerts, the premarket push (with one health clause) and failure alarms
#   7 reference     the old trigger book's board (six sources, tiers, weather checks): priced ONCE a day at the settle run (or --force)
#                   and carried through the day for the desk's "Levels (reference)" tab. Never in the push path.
# ======================================================================================================================================
PREMARKET_EVERY_MIN = 30   # ours: the premarket read is refreshed at most every 30 minutes (08:00 to 09:30 ET: about 3 reads)
LATE_MIN = 20              # ours: a check more than 20 minutes after the one before, while open, is an alarm (the cron is every 5 minutes)
PUSH_MAX = 199             # PROCESS.md section 4: every push is under 200 characters
SENT_KEEP = 3000           # ids already pushed, kept across sessions so a held-book alert is pushed once


def _short(t: str) -> str:
    t = re.sub(r"\s+", " ", str(t or "")).strip()
    return t if len(t) <= PUSH_MAX else t[:PUSH_MAX - 3].rstrip() + "..."


def prev_session(day: str, hols: dict) -> str:
    """The trading session before `day` (weekends and full-day holidays skipped)."""
    d = datetime.fromisoformat(day).date()
    while True:
        d -= timedelta(days=1)
        if d.weekday() < 5 and not (hols.get(d.isoformat()) or {}).get("closed"):
            return d.isoformat()


def load_list(path: Path, session_date: str, hols: dict) -> tuple[dict | None, str | None]:
    """The Execution List for `session_date`: written at the close of the session before. -> (list, None) or (None, the reason)."""
    try:
        el = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    except Exception as exc:  # noqa: BLE001
        return None, f"dist/execution_list.json could not be read ({type(exc).__name__})"
    if not el:
        return None, "dist/execution_list.json is not on the desk: the list was not built at the close"
    if el.get("status") not in ("OK", "PARTIAL"):
        return None, el.get("reason") or f"the Execution List reads {el.get('status')}"
    want = prev_session(session_date, hols)
    if el.get("session") != want:
        return None, f"the list is from the {el.get('session')} close, not the {want} close: the build after the close did not run"
    return el, None


def execution_block(el: dict | None, why: str | None, session_date: str, pre: bool, now: datetime, prev_block: dict | None, raw: dict | None = None) -> dict:
    """The list with its premarket read: {status, reason, session_date, list_session, headline, count, names[{ticker, line, ..., premarket}]}.
    raw: a dict that is filled with the extended-hours rows read at this check ({ticker: rows}), for the Cockpit's pre-market stop choices."""
    if el is None:
        return EXL.status_block(None, session_date, why_missing=why)
    same = (prev_block or {}).get("session_date") == session_date
    carried = {n["ticker"]: n.get("premarket") for n in (prev_block or {}).get("names") or []} if same else {}
    last = (prev_block or {}).get("premarket_read_at_iso") if same else None
    due = pre and (not last or (now - datetime.fromisoformat(last)).total_seconds() >= PREMARKET_EVERY_MIN * 60)
    pm, read_at = None, last
    if due:
        got = _get_many({x["ticker"]: f"historical-chart/5min?symbol={urllib.parse.quote(x['ticker'])}&from={session_date}&to={session_date}&extended=true"
                         for x in el.get("names") or []})
        pm = {}
        if raw is not None:
            raw.update({k: v for k, v in got.items() if isinstance(v, list)})
        for x in el.get("names") or []:
            rows = got.get(x["ticker"])
            b = EXL.premarket_bar(rows if isinstance(rows, list) else [], session_date, now.timestamp())
            pm[x["ticker"]] = None if b is None else {"at": b["at"], "price": b["price"]}
        read_at = now.isoformat(timespec="seconds")
    elif carried and any((v or {}).get("price") is not None for v in carried.values()):
        pm = {k: ({"at": v.get("at"), "price": v.get("price")} if (v or {}).get("price") is not None else None) for k, v in carried.items()}
    out = EXL.status_block(el, session_date, pm)
    out["premarket_read_at_iso"] = read_at
    if pm is None and not pre and not same:
        out["reason"] = out.get("reason") or "no premarket read for this session (the first check came after the open)"
    return out


def live_prices(tickers: list, ses: str, now: datetime) -> dict:
    """{ticker: the live price} for the names about to give a GO: a quote of this session at most 3 minutes old. A name without one is left out
    (its newest candle's close is the price now)."""
    out = {}
    for t, r in (_get_many({t: "quote?symbol=" + urllib.parse.quote(t) for t in tickers}) if tickers else {}).items():
        q = r[0] if isinstance(r, list) and r else {}
        px, ts = P._f(q.get("price")), P._f(q.get("timestamp"))
        if px and ts and datetime.fromtimestamp(ts, NY).date().isoformat() == ses and abs(now.timestamp() - ts) <= 180:
            out[t] = px
    return out


def signals_block(el: dict | None, why: str | None, ph: dict, now: datetime, prev_block: dict | None, held: set, weather: str | None = None,
                  settled: bool = False, candles: dict | None = None, voided: dict | None = None) -> tuple[dict, dict]:
    """THE CHECK (PROCESS.md sections 2-3) on the list names, every check while open and at the settle: one historical-chart/5min call per
    name. Signals already given today are carried (each id once). `settled` = this session's close has been processed: a later (forced) check
    still reads the bars for the record but adds no signal (ZS, 23 Dec 2026: a 10:20 ET GO came out after the close).
    candles = the session's candle store (tactics.freeze): every candle is kept as it settled, and the opening gap is decided once from the
    official open. voided = {id: correction}: a GO corrected in corrections.json is no GO any more. -> (block, {ticker: today's finished bars})."""
    ses = ph["session_date"]
    keep = [x for x in ((prev_block or {}).get("items") or []) if (prev_block or {}).get("session_date") == ses]
    given = {x["id"]: TC.sgt_hm(datetime.fromisoformat(x["bar_end_iso"])) for x in keep if x.get("go") or x.get("corrected")}   # a corrected GO was sent: its level has given its alert
    keep = [{**x, "go": False, "pushed": False, "corrected": voided[x["id"]]["text"], "reason": voided[x["id"]]["text"]} if x["id"] in (voided or {}) else x for x in keep]
    store = candles if candles is not None else {}
    base = {"session_date": ses, "list_session": (el or {}).get("session"), "rule": TC.RULE, "items": keep}
    if el is None:
        return {**base, "status": "MISSING", "reason": why, "watching": 0}, {}
    names = [e for e in el.get("names") or [] if e["ticker"] not in held and not e.get("held")]   # a held name is never an entry
    nolv = sorted(e["ticker"] for e in names if e.get("no_level"))   # a committee pick with no level the desk can check: listed, cannot GO
    names = [e for e in names if not e.get("no_level")]
    if ph["phase"] not in ("open", "settle"):
        return {**base, "status": "OK", "reason": "read from the first 5-minute bar after the open", "watching": len(names),
                **({"no_level": nolv} if nolv else {})}, {}
    got = _get_many({e["ticker"]: f"historical-chart/5min?symbol={urllib.parse.quote(e['ticker'])}&from={ses}&to={ses}" for e in names})
    opens = store.setdefault("opens", {})
    want = [e["ticker"] for e in names if e["ticker"] not in opens and any(x.get("if_opens_above") for x in e.get("supports") or [])]
    for t, r in _get_many({t: "quote?symbol=" + urllib.parse.quote(t) for t in want}).items() if want else []:
        q = r[0] if isinstance(r, list) and r else {}
        if q.get("open") and q.get("timestamp") and datetime.fromtimestamp(q["timestamp"], NY).date().isoformat() == ses:
            opens[t] = q["open"]   # the official open, once: the gap is not decided again
    seen = {x["id"] for x in keep}
    new, missing, bars_of = [], [], {}
    fell = store.setdefault("fell_back", {})   # {id: price}: a GO not sent because its price was already back under its level
    for e in names:
        rows = got.get(e["ticker"])
        if not isinstance(rows, list):
            missing.append(e["ticker"])
            continue
        bars_of[e["ticker"]] = TC.freeze(store, e["ticker"], TC.bars_regular(rows, ses, now.timestamp()), now)
    todo = [] if settled else [e for e in names if e["ticker"] in bars_of]
    quick = lambda e, **k: TC.read(e, bars_of[e["ticker"]], ses, seen, weather, open_px=opens.get(e["ticker"]), given=given, now_t=now, **k)   # noqa: E731
    ask = []
    for e in todo if ph["phase"] == "open" else []:   # a live price only for a name about to give a GO (or whose newest candle took it back)
        f = dict(fell)
        if any(x["go"] for x in quick(e, fell=f)) or any(i.startswith(f"sig-{e['ticker']}-") for i in f):
            ask.append(e["ticker"])
    live_px = live_prices(ask, ses, now)
    for e in todo:
        draft = {b["t"].strftime("%H:%M") for b in bars_of[e["ticker"]]} - set(store["by"].get(e["ticker"]) or {})
        for sig in quick(e, live_px=live_px.get(e["ticker"]), fell=fell):
            if not sig["go"] and sig["bar"] in draft and ph["phase"] == "open":
                continue   # held on a draft candle: read again when it has settled, so a draft never uses up a signal's id
            sig["at"] = TC.sgt_iso(now)
            TC.mark_late(sig, bars_of[e["ticker"]], now)
            new.append(sig)
            seen.add(sig["id"])
    allx = keep + new
    out = {**base, "items": allx, "watching": len(names), "status": "OK" if not missing else "PARTIAL",
           "reason": None if not missing else f"no 5-minute bars for {', '.join(missing)} at this check", "missing": missing,
           "go": sum(1 for x in allx if x.get("go")), "held": sum(1 for x in allx if not x.get("go") and not x.get("repeat") and not x.get("off_setup") and not x.get("review") and not x.get("corrected")),
           "review": sum(1 for x in allx if x.get("review")),   # found in an older candle: logged, never sent
           "repeats": sum(1 for x in allx if x.get("repeat")),
           "off_setup": sum(1 for x in allx if x.get("off_setup")),   # a break on a take-back set-up or the reverse: desk only (PB 431)
           "new": [x["id"] for x in new]}
    if nolv:
        out["no_level"] = nolv   # on the list, not watched: no level to check (the list row says why)
    if (held & {e["ticker"] for e in el.get("names") or []}) or any(e.get("held") for e in el.get("names") or []):
        out["held_skipped"] = sorted((held & {e["ticker"] for e in el.get("names") or []}) | {e["ticker"] for e in el.get("names") or [] if e.get("held")})   # a held name is managed, never entered again
    return out, bars_of


def premarket_text(exb: dict, cards: dict | None, health: str) -> str:
    """The ONE premarket push: the list for tonight and the held stops to confirm, with one health clause."""
    ns = exb.get("names") or []
    st = [((n.get("premarket") or {}).get("state")) for n in ns]
    bits = [f"{st.count('confirmed')} through the line"] if st.count("confirmed") else []
    if st.count("gapped past 5%"):
        bits.append(f"{st.count('gapped past 5%')} gapped past 5%")
    if bits:
        bits[-1] += " premarket"
    if st.count("waiting for the take-back"):
        bits.append(f"{st.count('waiting for the take-back')} need a take-back")
    nc = len((cards or {}).get("cards") or [])
    first = sorted(x["ticker"] for x in (cards or {}).get("not_carded") or [] if x.get("first_session"))   # bought for this session: a stop, nothing to confirm yet
    fw = ", ".join(first) if len(first) <= 3 else str(len(first))
    health = health.replace(f", {exb.get('count')} names, data", ", data")   # the count is already said once (199-character push)
    t = (f"Tonight's Execution List: {len(ns)} name{'s' if len(ns) != 1 else ''}" + (f" ({', '.join(bits)})" if bits else "") + ". "
         + (f"{nc} held stop{'s' if nc != 1 else ''} to confirm" + (f", {fw} new tonight" if first else "") + ". " if nc else f"New tonight: {fw}. " if first else "") + health)
    return _short(t)


def health_clause(exb: dict, hb: dict | None) -> str:
    """'list from the 18 Dec close, 9 names, data OK' (PROCESS.md: the premarket push carries one health clause); a name not read is named."""
    if exb.get("status") == "MISSING":
        return f"Health: NO LIST ({exb.get('reason')})."
    d = exb.get("list_session") or ""
    day = datetime.fromisoformat(d).strftime("%-d %b") if d else "?"
    ns = exb.get("names") or []
    nr = [n["ticker"] for n in ns if (n.get("premarket") or {}).get("state") == "not read"]
    cm = exb.get("committee") or {}   # the committee picks (PM, 21 Dec): a run for another session added nothing, and the push says so
    bad = ([(f"{', '.join(nr)} not read premarket" if len(nr) <= 4 else f"{len(nr)} of {len(ns)} not read premarket: {', '.join(nr)}")] if nr else []) + \
          ([f"held book {(hb or {}).get('status')}"] if (hb or {}).get("status") not in ("OK", None) else []) + \
          ([f"committee picks: {cm.get('short')}" if cm.get("status") == "PARTIAL" else f"no committee picks: {cm.get('short') or cm.get('status')}"]
           if cm.get("status") not in ("OK", None) else [])
    return f"Health: list from the {day} close, {exb.get('count')} names, data {'OK' if not bad else 'PARTIAL (' + '; '.join(bad) + ')'}."


# The desk opens inside the Claude app, where the only way to these files is the GitHub connector, and it refuses a file over about 1 MB (PM, 22 Dec: "MISSING.
# The latest check could not be read"). So the page gets two small files; triggers_status.json stays whole for the next check and the alerts session.
PAGE_FILE_MAX = 900_000


def write_files(status: dict, out_path: Path) -> None:
    """triggers_status.json (everything), and beside it live_status.json (everything but `names`: the Cockpit, the Monitor, the alerts) and
    live_levels.json (`names`, the reference levels priced at the settle)."""
    small = lambda x: json.dumps(x, separators=(",", ":"), default=str)  # noqa: E731
    live = small({k: v for k, v in status.items() if k not in ("names", "candles")})
    if len(live.encode()) > PAGE_FILE_MAX:   # never silent: the reading matter goes first, the Cockpit, the signals and the alerts always stay
        drop = [k for k in ("log", "summary", "vol", "items") if k in status]
        status["page_file_note"] = f"The live file was over {PAGE_FILE_MAX // 1000} KB, so the page is without: {', '.join(drop)}."
        live = small({k: v for k, v in status.items() if k not in ("names", "candles") and k not in drop})
    levels = small({"status": "OK", "checked_at_iso": status.get("checked_at_iso"), "session_date": status.get("session_date"), "names": status.get("names") or {}})
    out_path.write_text(json.dumps(status, indent=1, default=str), encoding="utf-8")
    out_path.with_name("live_status.json").write_text(live, encoding="utf-8")
    out_path.with_name("live_levels.json").write_text(levels, encoding="utf-8")


def load_corrections(path: Path) -> tuple[dict, str | None]:
    """THE CORRECTIONS (PM, 24 Dec 2026: the Cockpit and the phone must say the same thing). A wrong alert is corrected in ONE place,
    corrections.json beside paper.json: {"items": [{"corrects": <the alert's id>, "session", "text", "at_iso", "ticker", "by"}]}. The monitor sends
    the text once as its own alert (id fix-<id>), shows it on the alert it corrects, and takes the GO (or the false stop hit) off the Cockpit.
    -> ({id: item}, why it could not be used). No file = no corrections."""
    if not path.exists():
        return {}, None
    try:
        out, bad = {}, 0
        for x in json.loads(path.read_text(encoding="utf-8"))["items"]:
            if all(isinstance(x.get(k), str) and x[k] for k in ("corrects", "session", "text", "at_iso")) and datetime.fromisoformat(x["at_iso"]).tzinfo:
                out[x["corrects"]] = x
            else:
                bad += 1
        return out, f"{bad} of its entries lack an id, session, text or time" if bad else None
    except Exception as exc:  # noqa: BLE001
        return {}, f"{type(exc).__name__}: {exc}"


def push_feed(prev_feed: dict | None, ses: str, cands: list) -> dict:
    """ONE push feed (PROCESS.md section 4): {session_date, items[{id, kind, at, text, ticker}], new[ids], by_kind, sent_ids}. An id is pushed
    once, ever (held-book alerts keep their ids across sessions)."""
    pf = prev_feed or {}
    items = [dict(x, new=False) for x in (pf.get("items") or []) if pf.get("session_date") == ses]
    sent = list(pf.get("sent_ids") or [])
    have = set(sent) | {x["id"] for x in items}
    new = []
    for c in cands:
        if c["id"] in have:
            continue
        x = {"id": c["id"], "kind": c["kind"], "at": c["at"], "text": _short(c["text"]), "ticker": c.get("ticker"), "new": True}
        items.append(x)
        new.append(x["id"])
        have.add(x["id"])
        sent.append(x["id"])
    by = {}
    for x in items:
        by[x["kind"]] = by.get(x["kind"], 0) + 1
    return {"session_date": ses, "items": items, "new": new, "by_kind": by, "sent_ids": sent[-SENT_KEEP:],
            "rule": "aqev2/PROCESS.md section 4: a GO at once; held-book alerts once each; one premarket push; failures loud. Held signals are not pushed."}


def cockpit_block(now: datetime, ph: dict, el: dict | None, el_why: str | None, pdoc: dict | None, pinfo: dict, hb: dict, quotes: dict, hbars: dict,
                  bars_of: dict, pre_raw: dict, signals: dict | None, pushes: dict | None, real_pos: list, prev: dict | None, dist: Path,
                  weather: dict | None = None, candles: dict | None = None) -> dict:
    """THE COCKPIT's block (aqev2/trade_cockpit/block.py; PM, 21 Dec: one screen that sizes a trade from his 1R, on the paper book). The
    monitor only fetches what the block still needs: while the market is open (and at the settle) one 5-minute call for each held name and
    each index fund; once a session one daily call for each list name and index fund (the 20-day average daily range); at a premarket read
    one extended-hours call for each held name and index fund. It writes no order and never changes paper.json."""
    import trade_cockpit.block as CKB
    import trade_cockpit.engine as CKE
    cfg = CKE.load_config()
    ses, phase = ph["session_date"], ph["phase"]
    idx = list(cfg["focus"]["index_funds"])
    held_tk = sorted(set(P.open_tickers(pdoc)) | {p["ticker"] for p in real_pos or [] if p.get("ticker")})
    list_tk = [n["ticker"] for n in (el or {}).get("names") or [] if not n.get("held")]
    bars = dict(bars_of or {})
    q5 = lambda t, ext="": f"historical-chart/5min?symbol={urllib.parse.quote(t)}&from={ses}&to={ses}{ext}"   # noqa: E731
    if phase in ("open", "settle"):
        got = _get_many({t: q5(t) for t in held_tk + idx if t not in bars})
        bars.update({t: TC.freeze(candles if candles is not None else {}, t, TC.bars_regular(v, ses, now.timestamp()), now) for t, v in got.items() if isinstance(v, list)})
    pre = {}
    if phase == "premarket" and pre_raw:
        raw = {**pre_raw, **{t: v for t, v in _get_many({t: q5(t, "&extended=true") for t in held_tk + idx if t not in pre_raw}).items() if isinstance(v, list)}}
        pre = {t: CKE.bars_5m(v, ses, now, start=(4, 0), end=(9, 30)) for t, v in raw.items()}
    pc = (prev or {}).get("adr") or {}
    adr = dict(pc.get("by") or {}) if pc.get("session_date") == ses else {}
    need = [t for t in dict.fromkeys(list_tk + idx + held_tk) if t not in adr and not hbars.get(t)]
    if need:
        d0, d1 = (now.astimezone(NY) - timedelta(days=45)).date().isoformat(), now.astimezone(NY).date().isoformat()
        got = _get_many({t: f"historical-price-eod/full?symbol={urllib.parse.quote(t)}&from={d0}&to={d1}" for t in need})
        for t, v in got.items():
            b = H.bars_from_fmp(v if isinstance(v, list) else [], before=ses)
            a = CKE.adr_pct(b, cfg["adr_days"])
            if b and a is not None:
                adr[t] = {"pct": a, "as_of": b[-1]["d"], "prev_close": b[-1]["c"]}
    cq = {}
    for t in held_tk:
        q = quotes.get(t)
        if not q or q.get("stale") or q.get("price") is None:
            continue
        live = phase == "open"
        cq[t] = {"price": q["price"], "date": q.get("date"), "prev_close": q.get("prev_close"),
                 "at_iso": TC.sgt_iso(now) if live else CKB.close_iso(q.get("date")),
                 "from": "the quote at this check" if live else f"the {P.day_words(q.get('date'))} close"}
    try:
        shortlist = json.loads((dist / "shortlist.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        shortlist = None
    daily = {t: [b for b in (hbars.get(t) or []) if b["d"] < ses] for t in held_tk if hbars.get(t)}
    return CKB.build(now, ph, el, el_why, pdoc, pinfo, hb, cq, daily, bars, pre, signals, pushes, shortlist, real_pos, prev, adr, cfg, facts=CKB.load_facts(dist), weather=weather, money=CKB.load_money(dist))


def weather_now(book: dict, ph: dict, now: datetime, hols: dict) -> tuple[dict, dict]:
    """THE WEATHER at this check (the desk's one Weather rule, weather_one.py): the live market read (one screener call, the 16 funds) and
    the book's Weather checks, live where they can be. -> (live market block, {check id: item}). About 21 calls while the market is open."""
    live = ph["phase"] == "open"
    checked = sgt_stamp(now)
    day1 = now.astimezone(NY).date().isoformat()
    lm_phase = "open" if live else "settle" if ph["phase"] == "settle" else None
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
        lmb = {"status": "NOT_OPEN", "reason": "the market is not open: the readings are the last close's", "phase": ph["phase"], "at": checked}
    wx_items = {}
    wx = book.get("weather") or {}
    hist_cache, close_cache = {}, {}   # close_cache: the closes BEFORE this session (the Cockpit's last-close side)
    for rec in wx.get("checks", []):
        if rec["cadence"] != "live" and rec["key"] in LM.INTRADAY and lmb.get("status") in ("OK", "PARTIAL"):
            g = LM.weather_item(rec["key"], lmb, checked)
            if g:
                wx_items[rec["id"]] = g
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
                close_cache[sym] = [x["price"] for x in (h or []) if str(x.get("date"))[:10] < ph["session_date"]]
            fresh_ = bool(lm_phase and hist_cache[sym])
            wx_items[rec["id"]] = {**W.evaluate_live(rec, hist_cache[sym], live, checked), "live": fresh_, "read_at": checked if fresh_ else None,
                                   "close_value": W.evaluate_live(rec, close_cache.get(sym), False, checked).get("value")}
            if fresh_:
                wx_items[rec["id"]]["note"] = f"live: read at {checked}" if live else f"read after the close at {checked}"
            elif hist_cache[sym]:
                wx_items[rec["id"]]["not_refreshed"] = lmb.get("reason") or "the market is not open"
                wx_items[rec["id"]]["note"] = f"not refreshed at this check: {wx_items[rec['id']]['not_refreshed']}"
        else:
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
    return lmb, wx_items


def weather_word(wx_items: dict, live: bool, at: str, close_word: str | None, close_day: str | None) -> dict:
    """The Weather's word at this check (weather_one: RISK ON at 65% or more of the known checks, RISK OFF at 35% or fewer, NEUTRAL
    between). Live while the market is open; otherwise, or when nothing was read, the close read with its date."""
    known = [v for v in (wx_items or {}).values() if v.get("state") in ("MET", "NOT_MET")]
    met = sum(1 for v in known if v["state"] == "MET")
    fresh = any(v.get("live") for v in (wx_items or {}).values())
    if live and known and fresh:
        sh = met / len(known)
        w = "risk on" if sh >= WX1.ON else "risk off" if sh <= WX1.OFF else "neutral"
        return {"word": w, "met": met, "of": len(known), "live": True, "at": at, "push": w,
                "line": f"Weather {w}: {met} of {len(known)} checks good, read live at {at} (context only: it never blocks)"}
    cw = str(close_word or "").lower().replace("_", " ") or None
    return {"word": cw, "met": None, "of": None, "live": False, "at": close_day, "push": (f"{cw} at the {close_day} close" if cw and close_day else cw),
            "line": (f"Weather {cw} at the {close_day} close (not read live at this check)" if cw else "Weather not read")}


def reference_board(book: dict, prev: dict, ph: dict, now: datetime, hols: dict, held_reads: dict, htk: list, hb: dict, wxpre=None) -> dict:
    """THE OLD TRIGGER BOOK'S BOARD, for the desk's "Levels (reference)" tab only (no GO, no tier wording on the page; never pushed).
    One end-of-day bar per book name, the relative-return checks, the Weather checks, the market card, the live market read. Priced at the
    settle run (and --force). -> the status fields it owns."""
    live, pre = ph["phase"] == "open", ph["phase"] == "premarket"
    frac = check.volume_fraction(ph["minutes"]) if live else 1.0
    if live and ph.get("close_minutes") and ph["close_minutes"] < 390:  # early close: stretch the curve
        frac = check.volume_fraction(ph["minutes"] * 390 / ph["close_minutes"])
    syms = sorted({t["ticker"] for t in book["triggers"] if t["kind"] not in ("manual", "static", "relative_return")}
                  | {x for t in book["triggers"] if t["kind"] == "relative_return" for x in t["symbols"]})
    quotes, missing = {}, []
    day0 = (now.astimezone(NY) - timedelta(days=7)).date().isoformat()
    day1 = now.astimezone(NY).date().isoformat()
    path_of = lambda s: ("quote?symbol=" + urllib.parse.quote(s)) if live else \
        f"historical-price-eod/full?symbol={urllib.parse.quote(s)}&from={day0}&to={day1}"   # noqa: E731
    got = _get_many({s: path_of(s) for s in syms})
    retry = [s for s in syms if not got.get(s)]
    if retry:
        got.update({k: v for k, v in _get_many({s: path_of(s) for s in retry}).items() if v})
    for s in syms:
        r = got[s]
        if not r:
            missing.append(s)
            continue
        if live:
            q = r[0]
            qdate = datetime.fromtimestamp(q["timestamp"], NY).date().isoformat() if q.get("timestamp") else None
            quotes[s] = {"price": q.get("price"), "high": q.get("dayHigh"), "low": q.get("dayLow"), "volume": q.get("volume"), "date": qdate,
                         "open": q.get("open"), "prev_close": q.get("previousClose")}
            if qdate and qdate != ph["session_date"]:
                quotes[s]["stale"] = True
        else:
            b = r[0]
            quotes[s] = {"price": b["close"], "high": b["high"], "low": b["low"], "volume": b["volume"], "date": b["date"], "open": b.get("open"),
                         "prev_close": r[1]["close"] if len(r) > 1 else None}
            if ph["phase"] == "settle" and b["date"] != ph["session_date"]:
                quotes[s]["stale"] = True
    stale = [s for s, q in quotes.items() if q.get("stale")]
    for s in stale:
        quotes[s] = None
    vols = {}
    for st in book["stocks"]:
        q = quotes.get(st["ticker"]) or {}
        a = (st.get("ref") or {}).get("avg30_vol")
        if not q and not a:
            continue
        vols[st["ticker"]] = {"phase": ph["phase"] if ph["phase"] in ("open", "premarket") else "closed", "volume": q.get("volume"), "avg30": a, "frac": round(frac, 4),
                              "pace": None if pre else check.vol_pace(q.get("volume"), a, frac), "price": q.get("price"), "open": q.get("open"),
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
            base_px = h[t["days"] - (1 if live else 0)]["price"]
            rets.append((last if last is not None else h[0]["price"]) / base_px - 1)
        rel[t["id"]] = None if not rets else (rets[0] - rets[1]) * 100
    checked = sgt_stamp(now)
    lmb, wx_items = wxpre if wxpre else weather_now(book, ph, now, hols)
    wx = book.get("weather") or {}
    ctx = {"phase": "open" if live else "closed", "session_date": ph["session_date"], "frac": frac, "checked_at": checked}
    pitems = prev.get("items", {})
    items = {}
    for t in book["triggers"]:
        q = {"value": rel.get(t["id"])} if t["kind"] == "relative_return" else quotes.get(t["ticker"])
        items[t["id"]] = check.evaluate({**t}, q, ctx, pitems.get(t["id"]))
    log = [e for e in prev.get("log", []) if e.get("session_date") == ph["session_date"]]
    for t in book["triggers"]:
        a, b = (pitems.get(t["id"]) or {}).get("state"), items[t["id"]]["state"]
        if a != b and not (a is None and b in ("NOT_YET", "MANUAL", "STATIC")) and b not in ("EXPIRED",):
            log.append({"session_date": ph["session_date"], "at": checked, "ticker": t["ticker"], "role": t["role"], "level": t.get("level"),
                        "from": a or "first check", "to": b, "label": items[t["id"]]["label"], "plain": t["plain"], "price": items[t["id"]].get("price")})
    log += expired_log(book["triggers"], pitems, items, ph["session_date"], checked)
    mac = [t["id"] for t in book["triggers"] if t.get("cls") == "macro"]
    yest = prev.get("macro_yesterday") or {}
    if prev.get("session_date") and prev["session_date"] != ph["session_date"]:
        yest = {i: (pitems.get(i) or {}).get("label") for i in mac}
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
            nums.update((wx_items.get("wx15") or {}).get("nums") or {})
            pb = (prev.get("flag") or {}).get("baseline")
            base = pb if (pb and pb.get("call_for") == bf.get("call_for")) else bf.get("baseline")
            mflag = F.compute(hv["days"], closes, sp, nums, baseline=base, now_label=checked, fallback_mas=bf.get("mas"))
            if not closes:
                mflag["sp_missing"] = "the S&P 500 price history could not be read, so U-turns are not checked this time"
        except Exception as exc:  # noqa: BLE001
            mflag = {"status": "MISSING", "reason": f"the market card could not be computed: {type(exc).__name__}: {exc}"}
    ref = {"flag": mflag, "macro_yesterday": yest, "items": items, "log": log[-400:], "quotes_ok": len(quotes) - len(stale), "quotes_wanted": len(syms),
           "quotes_missing": missing, "quotes_stale": stale}
    tmp = {**ref, "checked_at": checked, "phase": ph["phase"], "session_date": ph["session_date"]}
    ref["summary"] = check.summarise(book, tmp)
    ref["gate"] = gate_block(book, wx_items, lmb, checked, live)
    ref["names"] = T.compute_names(book, items, prev.get("names") or {}, checked, now.isoformat(timespec="seconds"), ph["session_date"], live=True, vols=vols,
                                   call=((mflag or {}).get("call") if (mflag or {}).get("status") == "OK" else bf.get("call")),
                                   no_price=set(missing) | set(stale), phase=ph["phase"], gate=ref["gate"], held=held_reads)
    ref["vol"] = vols
    for k, v in wx_items.items():
        ref["items"][k] = v
    ref["live_market"] = lmb
    if wx:
        lab = {r["id"]: r["label"] for r in wx.get("checks", [])}
        fresh = [k for k, v in wx_items.items() if v.get("live")]
        stale_wx = [{"id": k, "label": lab.get(k), "why": v.get("not_refreshed") or v.get("note")} for k, v in wx_items.items() if not v.get("live")]
        met = sum(1 for v in wx_items.values() if v["state"] == "MET")
        ref["weather"] = {"met": met, "of": len(wx_items), "no_price": [k for k, v in wx_items.items() if v["state"] == "NO_QUOTE"],
                          "live": len(fresh), "not_refreshed": stale_wx,
                          "line": (f"Weather {met} of {len(wx_items)} signals good: {len(fresh)} read live at {checked}"
                                   + (f"; {len(stale_wx)} not refreshed at this check (" + "; ".join(f"{x['label']}: {x['why']}" for x in stale_wx) + ")" if stale_wx else "")
                                   + ". Context only: it never blocks.")}
    try:
        ref["radius"] = RD.impact(None, mflag, ref.get("weather"), RD.load_betas(), [])
    except Exception as exc:  # noqa: BLE001
        ref["radius"] = {"status": "MISSING", "reason": f"The impact radius could not be built ({type(exc).__name__}: {exc})."}
    ref["reference"] = {"status": "OK" if not (missing or stale) else "PARTIAL", "at": checked, "at_iso": now.isoformat(timespec="seconds"),
                        "session_date": ph["session_date"],
                        "reason": None if not (missing or stale) else f"{len(missing) + len(stale)} book names had no price for {ph['session_date']}",
                        "note": "The old trigger book's levels, priced once a day after the close, for reference only: no GO, never pushed."}
    return ref


REF_KEYS = ("flag", "macro_yesterday", "items", "log", "summary", "gate", "names", "vol",
            "live_market", "weather", "radius", "reference")


def run(book_path: Path, prev_path: Path, out_path: Path, force: bool, now: datetime | None = None, armed_path: Path | None = None,
        paper_path: Path | None = None, create_paper: bool = False, list_path: Path | None = None, reference: bool | None = None) -> dict | None:
    """One check of the daily process (see the block above). armed_path is accepted and ignored (the arm step left the push path, 19 Dec).
    reference: price the old book's board at this check (default: at the settle run and with --force)."""
    now = now or datetime.now(timezone.utc)
    CALLS["n"] = 0
    voids, vwhy = load_corrections((paper_path or (prev_path.parent / P.FILE)).with_name("corrections.json"))
    pdoc, pinfo = P.load(paper_path or (prev_path.parent / P.FILE), create=create_paper)
    book = json.loads(book_path.read_text(encoding="utf-8"))
    book.pop("candidates", None)
    prev = json.loads(prev_path.read_text(encoding="utf-8")) if prev_path.exists() else {}
    hols = load_holidays()
    ph = market_phase(now, hols)
    if ph["phase"] == "closed" and not force:
        print(f"skip: {ph.get('why')}")
        return None
    if ph["phase"] == "settle" and prev.get("settled_session") == ph["session_date"] and not force:
        print("skip: this session is already settled")
        return None
    live, pre, ses = ph["phase"] == "open", ph["phase"] == "premarket", ph["session_date"]
    checked, at_iso = sgt_stamp(now), TC.sgt_iso(now)
    pc_ = prev.get("candles") or {}
    candles = pc_ if pc_.get("session") == ses else {"session": ses, "opens": {}, "by": {}, "rewritten": {}}
    calls = {}
    status = {"status": "OK", "reason": None, "process": "aqev2/PROCESS.md", "checked_at": checked, "checked_at_iso": now.isoformat(timespec="seconds"),
              "phase": ph["phase"], "session_date": ses, "forced": bool(force and ph["phase"] == "closed"), "book_built_at": book.get("built_at")}
    # 1-2 THE LIST and its premarket read
    el, el_why = load_list(list_path or (DIST / "execution_list.json"), ses, hols)
    c0 = CALLS["n"]
    pre_raw: dict = {}
    status["execution_list"] = execution_block(el, el_why, ses, pre, now, prev.get("execution_list"), pre_raw)
    calls["premarket"] = CALLS["n"] - c0
    # 4 THE HELD BOOK (before the check: a held name is managed, never entered again)
    c0 = CALLS["n"]
    ptk = P.open_tickers(pdoc)
    real_pos, jinfo = H.real_from_book(book)
    hpos = H.positions(pdoc, None) + real_pos
    htk = H.tickers(hpos)
    hsyms = sorted(set(ptk) | set(htk))
    day0 = (now.astimezone(NY) - timedelta(days=7)).date().isoformat()
    dayh = (now.astimezone(NY) - timedelta(days=H.HIST_DAYS)).date().isoformat()
    day1 = now.astimezone(NY).date().isoformat()
    path_of = lambda s: ("quote?symbol=" + urllib.parse.quote(s)) if live else \
        f"historical-price-eod/full?symbol={urllib.parse.quote(s)}&from={dayh if s in htk else day0}&to={day1}"   # noqa: E731
    got = _get_many({s: path_of(s) for s in hsyms})
    retry = [s for s in hsyms if not got.get(s)]
    if retry:
        got.update({k: v for k, v in _get_many({s: path_of(s) for s in retry}).items() if v})
    hist_raw = {s: got.get(s) for s in htk} if not live else _get_many({s: f"historical-price-eod/full?symbol={urllib.parse.quote(s)}&from={dayh}&to={day1}" for s in htk})
    hbars = {s: H.bars_from_fmp(hist_raw.get(s), before=ses if live else None) for s in htk}
    quotes = {}
    for s in hsyms:
        r = got.get(s)
        if not r:
            continue
        if live:
            q = r[0]
            qdate = datetime.fromtimestamp(q["timestamp"], NY).date().isoformat() if q.get("timestamp") else None
            quotes[s] = {"price": q.get("price"), "high": q.get("dayHigh"), "low": q.get("dayLow"), "volume": q.get("volume"), "date": qdate,
                         "open": q.get("open"), "prev_close": q.get("previousClose"), **({"stale": True} if qdate and qdate != ses else {})}
        else:
            b = r[0]
            quotes[s] = {"price": b["close"], "high": b["high"], "low": b["low"], "volume": b["volume"], "date": b["date"], "open": b.get("open"),
                         "prev_close": r[1]["close"] if len(r) > 1 else None, **({"stale": True} if ph["phase"] == "settle" and b["date"] != ses else {})}
    pquotes = {s: (None if (quotes.get(s) or {}).get("stale") else ({**quotes[s], "hist": hbars[s]} if quotes.get(s) and hbars.get(s) else quotes.get(s))) for s in ptk}
    hquotes = {s: (None if (quotes.get(s) or {}).get("stale") else quotes.get(s)) for s in htk}
    pctx = {"phase": "open" if live else "premarket" if pre else "closed", "at": checked, "at_iso": now.isoformat(timespec="seconds")}
    m5: dict = {}   # a paper stop counts only prices after the entry (PM, 24 Dec): the names entered, or whose stop was moved, in this session
    if live or ph["phase"] == "settle":
        fresh_tk = sorted({str(t["ticker"]).upper() for t in (pdoc or {}).get("trades") or [] if t.get("status", "open") == "open" and P.counts_from(t, voids, ses)})
        raw5 = _get_many({t: f"historical-chart/5min?symbol={urllib.parse.quote(t)}&from={ses}&to={ses}" for t in fresh_tk}) if fresh_tk else {}
        m5 = {t: TC.freeze(candles, t, TC.bars_regular(v, ses, now.timestamp()), now) for t, v in raw5.items() if isinstance(v, list)}
        for t, b in m5.items():
            if pquotes.get(t):
                pquotes[t] = {**pquotes[t], "m5": b}
    status["paper"] = P.block(pdoc, pinfo, pquotes, pctx, prev.get("paper"), book.get("paper"), voids=voids)
    try:
        status["held_book"] = H.block(hpos, hbars, {s: ({"price": q["price"], "date": q.get("date")} if live and q else None) for s, q in hquotes.items()},
                                      {**pctx, "phase": "open" if live else "closed"}, (status["paper"] or {}).get("marks"),
                                      {"paper": {"status": pinfo.get("status"), "reason": pinfo.get("reason")}, "journal": jinfo}, prev.get("held_book"))
        status["held_book"]["session_date"] = ses
    except Exception as exc:  # noqa: BLE001
        status["held_book"] = {"status": "MISSING", "reason": f"the held book could not be read at this check ({type(exc).__name__}: {exc})",
                               "tickers": htk, "names": [], "alerts": []}
    hb = status["held_book"]
    held_reads = {x["ticker"]: x for x in hb.get("names") or []}
    if pre:
        status["premarket_confirm"] = H.premarket_cards(hb, ses, checked, now.isoformat(timespec="seconds"))
    elif (prev.get("premarket_confirm") or {}).get("session_date") == ses:
        status["premarket_confirm"] = prev["premarket_confirm"]
    calls["held_book"] = CALLS["n"] - c0
    # 2b THE WEATHER (context in the push, never a gate): read live while the market is open; otherwise the close read with its date
    c0 = CALLS["n"]
    wxpre = None
    if live or ph["phase"] == "settle":
        try:
            wxpre = weather_now(book, ph, now, hols)
        except Exception as exc:  # noqa: BLE001
            wxpre = None
            print(f"weather not read: {type(exc).__name__}: {exc}")
    bw = book.get("weather") or {}
    cword, cday = bw.get("word"), book.get("session")
    lw_ = next((((n.get("reads") or {}).get("weather")) for n in (el or {}).get("names") or [] if (n.get("reads") or {}).get("weather")), None)
    if lw_ and lw_ != "not read":   # the list's own close read, written with the list at its close (the same close as the book's, live)
        cword, cday = lw_, el.get("session") or cday
    status["weather_now"] = weather_word((wxpre or ({}, {}))[1], live, checked, cword,
                                         datetime.fromisoformat(cday).strftime("%-d %b") if cday else None)
    calls["weather"] = CALLS["n"] - c0
    # 3 THE CHECK
    c0 = CALLS["n"]
    try:
        status["signals"], bars_of = signals_block(el, el_why, ph, now, prev.get("signals"), set(htk), status["weather_now"].get("push"),
                                                   settled=ph["phase"] == "settle" and prev.get("settled_session") == ses,
                                                   candles=candles, voided=voids)
    except Exception as exc:  # noqa: BLE001
        bars_of = {}
        status["signals"] = {"status": "MISSING", "reason": f"the check could not be read ({type(exc).__name__}: {exc})", "session_date": ses,
                             "items": [x for x in ((prev.get("signals") or {}).get("items") or []) if (prev.get("signals") or {}).get("session_date") == ses]}
    calls["check"] = CALLS["n"] - c0
    # 5 THE RECORD (written at the settle run; carried otherwise)
    c0 = CALLS["n"]
    grec = prev.get("go_record")
    if ph["phase"] == "settle" or force:
        try:
            gos = [x for x in status["signals"].get("items") or [] if x.get("go")]
            want = sorted({e["ticker"] for e in GR.pending(grec) if e["session"] < ses})
            dfrom = (now.astimezone(NY) - timedelta(days=45)).date().isoformat()
            raw = _get_many({t: f"historical-price-eod/full?symbol={urllib.parse.quote(t)}&from={dfrom}&to={day1}" for t in want})
            daily = {t: [{"d": b["date"], "l": b["low"], "c": b["close"]} for b in reversed(v)] for t, v in raw.items() if isinstance(v, list) and v}
            grec = GR.update(grec, gos, bars_of, daily, ses, at_iso, settled=ph["phase"] == "settle")
        except Exception as exc:  # noqa: BLE001
            grec = {**(grec or {}), "status": "MISSING", "reason": f"the GO record could not be scored ({type(exc).__name__}: {exc})"}
    status["go_record"] = grec or {"status": "OK", "reason": None, "entries": [], "line": "No GO yet: the record starts with the first GO."}
    calls["record"] = CALLS["n"] - c0
    # 7 REFERENCE (the old book's board): once a day at the settle run, carried otherwise
    c0 = CALLS["n"]
    do_ref = reference if reference is not None else (ph["phase"] == "settle" or force or not prev.get("reference"))
    if do_ref:
        try:
            status.update(reference_board(book, prev, ph, now, hols, held_reads, htk, hb, wxpre))
        except Exception as exc:  # noqa: BLE001
            status["reference"] = {"status": "MISSING", "reason": f"the reference board could not be priced ({type(exc).__name__}: {exc})", "at": checked}
    else:
        status.update({k: prev[k] for k in REF_KEYS if k in prev})
    calls["reference"] = CALLS["n"] - c0
    # the dispatcher's dead-man bell reads these three: what THIS check asked for and got (the list names' 5-minute bars or premarket bars,
    # and the held symbols), and when it ran
    sg_ = status["signals"]
    if ph["phase"] in ("open", "settle"):
        lw, lo = sg_.get("watching") or 0, (sg_.get("watching") or 0) - len(sg_.get("missing") or [])
    else:
        exn = status["execution_list"].get("names") or []
        lw = len(exn) if status["execution_list"].get("premarket_read_at_iso") else 0
        lo = sum(1 for n in exn if (n.get("premarket") or {}).get("price") is not None) if lw else 0
    hw, ho = len(hsyms), sum(1 for x in hsyms if got.get(x))
    status["quotes_wanted"], status["quotes_ok"] = lw + hw, lo + ho
    status["quotes_missing"] = sorted(set(sg_.get("missing") or []) | {x for x in hsyms if not got.get(x)})
    # 6 HEALTH and THE PUSHES
    exb, sg = status["execution_list"], status["signals"]
    health = {"list": {"status": exb.get("status"), "reason": exb.get("reason")},
              **({"committee_picks": {"status": exb["committee"].get("status"), "reason": exb["committee"].get("reason")}} if exb.get("committee") else {}),
              "check": {"status": sg.get("status"), "reason": sg.get("reason")},
              "held_book": {"status": hb.get("status"), "reason": hb.get("reason")},
              "paper": {"status": (status["paper"] or {}).get("status"), "reason": (status["paper"] or {}).get("reason")},
              "go_record": {"status": status["go_record"].get("status"), "reason": status["go_record"].get("reason")},
              "reference": {"status": (status.get("reference") or {}).get("status"), "reason": (status.get("reference") or {}).get("reason")}}
    gap = None
    if live and (prev.get("session_date") == ses) and prev.get("checked_at_iso"):
        gap = (now - datetime.fromisoformat(prev["checked_at_iso"])).total_seconds() / 60
        health["monitor"] = {"status": "LATE" if gap > LATE_MIN else "OK", "reason": f"{gap:.0f} minutes since the check before" if gap > LATE_MIN else None}
    status["health"] = health
    status["health_line"] = health_clause(exb, hb)
    cands = []
    et = now.astimezone(NY).strftime("%H:%M")
    if exb.get("status") == "MISSING" and ph["phase"] in ("premarket", "open"):
        cands.append({"id": f"alarm-list-{ses}", "kind": "alarm", "at": at_iso,
                      "text": f"ALARM: no Execution List for {ses}: {exb.get('reason')}. Nothing is watched until it is rebuilt."})
    if pre and exb.get("status") != "MISSING" and exb.get("premarket_read_at_iso"):
        cands.append({"id": f"premarket-{ses}", "kind": "premarket", "at": at_iso,
                      "text": premarket_text(exb, status.get("premarket_confirm"), status["health_line"])})
    for x in sg.get("items") or []:
        if x.get("go") and x.get("pushed"):
            cands.append({"id": x["id"], "kind": "go", "at": x.get("at") or at_iso, "text": x["text"], "ticker": x["ticker"]})
    for v in voids.values():
        if v.get("session") == ses:
            cands.append({"id": f"fix-{v['corrects']}", "kind": "correction", "at": at_iso, "text": v["text"], "ticker": v.get("ticker")})
    for a in hb.get("alerts") or []:
        if a.get("before_entry"):
            continue   # already true when the PM bought it: on the desk, not a push (VNT, 25 Dec 2026)
        cands.append({"id": a["id"], "kind": "held_book", "at": a.get("at") or at_iso, "text": a.get("text") or f"{a['ticker']} {a['kind']}", "ticker": a.get("ticker")})
    if sg.get("missing") and live:
        cands.append({"id": f"alarm-bars-{ses}-{'-'.join(sg['missing'])[:60]}", "kind": "alarm", "at": at_iso,
                      "text": f"ALARM: no 5-minute bars at {et} ET for {', '.join(sg['missing'])}: their levels are not watched at this check."})
    if hb.get("status") == "MISSING" and htk:
        cands.append({"id": f"alarm-held-{ses}", "kind": "alarm", "at": at_iso, "text": f"ALARM: the held book was not read: {hb.get('reason')}."})
    if vwhy:
        health["corrections"] = {"status": "MISSING", "reason": vwhy}
        cands.append({"id": f"alarm-corrections-{ses}", "kind": "alarm", "at": at_iso, "text": f"ALARM: the corrections file could not be used: {vwhy}."})
    if gap is not None and gap > LATE_MIN:
        cands.append({"id": f"alarm-late-{ses}-{et}", "kind": "alarm", "at": at_iso,
                      "text": f"ALARM: the monitor is late: {gap:.0f} minutes since the check before ({et} ET). A signal in a candle that ended more than {TC.FRESH_MIN} minutes ago is on the review list, not pushed."})
    status["pushes"] = push_feed(prev.get("pushes"), ses, cands)
    for x in status["pushes"]["items"]:
        if x["id"] in voids:
            x["corrected"] = voids[x["id"]]["text"]
    status["candles"] = candles
    status["corrections"] = {"status": "MISSING" if vwhy else "OK", "reason": vwhy, "items": [v for v in voids.values() if v.get("session") == ses]}
    # 8 THE COCKPIT (aqev2/trade_cockpit; PM, 21 Dec): the paper book's tiles, positions and stops, the focus list with its stop choices, the
    # activity log and the closed-trade R curve, for the desk's Cockpit page. Readings and arithmetic on the PM's own 1R: never an order.
    c0 = CALLS["n"]
    try:
        import trade_cockpit.weather_table as WT
        try:
            lead = json.loads((DIST / "leadership.json").read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            lead = None
        wtab = WT.build(book, (wxpre or (None, None))[1], (wxpre or (None, None))[0], status["weather_now"], ph["phase"], checked, ses, prev_session(ses, hols), lead)
    except Exception as exc:  # noqa: BLE001
        wtab = {"status": "MISSING", "reason": f"the market weather table could not be built ({type(exc).__name__}: {exc})", "rows": []}
    try:
        status["cockpit"] = cockpit_block(now, ph, el, el_why, pdoc, pinfo, hb, quotes, hbars, bars_of, pre_raw, status["signals"], status["pushes"],
                                          real_pos, prev.get("cockpit"), (list_path or (DIST / "execution_list.json")).parent, wtab, candles)
    except Exception as exc:  # noqa: BLE001
        status["cockpit"] = {"status": "MISSING", "reason": f"the cockpit block could not be built at this check ({type(exc).__name__}: {exc})"}
    calls["cockpit"] = CALLS["n"] - c0
    health["cockpit"] = {"status": status["cockpit"].get("status"), "reason": status["cockpit"].get("reason")}
    bad = [f"{k}: {v['reason']}" for k, v in health.items() if v.get("status") not in ("OK", None) and v.get("reason")]
    if bad:
        status["status"] = "PARTIAL"
        status["reason"] = "; ".join(bad)[:600]
    calls["total"] = CALLS["n"]
    status["calls"] = calls
    status["settled_session"] = ses if (ph["phase"] == "settle" and sg.get("status") == "OK") else prev.get("settled_session")
    write_files(status, out_path)
    return status


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--book", default=str(DIST / "triggers.json"))
    ap.add_argument("--list", default=None, help="the Execution List (default: dist/execution_list.json)")
    ap.add_argument("--prev", default=str(DIST / "triggers_status.json"))
    ap.add_argument("--out", default=str(DIST / "triggers_status.json"))
    ap.add_argument("--armed", default=None, help="ignored (the arm step left the push path, 19 Dec)")
    ap.add_argument("--paper", default=None, help="the PM's paper book (default: paper.json next to --prev)")
    ap.add_argument("--create-paper", action="store_true", help="write the committed seed there when the paper book is absent (the workflow passes it)")
    a = ap.parse_args()
    s = run(Path(a.book), Path(a.prev), Path(a.out), a.force, paper_path=Path(a.paper) if a.paper else None, create_paper=a.create_paper,
            list_path=Path(a.list) if a.list else None)
    if s:
        ex, sg, pf = s["execution_list"], s["signals"], s["pushes"]
        print(f"{s['status']} · {s['checked_at']} · {s['phase']} · {s['health_line']} · calls {s['calls']}")
        print(f"list: {ex.get('status')} · {ex.get('headline') or ex.get('reason')}")
        print(f"check: {sg.get('status')} · watching {sg.get('watching')} · {sg.get('go', 0)} GO, {sg.get('held', 0)} held · {sg.get('reason') or ''}")
        print(f"pushes this check: {len(pf['new'])} · {pf['by_kind']}")
        for x in pf["items"]:
            if x["new"]:
                print("  PUSH", x["kind"], x["id"], ":", x["text"])
        print(f"record: {s['go_record'].get('line')}")
