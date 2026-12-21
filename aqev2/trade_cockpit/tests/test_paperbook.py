"""The paper book's moves (paperbook.py): what one click on the Cockpit page writes, and what the engine refuses at the monitor's next check."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from aqev2.trade_cockpit import engine as E  # noqa: E402
from aqev2.trade_cockpit import paperbook as PB  # noqa: E402

SCHED = {"key": "paper_book", "per_share": 0.0145, "minimum": 1.99}
AT, WORDS = "2026-12-18T23:31:00+08:00", "Fri 18 Dec 23:31 SGT"
PCTS = [10, 20, 25, 33, 50]


def ticket(**k):
    return {"id": "BB-20261218-2331", "review_id": "r1", "ticker": "BB", "shares": 100, "entry": 13.17, "stop": 12.67, "stop_source": "Day's low: the low of today's regular session",
            "shares_seen": 100, "at_iso": AT, "at_words": WORDS, "kind": "market", "price_at_iso": AT, **k}


def book():
    return PB.enter({"version": 1, "trades": []}, ticket())


def lots(doc, tk="BB"):
    return [t for t in doc["trades"] if t["status"] == "open" and not t.get("trim_of") and t["ticker"] == tk]


def test_entry_carries_the_original_stop_its_source_and_the_shares_seen():
    t = book()["trades"][0]
    assert (t["stop"], t["initial_stop"], t["stop_shares"], t["initial_shares"], t["shares_seen"]) == (12.67, 12.67, 100, 100, 100)
    assert t["stop_source"].startswith("Day's low") and t["cockpit"] and t["from"] == "Cockpit (paper)" and t["add_to"] is None
    assert PB.check_book(book(), 620, SCHED) == []


def test_one_review_writes_one_paper_trade():
    with pytest.raises(E.Refuse, match="already used"):
        PB.enter(book(), ticket())


def test_more_shares_than_seen_or_a_wrong_side_stop_is_refused():
    with pytest.raises(E.Refuse, match="More shares than you saw"):
        PB.enter({"trades": []}, ticket(shares=120))
    with pytest.raises(E.Refuse, match="wrong side"):
        PB.enter({"trades": []}, ticket(stop=13.50))
    with pytest.raises(E.Refuse, match="missing"):
        PB.enter({"trades": []}, ticket(stop=None))


def test_an_add_is_its_own_lot_with_its_own_stop_and_not_a_new_trade():
    d = PB.enter(book(), ticket(id="BB-20261218-2340", review_id="r2", shares=50, shares_seen=50, entry=13.60, stop=13.20))
    a, b = lots(d)
    assert b["add_to"] == a["id"] and (b["stop"], b["initial_stop"]) == (13.20, 13.20)
    v = E.lots_view([a, b])
    assert v["shares"] == 150 and abs(v["entry"] - (100 * 13.17 + 50 * 13.60) / 150) < 1e-9 and abs(v["original_stop"] - (100 * 12.67 + 50 * 13.20) / 150) < 1e-9
    rem = E.reminders(d["trades"], [], "2026-12-18", lambda iso: "2026-12-18", {"max_trades_per_day": 3, "max_at_risk": 3})
    assert rem["trades_today"] == 1


@pytest.mark.parametrize("pct", PCTS)
def test_m1_after_every_trim_stop_shares_equal_shares_held(pct):
    d = book()
    for _ in range(3):
        d = PB.trim(d, "BB", pct, 14.00, AT, WORDS, PCTS)
        for t in lots(d):
            assert t["stop_shares"] == t["shares"] and t["initial_stop"] == 12.67 and t["initial_shares"] == 100
    sold = sum(t["shares"] for t in d["trades"] if t.get("trim_of"))
    assert sold + sum(t["shares"] for t in lots(d)) == 100


def test_a_trim_is_its_own_closed_record_and_r_counts_it_in():
    d = PB.close_all(PB.trim(book(), "BB", 50, 14.17, AT, WORDS, PCTS), "BB", 12.67, AT, WORDS)
    r = E.closed_r(d["trades"])
    assert len(r) == 1 and r[0]["r"] == E.rnd((50 * 1.00 + 50 * -0.50) / (100 * 0.50), 2)      # +0.5R: half out at +2R, half at -1R


def test_trim_refusals():
    with pytest.raises(E.Refuse, match="not one of the buttons"):
        PB.trim(book(), "BB", 40, 14.0, AT, WORDS, PCTS)
    with pytest.raises(E.Refuse, match="no price"):
        PB.trim(book(), "BB", 25, None, AT, WORDS, PCTS)
    with pytest.raises(E.Refuse, match="less than one share"):
        PB.trim(PB.enter({"trades": []}, ticket(shares=3, shares_seen=3)), "BB", 10, 14.0, AT, WORDS, PCTS)
    with pytest.raises(E.Refuse, match="no open"):
        PB.trim(book(), "ZZ", 25, 14.0, AT, WORDS, PCTS)


def test_move_stop_keeps_the_original_stop_so_r_is_unchanged():
    d = PB.move_stop(book(), "BB", 13.00, 13.50, AT)
    t = lots(d)[0]
    assert (t["stop"], t["initial_stop"], t["stop_set_at_iso"]) == (13.00, 12.67, AT)
    assert E.lots_view([t])["r_per_share"] == pytest.approx(0.50)
    with pytest.raises(E.Refuse, match="fill at once"):
        PB.move_stop(book(), "BB", 13.60, 13.50, AT)
    with pytest.raises(E.Refuse, match="not a number"):
        PB.move_stop(book(), "BB", "abc", 13.50, AT)


def test_a_trade_from_before_the_cockpit_gets_its_original_stop_on_the_record_before_the_stop_moves():
    old = {"trades": [{"id": "DIS-1", "ticker": "DIS", "shares": 17, "entry": 133.21, "stop": 115.11, "status": "open"}]}
    t = lots(PB.move_stop(old, "DIS", 120.0, 130.0, AT), "DIS")[0]
    assert (t["initial_stop"], t["stop"], t["stop_shares"]) == (115.11, 120.0, 17)


def test_stop_to_breakeven_is_the_entry_plus_both_fees():
    d = PB.to_breakeven(book(), "BB", 14.00, SCHED, AT)
    be = E.breakeven("long", 13.17, 100, SCHED, 0.0)
    assert lots(d)[0]["stop"] == be and be == 13.21          # two $1.99 minimum fees over 100 shares: 4 cents
    with pytest.raises(E.Refuse, match="already at or above breakeven"):
        PB.to_breakeven(d, "BB", 14.00, SCHED, AT)
    with pytest.raises(E.Refuse, match="fill at once"):
        PB.to_breakeven(book(), "BB", 13.20, SCHED, AT)


def test_close_all_ends_flat_and_logs_it():
    d = PB.close_all(book(), "BB", 13.90, AT, WORDS)
    assert lots(d) == [] and d["trades"][0]["exit"] == 13.90 and d["trades"][0]["exit_reason"] == "Close all (Cockpit)"
    assert [e["kind"] for e in d["cockpit_log"]] == ["Buy", "Close"]
    with pytest.raises(E.Refuse, match="no price"):
        PB.close_all(book(), "BB", None, AT, WORDS)


def test_nothing_changes_the_book_it_was_given():
    d = book()
    before = repr(d)
    PB.trim(d, "BB", 25, 14.0, AT, WORDS, PCTS), PB.move_stop(d, "BB", 13.0, 13.5, AT), PB.close_all(d, "BB", 13.9, AT, WORDS)
    assert repr(d) == before


def test_the_engine_names_a_trade_the_page_should_not_have_written():
    d = book()
    d["trades"][0].update({"shares": 5000, "initial_shares": 5000, "stop_shares": 5000, "shares_seen": 5000})
    assert "more than your 1R" in PB.check_book(d, 620, SCHED)[0]["reason"]
    d = book()
    d["trades"][0]["stop_shares"] = 150
    assert "covers 150 shares but 100 are held" in PB.check_book(d, 620, SCHED)[0]["reason"]
    d = book()
    d["trades"][0].update({"shares": 120, "initial_shares": 120, "stop_shares": 120})
    assert "more than the 100 you saw" in PB.check_book(d, 620, SCHED)[0]["reason"]
    d = book()
    d["trades"][0].update({"stop": None})
    assert "no stop" in PB.check_book(d, 620, SCHED)[0]["reason"]
    hand = {"trades": [{"id": "X", "ticker": "X", "shares": 9999, "entry": 10, "stop": 1, "status": "open"}]}
    assert PB.check_book(hand, 620, SCHED) == []            # a trade typed by hand in the paper book is the PM's own: not the Cockpit's to refuse
