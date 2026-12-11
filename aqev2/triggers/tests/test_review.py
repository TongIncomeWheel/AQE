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


def test_market_said_once_book_watch_and_price_note():
    """Polish (12 Dec): the market is said once at the top, not in every line; held names near the stop or with a live PASS are flagged;
    one stale price is one sentence in the header."""
    names = {"HHH": {"tier": "go", "changes": []}, "BBB": {"tier": "go", "changes": []}}
    bk = {"stocks": [{"ticker": "HHH", "sources": ["Daily Scan"]}, {"ticker": "BBB", "sources": ["AIC"]}], "holidays": []}
    pap = {"trades": [{"id": "H1", "ticker": "HHH", "status": "open", "stop": 99.0}, {"id": "K1", "ticker": "KKK", "status": "open", "stop": 50.0}],
           "marks": {"H1": {"risk_r": 0.5, "pnl_r": -0.4, "stop_dist_pct": 0.9, "stop_state": "OK"}, "K1": {"risk_r": 0.5, "stop_dist_pct": 6.0, "stop_state": "OK"}},
           "summary": {"open_risk_r": 1.0}, "headline": "2 paper trades open."}
    live = {"reads": {"KKK": {"verdict": "PASS", "counts": {"ADVANCE": 0, "HOLD": 1, "PASS": 6}, "voters": 7, "session_date": "2026-12-11"}}}
    r = RV.block(bk, names, {"HHH": {"pace": 0.4}, "BBB": {"pace": 0.4}}, pap, {"met": 4, "of": 16}, {"call": "MILDLY BEARISH", "word": "Mildly bearish"},
                 "2026-12-11", SECT, live, quotes={"ok": 330, "wanted": 331, "missing": [], "stale": ["OGN"]})
    assert "the market check fails for all of them" in r["headline"] and r["market"]["check"]["fails_for"] == 2
    assert all("market" in v["fails"] and "market is against" not in v["line"] for v in r["names"].values())
    assert r["book"]["watch"]["flags"] == {"H1": ["it is 0.9% above its stop 99.0"], "K1": ["the live committee passes on it (6 of 7)"]}
    assert "Held names to look at: HHH: it is 0.9% above its stop 99.0; KKK:" in r["book"]["line"]
    assert r["quotes_note"].startswith("Prices: 330 of 331 live this check; OGN had only an earlier day's price")
    assert RV.quotes_note(331, 331) == ""


def test_sector_rank_carries_both_bases(tmp_path):
    f = tmp_path / "sq.json"
    f.write_text('{"sectors": [{"etf": "XLK", "name": "Technology", "fund": {"chg_1d": -1.0}, "members": [{"ticker": "BBB"}]},'
                 ' {"etf": "XLV", "name": "Health Care", "fund": {"chg_1d": 0.5}, "members": [{"ticker": "AAA"}]}]}')
    m = RV.sector_map(f)
    assert m["AAA"]["sector"] == "Healthcare" and (m["AAA"]["rank"], m["AAA"]["move_rank"], m["AAA"]["chg_1d"]) == (2, 1, 0.5)
    assert (m["BBB"]["rank"], m["BBB"]["move_rank"], m["BBB"]["move_of"]) == (1, 2, 2)
