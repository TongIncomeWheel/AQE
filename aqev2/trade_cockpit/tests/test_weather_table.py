"""The market weather table: the last close against now, one row per Weather check, with nothing shown live that was not read live."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from trade_cockpit import block as B  # noqa: E402
from trade_cockpit import weather_table as WT  # noqa: E402

CHK = [{"id": "a", "key": "qqq_daily", "group": "Trend", "label": "QQQ up", "cadence": "live", "build_ok": True, "value": "read at the first price check", "as_of": "2026-12-18"},
       {"id": "b", "key": "up4", "group": "Breadth", "label": "More up than down", "cadence": "daily", "build_ok": False, "value": "40 up and 60 down", "as_of": "2026-12-18"},
       {"id": "c", "key": "y2", "group": "Rates", "label": "2-year calm", "cadence": "daily", "build_ok": True, "value": "4.8%", "as_of": "2026-12-18"},
       {"id": "d", "key": "spread", "group": "Credit", "label": "Spread calm", "cadence": "daily", "build_ok": None, "value": None, "as_of": "2026-12-18"}]
BOOK = {"session": "2026-12-18", "weather": {"word": "NEUTRAL", "passed": 2, "known": 3, "checks": CHK}}
ITEMS = {"a": {"state": "NOT_MET", "live": True, "value": "QQQ 600", "read_at": "now", "close_value": "QQQ 650"}, "b": {"state": "MET", "live": True, "value": "81 up", "read_at": "now"},
         "c": {"state": "MET", "live": False, "not_refreshed": "the Treasury yield table publishes a day late"}, "d": {"state": "MANUAL", "live": False, "not_refreshed": "publishes a day late"}}
LMB = {"sectors": {"rows": [{"etf": "XLK", "name": "Technology", "rank": 1, "chg_pct": 1.2, "vs_spy_pts": 0.5}]}}
LEAD = {"as_of": "2026-12-18", "sectors": [{"etf": "XLK", "name": "Technology", "rank_1d": 4, "rank_5d": 2, "chg_1d": 0.1}]}


def table(items=ITEMS, phase="open", expected="2026-12-18", lmb=LMB, lead=LEAD):
    return WT.build(BOOK, items, lmb, {"word": "neutral", "live": True} if items else {"live": False}, phase, "Mon", "2026-12-21", expected, lead)


def test_each_signal_shows_the_close_against_now_and_names_what_turned():
    t = table()
    r = {x["id"]: x for x in t["rows"]}
    assert (r["a"]["change"], r["b"]["change"]) == ("worse", "better") and (t["better"], t["worse"]) == (1, 1)
    assert r["a"]["close"] == {"good": True, "value": "QQQ 650", "as_of": "2026-12-18"}
    assert t["status"] == "OK" and t["now"] == {"word": "Neutral", "met": 2, "of": 3, "read_live": 2}
    assert "Turned good: More up than down." in t["headline"] and "Turned bad: QQQ up." in t["headline"]


def test_a_signal_that_is_not_live_says_why_and_is_never_called_unchanged():
    r = {x["id"]: x for x in table()["rows"]}["c"]
    assert r["live"] == {"read": False, "good": None, "value": None, "at": None, "why_not": "the Treasury yield table publishes a day late"} and r["change"] is None


def test_before_the_open_only_the_close_side_is_filled():
    t = table(items=None, phase="premarket", lmb=None)
    assert t["status"] == "OK" and t["now"] is None and all(not x["live"]["read"] for x in t["rows"]) and "once the US market opens" in t["headline"]


def test_a_failed_live_read_a_stale_book_and_a_missing_book_are_loud():
    assert table(items=None)["status"] == "PARTIAL"
    t = table(expected="2026-12-19")
    assert t["status"] == "PARTIAL" and "2026-12-18 close, not the last session's" in t["reason"]
    failed = {**ITEMS, "b": {"state": "NOT_MET", "live": False, "not_refreshed": "the live read failed at this check: no rows"}}
    assert "More up than down" in table(items=failed)["reason"]
    assert WT.build({}, None, None, None, "open", "x", "2026-12-21")["status"] == "MISSING"


def test_sectors_show_the_places_gained_since_the_close():
    s = table()["sectors"]
    assert s["status"] == "OK" and s["rows"][0]["close_rank"] == 4 and s["rows"][0]["rank"] == 1 and s["rows"][0]["moved"] == 3
    assert table(lead=None)["sectors"]["status"] == "PARTIAL"


def test_the_filter_fields_come_from_the_list_first_and_the_committee_run_otherwise():
    e = {"ticker": "GKOS", "sector": "Healthcare", "on_his_rules": False, "source": "Committee pick", "committee_pick": {"text": "x"},
         "reads": {"committee": "ADVANCE (3 of 7 advance)", "daily_scan": "on the Daily Scan", "trendscan": "not on TrendScan"}}
    assert B._tags("GKOS", e, None, True) == {"sector": "Health Care", "sources": ["Daily Scan", "Committee pick", "Your shortlist"], "vote": {"verdict": "Advance", "advance": 3, "voters": 7}}
    f = {"sector": "Energy", "vote": {"verdict": "Hold", "advance": 2, "voters": 7}}
    assert B._tags("XOM", None, f, False, "Paper book") == {"sector": "Energy", "sources": ["Paper book"], "vote": f["vote"]}
    assert B._tags("ZZ", {"reads": {"committee": "not reviewed"}}, f, False)["vote"] is None   # the list's own word wins


def test_a_go_whose_stop_was_hit_afterwards_says_when():
    from datetime import datetime, timedelta
    t0 = datetime(2026, 12, 21, 9, 45, tzinfo=B.E.NY)
    bars = [{"t": t0 + timedelta(minutes=5 * i), "l": lo} for i, lo in enumerate([719.0, 722.0, 719.5, 725.0])]
    sig = {"bar_end_iso": "2026-12-21T09:50-05:00", "stop": 720.0}
    assert B._stop_hit(sig, bars) == "2026-12-21T23:00+08:00"      # the 09:45 candle made the GO: its own low does not count
    assert B._stop_hit({**sig, "stop": 700}, bars) is None and B._stop_hit(sig, None) is None and B._stop_hit({}, bars) is None
