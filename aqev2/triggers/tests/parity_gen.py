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

import check  # noqa: E402
import tier  # noqa: E402

BOOK = HERE.parents[1] / "dist" / "triggers.json"
CTX_OPEN = {"phase": "open", "session_date": "2026-12-04", "frac": 0.35, "checked_at": "Fri 04 Dec 23:03 SGT"}
CTX_CLOSED = {"phase": "closed", "session_date": "2026-12-04", "frac": 1.0, "checked_at": "Sat 05 Dec 05:33 SGT"}


def _t(kind, level=100.0, role="acts", **kw):
    return {"id": "x", "ticker": "X", "role": role, "kind": kind, "level": level, "valid_until": "2026-12-20", "sources": ["Entry Scanner"], "scope": "stock", **kw}


def eval_cases() -> list:
    q = lambda price, **k: {"price": price, "high": k.get("high", price), "low": k.get("low", price), "volume": k.get("volume", 1_000_000), "date": k.get("date", "2026-12-04"),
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
    ]:
        C.append({"name": name, "t": t, "q": qq, "ctx": ctx, "prev": prev, "expected": check.evaluate(t, qq, ctx, prev)})
    return C


def _stock_expect(book: dict, items: dict) -> dict:
    by: dict = {}
    for t in book["triggers"]:
        if t["scope"] != "market":
            by.setdefault(t["ticker"], []).append(t)
    mac = tier.macro_contradicts([t for t in book["triggers"] if t["scope"] == "market"], items)
    out = {}
    for s in book["stocks"]:
        r = tier.stock_state(s, by.get(s["ticker"], []), items, mac, True)
        out[s["ticker"]] = {k: r.get(k) for k in ("cls", "word", "reason", "lvl", "stop", "px")}
    return out


def _cycle(book: dict, status: dict) -> dict:
    """Push every stock's levels through every state in turn (deterministic), with prices that make the numbers meaningful."""
    cyc = ["MET", "NOT_YET", "NEAR", "AWAITING_CLOSE", "PARTIAL", "SKIPPED", "MET", "NOT_YET"]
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
        items[t["id"]] = {"state": st, "label": check._label(t["role"], st), "price": px, "dist_pct": 0.8 if st == "NEAR" else (-1.2 if st == "MET" else 3.0), "vol_ratio": 1.7, "gap_pct": 0.6}
        if t["kind"] == "open_gap" and st not in ("MET", "SKIPPED", "NOT_YET"):
            items[t["id"]]["state"] = "NOT_YET"
    return {**status, "items": items}


def main(out_dir: str, status_path: str) -> None:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    book = json.loads(BOOK.read_text(encoding="utf-8"))
    status = json.loads(Path(status_path).read_text(encoding="utf-8"))
    (out / "eval.json").write_text(json.dumps(eval_cases()), encoding="utf-8")
    (out / "status_real.json").write_text(json.dumps(status), encoding="utf-8")
    (out / "expect_real.json").write_text(json.dumps(_stock_expect(book, status["items"])), encoding="utf-8")
    cyc = _cycle(book, status)
    (out / "status_cycle.json").write_text(json.dumps(cyc), encoding="utf-8")
    (out / "expect_cycle.json").write_text(json.dumps(_stock_expect(book, cyc["items"])), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
