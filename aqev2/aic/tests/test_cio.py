"""The CIO view (PM, 23 Dec 2026: "it's just rule reading"): the arithmetic behind it, and that a run cannot ship without it."""
import json
import sys
from pathlib import Path

import pandas as pd

A = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(A / "aic"), str(A)]
import cio_facts as CF  # noqa: E402
import validate as V  # noqa: E402


def test_payoff_counts_the_room_in_risks():
    p = CF.payoff(107.79, 104.91, 107.2, 113.91, 2.36)
    assert (p["risk_pct"], p["room_to_high_r"], p["clear_air"]) == (2.7, 2.1, False)
    at_high = CF.payoff(343.88, 325.52, 337.92, 343.88, 8.55)
    assert at_high["room_to_high_r"] == 0 and at_high["clear_air"]
    assert CF.payoff(100, 101, 99, 120, 2) is None and CF.payoff(None, 9, 9, 9, 1) is None


def test_growth_needs_the_same_quarter_a_year_ago():
    q = [{"date": f"2026-0{i}-01", "revenue": 100 + i, "operatingIncome": 10} for i in range(1, 6)]
    assert CF.growth(q)["revenue_growth_pct"] == 4 and CF.growth(q[:4]) is None


def test_record_uses_earlier_runs_only():
    C = pd.DataFrame({"AA": [10.0, 11, 12], "SPY": [100.0, 100, 101]}, index=["2026-12-01", "2026-12-02", "2026-12-03"])
    arch = [{"session": s, "names": [{"ticker": "AA", "verdict": "ADVANCE", "counts": {"ADVANCE": 3}}]} for s in ("2026-12-01", "2026-12-03")]
    r = CF.record(C, arch, "2026-12-03")
    assert r["picks"] == 1 and r["average_pct"] == 20.0 and r["average_sp500_pct"] == 1.0
    assert CF.record(C, [], "2026-12-03")["average_pct"] is None


def test_a_run_with_picks_needs_the_cio_view():
    doc = {"cio": {}, "advance_notes": [{"ticker": "AA", "cio": {"rank": 1}}, {"ticker": "BB", "cio": {"rank": 1}}]}
    assert len(V.check_cio(doc, ["AA", "BB"], None)) == 3
    doc["cio"], doc["advance_notes"][1]["cio"]["rank"] = {"headline": "x"}, 2
    assert V.check_cio(doc, ["AA", "BB"], {"names": {}}) == [] and V.check_cio({"advance_notes": []}, [], None) == []


def test_figures_in_the_cio_view_are_checked():
    n = {"ticker": "AA", "why_agreed": "x", "dissent": "x", "cio": {"rank": 1, "call": "Up 77.7% since.", "read": "x", "payoff": "x", "drop_if": "x"}}
    doc = {"session": "s", "verdict": "x", "market_context": "x", "advance_notes": [n], "hold_note": "x", "pass_note": "x", "what_changes_the_call": "x"}
    assert any("cio.call" in i for i in V.check_chair("s", doc, set(), set()))


def test_the_page_shows_it_on_every_screen():
    h = (A / "dist" / "index.html").read_text(encoding="utf-8")
    for s in ("h+=cioTop(A)", "${cioList(L.session)}", "cioShort(tk,", "A.chair.cio.headline"):
        assert s in h
