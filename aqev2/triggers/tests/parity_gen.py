"""Writes the cases the browser parity check (ui_parity.js) feeds to the page, with what the PYTHON rule answers for each.

  python3 parity_gen.py <out_dir> <triggers_status.json>

    eval.json                  made-up (trigger, quote, context, previous reading) -> check.evaluate's answer
    status_real.json / expect_real.json    the real status file, and tier.stock_state's answer for every stock
    status_cycle.json / expect_cycle.json  the same, with every stock's levels pushed through every state in turn, so each tier and each reason is exercised
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import armed as AR  # noqa: E402
import check  # noqa: E402
import tier  # noqa: E402

BOOK = HERE.parents[1] / "dist" / "triggers.json"
CTX_OPEN = {"phase": "open", "session_date": "2026-12-04", "frac": 0.35, "checked_at": "Fri 04 Dec 23:03 SGT"}
CTX_CLOSED = {"phase": "closed", "session_date": "2026-12-04", "frac": 1.0, "checked_at": "Sat 05 Dec 05:33 SGT"}


def _t(kind, level=100.0, role="acts", **kw):
    return {"id": "x", "ticker": "X", "role": role, "kind": kind, "level": level, "valid_until": "2026-12-20", "sources": ["Entry Scanner"], "scope": "stock", **kw}


def eval_cases() -> list:
    q = lambda price, **k: {"price": price, "high": k.get("high", price), "low": k.get("low", min(price, k.get("open") or price)), "volume": k.get("volume", 1_000_000), "date": k.get("date", "2026-12-04"),
                            "open": k.get("open"), "prev_close": k.get("prev_close")}
    vol = {"vol_mult": 1.4, "vol_ref": "avg20", "ref": {"avg20_vol": 2_000_000, "prev_vol": 1_800_000}}
    C = []
    for name, t, qq, ctx, prev in [
        ("near under a close level", _t("close_above"), q(99.0), CTX_OPEN, None),
        ("through a close level while open: the close decides", _t("close_above"), q(101.0), CTX_OPEN, None),
        ("through a close level after the close: met", _t("close_above"), q(101.0), CTX_CLOSED, None),
        ("volume short", _t("close_above", **vol), q(101.0, volume=100_000), CTX_CLOSED, None),
        ("volume met", _t("close_above", **vol), q(101.0, volume=2_000_000), CTX_CLOSED, None),
        ("volume on the previous day", _t("close_above", vol_mult=1.0, vol_ref="prev", ref={"prev_vol": 1_800_000, "avg20_vol": 2_000_000}), q(101.0, volume=900_000), CTX_OPEN, None),
        ("an intraday level touched by the high", _t("price_above"), q(99.0, high=100.5), CTX_OPEN, None),
        ("a stop set at the low is not broken", _t("price_below", role="wrong"), q(101.0, low=100.0), CTX_OPEN, None),
        ("a stop broken", _t("price_below", role="wrong"), q(99.0, low=98.0), CTX_OPEN, None),
        ("close below", _t("close_below", role="wrong"), q(99.0), CTX_CLOSED, None),
        # the desk's standard pullback level (PM, 7 Dec; 11 Dec: the bounce back above it is the entry, not the touch)
        ("a pullback level near", _t("price_below", sources=["Desk standard levels (no set-up on the chart)"]), q(101.0), CTX_OPEN, None),
        ("a pullback level touched", _t("price_below", sources=["Desk standard levels (no set-up on the chart)"]), q(100.4, low=99.8), CTX_OPEN, None),
        ("a pullback level under now (waiting for the bounce)", _t("price_below", sources=["Desk standard levels (no set-up on the chart)"]), q(99.5, low=99.2), CTX_OPEN, None),
        ("a pullback level bounced back above after a close under it", _t("price_below", sources=["Desk standard levels (no set-up on the chart)"]), q(100.6, low=100.2, prev_close=99.4), CTX_OPEN, None),
        ("a pullback bounce settled at the close", _t("price_below", sources=["Desk standard levels (no set-up on the chart)"]), q(100.8, low=99.7), CTX_CLOSED, None),
        ("a pullback level touched and bounced: held for its session", _t("price_below", sources=["Desk standard levels (no set-up on the chart)"]), q(101.2, low=101.0), CTX_OPEN,
         {"state": "MET", "met_session": "2026-12-04", "first_met_at": "Fri 04 Dec 22:40 SGT"}),
        ("the scanner's own entry test not met", _t("close_above", gate="its entry test"), q(101.0), CTX_CLOSED, None),
        ("a level written after the session applies next session", _t("close_above", active_from="2026-12-07"), q(101.0), CTX_CLOSED, None),
        ("sticky met on a close", _t("close_above"), q(98.0), CTX_CLOSED, {"state": "MET", "met_session": "2026-12-03", "first_met_at": "the close of 2026-12-03"}),
        ("sticky intraday touch holds for its session", _t("price_above"), q(98.0), CTX_OPEN, {"state": "MET", "met_session": "2026-12-04", "first_met_at": "Fri 04 Dec 22:33 SGT"}),
        ("an intraday touch does not carry to the next session", _t("price_above"), q(98.0), {**CTX_OPEN, "session_date": "2026-12-07"}, {"state": "MET", "met_session": "2026-12-04", "first_met_at": "x"}),
        ("expired", _t("close_above", valid_until="2026-12-03"), q(101.0), CTX_OPEN, None),
        ("manual", _t("manual", level=None), None, CTX_OPEN, None),
        ("static", _t("static", level=None), None, CTX_OPEN, None),
        ("no quote", _t("close_above"), None, CTX_OPEN, None),
        ("relative return met", _t("relative_return", level=0.0), {"value": 1.234}, CTX_OPEN, None),
        ("relative return not met", _t("relative_return", level=2.0), {"value": 1.234}, CTX_OPEN, None),
        ("macro line confirms", _t("close_above", cls="macro", dir="confirms", role="market"), q(101.0), CTX_CLOSED, None),
        ("macro line unchanged", _t("close_above", cls="macro", dir="contradicts", role="market"), q(90.0), CTX_CLOSED, None),
        ("open rebound inside the limit", _t("open_gap", level=102.0, valid_until="2026-12-04"), q(101.5, open=101.0, prev_close=100.0), CTX_OPEN, None),
        ("open rebound skipped", _t("open_gap", level=102.0, valid_until="2026-12-04"), q(104.0, open=103.0, prev_close=100.0), CTX_OPEN, None),
        ("open rebound stays decided", _t("open_gap", level=102.0, valid_until="2026-12-04"), q(110.0, open=109.0, prev_close=100.0), CTX_OPEN,
         {"state": "MET", "decided_on": "2026-12-04", "open": 101.0, "gap_pct": 1.0}),
        ("open rebound with yesterday's bar", _t("open_gap", level=102.0, valid_until="2026-12-04"), q(101.5, open=101.0, prev_close=100.0, date="2026-12-03"), CTX_OPEN, None),
        ("open rebound before its day", _t("open_gap", level=102.0, valid_until="2026-12-07"), q(101.5, open=101.0, prev_close=100.0), CTX_OPEN, None),
        ("open rebound decided earlier (old word MET), price read again", _t("open_gap", level=102.0, valid_until="2026-12-04"), q(100.4, open=101.0, prev_close=100.0), CTX_OPEN,
         {"state": "MET", "decided_on": "2026-12-04", "open": 101.0, "gap_pct": 1.0}),
        ("volume on the 30-day average", _t("close_above", vol_mult=1.4, vol_ref="avg30", ref={"avg30_vol": 2_000_000}), q(101.0, volume=1_000_000), CTX_OPEN, None),
        ("volume not readable never reads short", _t("close_above", vol_mult=1.4, vol_ref="avg30", ref={}), q(101.0, volume=1_000_000), CTX_OPEN, None),
        ("the day before = the book's last bar for a later quote", _t("close_above", vol_mult=1.0, vol_ref="prev", ref={"prev_vol": 1_000_000, "last_vol": 3_000_000, "close_date": "2026-12-03"}),
         q(101.0, volume=900_000), CTX_OPEN, None),
        ("undercut and rally reclaimed today", _t("close_above", setup_family="unr"), q(101.0, low=99.0, prev_close=100.5), CTX_OPEN, None),
        ("undercut and rally reclaimed from yesterday's close", _t("close_above", setup_family="unr"), q(101.0, low=100.2, prev_close=99.5), CTX_CLOSED, None),
        ("undercut and rally undercut now", _t("close_above", setup_family="unr"), q(99.5, low=99.0, prev_close=100.5), CTX_OPEN,
         {"state": "AWAITING_CLOSE", "thru_session": "2026-12-04", "first_thru_at": "Fri 04 Dec 22:50 SGT"}),
        ("undercut and rally never undercut", _t("close_above", setup_family="unr"), q(102.0, low=100.5, prev_close=101.0), CTX_OPEN, None),
        ("already through at the build", _t("close_above", through_at_build={"close": 102.0, "date": "2026-12-03"}), q(101.0), CTX_OPEN,
         {"state": "MET", "met_session": "2026-12-03", "first_met_at": "the close of 2026-12-03"}),
        ("already through at the build re-arms after a close under", _t("close_above", through_at_build={"close": 102.0, "date": "2026-12-03"}), q(101.0, date="2026-12-07"),
         {**CTX_OPEN, "session_date": "2026-12-07"}, {"state": "NEAR", "rearm_after": "2026-12-04"}),
        ("a gap open above a breakout level", _t("close_above"), q(101.5, open=101.0, prev_close=99.0), CTX_OPEN, None),
        ("through now, remembered when it falls back", _t("close_above"), q(99.6), CTX_OPEN, {"state": "AWAITING_CLOSE", "thru_session": "2026-12-04", "first_thru_at": "Fri 04 Dec 22:50 SGT"}),
        # re-arm on reclaim (PM, 17 Dec): a wrong-if level broken on an earlier close is cleared by a later close back above it; live it stays met
        ("a broken wrong-if level cleared by a later close above it", _t("close_below", role="wrong"), q(101.0), CTX_CLOSED,
         {"state": "MET", "met_session": "2026-12-03", "first_met_at": "the close of 2026-12-03"}),
        ("a broken wrong-if level stays met while open, even above it", _t("close_below", role="wrong"), q(101.0), CTX_OPEN,
         {"state": "MET", "met_session": "2026-12-03", "first_met_at": "the close of 2026-12-03"}),
        ("a broken wrong-if level stays met on the same session's close", _t("close_below", role="wrong"), q(101.0, date="2026-12-03"), CTX_CLOSED,
         {"state": "MET", "met_session": "2026-12-03", "first_met_at": "the close of 2026-12-03"}),
    ]:
        C.append({"name": name, "t": t, "q": qq, "ctx": ctx, "prev": prev, "expected": check.evaluate(t, qq, ctx, prev)})
    return C


def _call(book: dict, status: dict):
    """The Market read's call the page uses (trFlagData): the monitor's card when it is OK, else the book's."""
    f = status.get("flag") or {}
    return f.get("call") if f.get("status") == "OK" else (book.get("flag") or {}).get("call")


KEYS = ("cls", "word", "reason", "lvl", "stop", "px", "level_text", "pace", "vol_text", "vol_light", "gate_hold", "funnel", "funnel_note", "setup", "funnel_read")


def _gate(book: dict, status: dict):
    """The funnel's live read the page uses (trGateCtx): the monitor's `gate` block, else the book's close read."""
    return status.get("gate") or book.get("gate_close")


def _stock_expect(book: dict, items: dict, vols: dict | None = None, call: str | None = None, names: dict | None = None, session: str | None = None,
                  gate: dict | None = None) -> dict:
    by: dict = {}
    for t in book["triggers"]:
        if t["scope"] != "market":
            by.setdefault(t["ticker"], []).append(t)
    mac = tier.macro_contradicts([t for t in book["triggers"] if t["scope"] == "market"], items)
    out = {}
    for s in book["stocks"]:
        r = tier.stock_state(s, by.get(s["ticker"], []), items, mac, True, (vols or {}).get(s["ticker"]), call=call,
                             reclaim=tier.active_reclaim((names or {}).get(s["ticker"]), session), gate=gate)
        out[s["ticker"]] = {k: r.get(k) for k in KEYS}
    return out


def _cycle(book: dict, status: dict) -> dict:
    """Push every stock's levels through every state in turn (deterministic), with prices that make the numbers meaningful."""
    cyc = ["MET", "NOT_YET", "NEAR", "AWAITING_CLOSE", "PARTIAL", "SKIPPED", "MET", "NOT_YET", "UNDERCUT", "ALREADY_THROUGH", "NEVER_UNDERCUT", "OPEN_OK"]
    items, i = {}, 0
    for t in book["triggers"]:
        if t["scope"] == "market":
            items[t["id"]] = status["items"].get(t["id"]) or {"state": "NOT_YET", "label": "Not yet"}
            continue
        st = cyc[i % len(cyc)]
        i += 1
        if t["role"] == "wrong":
            st = "MET" if i % 11 == 0 else "NOT_YET"
        lv = t.get("level") or 0
        px = round(lv * (1.012 if st == "MET" else 0.992 if st == "NEAR" else 1.004), 2) if lv else None
        if st == "UNDERCUT" and lv:
            px = round(lv * 0.995, 2)
        items[t["id"]] = {"state": st, "label": check._label(t["role"], st), "price": px, "dist_pct": 0.8 if st == "NEAR" else (-1.2 if st == "MET" else 3.0), "vol_ratio": 1.7, "gap_pct": 0.6,
                          "low": round(lv * 0.99, 2) if lv else None, "prev_close": round(lv * 1.01, 2) if lv else None}
        if st == "ALREADY_THROUGH":
            items[t["id"]]["through_at_build"] = {"close": round(lv * 1.02, 2), "date": "2026-12-03"}
        if st in ("MET", "AWAITING_CLOSE") and i % 3 == 0:
            items[t["id"]].update({"undercut": "today" if i % 2 else "prev_close", "first_thru_at": "Fri 04 Dec 23:26 SGT"})
        if st == "MET" and i % 4 == 1:
            items[t["id"]]["gap_open"] = {"open": round(lv * 1.005, 2), "gap_pct": 1.4}
        if t["kind"] == "open_gap":
            items[t["id"]]["state"] = "OPEN_OK" if st in ("MET", "OPEN_OK") else st if st in ("SKIPPED", "NOT_YET") else "NOT_YET"
            items[t["id"]].update({"open": round(lv * 0.99, 2), "vs_open_pct": -0.36})
        elif st == "OPEN_OK":
            items[t["id"]]["state"] = "NOT_YET"
    vols = {}
    for k, s_ in enumerate(book["stocks"]):   # the volume line, in every phase
        vols[s_["ticker"]] = {"phase": ["open", "premarket", "closed"][k % 3], "avg30": [1_348_761.1, 845_000.0, None][k % 4 % 3], "pace": [1.83, None, 0.4][k % 3], "volume": 1}
    # re-arm on reclaim (PM, 17 Dec): every 5th stock with a wrong-if level carries an active reclaim at that level (some broken, some not)
    names, ses = {}, status.get("session_date") or "2026-12-04"
    k = 0
    for s_ in book["stocks"]:
        w = [t for t in book["triggers"] if t["ticker"] == s_["ticker"] and t["role"] == "wrong" and t.get("level") is not None]
        if not w:
            continue
        k += 1
        if k % 5:
            continue
        lv = max(t["level"] for t in w)
        names[s_["ticker"]] = {"tier": "ready", "reclaim": {"active": True, "how": "live", "level": lv, "kind": w[0]["kind"], "session_date": ses, "broke_on": "2026-12-03",
                                                           "price": round(lv * 1.01, 2), "text": f"reclaimed {lv:.2f}, the wrong-if level it closed under on 3 Dec: now {lv * 1.01:.2f}"}}
    # the funnel's live read (PM, 18 Dec): every sector fund the book names, in turn leading today, lagging today, or neither; risk-off weather
    etfs = sorted({(s_.get("funnel") or {}).get("etf") for s_ in book["stocks"]} - {None})
    secs = {e: ({"rank": 1, "of": 11, "text": "1st of 11 sector funds today (+1.2%)", "leading_now": True, "lagging": False} if k % 3 == 0 else
                {"rank": 11, "of": 11, "text": "11th of 11 sector funds today (-1.9%)", "leading_now": False, "lagging": True, "fail": "it is 11th of 11 sector funds today, 2.1 points behind the S&P"} if k % 3 == 1 else
                {"rank": 6, "of": 11, "text": "6th of 11 sector funds today (+0.1%)", "leading_now": False, "lagging": False}) for k, e in enumerate(etfs)}
    gate = {"status": "OK", "live": True, "at": "Fri 04 Dec 23:26 SGT", "money_status": "OK", "money_reason": None, "sectors": secs,
            "weather": {"met": 6, "of": 16, "risk_off": True, "ok": True, "line": "Weather: risk-off, 6 of 16 signals good (live, Fri 04 Dec 23:26 SGT)"}}
    return {**status, "items": items, "vol": vols, "names": names, "session_date": ses, "gate": gate}


def main(out_dir: str, status_path: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    book = json.loads(BOOK.read_text(encoding="utf-8"))
    status = json.loads(Path(status_path).read_text(encoding="utf-8"))
    # the armed set the status file carries is merged into the book first, as the monitor does (armed.apply) and the page does (trArmApply): an armed
    # copy's funnel wins over the book's own, so without this the two sides read a different funnel for an armed name (FUNNEL.md: one line per name)
    AR.apply(book, (status.get("armed") or {}).get("set"))
    # the page reads a level the status file does not carry (a level newer than the last check) from the book's at-build reading: so does this test
    status = {**status, "items": {**((book.get("at_build") or {}).get("items") or {}), **(status.get("items") or {})}}
    (out / "eval.json").write_text(json.dumps(eval_cases()), encoding="utf-8")
    (out / "status_real.json").write_text(json.dumps(status), encoding="utf-8")
    (out / "expect_real.json").write_text(json.dumps(_stock_expect(book, status["items"], status.get("vol"), _call(book, status), status.get("names"), status.get("session_date"),
                                                                  _gate(book, status))), encoding="utf-8")
    cyc = _cycle(book, status)
    (out / "status_cycle.json").write_text(json.dumps(cyc), encoding="utf-8")
    (out / "expect_cycle.json").write_text(json.dumps(_stock_expect(book, cyc["items"], cyc.get("vol"), _call(book, cyc), cyc.get("names"), cyc.get("session_date"),
                                                                   _gate(book, cyc))), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
