"""A ticked name is watched on its own module's levels (PM, 7 Dec), the gate still holds GO, and a name with no level says why."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import armed as AR  # noqa: E402
import candidates as CD  # noqa: E402
import check  # noqa: E402
import tier  # noqa: E402

DIST = HERE.parents[1] / "dist"


def _hit(t, status, up=(50.0, 60.0), lo=(40.0, 45.0), close=55.0):
    return {"ticker": t, "name": t, "close": close, "status": status, "kind": "Symmetrical triangle",
            "detail": {"Pattern": "Symmetrical triangle", "Status": status, "Upper line": up[1], "Lower line": lo[1]},
            "draw": {"levels": [], "zones": [], "series": [], "lines": [{"x0": 1, "p0": up[0], "x1": 103, "p1": up[1], "t": "Upper"},
                                                                         {"x0": 1, "p0": lo[0], "x1": 103, "p1": lo[1], "t": "Lower"}]}}


def _scans():
    return {"session": "2026-12-04", "scans": [
        {"title": "Triangle or wedge (weekly chart)", "tf": "Weekly", "hits": [_hit("FORM", "forming"), _hit("UP", "broke up", close=62.0), _hit("DOWN", "broke down", close=38.0)]},
        {"title": "Trend template (strength list)", "tf": "Daily", "hits": [{"ticker": "TT", "name": "TT", "close": 10.0, "detail": {}}]},
    ]}


def test_forming_triangle_acts_above_the_upper_line_and_is_wrong_below_the_lower_line():
    items, none = CD.trendscan_levels(_scans())
    f = {(i["role"], i["kind"]): i for i in items["FORM"]}
    assert set(f) == {("acts", "close_above"), ("wrong", "close_below")}
    assert f[("acts", "close_above")]["level"] == 60.0 and f[("wrong", "close_below")]["level"] == 45.0   # the line's value at the latest bar (p1), not p0
    assert "slopes" in f[("acts", "close_above")]["plain"]


def test_broken_up_triangle_is_only_wrong_on_a_close_back_below_the_upper_line():
    items, _ = CD.trendscan_levels(_scans())
    u = items["UP"]
    assert [(i["role"], i["kind"], i["level"]) for i in u] == [("wrong", "close_below", 60.0)]
    assert "No fresh buy level" in u[0]["plain"]


def test_broke_down_and_lists_without_a_line_give_no_level_and_say_why():
    items, none = CD.trendscan_levels(_scans())
    assert "DOWN" not in items and "broke down" in none["DOWN"][0]
    assert "TT" not in items and "draws no line" in none["TT"][0]


def _stock(gate_ok: bool):
    return {"ticker": "X", "ref": {"close": 100.0}, "blocked_by": [], "entry": None, "exempt": {"advance": False, "rebound": False},
            "gate": {"group": gate_ok, "theme": False, "rs": gate_ok, "rs_rank": 0.69 if not gate_ok else 0.9}}


def _rows(cand=True):
    a = {"id": "a", "ticker": "X", "scope": "stock", "role": "acts", "kind": "close_above", "level": 100.0, "sources": ["TrendScan: Triangle or wedge (weekly chart)"], "valid_until": "2026-12-20"}
    w = {"id": "w", "ticker": "X", "scope": "stock", "role": "wrong", "kind": "close_below", "level": 96.0, "sources": ["TrendScan: Triangle or wedge (weekly chart)"], "valid_until": "2026-12-20"}
    if cand:
        a["cand"] = w["cand"] = True
    return [a, w]


ITEMS = {"a": {"state": "AWAITING_CLOSE", "price": 100.8, "dist_pct": -0.8}, "w": {"state": "NOT_YET", "price": 100.8, "dist_pct": 4.8}}


def test_a_ticked_name_crossing_its_own_level_is_go_when_it_passes_the_gate():
    r = tier.stock_state(_stock(True), _rows(), ITEMS, False, True, None)
    assert r["word"] == "ACT" and r["gate_hold"] is None


def test_the_gate_holds_go_on_a_ticked_name_and_the_tile_says_so():
    r = tier.stock_state(_stock(False), _rows(), ITEMS, False, True, None)
    assert r["word"] == "Met, not clean" and r["reason"].startswith("the gate holds GO")
    assert "not an RS leader (RS 69 of 100; the gate needs 80)" in r["reason"] and r["gate_hold"] == r["reason"]


def test_the_firm_source_check_is_gone_and_the_funnel_set_up_stage_covers_it():
    """FUNNEL.md row 21 is removed (row 6 covers it): with no funnel, a TrendScan line is no longer held by a "firm source" check;
    with the funnel on, a level that is not a named set-up stops at the Set-up stage."""
    r = tier.stock_state(_stock(True), _rows(cand=False), ITEMS, False, True, None)
    assert "holding" not in (r["reason"] or "") and "no scanner or advancing voice" not in str(r.get("checks"))


def test_every_shortlisted_name_has_levels_or_says_why_not():
    b = json.loads((DIST / "triggers.json").read_text(encoding="utf-8"))
    sl = json.loads((DIST / "shortlist.json").read_text(encoding="utf-8"))["items"] if (DIST / "shortlist.json").exists() else []
    stocks = {s["ticker"]: s for s in b["stocks"]}
    lv = {t["ticker"] for t in b["triggers"] if t["scope"] == "stock"}
    for e in sl:
        s = stocks[e["t"]]   # never vanishes
        assert e["t"] in lv or (s.get("no_levels") and ":" in s["no_levels"]), e["t"]
    c = b["candidates"]
    assert c["names_with_levels"] == len(c["names"]) and c["levels"] > 0
    for tk in c["names"]:
        v = AR.cand_entry(c, tk)
        assert v["triggers"] and all(t["sources"] and t["texts"] and t["id"] for t in v["triggers"]), tk
    # every ticked name has levels (PM, 7 Dec: "I picked them from our available scanners today"), unless its chart cannot be read, which says so
    for e in sl:
        assert e["t"] in lv or "Desk standard levels:" in (stocks[e["t"]].get("no_levels") or ""), e["t"]


# ---------------------------------------------------------------- the desk's standard levels (PM, 7 Dec)
def _panel(tmp_path, tickers=("STD",), n=60, session="2026-12-04"):
    import pandas as pd
    days = pd.bdate_range(end=session, periods=n)
    rows = []
    for tk in tickers:
        for i, d in enumerate(days):
            c = 100.0 + i   # a steady climb: close 100..159
            rows.append({"date": d, "ticker": tk, "open": c, "high": c + 2.0, "low": c - 1.0, "close": c, "volume": 1000})
    p = tmp_path / "panel.parquet"
    pd.DataFrame(rows).to_parquet(p)
    return p


def test_standard_levels_are_the_20_day_high_the_21_day_average_and_the_50_day_average(tmp_path):
    import pandas as pd
    p = _panel(tmp_path)
    items, none, st = CD.standard_levels(["STD"], "2026-12-04", p)
    assert st["status"] == "OK" and not none
    closes = pd.Series([100.0 + i for i in range(60)])
    want = {("acts", "close_above"): 161.0,   # the highest high of the last 20 sessions: 159 + 2
            ("acts", "price_below"): round(float(closes.ewm(span=21, adjust=False).mean().iloc[-1]), 2),
            ("wrong", "close_below"): round(float(closes.tail(50).mean()), 2)}   # 134.5
    got = {(i["role"], i["kind"]): i["level"] for i in items["STD"]}
    assert got == want and got[("wrong", "close_below")] == 134.5
    assert all(i["source"] == CD.STD_SOURCE == "Desk standard levels (no set-up on the chart)" for i in items["STD"])
    plain = " ".join(i["plain"] for i in items["STD"])
    assert "a close above its 20-day high, 161.00: the stock breaking out of its last month's range" in plain
    assert "a pullback to its 21-day average" in plain and "the moving-average pullback entry" in plain
    assert "wrong on a close below its 50-day average, 134.50" in plain


def test_standard_levels_use_only_bars_up_to_the_books_session(tmp_path):
    p = _panel(tmp_path, n=60, session="2026-12-07")   # the file runs one session past the book
    items, none, _ = CD.standard_levels(["STD"], "2026-12-04", p)
    assert {(i["role"], i["kind"]): i["level"] for i in items["STD"]}[("acts", "close_above")] == 160.0   # 158 + 2: the 7 Dec bar is not read


def test_standard_levels_say_why_when_the_chart_cannot_be_read(tmp_path):
    p = _panel(tmp_path, n=30)
    items, none, _ = CD.standard_levels(["STD", "NOPE"], "2026-12-04", p)
    assert not items and "only 30 sessions" in none["STD"][0] and "only 0 sessions" in none["NOPE"][0]
    items, none, st = CD.standard_levels(["STD"], "2026-12-04", tmp_path / "missing.parquet")
    assert st["status"] == "MISSING" and "is not on this machine" in st["reason"] and none["STD"][0].startswith("Desk standard levels:")


def test_standard_levels_apply_only_to_names_no_module_gives_a_level(tmp_path, monkeypatch):
    p = _panel(tmp_path, tickers=("FORM", "TT", "TICK"))
    monkeypatch.setattr(CD.S, "daily_scan", lambda: ({"status": "MISSING", "reason": "test"}, []))
    monkeypatch.setattr(CD.S, "entry_scanner", lambda *a, **k: ({"status": "MISSING", "reason": "test"}, []))
    monkeypatch.setattr(CD.S, "aic", lambda: ({"status": "MISSING", "reason": "test"}, []))
    sc = _scans()
    monkeypatch.setattr(CD.S, "_load", lambda name: ({**sc, "status": "OK"}, None) if name == "chart_scans.json" else (None, "test"))
    c = CD.build(extra=["TICK"], panel_path=p)
    std = lambda tk: [i for i in c["items"].get(tk, []) if i["source"] == CD.STD_SOURCE]
    assert not std("FORM") and len(c["items"]["FORM"]) == 2          # TrendScan's own lines: no standard levels on top
    assert len(std("TT")) == 3 and "draws no line" in c["standard"]["TT"][0]   # listed, no level -> the three standard levels
    assert len(std("TICK")) == 3 and c["standard"]["TICK"] == ["no module lists it today"]   # ticked, listed nowhere
    assert "TT" not in c["none"] and c["status"]["Desk standard levels"]["status"] == "OK"


def _std_rows():
    src = [CD.STD_SOURCE]
    return [{"id": "b", "ticker": "X", "scope": "stock", "role": "acts", "kind": "close_above", "level": 110.0, "sources": src, "valid_until": "2026-12-20", "cand": True},
            {"id": "p", "ticker": "X", "scope": "stock", "role": "acts", "kind": "price_below", "level": 100.0, "sources": src, "valid_until": "2026-12-20", "cand": True},
            {"id": "w", "ticker": "X", "scope": "stock", "role": "wrong", "kind": "close_below", "level": 96.0, "sources": src, "valid_until": "2026-12-20", "cand": True}]


def test_the_bounce_off_the_pullback_level_is_go_on_a_ticked_name_that_passes_the_gate():
    # PM, 11 Dec ("clean up the stray GOs"): the bounce back above the 21-day level is the entry, not the touch
    items = {"b": {"state": "NOT_YET", "price": 100.6, "dist_pct": 9.3}, "p": {"state": "AWAITING_CLOSE", "price": 100.6, "dist_pct": -0.6, "undercut": "today", "low": 99.7},
             "w": {"state": "NOT_YET", "price": 100.6, "dist_pct": 4.6}}
    r = tier.stock_state(_stock(True), _std_rows(), items, False, True, None)
    assert r["word"] == "ACT" and r["stop"] == 96.0 and round(r["ext"], 2) == 0.6
    assert r["checks"]["level"]["text"].startswith("reclaimed 100.00 today: the low 99.70 was under it, now 100.60")
    r = tier.stock_state(_stock(False), _std_rows(), items, False, True, None)
    assert r["word"] == "Met, not clean" and r["reason"].startswith("the gate holds GO")


def test_a_pullback_bounce_is_not_held_by_a_bearish_call_it_is_said_as_context():
    items = {"b": {"state": "NOT_YET", "price": 100.6, "dist_pct": 9.3}, "p": {"state": "AWAITING_CLOSE", "price": 100.6, "dist_pct": -0.6, "undercut": "today", "low": 99.7},
             "w": {"state": "NOT_YET", "price": 100.6, "dist_pct": 4.6}}
    r = tier.stock_state(_stock(True), _std_rows(), items, False, True, None, call="MILDLY BEARISH")
    # PM ruled 19 Dec ("Drop weather as block"): the call is said on the check, never a hold (FUNNEL.md row 20)
    assert r["word"] == "ACT" and r["checks"]["pullback_market"]["ok"] and "context only" in r["checks"]["pullback_market"]["text"]
    assert tier.stock_state(_stock(True), _std_rows(), items, False, True, None, call="NEUTRAL")["word"] == "ACT"
    # a breakout is not held by the call
    brk = {**items, "b": {"state": "AWAITING_CLOSE", "price": 110.5, "dist_pct": -0.45}, "p": {"state": "NOT_YET", "price": 110.5, "dist_pct": 9.5}}
    r = tier.stock_state(_stock(True), _std_rows(), brk, False, True, None, call="BEARISH")
    assert "market is called" not in r["reason"] and "pullback_market" not in r["checks"]   # (held only by the 8% stop cap in this made-up case)


def test_under_the_pullback_level_is_ready_not_go():
    items = {"b": {"state": "NOT_YET", "price": 99.4, "dist_pct": 10.7}, "p": {"state": "UNDERCUT", "price": 99.4, "dist_pct": -0.6, "low": 99.1},
             "w": {"state": "NOT_YET", "price": 99.4, "dist_pct": 3.4}}
    r = tier.stock_state(_stock(True), _std_rows(), items, False, True, None)
    assert r["word"] == "At pullback" and tier.tier_of(r) == "ready"
    assert r["reason"] == "at or under 100.00, the pullback level, now 99.40: GO on a bounce back above it"


def test_the_checker_reads_the_pullback_level_as_a_bounce():
    t = {"role": "acts", "kind": "price_below", "level": 100.0, "sources": [CD.STD_SOURCE], "valid_until": "2026-12-20"}
    op = {"phase": "open", "session_date": "2026-12-11", "frac": 0.5, "checked_at": "x"}
    q = lambda price, low, pc=101.0: {"price": price, "high": price, "low": low, "volume": 1, "date": "2026-12-11", "prev_close": pc}
    assert check.evaluate(t, q(99.5, 99.2), op)["state"] == "UNDERCUT"                     # sliding through the level: not the entry
    o = check.evaluate(t, q(100.4, 99.6), op)
    assert o["state"] == "AWAITING_CLOSE" and o["undercut"] == "today"                     # dipped under and back above: the entry, read intraday (row 14)
    assert check.evaluate(t, q(100.4, 99.6), {**op, "phase": "closed"})["state"] == "MET"  # held on the close
    assert check.evaluate(t, q(100.5, 100.5, 99.0), op)["undercut"] == "prev_close"       # closed under it yesterday, back above today
    assert check.evaluate(t, q(101.0, 100.6), op)["state"] == "NEAR"                       # not touched yet


def test_the_pullback_level_reads_in_words_when_near():
    near = {"b": {"state": "NOT_YET", "price": 101.0, "dist_pct": 8.9}, "p": {"state": "NEAR", "price": 101.0, "dist_pct": 0.99}, "w": {"state": "NOT_YET", "price": 101.0, "dist_pct": 5.0}}
    r = tier.stock_state(_stock(True), _std_rows(), near, False, True, None)
    assert r["word"] == "Near" and r["reason"] == "1.0% above 100.00, the pullback level"


def test_standard_levels_are_watched_by_default():
    assert tier.tag(CD.STD_SOURCE) == "Desk standard levels" and tier.watched(_std_rows()[0], {})


# ---------------------------------------------------------------- AIC: a SKIP voice's levels are never used (PM, 7 Dec; "pass" before 12 Dec, still read)
def test_a_hold_name_uses_only_the_levels_of_voices_that_did_not_vote_pass(tmp_path, monkeypatch):
    its = [{"ticker": "H", "role": "acts", "kind": "close_above", "level": 50.0, "source": "AIC oneil (hold)", "session": "2026-12-04", "plain": "x"},
           {"ticker": "H", "role": "wrong", "kind": "close_below", "level": 47.0, "source": "AIC weis (pass)", "session": "2026-12-04", "plain": "x"},
           {"ticker": "P", "role": "wrong", "kind": "close_below", "level": 20.0, "source": "AIC weis (skip)", "session": "2026-12-04", "plain": "x"},
           {"_ctx": {"H": {"verdict": "HOLD", "name": "H"}, "P": {"verdict": "HOLD", "name": "P"}}}]
    monkeypatch.setattr(CD.S, "daily_scan", lambda: ({"status": "MISSING", "reason": "test"}, []))
    monkeypatch.setattr(CD.S, "entry_scanner", lambda *a, **k: ({"status": "MISSING", "reason": "test"}, []))
    monkeypatch.setattr(CD.S, "aic", lambda: ({"status": "OK", "reason": None, "session": "2026-12-04"}, [dict(x) for x in its]))
    monkeypatch.setattr(CD.S, "_load", lambda name: (None, "test"))
    c = CD.build(panel_path=tmp_path / "missing.parquet")
    assert [i["source"] for i in c["items"]["H"]] == ["AIC oneil (hold)"]   # the pass voice's wrong-if is dropped: it can never mark H broken
    assert "P" not in c["items"] and any("voted skip" in r for r in c["none"]["P"])
