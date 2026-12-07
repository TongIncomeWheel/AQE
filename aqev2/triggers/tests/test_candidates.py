"""A ticked name is watched on its own module's levels (PM, 7 Dec), the gate still holds GO, and a name with no level says why."""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import candidates as CD  # noqa: E402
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


def test_without_the_tick_a_trendscan_line_is_not_a_firm_buy_level():
    r = tier.stock_state(_stock(True), _rows(cand=False), ITEMS, False, True, None)
    assert r["word"] == "Met, not clean" and "holding" in r["reason"]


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
    for tk, v in c["names"].items():
        assert v["triggers"] and all(t["sources"] and t["texts"] and t["id"] for t in v["triggers"]), tk
