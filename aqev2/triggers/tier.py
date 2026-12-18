"""The tile rule in Python: GO / READY / BROKEN / waiting for one stock, from its levels and their states.

The desk page runs the SAME rule in JavaScript (`trStock` in dist/index.html); `tests/ui_parity.js` feeds both the same book and status and compares the
words, levels, stops and reasons name by name, so they cannot drift apart. The monitor uses this copy to remember WHEN each name changed tier and WHY
(`names[ticker].changes` in triggers_status.json), because only the monitor sees every check.

Defaults the monitor assumes (it has no access to the PM's switches): every module on except the Adhoc insights, every stock covered, no level muted.

Every rule here carries its row in aqev2/triggers/FUNNEL.md (the written funnel). "Desk default, no PM ruling" = a number an agent set that the PM
has not ruled on: it keeps its behaviour until he does. The stop's distance is REPORTED, never a gate (row 16). Each name's one funnel line
(stages.funnel_read) names the one stage that stopped it.
"""
from __future__ import annotations

import math

import check
import stages as SG

# FUNNEL.md row 16: there is NO cap on the stop's distance. The 8% limit that stood here carried a PM label, but the PM never set it
# (18 Dec 22:56: "I never recalled 8% rule"; 14 Dec: "I don't agree to hard caps"). The trigger reports the stop and its distance instead.
STRETCH_LIMIT = 4.0     # PB 979 (his rule): 4+ daily ranges above the EMA 50, read at the entry (coordinator 19 Dec)
EXTENDED_PCT = 3.0      # FUNNEL.md row 17: desk default, no PM ruling (kept by "keep the holds", 18 Dec): percent past the buy level = extended
BEARISH_CALLS = ("MILDLY BEARISH", "BEARISH")   # FUNNEL.md row 20: said as context on a pullback buy; never a hold since the PM ruled 19 Dec ("Drop weather as block")
DEFAULT_ON = {"Daily Scan", "TrendScan", "Entry Scanner", "AIC", "Weather", "Market read", "Desk standard levels"}
STD = "Desk standard levels"   # the desk's three levels on a ticked name no module gives a level (PM, 7 Dec); on whenever the stock modules are
STOP_PREF = ("Entry Scanner", "Daily Scan")   # which wrong-if level is the stop when the set-up names none (a choice of level, not a gate)
# FUNNEL.md row 21 ("firm source": a scanner or an advancing voice must name the level) is REMOVED: row 6 (a named set-up) covers it exactly.
RECLAIM_PACE = 1.0      # FUNNEL.md row 25 (re-arm on reclaim, PM merge of #226): the number is a desk default, no PM ruling
RECLAIM_DAYS = 14       # FUNNEL.md row 25: desk default, no PM ruling: a break is remembered this many calendar days (about 10 sessions)


def tag(src: str) -> str:
    for k in ("Entry Scanner", "Daily Scan", "AIC", "TrendScan", "Market read", STD):
        if src.startswith(k):
            return k
    return "Adhoc insights"


def fixed1(x) -> str:
    """x to one decimal exactly as the page's toFixed(1) does (a tie on the exact binary value goes up), so a tile and its tier never differ by 0.1."""
    from decimal import ROUND_HALF_UP, Decimal
    return str(Decimal(x).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))   # (toFixed works on the size and puts the sign back)


def jsn(x) -> str:
    """A number as the page's JavaScript writes it in a template string (1.0 -> "1", 2.3 -> "2.3"), so a reason reads the same on both sides."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)


def num(x, d: int = 2) -> str:
    return "–" if x is None else f"{x:,.{d}f}"


def watched(t: dict, it: dict) -> bool:
    """Is this level being watched? (the same test as trWatch, with the monitor's defaults)"""
    if t["kind"] in ("manual", "static") or t.get("unwatched"):   # (unwatched: an Undercut and rally set-up outside a strong sector: FUNNEL.md row 27, part of row 5)
        return False
    if t.get("scope") != "market" and it.get("state") == "EXPIRED":   # (the page drops expired stock levels, not the macro lines)
        return False
    return any(tag(s) in DEFAULT_ON for s in t["sources"])


def macro_contradicts(book_triggers: list, items: dict) -> str | None:
    """FUNNEL.md row 23: desk default, no PM ruling (the hold is kept). A long is contradicted only when a met house-view line moves the macro
    read BEARISH (`against_longs`, sources.against_longs). -> the hold's words (what contradicts what), or None. Mirrors the page's trMacroHold."""
    return next((t["against_longs"] for t in book_triggers if t.get("cls") == "macro" and t.get("against_longs")
                 and (items.get(t["id"]) or {}).get("state") == "MET" and watched(t, items.get(t["id"]) or {})), None)


def lane_block(s: dict) -> list:
    """Why a name on the Open rebounds lane may not be GO (FUNNEL.md row 26: desk default, no PM ruling): the committee is on HOLD or SKIP, or the scan's odds lean down
    (its chance of -10% is at least its chance of +15%). [] = nothing holds it back. The page's switch "Rebound names need the committee and the odds"."""
    if not (s.get("exempt") or {}).get("rebound"):
        return []
    out = []
    a = s.get("aic") or {}
    if a.get("verdict") in ("HOLD", "SKIP", "PASS"):
        n = (a.get("counts") or {}).get("ADVANCE")
        out.append(f"committee {'on hold' if a['verdict'] == 'HOLD' else 'skipped it'}" + (f" ({n} of {a.get('voters') or 7} advance)" if n is not None else ""))
    o = (s.get("evidence") or {}).get("odds") or {}
    if o.get("rise15") is not None and o.get("drop10") is not None and o["drop10"] >= o["rise15"]:
        out.append(f"odds lean down ({o['rise15']}% chance of +15% against {o['drop10']}% of -10%)")
    return out


_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def day_short(iso) -> str:
    """2026-12-03 -> 3 Dec (the page's trDayS)."""
    return f"{int(iso[8:10])} {_MON[int(iso[5:7]) - 1]}" if iso and len(iso) >= 10 else (iso or "")


def _pct1(v) -> str:
    return ("+" if v > 0 else "\u2212" if v < 0 else "") + f"{math.floor(abs(v) * 10 + 0.5) / 10:.1f}%"   # (rounded the way the page rounds)


def open_line(t: dict, it: dict) -> str:
    """The open check in words. It is a skip filter only: never a buy signal (PM, 4 Dec)."""
    g = it.get("gap_pct")
    if it.get("state") == "SKIPPED":
        return f"opened {_pct1(g) if g is not None else 'too far'} over the prior close (2% or more): skipped for the day"
    if it.get("state") == "OPEN_OK":
        line = f"opened {_pct1(g)} (not skipped)" if g is not None else "opened under the skip line (not skipped)"
        if it.get("vs_open_pct") is not None and it.get("open"):
            line += f"; now {_pct1(it['vs_open_pct'])} vs today's open {num(it['open'])}"
        return line
    return f"skip if it opens over {num(t['level'])}"


def gate_hold(s: dict) -> str | None:
    """The gate on a ticked or armed name (FUNNEL.md row 5: PM, 4 Dec: "Actually I respect the relative strength a lot"): watched on its own module's levels, but GO is held
    while it does not pass the gate (strong group or leading theme, AND RS leader), and the tile says so. Exempt: ADVANCE, the open rebounds, UnR in a
    strong sector. Mirrors trGateHold (every gate switch on, as the monitor assumes).
    FUNNEL.md row 5 (Money stage): the gate is kept; the RS cut-off 80 is a desk default, no PM ruling."""
    e = s.get("exempt") or {}
    if e.get("advance") or e.get("rebound") or e.get("unr"):
        return None
    g = s.get("gate") or {}
    out = []
    if not (g.get("group") or g.get("theme")):
        out.append("not in a strong group or a leading theme")
    if not g.get("rs"):
        out.append("not an RS leader" + (f" (RS {math.floor(g['rs_rank'] * 100 + 0.5)} of 100; the gate needs 80)" if g.get("rs_rank") is not None else ""))
    return "the gate holds GO: " + " and ".join(out) if out else None


def static_holds(s: dict, trs: list, call: str | None = None, book_ids=frozenset(), all_cand: bool = False, unr_strong: set | None = None) -> list:
    """The holds a cross of the name's set-up buy point would meet that are known at the close (19 Dec: "able to GO" must mean a cross WOULD be
    a GO). The same tests stock_state applies at the cross, each tagged with its funnel stage: [[stage, text]].
      money    the RS gate on a ticked or armed name's own levels (FUNNEL.md row 5: the gate kept; the cut-off 80 a desk default, no PM ruling);
               it applies when every set-up level is a candidate level (all_cand: an armed copy) and not one of the book's own (book_ids);
               an Undercut and rally set-up outside a strong sector is not watched (row 27, part of row 5), so a name whose only set-ups are
               Undercut and rally is held there unless it is in unr_strong (the Entry Scanner's strong-sector list; None = not read)
      set-up   the scanner's own block (blocked_by)
      trigger  the Entry Scanner's stop over its daily-range limit (row 22, his PB 985 rule, kept as it stands); the open-rebound lane's committee
               and odds (row 26). (Row 20, a pullback buy while the Market read is called bearish, is context only since 19 Dec.)
    The live checks (extended past the level, the do-not-chase line, the macro read, the live sector rank) are read only at the cross."""
    f = s.get("funnel") or {}
    su = f.get("setups") or {}
    if not su:
        return []
    by = {t["id"]: t for t in trs}
    sut = [by[i] for i in su if i in by]
    out = []
    if sut and all((all_cand or t.get("cand")) and t["id"] not in book_ids for t in sut):
        gh = gate_hold(s)
        if gh:
            out.append(["money", gh])
    if unr_strong is not None and sut and all(t.get("setup_family") == "unr" for t in sut) and s.get("ticker") not in unr_strong:
        out.append(["money", "Undercut and rally set-up not in a strong sector: not watched (FUNNEL.md row 27)"])
    bl = [b for b in s.get("blocked_by") or [] if not SG.is_weather_hold(b.get("text"))]   # the Weather never blocks (PM ruled 19 Dec)
    if bl:
        txt = bl[0]["text"]
        txt = txt[len("Entry Scanner: "):] if txt.startswith("Entry Scanner: ") else txt
        out.append(["setup", "blocked: " + (txt[:-1] if txt.endswith(".") else txt)])
    ent = s.get("entry")
    if ent and ent.get("stop_ok") is False:
        out.append(["trigger", f"stop is {jsn(ent.get('stop_atr'))} daily ranges away, over the {jsn(ent.get('stop_limit'))} limit"])
    sr = s.get("stretch_ref") or {}
    lv_ = [t["level"] for t in sut if t.get("role") == "acts" and t.get("level") and not t["kind"].endswith("below")]
    if sr.get("range") and lv_:   # a cross can come no lower than its buy level: stretched there, every cross is held (PB 979, read at the entry)
        st_ = (min(lv_) - sr["ema50"]) / sr["range"]
        if st_ >= STRETCH_LIMIT:
            out.append(["trigger", f"a cross at {num(min(lv_))} would be {st_:.1f} daily ranges above the EMA 50 (limit 4, PB 979)"])
    lb = lane_block(s)
    if lb:
        out.append(["trigger", "; ".join(lb)])
    # a watched wrong-if level the last close is already under: the first live check reads the name Invalidated (a met wrong-if level comes
    # before any GO in stock_state and stays met through the session) unless it opens above the level
    # (a close-based wrong-if level already live at that close is met at the settle and stays broken until a reclaim)
    c0, cd = (s.get("ref") or {}).get("close"), (s.get("ref") or {}).get("close_date") or ""
    bw = sorted((t for t in trs if t.get("role") == "wrong" and t.get("level") is not None and c0 is not None and c0 < t["level"] and watched(t, {})
                 and (t.get("kind") == "price_below" or (t.get("kind") == "close_below" and (t.get("active_from") or "") <= cd))),
                key=lambda t: -t["level"])
    if bw:
        t = bw[0]
        out.append(["trigger", (f"it closed {num(c0)}, under its wrong-if level {num(t['level'])} ({tag(t['sources'][0])}): broken at the close, "
                                "watched again only on a reclaim") if t["kind"] == "close_below" else
                    (f"its wrong-if level {num(t['level'])} ({tag(t['sources'][0])}) is above the last close {num(c0)}: "
                     "the first live check reads it broken unless it opens above that level")])
    # (row 20, the market called bearish holding a pullback buy, is context only since the PM ruled 19 Dec: "Drop weather as block")
    return out


def close_read(s: dict, trs: list, call: str | None = None, book_ids=frozenset(), all_cand: bool = False, wx: dict | None = None,
               unr_strong: set | None = None) -> dict | None:
    """THE close read of a name (19 Dec): its funnel at the close plus the holds a cross would meet; `stopped_at` (stages.stopped_at) is the ONE
    stopping stage the book, the arm (watch.py) and the monitor (stages.funnel_read) all name; `can_go` = a cross of its set-up would be GO."""
    f = s.get("funnel")
    if not f:
        return None
    f["holds"] = static_holds(s, trs, call, book_ids, all_cand, unr_strong)
    f["stopped_at"] = SG.stopped_at(f)
    f["can_go"] = f["stopped_at"] is None
    if wx is not None:
        f["read"] = SG.funnel_read(s, None, {"weather": wx})
    return f


def stock_state(s: dict, rows: list, items: dict, mac: bool, live: bool = True, vol: dict | None = None, lane_gate: bool = True, call: str | None = None,
                reclaim: dict | None = None, gate: dict | None = None) -> dict:
    """-> {cls, rank, word, reason, lvl, kind, stop, px, d, until, checks, pace, gate_hold}. Mirrors trStock line by line.
    call = the Market read's current call (BEARISH ... BULLISH): said on a pullback buy as context, never a hold (FUNNEL.md row 20; PM ruled 19 Dec: "Drop weather as block").
    reclaim = the monitor's active reclaim for this name (names[tk].reclaim, today's session): a wrong-if level at or under the reclaimed level no
    longer marks the name broken, and a name with nothing else to show is READY "Reclaimed" with the reason (PM, 17 Dec).
    gate = the funnel's live read (stages.gate_ctx; the monitor's `gate` block): with it, a GO needs the whole funnel (PM, 18 Dec): a named set-up crossing
    its own buy point, its group leading, no committee skip majority, fresh data; a cross that fails reads WATCH (no set-up, or a stage failed) or
    TESTING (a set-up crossing held by a live check). None = an old caller with no funnel (the tests of the older rules)."""
    rc = reclaim if (reclaim or {}).get("active") else None
    r = _stock_state(s, rows, items, mac, live, vol, lane_gate, call, rc, gate)
    if rc:
        if (r["cls"] in ("grey", "off", "amber") and r["word"] not in ("Skipped", "Entry test not met")):   # (it would sit in "waiting", off the board)
            r = {"cls": "near", "rank": 2, "word": "Reclaimed", "reason": rc["text"] + (f"; also {r['reason']}" if r["cls"] == "amber" else ""), "d": None, "lvl": rc["level"],
                 "kind": rc.get("kind"), "px": rc.get("price"), "until": None, "open_only": r.get("open_only", False)}
        else:
            r["reclaimed"] = rc["text"]
            if r.get("checks") is not None:
                r["checks"]["reclaimed"] = {"ok": True, "text": rc["text"]}
    r["pace"] = check.pace_text(vol)
    if gate is not None and r["cls"] != "green" and r.get("word") not in ("Watch", "Testing"):
        f = s.get("funnel")
        r["funnel_note"] = ("watch only: " + SG.why_of(f)) if f and not f.get("can_go", f.get("armed")) else None if f else "watch only: the funnel was not read for this name"
    r["gate_hold"] = gate_hold(s) if any(t.get("cand") and t["role"] == "acts" and watched(t, items.get(t["id"]) or {}) for t in rows) else None
    if gate is not None or r.get("stage_lines") is not None:   # ONE LINE PER NAME (FUNNEL.md: consistency): the five stages, the one that stopped it
        r["funnel_read"] = SG.funnel_read(s, r, gate)
    return r


def active_reclaim(rec: dict | None, session_date: str | None) -> dict | None:
    """The name's reclaim if it is active in this session (the page's trReclaimOf)."""
    rc = (rec or {}).get("reclaim") or {}
    return rc if rc.get("active") and rc.get("session_date") == session_date else None


def _day_word(iso: str | None) -> str:
    return day_short(iso) if iso else "an earlier session"


def reclaim_read(broke: dict | None, prev_rc: dict | None, vol: dict | None, phase: str, session_date: str, checked: str, no_price: bool = False) -> dict | None:
    """RE-ARM ON RECLAIM (PM, 17 Dec: CRWD, DDOG and RBRK were marked broken at the 16 Dec close and then ran; a broken name was never watched again).
    A name broken on an EARLIER session goes back on watch, as "Reclaimed", when
      - during the session: the price is back above the level it broke, the stock is up on the day (above yesterday's close), and its volume is at or
        above its normal pace for the time of day (RECLAIM_PACE x the 30-day average, prorated); once reclaimed it stays reclaimed for the session while
        the price stays above the level (a fall back under it is broken again, said in words); or
      - a later session closes back above the level (no volume test): the break is cleared for good (`clear`), the level is live again.
    broke = names[tk].broke {level, kind, session_date, at}; prev_rc = the reclaim from the last check; vol = the monitor's {price, prev_close, pace, phase}.
    -> {active, how, level, kind, session_date, broke_on, price, text, since, clear} or None (nothing to read)."""
    if not broke or not broke.get("session_date") or broke["session_date"] >= session_date or no_price:
        return None
    v = vol or {}
    px, pc, pace = v.get("price"), v.get("prev_close"), v.get("pace")
    if px is None:
        return None
    lvl = float(broke["level"])
    what = "the stop it traded under" if broke.get("kind") == "price_below" else "the wrong-if level it closed under"
    base = {"level": lvl, "kind": broke.get("kind"), "session_date": session_date, "broke_on": broke["session_date"], "price": px}
    held = prev_rc if (prev_rc or {}).get("active") and prev_rc.get("session_date") == session_date else None
    if phase != "open":   # the session's close decides, no volume test
        if px > lvl:
            return {**base, "active": True, "how": "close", "clear": True, "since": checked,
                    "text": f"closed back above {num(lvl)} ({num(px)}), {what} on {_day_word(broke['session_date'])}: back on watch"}
        return {**base, "active": False, "how": None, "text": f"closed under {num(lvl)} again ({num(px)}): still broken since {_day_word(broke['session_date'])}"}
    chg = (px / pc - 1) * 100 if pc else None
    if px <= lvl:
        lost = f"lost the reclaim: back under {num(lvl)} at {checked}, now {num(px)}" if held else f"still under {num(lvl)}, {what} on {_day_word(broke['session_date'])}: now {num(px)}"
        return {**base, "active": False, "how": None, "text": lost}
    if held:
        return {**held, "price": px}
    miss = []
    if chg is None:
        miss.append("yesterday's close is not in the quote")
    elif chg <= 0:
        miss.append(f"it is down on the day ({_pct1(chg)})")
    if pace is None:
        miss.append("volume not readable yet")
    elif pace < RECLAIM_PACE:
        miss.append(f"volume {pace:.2f}× its normal pace (it needs {check.x1(RECLAIM_PACE)}×)")
    if miss:
        return {**base, "active": False, "how": None,
                "text": f"back above {num(lvl)} ({num(px)}) but not with strength yet: " + " and ".join(miss) + "; a close above it re-arms it"}
    return {**base, "active": True, "how": "live", "since": checked,
            "text": f"reclaimed {num(lvl)}, {what} on {_day_word(broke['session_date'])}: now {num(px)}, {_pct1(chg)} on the day, volume {check.x1(pace)}× its normal pace "
                    f"for this time of day (first seen {checked})"}


def thru_now(t: dict, it: dict) -> bool:
    """Is the price through this buy level RIGHT NOW? (PM, 4 Dec: "breakouts need watching": a live trade through the level is GO the moment it happens;
    GO is intraday (FUNNEL.md row 14); the close is not a condition. A level met earlier but with the price back under it is not through now.)"""
    if it.get("state") == "PARTIAL" and not it.get("gated"):
        pass   # a "volume short" reading from an older monitor: volume never holds a cross (FUNNEL.md row 15: PM, 18 Dec 00:19, "Just report the volume")
    elif it.get("state") not in ("MET", "AWAITING_CLOSE"):
        return False
    px, lv = it.get("price"), t.get("level")
    if px is None or lv is None:
        return it.get("state") == "MET"
    return px > lv if (t["kind"].endswith("above") or it.get("undercut")) else px < lv   # a pullback level is through on the bounce back above it (PM, 11 Dec)


def _reclaimed(t: dict, rc: dict | None) -> bool:
    """A wrong-if level at or under the reclaimed level no longer marks the name broken (PM, 17 Dec)."""
    return bool(rc) and t.get("level") is not None and float(t["level"]) <= float(rc["level"]) + 0.005


def _stock_state(s, rows, items, mac, live, vol, lane_gate, call=None, rc=None, gate=None):
    W = [(t, items.get(t["id"]) or {"state": "NO_QUOTE", "label": "No price: not checked"}) for t in rows]
    on = [(t, it) for t, it in W if watched(t, it)]
    if not on:
        return {"cls": "off", "rank": 5, "word": "Not watched", "reason": (rows[0].get("unwatched") if rows else None) or "no level in any source", "acts": 0}
    OG = [(t, it) for t, it in on if t["kind"] == "open_gap"]          # the open check: a skip filter, never a buy level
    A = [(t, it) for t, it in on if t["role"] == "acts" and t["kind"] != "open_gap"]
    inv = [(t, it) for t, it in on if t["role"] == "wrong" and it["state"] == "MET" and not _reclaimed(t, rc)]
    metA = [(t, it) for t, it in A if thru_now(t, it)]
    back = [(t, it) for t, it in A if (it["state"] in ("MET", "AWAITING_CLOSE") and not thru_now(t, it)) or it.get("was_thru")]
    chase = [(t, it) for t, it in on if t["role"] == "block" and it["state"] == "MET"]
    near = [(t, it) for t, it in A if it["state"] == "NEAR"]
    pa = [(t, it) for t, it in A if it["state"] == "PARTIAL" and it.get("gated")]
    und = [(t, it) for t, it in A if it["state"] == "UNDERCUT"]
    already = [(t, it) for t, it in A if it["state"] == "ALREADY_THROUGH"]
    never = [(t, it) for t, it in A if it["state"] == "NEVER_UNDERCUT"]
    nextA = sorted([(t, it) for t, it in A if it.get("dist_pct") is not None and it["dist_pct"] > 0], key=lambda x: x[1]["dist_pct"])
    nextA = nextA[0] if nextA else None
    open_only = bool(OG) and not metA        # a rebound name whose only "met" thing could be the open check: the open check is not a buy signal
    if inv:
        t, it = inv[0]
        return {"cls": "red", "rank": 4, "word": "Invalidated", "reason": f"price hit {num(t['level'])}, a wrong-if level", "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until"), "open_only": open_only}
    if OG and OG[0][1]["state"] == "SKIPPED":
        t, it = OG[0]
        return {"cls": "grey", "rank": 5, "word": "Skipped", "reason": open_line(t, it), "lvl": t["level"], "kind": "open_gap", "px": it.get("price"), "until": t.get("valid_until"), "open_only": open_only}
    if OG and not A:
        t, it = OG[0]
        return {"cls": "grey", "rank": 3, "word": "No buy level", "reason": "open rebound candidate: no buy level set; " + open_line(t, it), "lvl": t["level"], "kind": "open_gap",
                "px": it.get("price") if it.get("price") is not None else (s.get("ref") or {}).get("close"), "until": t.get("valid_until"), "open_only": True}
    if metA:
        px = metA[0][1].get("price") if metA[0][1].get("price") is not None else (s.get("ref") or {}).get("close")
        def ext_of(a):
            t = a[0]
            return (px - t["level"]) / t["level"] * 100 if px and t.get("level") and (not t["kind"].endswith("below") or a[1].get("undercut")) else None   # a pullback bounce is measured from the level
        su_ids = ((s.get("funnel") or {}).get("setups") or {}) if gate is not None else {}
        pick = [a for a in metA if a[0]["id"] in su_ids] or metA   # with the funnel: a named set-up's own buy point first (PM, 18 Dec)
        best_t, best_it = min(pick, key=lambda a: (ext_of(a) if ext_of(a) is not None else 99))
        best_ext = ext_of((best_t, best_it))
        fh = SG.hold(s, best_t, gate)
        cands = [(t, it) for t, it in on if t["role"] == "wrong" and t.get("level") is not None and (px is None or t["level"] < px)]
        pref = [(t, it) for t, it in cands if any(z.startswith(STOP_PREF) for z in t["sources"])]
        pool = pref or cands
        stop = max(t["level"] for t, _ in pool) if pool else None
        if fh and fh["setup"] and (px is None or fh["setup"]["stop"] < px):
            stop = fh["setup"]["stop"]   # the set-up's own stop (PM, 18 Dec: "the GO alert names the set-up and its stop")
        risk = (px - stop) / px * 100 if stop is not None and px else None      # at the CURRENT price, on every check
        checks: dict = {}
        closing = best_t["kind"].startswith("close_")
        side = "above" if best_t["kind"].endswith("above") else "under"
        live_thru = best_it.get("state") == "AWAITING_CLOSE" or (live and not closing)
        crossed = best_it.get("first_thru_at") or (best_it.get("first_met_at") if best_it.get("state") == "MET" else None)
        conf = ""   # FUNNEL.md row 14: GO is intraday, as it happens; the close confirms nothing (19 Dec: the words are gone too)
        seen = f" (first seen {crossed})" if crossed and live_thru else ""
        if best_it.get("undercut") == "today":   # Undercut and rally: the reclaim happened inside today's session
            checks["level"] = {"ok": True, "text": f"reclaimed {num(best_t['level'])} today: the low {num(best_it.get('low'))} was under it, now {num(px)}{seen}{conf}"}
        elif best_it.get("undercut") == "prev_close":
            checks["level"] = {"ok": True, "text": f"reclaimed {num(best_t['level'])} from under yesterday's close {num(best_it.get('prev_close'))}: now {num(px)}{seen}{conf}"}
        elif best_it.get("gap_open"):            # it opened above the level: a gap, not a cross
            g = best_it["gap_open"]
            checks["level"] = {"ok": True, "text": f"opened above {num(best_t['level'])} at {num(g['open'])}" + (f" (gap {_pct1(g['gap_pct'])})" if g.get("gap_pct") is not None else "") + f"; now {num(px)}{conf}"}
        elif best_t["kind"] == "price_below":   # the desk's pullback level (PM, 7 Dec): a touch of the 21-day average is the entry
            checks["level"] = {"ok": True, "text": f"touched {num(best_t['level'])}, the pullback level: now {num(px)}{seen}"}
        elif best_it.get("state") == "AWAITING_CLOSE":
            checks["level"] = {"ok": True, "text": f"THROUGH {num(best_t['level'])} now: {num(px)}{seen}"}
        elif closing:
            checks["level"] = {"ok": True, "text": f"closed {side} {num(best_t['level'])}"}
        else:
            checks["level"] = {"ok": True, "text": f"THROUGH {num(best_t['level'])} now: {num(px)}{seen}"}
        if OG:
            checks["open"] = {"ok": True, "text": open_line(*OG[0])}
        pt = check.pace_text(vol)
        if best_t.get("vol_mult") and best_it.get("vol_unknown"):
            checks["volume"] = {"ok": None, "text": f"volume not readable (the source asks {check.xg(best_t['vol_mult'])}×): it neither passes nor blocks"}
        elif best_t.get("vol_mult") and best_it.get("vol_ratio") is not None:
            vr, vm = check.xg(best_it["vol_ratio"]), check.xg(best_t["vol_mult"])
            if best_it["vol_ratio"] < best_t["vol_mult"]:   # a warning, never a hold (FUNNEL.md row 15: PM, 18 Dec 00:19): a clean live cross is GO with light volume
                checks["volume"] = {"ok": None, "warn": True, "text": f"volume light: {vr}× its 30-day pace for this time of day (the source asked {vm}×)"}
            else:
                checks["volume"] = {"ok": True, "text": f"volume {vr}× its 30-day pace (the source asked {vm}×) ✓"}
        else:
            checks["volume"] = {"ok": True, "text": "no volume test on this level" + (f"; {pt}" if pt else "")}
        # each hold is tagged with its funnel stage, so the line names the ONE stage that stopped the name (FUNNEL.md: consistency)
        tw: list = []   # [(stage, text)]
        if not live:
            tw.append(("trigger", "met at the last close; waiting for the first price check"))   # FUNNEL.md row 24 (no GO without a live price check)
        clean = []
        if chase:   # FUNNEL.md row 18 (Keep: the scan's own do-not-chase line)
            tw.append(("trigger", f"met, but past the scan's do-not-chase line {num(chase[0][0]['level'])}"))
            clean.append(f"past the scan's do-not-chase line {num(chase[0][0]['level'])}")
        extended = best_ext is not None and best_ext > EXTENDED_PCT   # FUNNEL.md row 17: desk default, no PM ruling
        if extended:
            tw.append(("trigger", f"already {best_ext:.1f}% above {num(best_t['level'])}: extended"))
        sr = s.get("stretch_ref") or {}
        lv_ = best_t.get("level")
        if lv_ and sr.get("range"):   # PB 979, 986: the stretch is DECIDED at the signal's own price, the level it crossed (desk reading of PB 986, PM to
            st_ = (lv_ - sr["ema50"]) / sr["range"]   # confirm: "orders wise it's the same"); the live price is said, a limit passed only there is a flag
            st_now = (px - sr["ema50"]) / sr["range"] if px else None
            if st_ >= STRETCH_LIMIT:
                tw.append(("trigger", f"stretched {st_:.1f} daily ranges above the EMA 50 at {num(lv_)}, the level it crossed (limit 4, PB 979)"))
            elif st_now is not None and st_now >= STRETCH_LIMIT:
                checks["stretch_now"] = {"ok": True, "text": f"now {num(px)}: {st_now:.1f} stretched, past his limit at this price (a flag: decided at {num(lv_)})"}
        checks["extension"] = {"ok": not extended, "text": (f"{best_ext:.1f}% past the level" + (": extended" if extended else "")) if best_ext is not None
                               else "a pullback level: at or under it is the buy zone, so no extension test" if best_t["kind"] == "price_below" else "no price to measure"}
        blocked = [b for b in s.get("blocked_by") or [] if not SG.is_weather_hold(b.get("text"))]   # the Weather never blocks (PM ruled 19 Dec)
        if blocked:
            txt = blocked[0]["text"]
            txt = txt[len("Entry Scanner: "):] if txt.startswith("Entry Scanner: ") else txt
            txt = txt[:-1] if txt.endswith(".") else txt
            tw.append(("setup", "blocked: " + txt))   # the scanner's own block on its set-up (Set-up stage)
            clean.append("blocked: " + txt)
        ent = s.get("entry")
        stop_bad = None
        if ent and ent.get("stop_ok") is False:   # FUNNEL.md row 22: the Entry Scanner's own rule (kept as it stands)
            stop_bad = f"stop is {jsn(ent.get('stop_atr'))} daily ranges away, over the {jsn(ent.get('stop_limit'))} limit"
            tw.append(("trigger", stop_bad))
        if stop is None:   # FUNNEL.md row 11 (arithmetic): no stop under the price = no trade to describe
            tw.append(("trigger", "no stop level under the price"))
            checks["stop"] = {"ok": False, "text": "no stop level under the price"}
        else:   # FUNNEL.md row 16: the stop and its distance are REPORTED, never a gate (no percentage cap)
            checks["stop"] = {"ok": stop_bad is None, "text": f"stop {num(stop)}, {risk:.1f}% away" + (f"; {stop_bad}" if stop_bad else "")}
        lb = lane_block(s) if lane_gate else []   # FUNNEL.md row 26: desk default, no PM ruling
        if lb:
            tw.append(("trigger", "; ".join(lb)))
        if (s.get("exempt") or {}).get("rebound"):
            checks["committee"] = {"ok": not lb, "text": "; ".join(lb) if lb else ("the committee and the odds do not hold it back" if lane_gate else "switched off on Control")}
        gh = gate_hold(s) if all(t.get("cand") for t, _ in metA) else None   # the gate holds GO on a ticked name's own levels (PM, 7 Dec; FUNNEL.md row 5: Money)
        if gh:
            tw.append(("money", gh))
            clean.append(gh)
        checks["gate"] = {"ok": not gh, "text": gh or "passes the gate, or the level is not only from your tick"}
        if best_t["kind"] == "price_below":   # FUNNEL.md row 20: context only since the PM ruled 19 Dec ("Drop weather as block"): said, never a hold
            checks["pullback_market"] = {"ok": True, "text": (f"the market is called {call.lower()} (context only: the market read never holds a name, PM 19 Dec)"
                                                              if call in BEARISH_CALLS else "the market is not called bearish")}
        mtxt = (mac if isinstance(mac, str) else "a met house-view line moves the macro read bearish") if mac else None
        # FUNNEL.md row 23: context only since the PM ruled 19 Dec (the macro read is the market's, like the Weather): said, never a hold
        checks["market"] = {"ok": True, "text": (mtxt + " (context only, PM 19 Dec)") if mtxt else "no met house-view line moves the macro read bearish"}
        checks["live"] = {"ok": bool(live), "text": "read from a live price check" if live else "the last close only: no price check yet"}
        checks["clean"] = {"ok": not clean, "text": "; ".join(clean) if clean else "nothing blocks it"}
        base = {"acts": len(metA), "lvl": best_t["level"], "kind": best_t["kind"], "stop": stop, "px": px, "until": best_t.get("valid_until"), "checks": checks,
                "closing": closing, "live_thru": live_thru, "vol_ratio": best_it.get("vol_ratio"), "vol_light": bool(best_t.get("vol_mult") and best_it.get("vol_ratio") is not None and best_it["vol_ratio"] < best_t["vol_mult"]), "vol_unknown": bool(best_t.get("vol_mult") and best_it.get("vol_unknown")), "ext": best_ext, "risk": risk, "open_only": False,
                "vol_text": checks["volume"]["text"] if best_t.get("vol_mult") and (best_it.get("vol_unknown") or best_it.get("vol_ratio") is not None) else None,
                "crossed_at": crossed, "undercut": best_it.get("undercut"), "gap_open": best_it.get("gap_open"), "level_text": checks["level"]["text"]}
        # the trigger's line: the cross, the volume (reported), the stop and its distance (reported: FUNNEL.md row 16), and what holds it at this stage
        sl = (f"; stop {num(stop)}, {risk:.1f}% away" if stop is not None and risk is not None else "; no stop under the price")
        pt_ = check.pace_text(vol)
        vl = (checks["volume"]["text"] if best_t.get("vol_mult") and (best_it.get("vol_ratio") is not None or best_it.get("vol_unknown")) else pt_)
        trig = "Trigger: " + checks["level"]["text"] + (f"; {vl}" if vl else "") + sl
        trig_hold = [x for k, x in tw if k == "trigger"]
        fails = list((fh or {}).get("fails") or []) + tw
        fails.sort(key=lambda kv: SG.STAGE_ORDER.index(kv[0]))   # in the funnel's order: the first is the ONE stage that stopped it (stable within a stage)
        stl = dict((fh or {}).get("stage_lines") or {})
        for k, x in tw:   # a hold outside the trigger joins its own stage's line
            if k in ("money", "setup"):
                stl[k] = ((stl.get(k) + "; ") if stl.get(k) else f"{SG.STAGE_WORD[k]}: ") + x
        stl["trigger"] = trig + (("; held: " + "; ".join(trig_hold)) if trig_hold else "")
        base["fails"], base["stage_lines"] = fails, stl
        if fh is not None:   # THE FUNNEL (PM, 18 Dec): five stages, one plain line each, on every GO, TESTING and WATCH
            base["funnel"] = fh["lines"] + [trig]
            base["setup"] = (fh["setup"] or {}).get("name")
            if fh["word"] == "Watch":
                return {"cls": "amber", "rank": 1, "word": "Watch", "reason": fails[0][1], "d": 0, **base}
            if fh["word"] or tw:
                return {"cls": "amber", "rank": 1, "word": "Testing", "reason": fails[0][1], "d": 0, **base}
        if tw:
            return {"cls": "amber", "rank": 1, "word": "Met, not clean", "reason": fails[0][1], "d": 0, **base}
        return {"cls": "green", "rank": 0, "word": "ACT", "reason": "every condition is met", **base}
    if pa:   # the price is through, but the Entry Scanner's own entry test is not met (never a volume problem: volume never holds a cross)
        t, it = pa[0]
        return {"cls": "amber", "rank": 1, "word": "Entry test not met", "reason": f"through {num(t['level'])} now, but {it['gated']}", "d": 0, "lvl": t["level"], "kind": t["kind"], "px": it.get("price"),
                "until": t.get("valid_until"), "open_only": open_only}
    if back:
        t, it = back[0]
        if t["kind"] == "price_below":   # touched the pullback level and traded back above it
            return {"cls": "near", "rank": 2, "word": "Touched", "reason": f"touched {num(t['level'])} and back above it: now {num(it.get('price'))}", "d": it.get("dist_pct"), "lvl": t["level"],
                    "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until"), "open_only": open_only}
        return {"cls": "near", "rank": 2, "word": "Back under", "reason": f"back under {num(t['level'])}: now {num(it.get('price'))}", "d": it.get("dist_pct"), "lvl": t["level"], "kind": t["kind"], "px": it.get("price"),
                "until": t.get("valid_until"), "open_only": open_only}
    if und:   # Undercut and rally: under the level now; a trade back above it is the reclaim
        t, it = und[0]
        if t["kind"] == "price_below":   # the pullback level: at or under it now; the bounce back above it is the entry (PM, 11 Dec)
            return {"cls": "near", "rank": 2, "word": "At pullback", "reason": f"at or under {num(t['level'])}, the pullback level, now {num(it.get('price'))}: GO on a bounce back above it",
                    "d": it.get("dist_pct"), "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until"), "open_only": open_only}
        return {"cls": "near", "rank": 2, "word": "Undercut", "reason": f"undercut now, reclaim pending: {num(it.get('price'))} under {num(t['level'])}", "d": it.get("dist_pct"), "lvl": t["level"], "kind": t["kind"],
                "px": it.get("price"), "until": t.get("valid_until"), "open_only": open_only}
    if near:
        t, it = near[0]
        return {"cls": "near", "rank": 2, "word": "Near", "reason": f"{fixed1(it['dist_pct'])}% " + (f"above {num(t['level'])}, the pullback level" if t["kind"] == "price_below" else f"under {num(t['level'])}"), "d": it["dist_pct"], "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until"), "open_only": open_only}
    if already:   # closed above the buy point at the build: not a fresh breakout, never GO, never an alert
        t, it = already[0]
        tb = t.get("through_at_build") or it.get("through_at_build") or {}
        return {"cls": "grey", "rank": 3, "word": "Already through", "reason": f"already above its {num(t['level'])} buy point at the {day_short(tb.get('date'))} close ({num(tb.get('close'))}): not a fresh breakout",
                "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until"), "open_only": open_only}
    if never:     # Undercut and rally with no undercut: no set-up today
        t, it = never[0]
        pc = it.get("prev_close")
        return {"cls": "grey", "rank": 3, "word": "Never undercut", "reason": f"never undercut: the low {num(it.get('low'))} stayed above {num(t['level'])}" + (f" and yesterday's close {num(pc)} was above it" if pc is not None else "") + ": no set-up today",
                "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until"), "open_only": open_only}
    return {"cls": "grey", "rank": 3, "word": "Not yet", "reason": (f"next level {num(nextA[0]['level'])}, " + ("the pullback level, " if nextA[0]["kind"] == "price_below" else "") + f"{fixed1(nextA[1]['dist_pct'])}% away" if nextA else "no acts-when level near"),
            "d": nextA[1]["dist_pct"] if nextA else None, "open_only": open_only}


def tier_of(res: dict) -> str:
    """go / ready / broken / waiting (the page's trTierOf)."""
    if res["cls"] == "green":
        return "go"
    if res["cls"] == "red":
        return "broken"
    if res["cls"] == "near" or res["word"] in ("Entry test not met", "Testing", "Watch"):   # a cross held by the funnel stays on the board (PM, 18 Dec)
        return "ready"
    return "waiting"


def why_line(res: dict, tier: str) -> str:
    """One plain line for the log: why the name sits in this tier now."""
    if tier == "go":
        c = res.get("checks") or {}
        bits = [(c.get("level") or {}).get("text")]
        if res.get("vol_ratio") is not None:
            bits.append(((c.get("volume") or {}).get("text")) or f"volume {res['vol_ratio']}× its 30-day pace")
        elif res.get("pace"):
            bits.append(res["pace"])
        if res.get("ext") is not None:
            bits.append(f"{res['ext']:.1f}% past the level")
        if res.get("risk") is not None:
            bits.append(f"stop {res['risk']:.1f}% away")
        return ", ".join(b for b in bits if b)
    return res.get("reason") or ""


def compute_names(book: dict, items: dict, prev_names: dict, checked: str, now_iso: str, session_date: str, live: bool = True, vols: dict | None = None, call: str | None = None,
                  no_price: set | None = None, phase: str = "open", gate: dict | None = None, held: dict | None = None) -> dict:
    """names[ticker] = {tier, word, since, changes:[{from,to,at,at_iso,session_date,price,reason,checks}], broke, reclaim}. History is carried across runs (newest last, 30 kept).
    no_price = the tickers with no fresh quote at this check (missing or stale): a missing price never changes a tier (PM, 12 Dec: "data glitches
    unacceptable"); the last tier is kept, flagged `stale` with the time of the last real read.
    broke = the highest wrong-if level the name broke and the session it broke in, kept across checks and books (RECLAIM_DAYS); reclaim = today's
    reclaim read of that level (reclaim_read). phase = open | settle | closed (the monitor's).
    held = {ticker: the held book's read} (held.py, PM 18 Dec): a held name is NEVER scored as an entry. Its tier is "held", its word "Held" and its
    reason the management sentence; what its levels alone would have said is kept as `levels_read` (shown as context, never as GO / READY)."""
    by: dict[str, list] = {}
    for t in book["triggers"]:
        if t["scope"] != "market":
            by.setdefault(t["ticker"], []).append(t)
    mac = macro_contradicts([t for t in book["triggers"] if t["scope"] == "market"], items)
    out = {}
    for s in book["stocks"]:
        tk = s["ticker"]
        prev = (prev_names or {}).get(tk) or {}
        broke = prev.get("broke")
        if broke and broke.get("session_date") and (_days_between(broke["session_date"], session_date) > RECLAIM_DAYS):
            broke = None
        rc = reclaim_read(broke, prev.get("reclaim"), (vols or {}).get(tk), phase, session_date, checked, no_price=tk in (no_price or ()))
        res = stock_state(s, by.get(tk, []), items, mac, live, (vols or {}).get(tk), call=call, reclaim=rc, gate=gate)
        tier = tier_of(res) if res["cls"] != "off" else "off"
        if tk in (no_price or ()) and prev.get("tier"):
            last = prev.get("last_read") or prev.get("since")
            out[tk] = {**prev, "stale": True, "last_read": last,
                       "stale_note": f"no fresh price at this check ({checked}); the last tier is kept, not changed by a missing quote"}
            continue
        if rc and rc.get("clear"):
            broke = None   # a close back above the level: the break is over (the level itself is live again)
        if tier == "broken":   # remember the highest wrong-if level hit; a sticky break keeps its first session, so tomorrow it can be reclaimed
            hit = [t for t in by.get(tk, []) if t["role"] == "wrong" and t.get("level") is not None and (items.get(t["id"]) or {}).get("state") == "MET"
                   and watched(t, items.get(t["id"]) or {}) and not _reclaimed(t, rc if (rc or {}).get("active") else None)]
            if hit:
                top = max(hit, key=lambda t: t["level"])
                if not broke or abs(float(broke["level"]) - float(top["level"])) > 0.005:
                    ms = (items.get(top["id"]) or {}).get("met_session") or session_date
                    broke = {"level": top["level"], "kind": top["kind"], "session_date": min(ms, session_date), "at": checked, "id": top["id"]}
        changes = list(prev.get("changes") or [])
        hr = (held or {}).get(tk)
        if hr is not None:   # held: managed, never entered (PM, 18 Dec: HAS read "At pullback, GO on a bounce" while it rode back to its stop)
            lv = {"tier": tier, "word": res["word"], "reason": res.get("reason")}
            tier, res = "held", {**res, "cls": "held", "word": "Held", "reason": hr.get("sentence"), "funnel": None, "funnel_read": SG.held_read(hr.get("sentence"))}
        rec = {"tier": tier, "word": res["word"], "reason": res.get("reason"), "since": prev.get("since") or now_iso, "last_read": now_iso}
        if hr is not None:
            rec["levels_read"], rec["held_state"], rec["held_flags"] = lv, hr.get("state"), hr.get("flags") or []
        if res.get("funnel"):   # the five stage lines (PM, 18 Dec), for the GO review and the alerts
            rec["funnel"], rec["setup"] = res["funnel"], res.get("setup")
        if res.get("funnel_read"):   # the ONE funnel line (FUNNEL.md: consistency): the GO review, the alerts, the log and the page read this
            rec["funnel_read"] = res["funnel_read"]
        if prev.get("tier") and prev["tier"] != tier and tier != "off" and prev["tier"] != "off":
            why = why_line(res, tier)
            if prev["tier"] == "go" and res.get("open_only"):   # a GO that only the open check made (before the fix of 4 Dec): say so
                why = "the open check is not a buy signal; " + why
            if res.get("reclaimed") and res["word"] != "Reclaimed":
                why += f"; {res['reclaimed']}"
            changes.append({"from": prev["tier"], "to": tier, "at": checked, "at_iso": now_iso, "session_date": session_date, "price": res.get("px"),
                            "level": res.get("lvl"), "reason": why, "word": res["word"], "checks": res.get("checks") or {}, **({"funnel": res["funnel"]} if res.get("funnel") else {}),
                            **({"funnel_read": res["funnel_read"]} if res.get("funnel_read") else {})})
            rec["since"] = now_iso
        rec["changes"] = changes[-30:]
        if broke:
            rec["broke"] = broke
        if rc:
            rec["reclaim"] = {k: v for k, v in rc.items() if k != "clear"}
        out[tk] = rec
    return out


def _days_between(a: str, b: str) -> int:
    from datetime import date
    try:
        return (date.fromisoformat(b) - date.fromisoformat(a)).days
    except ValueError:
        return 0
