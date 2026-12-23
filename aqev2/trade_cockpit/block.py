"""THE `cockpit` BLOCK the 5-minute monitor writes into triggers_status.json (triggers/monitor.py calls build()).

Everything the Cockpit page shows that needs a price or a rule comes from here, computed by the engine: the tiles, the open
positions (the paper book) with the one suggestion line under each, the pending paper stops, the focus list with each name's
stop choices and 20-day average daily range, the activity log, and the closed-trade R curve.

Every price carries its time (`price_at_iso`) and where it came from. A name with no price has price None and says why: the
page shows a dash with the ticker, and no total quietly leaves it out (engine.totals). A source that cannot be read is LOUD
(`status` + `reason`), never an empty table. Phase A: the broker is the pretend one, i.e. the paper book; nothing here can reach
a real broker, and nothing here writes paper.json.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

from . import engine as E
from . import paperbook as PB

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "triggers"))
import paper as P  # noqa: E402  (entry_session: the US session a paper trade belongs to)
import review as RV  # noqa: E402  (the live sector rule's numbers)
import stages as SG  # noqa: E402  (THE desk's one money rule)

PHASE = {"phase": "A", "broker": "the pretend broker (the paper book)", "live_orders": False,
         "not_built": ["live orders", "any broker connection", "shorting on the page (the engine and its tests carry both sides)",
                       "waiting entries (a buy stop needs a broker to fill it)", "the leveraged-fund columns", "options"]}
HONEST = ["This is the paper book: Buy writes a paper trade, never an order. No broker is connected.",
          "Prices are the monitor's 5-minute read, not a live feed: each price shows its time and goes grey when it is old.",
          "A stop is not a guaranteed price: a gap through it loses more than planned.",
          "The monitor reads a stop only in the regular session (09:30 to 16:00 New York) and never closes a paper trade: your click does."]


def _iso(dt: datetime) -> str:
    return dt.astimezone(E.SGT).isoformat(timespec="minutes")


def close_iso(day: str | None) -> str | None:
    """The 16:00 New York close of a session date, as a time with its zone (an early close is still stamped by its date)."""
    try:
        return _iso(datetime.fromisoformat(f"{day}T16:00:00").replace(tzinfo=E.NY)) if day else None
    except ValueError:
        return None


def _bar_price(bars: list) -> dict | None:
    """The last finished 5-minute candle's close, with its time."""
    if not bars:
        return None
    b = bars[-1]
    end = b["t"] + timedelta(minutes=5)
    return {"price": E.rnd(b["c"]), "price_at_iso": _iso(end), "price_from": f"the close of {E.candle_words(b['t'], 5)}"}


def _pm_range(bars: list) -> dict | None:
    if not bars:
        return None
    return {"low": min(b["l"] for b in bars), "high": max(b["h"] for b in bars), "from": bars[0]["t"].strftime("%H:%M"),
            "to": (bars[-1]["t"] + timedelta(minutes=5)).strftime("%H:%M")}


def _stops(ses: dict, now: datetime, reg: list, pre: list, pm: dict | None, price, adr) -> list:
    """The long stop choices for one name (the page shows Long only in phase A). The pre-market low read before the open is carried
    into the session as a level, with the time it was read to."""
    s = ses.get("session")
    out = E.stop_choices("long", ses, now, reg if s == "regular" else [], pre or [], reg if s in ("after", "closed") else None, price, None, adr)
    if pm and not pre:
        for c in out:
            if c["key"] == "premarket":
                ok = price is None or price > pm["low"]
                c.update({"ok": ok, "price": E.rnd(pm["low"]), "source": f"the low of today's pre-market as read from {pm['from']} to {pm['to']} New York",
                          "reason": None if ok else f"The price {price:.2f} is already at or under this stop ({pm['low']:.2f})."})
                if ok and price is not None:
                    c.update(E.stop_distance("long", price, pm["low"], adr))
    return [c for c in out if c["key"] != "typed"]


def focus_name(tk: str, ses: dict, now: datetime, src: dict, base: dict | None = None) -> dict:
    """One focus-list name: its price with its time, its change on the day, its 20-day average daily range and its stop choices.
    src = {bars, pre, pm, quote ({price, at_iso, from}), prev_close, adr, close ({price, date})}."""
    s = ses.get("session")
    reg, pre = src.get("bars") or [], src.get("pre") or []
    px = None
    if s == "premarket":
        px = _bar_price(pre)
    elif reg:
        px = _bar_price(reg)
    if px is None and (src.get("quote") or {}).get("price") is not None:
        q = src["quote"]
        px = {"price": E.rnd(q["price"]), "price_at_iso": q.get("at_iso"), "price_from": q.get("from") or "the quote at the check"}
    from_close = False
    if px is None and (src.get("close") or {}).get("price") is not None:
        c = src["close"]
        px = {"price": E.rnd(c["price"]), "price_at_iso": close_iso(c.get("date")), "price_from": f"the {P.day_words(c.get('date'))} close"}
        from_close = True                                         # the last close is not a change "today": no change is shown beside it
    adr = (src.get("adr") or {}).get("pct")
    out = {"ticker": tk, **(base or {}), "price": None, "price_at_iso": None, "price_from": None, "price_reason": None,
           "prev_close": src.get("prev_close"), "change_pct": None, "adr_pct": adr, "adr_as_of": (src.get("adr") or {}).get("as_of")}
    if px is None:
        out["price_reason"] = f"no price for {tk} at this check"
    else:
        out.update(px)
        if src.get("prev_close") and not from_close:
            out["change_pct"] = E.rnd((px["price"] / src["prev_close"] - 1) * 100, 2)
    out["stops"] = _stops(ses, now, reg, pre, src.get("pm"), out["price"], adr)
    out["default_stop"] = "day"
    return out


SECTOR_WORDS = {"Healthcare": "Health Care", "Financial Services": "Financials", "Communication": "Communication Services", "Basic Materials": "Materials",
                "Consumer Cyclical": "Consumer Discretionary", "Consumer Defensive": "Consumer Staples"}


MONEY_WORDS = {"with": "With the money", "arriving": "Money arriving today", "leaving": "Money leaving today", "not": "Not where the money is"}


def load_money(dist: Path) -> dict | None:
    """What the money rule needs, as the last close left it: the sector table, each stock's sector fund and its themes (stages.context: the
    same inputs the Execution List was built with, so the Cockpit can never give a name a second answer). None = not readable, said LOUD."""
    try:
        return SG.context(Path(dist))
    except Exception:  # noqa: BLE001
        return None


def money_of(tk: str, ctx: dict | None, live: dict | None) -> dict:
    """Is this name where the money is? -> {side, word, line, today, etf, sector, rank_5d, rank_now}. The close is stages.money_for, the rule that puts a
    name on the list; `live` = {ETF: this check's sector row} turns it with the desk's live rule: a sector in the bottom 3 of 11 today and a
    point or more behind the S&P is leaving; one in the top 3 and ahead of the S&P is arriving. Not read = side None and the reason."""
    mt = (ctx or {}).get("money") or {}
    sec = ((ctx or {}).get("sector_of") or {}).get(tk) or {}
    etf = sec.get("etf")
    th = ((ctx or {}).get("themes_of") or {}).get(tk) or []
    out = {"side": None, "word": "Not read", "line": None, "today": None, "etf": etf, "sector": sec.get("sector"), "rank_5d": None, "rank_now": None}
    if mt.get("status") != "OK":
        return {**out, "line": f"the money read is missing ({mt.get('reason') or 'Where the money is was not on the desk at this check'})"}
    if not etf and not any(t in set(mt.get("lead_themes") or []) for t in th):
        return {**out, "word": "Sector not known", "line": "the desk has no sector for this stock"}
    m = SG.money_for(etf, th, mt)
    r = (mt.get("etfs") or {}).get(etf) or {}
    out.update(side="with" if m["ok"] else "not", line=re.sub(r"^Money: ", "", m["line"]), rank_5d=r.get("rank_5d"))
    lv = (live or {}).get(etf) or {}
    rk, vs = lv.get("rank"), lv.get("vs_spy_pts")
    if rk is not None:
        out["rank_now"] = rk
        out["today"] = f"{SG._ord(rk)} of 11 now" + (f", {abs(vs):.1f} points {'ahead of' if vs >= 0 else 'behind'} the S&P" if vs is not None else "")
        if vs is not None:
            if m["ok"] and rk > 11 - RV.SECTOR_LIVE_LOW and vs <= -RV.SECTOR_LAG_PTS:
                out["side"] = "leaving"
            elif not m["ok"] and rk <= SG.LIVE_TOP and vs > 0:
                out["side"] = "arriving"
    out["word"] = MONEY_WORDS[out["side"]]
    return out


def money_strip(ctx: dict | None, sectors: list, groups: list) -> dict:
    """The one line above the watchlist: which sectors and themes lead, which are moving up or fading, and how the list and the book line up."""
    mt = (ctx or {}).get("money") or {}
    if mt.get("status") != "OK":
        return {"status": "MISSING", "reason": mt.get("reason") or "Where the money is was not on the desk at this check", "leaders": [], "themes": [], "fading": [], "list": None, "held": None}
    now = {r.get("etf"): r.get("rank") for r in sectors or []}
    rows = sorted(({"etf": e, **{k: v.get(k) for k in ("name", "rank_5d", "rotation", "short_lead")}, "rank_now": now.get(e)} for e, v in (mt.get("etfs") or {}).items()),
                  key=lambda r: r["rank_5d"] or 99)

    def tally(key):
        ns = [n for g in groups if g["key"] == key for n in g["names"]]
        by: dict = {}
        for n in ns:
            by.setdefault((n.get("money") or {}).get("side") or "unknown", []).append(n["ticker"])
        return {"n": len(ns), "by": by}
    return {"status": "OK", "reason": None, "as_of": mt.get("as_of"), "leaders": [r for r in rows if r["short_lead"]], "themes": mt.get("lead_themes") or [],
            "fading": [r["name"] for r in rows if r["rotation"] == "fading"], "list": tally("list"), "held": tally("held")}


def _stop_hit(sig: dict, bars: list | None) -> str | None:
    """When a finished 5-minute candle AFTER the GO first traded at or under the GO's own stop (None = it has not): a stopped GO must not
    read as a live one on the watchlist."""
    try:
        t0, stop = datetime.fromisoformat(sig["bar_end_iso"]), float(sig["stop"])
    except (KeyError, TypeError, ValueError):
        return None
    return next((_iso(b["t"] + timedelta(minutes=5)) for b in bars or [] if b["t"] >= t0 and b["l"] <= stop), None)


def load_facts(dist: Path) -> dict:
    """{ticker: {sector, name, vote}} for the watchlist's filters, from the last committee run (dist/aic.json): the names you hold and your
    shortlist are not on the Execution List, so their sector and vote come from there. Unreadable = {} and the page says "not known"."""
    try:
        a = json.loads((Path(dist) / "aic.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for n in a.get("names") or []:
        if n.get("ticker"):
            out[n["ticker"]] = {"sector": n.get("sector"), "name": n.get("name"), "vote": {
                "verdict": str(n.get("verdict") or "").capitalize() or None, "advance": (n.get("counts") or {}).get("ADVANCE"), "voters": n.get("voters"), "session": a.get("session")}}
    return out


def _tags(tk: str, entry: dict | None, fact: dict | None, tracked: bool, held_from: str | None = None) -> dict:
    """The watchlist's filter fields for one name: sector, the lists it came from, and the committee's vote. entry = its Execution List row."""
    e, f = entry or {}, fact or {}
    rd = e.get("reads") or {}
    src = []
    if entry and e.get("on_his_rules", (e.get("source") or "His rules") != "Committee pick"):
        src.append("Entry Scanner")
    if rd.get("daily_scan") == "on the Daily Scan":
        src.append("Daily Scan")
    if rd.get("trendscan") == "on TrendScan":
        src.append("TrendScan")
    if e.get("committee_pick"):
        src.append("Committee pick")
    if tracked:
        src.append("Your shortlist")
    if held_from:
        src.append(held_from)
    vote = None
    m = re.match(r"(ADVANCE|HOLD|SKIP)(?: \((\d+) of (\d+) advance\))?", str(rd.get("committee") or ""))
    if m:   # the vote the list itself was built with
        vote = {"verdict": m.group(1).capitalize(), "advance": int(m.group(2)) if m.group(2) else None, "voters": int(m.group(3)) if m.group(3) else None}
    elif not entry or "committee" not in rd:
        vote = f.get("vote")
    sec = e.get("sector") or f.get("sector")
    return {"sector": SECTOR_WORDS.get(sec, sec), "sources": src, "vote": vote}


def _levels(n: dict) -> list:
    return ([{"kind": "break", "name": b["name"], "level": b["level"]} for b in n.get("breaks") or []]
            + [{"kind": "support", "name": x["name"], "level": x["level"]} for x in n.get("supports") or []])


def build(now: datetime, ph: dict, el: dict | None, el_why: str | None, paper_doc: dict | None, paper_info: dict, held_book: dict | None,
          quotes: dict, daily: dict, bars: dict, pre_bars: dict, signals: dict | None, pushes: dict | None, shortlist: dict | None,
          real_positions: list | None, prev: dict | None, adr: dict | None = None, cfg: dict | None = None, root: Path | None = None,
          facts: dict | None = None, weather: dict | None = None, money: dict | None = None) -> dict:
    """quotes = {ticker: {price, date, prev_close, at_iso, from}} (the monitor's own read of the held names; None = no price);
    daily = {ticker: finished daily bars [{d, h, l, c}]}; bars / pre_bars = {ticker: this session's FINISHED regular / pre-market
    5-minute bars}; adr = {ticker: {pct, as_of}} read once a session for the names with no daily bars in hand; prev = the last block."""
    cfg = cfg or E.load_config()
    ses = E.session_at(now)
    fund = E.fund(cfg, root)
    sched = E.schedule(cfg)
    r1, acct = fund.get("one_r"), fund.get("account")
    same = (prev or {}).get("session_date") == ph.get("session_date")
    out = {"status": "OK", "reason": None, **PHASE, "at": now.astimezone(E.SGT).strftime("%a %d %b %H:%M SGT"), "at_iso": _iso(now),
           "session_date": ph.get("session_date"), "monitor_phase": ph.get("phase"), "session": ses, "fund": fund,
           "fees": sched, "spread_default": cfg["spread"]["default_usd"], "spread_note": cfg["spread"]["note"],
           "entry": {k: cfg["entry"][k] for k in ("review_seconds", "price_jump_fraction", "double_click_seconds", "monitor_price_age_minutes", "limit_max_pct")},
           "trim_pcts": cfg["manage"]["trim_pcts"], "risk_cfg": cfg["risk"], "limits": cfg["reminders"],
           "rule_set": {"key": cfg["rule_set"], **cfg["rule_sets"][cfg["rule_set"]]}, "honest": HONEST}
    loud = []
    if fund["status"] != "OK":
        loud.append(fund["reason"])
    if not ses.get("calendar_ok", True):
        loud.append(ses["reason"])
    # ---- the paper book (the pretend broker's book)
    trades = list((paper_doc or {}).get("trades") or [])
    if paper_doc is None or paper_info.get("status") not in ("OK", None):
        loud.append(f"the paper book: {paper_info.get('reason') or 'not read'}")
    out["trades"], out["doc_updated_at_iso"] = trades, (paper_doc or {}).get("updated_at_iso")
    held = {x.get("id"): x for x in (held_book or {}).get("names") or []}
    by_tk: dict = {}
    for t in trades:
        if t.get("status", "open") == "open" and t.get("ticker") and not t.get("trim_of"):
            by_tk.setdefault(str(t["ticker"]).upper(), []).append(t)
    rows = []
    adr = dict(adr or {})
    for tk, d in (daily or {}).items():
        a = E.adr_pct(d, cfg["adr_days"])
        if a is not None and d:
            adr[tk] = {"pct": a, "as_of": d[-1]["d"]}
    for tk, lots in by_tk.items():
        q = quotes.get(tk) or {}
        h = held.get(lots[0].get("id")) or {}
        try:
            row = E.position_row(tk, lots, q.get("price"), {"account": acct, "one_r": r1, "sched": sched, "spread": 0.0, "price_at_iso": q.get("at_iso"),
                                                             "prev_close": q.get("prev_close"), "sessions_held": h.get("sessions_held")})
        except Exception as exc:  # noqa: BLE001
            loud.append(f"{tk} could not be read as a position ({type(exc).__name__}: {exc})")
            continue
        closes = [b["c"] for b in (daily or {}).get(tk) or [] if b.get("c") is not None]
        rs = cfg["rule_sets"][cfg["rule_set"]]
        e9 = E.ema(closes, rs["trail_ema_days"]) if rs.get("trail_ema_days") else None
        row["suggestion"] = E.suggestion(cfg, row, h.get("trail"), e9, closes[-1] if closes else None)
        row.update({"price_from": q.get("from"), "price_reason": None if q.get("price") is not None else f"no price for {tk} at this check",
                    "state": h.get("state"), "stop_state": h.get("stop_state"), "stop_on": lots[0].get("stop_on") or "trade",
                    "stop_sources": [t.get("stop_source") for t in lots], "from": lots[0].get("from"), "adr_pct": (adr.get(tk) or {}).get("pct")})
        rows.append(row)
    rows.sort(key=lambda r: r["ticker"])
    # the engine reads every Cockpit trade again (paperbook.check_trade): one it refuses is named on its position, loudly
    out["checks"] = PB.check_book(paper_doc, r1, sched)
    for r in rows:
        r["engine_refuses"] = [c["reason"] for c in out["checks"] if str(c["ticker"]).upper() == r["ticker"]]
    out["positions"] = rows
    out["totals"] = E.totals(rows, acct, r1)
    out["reminders"] = E.reminders(trades, rows, ph.get("session_date"), P.entry_session, cfg["reminders"])
    cr = E.closed_r(trades)
    out["risk"] = E.risk_mode([x["r"] for x in cr], r1, cfg["risk"])
    cum, pts = 0.0, []
    for x in cr:
        if x["r"] is not None:
            cum += x["r"]
            pts.append({**x, "cum": E.rnd(cum, 2)})
    out["curve"] = {"points": pts, "average": out["risk"]["average"], "of": out["risk"]["points"],
                    "no_r": [f"{x['ticker']} ({x['id']})" for x in cr if x["r"] is None],
                    "rule": "One point per closed paper trade, oldest first: its realised dollars (trims counted in) over its own original risk, added up. "
                            "The dashed line is the average of the last 10 points; the risk per trade is normal at or above it and reduced under it, or with fewer than 10 closed trades."}
    t = out["totals"]
    out["tiles"] = {"trades_today": out["reminders"]["trades_today"], "max_trades_per_day": cfg["reminders"]["max_trades_per_day"],
                    "at_risk": out["reminders"]["at_risk"], "max_at_risk": cfg["reminders"]["max_at_risk"],
                    "risk_mode": out["risk"]["mode"], "risk_budget": out["risk"]["budget"], "risk_why": out["risk"]["why"], "one_r": r1,
                    "account": acct, "account_basis": fund.get("account_basis"), "exposure_pct": t["exposure_pct"], "exposure_usd": t["exposure_usd"],
                    "open_risk_usd": t["open_risk_usd"], "open_risk_r": t["open_risk_r"], "open_risk_pct": t["open_risk_pct"], "no_limit": t["no_limit"],
                    "worst_case_usd": t["at_stop_usd"], "worst_case_pct": t["at_stop_pct"], "missing": t["missing"]}
    # ---- pending orders: the paper stops
    pend = []
    for r in rows:
        for lot in by_tk[r["ticker"]]:
            if lot.get("stop") in (None, ""):
                continue
            st, en = float(lot["stop"]), float(lot["entry"])
            sh = float(lot.get("stop_shares") if lot.get("stop_shares") is not None else lot["shares"])
            pnl = (st - en) * sh
            pend.append({"ticker": r["ticker"], "trade_id": lot.get("id"), "order": "Stop loss", "action": "Sell", "shares": sh, "price": st,
                         "acts_on": "a close under it" if lot.get("stop_on") == "close" else "a trade under it",
                         "if_filled": "a gain: the stop is above your entry" if pnl > 0 else "a loss: the stop is under your entry" if pnl < 0 else "about even",
                         "pnl_if_filled_usd": E.rnd(pnl), "from_price_pct": E.rnd((st / r["price"] - 1) * 100, 1) if r.get("price") else None,
                         "placed_in": "Cockpit" if lot.get("cockpit") else "Paper book", "source": lot.get("stop_source"), "hit": r.get("stop_state") in ("HIT", "HIT_CLOSE")})
    out["pending"] = pend
    # ---- the focus list
    go_of: dict = {}
    for x in ((signals or {}).get("items") or []):
        if x.get("go") and (signals or {}).get("session_date") == ph.get("session_date"):
            go_of.setdefault(x["ticker"], []).append({"id": x["id"], "tactic": x.get("tactic"), "level": x.get("level"), "level_name": x.get("level_name"),
                                                      "price": x.get("price"), "stop": x.get("stop"), "at": x.get("at"), "bar_end_iso": x.get("bar_end_iso"), "text": x.get("text"),
                                                      "stop_hit_iso": _stop_hit(x, (bars or {}).get(x["ticker"]))})
    pm_prev = ((prev or {}).get("premarket_levels") or {}) if same else {}
    pm_now = {tk: _pm_range(b) for tk, b in (pre_bars or {}).items() if b}
    pm_all = {**pm_prev, **{k: v for k, v in pm_now.items() if v}}
    out["premarket_levels"] = pm_all

    def src(tk, prev_close=None, close=None):
        q = quotes.get(tk) or {}
        a = adr.get(tk) or {}
        if close is None and a.get("prev_close") is not None:      # no bar and no quote (the market is shut): the last finished close, dated
            close = {"price": a["prev_close"], "date": a.get("as_of")}
        return {"bars": (bars or {}).get(tk), "pre": (pre_bars or {}).get(tk), "pm": pm_all.get(tk), "adr": adr.get(tk),
                "quote": q if q.get("price") is not None else None, "close": close,
                "prev_close": prev_close if prev_close is not None else (q.get("prev_close") or (adr.get(tk) or {}).get("prev_close"))}

    groups, seen = [], set()
    facts = facts or {}
    entry_of = {n["ticker"]: n for n in (el or {}).get("names") or []}
    tracked = {x.get("t") for x in (shortlist or {}).get("items") or []}
    sec_rows = (((weather or {}).get("sectors") or {}).get("rows")) or []
    live_sec = {x.get("etf"): x for x in sec_rows}

    def tags(tk, held_from=None):
        t = _tags(tk, entry_of.get(tk), facts.get(tk), tk in tracked, held_from)
        m = money_of(tk, money, live_sec)
        t["sector"] = t["sector"] or SECTOR_WORDS.get(m["sector"], m["sector"])
        return {**t, "money": m}

    def on_list(tk):
        """A name you hold that is on tonight's list too: its set-up, so the position shows the same case the list makes."""
        s = (entry_of.get(tk) or {}).get("setup") or {}
        return {"setup": s.get("name"), "setup_status": s.get("status")} if s.get("name") else {}
    fstat, fwhy = "OK", None
    if el is None:
        fstat, fwhy = "MISSING", f"tonight's Execution List is not on the desk ({el_why or 'not built'}): the focus list shows only what you hold, the index funds and your shortlist"
    else:
        by_setup: dict = {}
        for n in el.get("names") or []:
            if n.get("held") or n["ticker"] in by_tk:
                continue
            by_setup.setdefault((n.get("setup") or {}).get("name") or "Set-up", []).append(n)
        for name, ns in by_setup.items():
            pick = name == "Committee pick"   # PM, 21 Dec 2026: "Bring in committees advance picks": on the list on the committee's word, its own group here
            g = {"key": "list", "label": name, "names": [],
                 "note": (f"tonight's Execution List (the {el.get('session')} close): advanced by the committee, not on the list by his rules" if pick
                          else f"tonight's Execution List (the {el.get('session')} close)")}
            for n in ns:
                seen.add(n["ticker"])
                g["names"].append(focus_name(n["ticker"], ses, now, src(n["ticker"], n.get("yc"), {"price": n.get("close"), "date": el.get("session")}),
                                             {"name": n.get("name"), **tags(n["ticker"]), "setup": (n.get("setup") or {}).get("name"), "setup_status": (n.get("setup") or {}).get("status"),
                                              "tactics": n.get("tactics"), "buy": n.get("buy"), "levels": _levels(n), "range": n.get("range"), "go": go_of.get(n["ticker"]) or [],
                                              **({"source": n.get("source"), "committee": (n.get("committee_pick") or {}).get("text"), "no_level": n.get("no_level")} if "source" in n else {})}))
            groups.append(g)
    hold = {"key": "held", "label": "You hold", "note": "the paper book, then the journal's real positions (read only)", "names": []}
    for tk, lots in sorted(by_tk.items()):
        seen.add(tk)
        hold["names"].append(focus_name(tk, ses, now, src(tk), {"name": (entry_of.get(tk) or facts.get(tk) or {}).get("name"), **tags(tk, "Paper book"), **on_list(tk), "held": {"book": "paper", "shares": sum(float(x["shares"]) for x in lots)}, "levels": [], "go": []}))
    for p in real_positions or []:
        tk = p.get("ticker")
        if tk and tk not in seen:
            seen.add(tk)
            hold["names"].append(focus_name(tk, ses, now, src(tk), {"name": (entry_of.get(tk) or facts.get(tk) or {}).get("name"), **tags(tk, "Trade journal"), **on_list(tk), "held": {"book": "real", "shares": p.get("shares")}, "levels": [], "go": []}))
    if hold["names"]:
        groups.append(hold)
    idx = {"key": "index", "label": "Index funds", "note": "the market today", "names": []}
    for tk in cfg["focus"]["index_funds"]:
        seen.add(tk)
        idx["names"].append(focus_name(tk, ses, now, src(tk), {"levels": [], "go": []}))
    groups.append(idx)
    sl = [x for x in ((shortlist or {}).get("items") or []) if x.get("t") and x["t"] not in seen]
    if sl:
        groups.append({"key": "tracking", "label": "Tracking (your shortlist)", "note": cfg["focus"]["tracking_note"],
                       "names": [{"ticker": x["t"], "name": x.get("name"), **tags(x["t"]), "price": None, "price_at_iso": None, "price_from": None, "price_reason": "tracking: not priced by the 5-minute read",
                                  "prev_close": None, "change_pct": None, "adr_pct": None, "stops": [], "levels": [], "go": [], "tracking": True} for x in sl]})
    elif shortlist is None:
        groups.append({"key": "tracking", "label": "Tracking (your shortlist)", "note": "the shortlist file is not on the desk at this check", "names": []})
    out["money"] = money_strip(money, sec_rows, groups)
    if out["money"]["status"] != "OK":
        loud.append(f"Where the money is: {out['money']['reason']}")
    # one thread per position: the case it was bought on (kept on the trade), beside the same reads today
    held_row = {n["ticker"]: n for n in hold["names"]}
    for r in rows:
        n = held_row.get(r["ticker"]) or {}
        r["thread"] = {"entry": next((x["thread"] for x in by_tk[r["ticker"]] if x.get("thread")), None),
                       "now": {"money": n.get("money"), "vote": n.get("vote"), "setup": n.get("setup")}}
    missing = [n["ticker"] for g in groups if g["key"] != "tracking" for n in g["names"] if n.get("price") is None]
    if missing:
        fstat = "PARTIAL" if fstat == "OK" else fstat
        fwhy = "; ".join(x for x in (fwhy, f"no price at this check for {', '.join(missing)}") if x)
    out["focus"] = {"status": fstat, "reason": fwhy, "groups": groups, "count": sum(len(g["names"]) for g in groups), "priced": sum(1 for g in groups for n in g["names"] if n.get("price") is not None)}
    if fwhy:
        loud.append(fwhy)
    # ---- the market weather table: the last close against now (weather_table.py)
    out["market"] = weather or {"status": "MISSING", "reason": "the market weather was not handed to the Cockpit at this check", "rows": []}
    if weather and weather.get("status") == "MISSING":
        loud.append(f"the market weather table: {out['market'].get('reason')}")
    # ---- activity: the session's pushes and every paper-book event
    act = [{"at_iso": x.get("at"), "kind": {"go": "GO", "held_book": "Held book", "premarket": "Premarket", "alarm": "ALARM", "correction": "Correction"}.get(x.get("kind"), x.get("kind")), "text": x.get("text")}
           for x in ((pushes or {}).get("items") or [])]
    for e in (paper_doc or {}).get("cockpit_log") or []:
        act.append({"at_iso": e.get("at_iso"), "kind": "Cockpit", "text": e.get("text")})
    logged = {e.get("trade_id") for e in (paper_doc or {}).get("cockpit_log") or []}
    for tr in trades:
        if tr.get("trim_of") or tr.get("id") in logged:
            continue
        if tr.get("entered_at_iso"):
            act.append({"at_iso": tr["entered_at_iso"], "kind": "Paper book", "text": f"Paper trade: {tr.get('shares')} {tr.get('ticker')} at {float(tr['entry']):.2f}"
                                                                                       + (f", stop {float(tr['stop']):.2f}" if tr.get("stop") not in (None, "") else ", no stop") + "."})
        if tr.get("status") == "closed" and tr.get("exit_at_iso"):
            act.append({"at_iso": tr["exit_at_iso"], "kind": "Paper book", "text": f"Closed: {tr.get('ticker')} at {float(tr['exit']):.2f}" + (f" ({tr['exit_reason']})" if tr.get("exit_reason") else "") + "."})

    def key(x):
        try:
            return datetime.fromisoformat(str(x.get("at_iso")).replace("Z", "+00:00")).timestamp()
        except (TypeError, ValueError):
            return 0.0
    act.sort(key=key, reverse=True)
    out["activity"] = act
    out["real_not_counted"] = sorted({p.get("ticker") for p in real_positions or [] if p.get("ticker")})
    out["adr"] = {"session_date": ph.get("session_date"), "by": adr}
    if loud:
        out["status"] = "MISSING" if fund["status"] == "MISSING" or paper_doc is None else "PARTIAL"
        out["reason"] = "; ".join(str(x) for x in loud if x)
    out["headline"] = headline(out)
    return out


def headline(b: dict) -> str:
    """Answer first, one sentence."""
    rk, t, rem = b["risk"], b["totals"], b["reminders"]
    n = t["positions"]
    if not b["fund"].get("one_r"):
        return "The cockpit cannot size: " + (b["fund"].get("reason") or "the 1R is not read") + "."
    s = (f"The engine refuses {len(b['checks'])} paper trade{'' if len(b['checks']) == 1 else 's'}: {b['checks'][0]['reason']} " if b.get("checks") else "")
    s += f"Risk per trade is ${rk['budget']:,.0f} ({rk['mode']}: {rk['why']}). "
    s += f"{n} paper position{'' if n == 1 else 's'} open"
    if n:
        s += ", open risk " + ("with no limit (a position has no stop)" if t["no_limit"] else f"${t['open_risk_usd']:,.0f} ({t['open_risk_r']:.2f}R)")
        s += ("; open profit not totalled, no price for " + ", ".join(t["missing"])) if t["missing"] else f"; open profit ${t['open_pnl_usd']:+,.0f}"
    s += f". {rem['trades_today']} of {rem['max_trades_per_day']} trades today, {rem['at_risk']} of {rem['max_at_risk']} still at risk."
    return s
