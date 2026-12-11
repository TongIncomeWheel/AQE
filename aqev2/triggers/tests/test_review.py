"""The GO review (PM, 12 Dec) and the no-glitch rule: a missing quote never changes a tier."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review as RV  # noqa: E402
import tier as T  # noqa: E402

SECT = {"AAA": {"sector": "Healthcare", "etf": "XLV", "rank": 2, "of": 11, "assessment": "STRONG"},
        "BBB": {"sector": "Technology", "etf": "XLK", "rank": 8, "of": 11, "assessment": "MIXED"},
        "HHH": {"sector": "Healthcare", "etf": "XLV", "rank": 2, "of": 11, "assessment": "STRONG"}}
PAPER = {"trades": [{"id": "H1", "ticker": "HHH", "status": "open"}], "marks": {"H1": {"risk_r": 1.0, "pnl_r": 0.2}},
         "summary": {"open_risk_r": 1.0, "open_pnl_r": 0.2}, "headline": "1 paper trade open"}
GOOD_MK = ({"met": 10, "of": 16}, {"call": "NEUTRAL", "word": "Neutral", "sp_now": 7100, "mas": {"ma50": 7000, "ma200": 6900}, "nearest": {"text": "x"}})


def _book(**kw):
    s = {"ticker": "BBB", "sources": ["AIC", "Entry Scanner"], "aic": {"verdict": "ADVANCE", "counts": {"ADVANCE": 4, "HOLD": 3, "PASS": 0}, "voters": 7}}
    s.update(kw)
    return {"stocks": [s, {"ticker": "AAA", "sources": ["Desk standard levels"]}], "holidays": []}


def test_action_ready_needs_every_check():
    names = {"BBB": {"tier": "go", "changes": [{"to": "go", "from": "ready", "session_date": "2026-12-11"}]}}
    live = {"reads": {"BBB": {"verdict": "ADVANCE", "counts": {"ADVANCE": 5, "HOLD": 2}, "voters": 7, "at": "Sat 12 Dec 02:40 SGT", "session_date": "2026-12-11"}}}
    r0 = RV.block(_book(), names, {"BBB": {"pace": 1.3}}, PAPER, *GOOD_MK, "2026-12-11", SECT)
    assert r0["names"]["BBB"]["fails"] == ["conviction"] and "morning read (last close, stale)" in r0["names"]["BBB"]["line"]   # the morning read is never enough
    old = {"reads": {"BBB": {**live["reads"]["BBB"], "session_date": "2026-12-10"}}}
    assert RV.block(_book(), names, {"BBB": {"pace": 1.3}}, PAPER, *GOOD_MK, "2026-12-11", SECT, old)["names"]["BBB"]["grade"] == "REVIEW"   # yesterday's sitting
    r = RV.block(_book(), names, {"BBB": {"pace": 1.3}}, PAPER, *GOOD_MK, "2026-12-11", SECT, live)
    assert r["names"]["BBB"]["grade"] == "ACTION-READY" and r["action_ready"] == ["BBB"] and r["names"]["BBB"]["committee"]["read"] == "live"
    r2 = RV.block(_book(), names, {"BBB": {"pace": 0.4}}, PAPER, *GOOD_MK, "2026-12-11", SECT, live)
    assert r2["names"]["BBB"]["grade"] == "REVIEW" and r2["names"]["BBB"]["fails"] == ["volume"] and "volume is light" in r2["names"]["BBB"]["line"]


def test_standard_levels_alone_never_action_ready_and_sector_cap():
    names = {"AAA": {"tier": "go", "changes": []}}
    pap = {**PAPER, "marks": {"H1": {"risk_r": 1.8}}, "summary": {"open_risk_r": 1.8}}
    r = RV.block(_book(), names, {"AAA": {"pace": 2.0}}, pap, *GOOD_MK, "2026-12-11", SECT)
    v = r["names"]["AAA"]
    assert v["grade"] == "REVIEW" and "source" in v["fails"] and "book" in v["fails"]   # 1.8R + 0.5R > the 2R Healthcare cap
    assert "only desk standard levels" in v["line"] and "against its 2.00R cap" in v["line"]


def test_bearish_market_and_held_names_go_to_review():
    names = {"HHH": {"tier": "go", "changes": []}}
    bk = {"stocks": [{"ticker": "HHH", "sources": ["Daily Scan"], "scan": {"rise15": 50, "drop10": 30}}], "holidays": []}
    r = RV.block(bk, names, {"HHH": {"pace": 1.5}}, PAPER, {"met": 4, "of": 16}, {"call": "MILDLY BEARISH", "word": "Mildly bearish"}, "2026-12-11", SECT)
    v = r["names"]["HHH"]
    assert set(v["fails"]) == {"conviction", "market", "book"} and "already in the paper book" in v["line"] and "no committee has reviewed it" in v["line"]


def test_history_counts_go_days_and_repeat_flips():
    rec = {"tier": "go", "changes": [{"from": "go", "to": "waiting", "session_date": "2026-12-09"},
                                     {"from": "waiting", "to": "go", "session_date": "2026-12-11"}, {"from": "go", "to": "ready", "session_date": "2026-12-11"},
                                     {"from": "ready", "to": "go", "session_date": "2026-12-11"}]}
    h = RV.history(rec, "2026-12-11")
    assert h == {"go_3s": 2, "go_days_3s": 2, "go_today": 2, "repeat_today": 1}


def test_missing_quote_keeps_the_last_tier():
    book = {"triggers": [], "stocks": [{"ticker": "MDLN", "sources": ["AIC"]}]}
    prev = {"MDLN": {"tier": "go", "word": "ACT", "reason": "every condition is met", "since": "2026-12-11T14:33:45+00:00", "changes": []}}
    out = T.compute_names(book, {}, prev, "Sat 12 Dec 01:59 SGT", "2026-12-11T17:59:07+00:00", "2026-12-11", no_price={"MDLN"})
    assert out["MDLN"]["tier"] == "go" and out["MDLN"]["stale"] and out["MDLN"]["changes"] == []
    out2 = T.compute_names(book, {}, prev, "Sat 12 Dec 01:59 SGT", "2026-12-11T17:59:07+00:00", "2026-12-11")
    assert out2["MDLN"]["tier"] != "go"   # without the guard, no levels/price would have changed it
