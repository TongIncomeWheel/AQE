"""Short-term leadership (aqev2/leadership.py): the 1/3/5-session changes, the ranks, the longer rank, the rotation
tags and the rotation flag + sentence."""
import sys
from pathlib import Path

import pandas as pd

import importlib.util

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# Loaded by file path under its own name: daily_scan/leadership.py (the Leadership pass) is also a module called "leadership",
# and in one pytest run whichever is imported first would win.
_spec = importlib.util.spec_from_file_location("money_leadership", Path(__file__).resolve().parents[1] / "leadership.py")
L = importlib.util.module_from_spec(_spec)
sys.modules["money_leadership"] = L
_spec.loader.exec_module(L)


def _sec(name, r5, rl, chg5=0.0):
    return {"name": name, "rank_5d": r5, "rank_long": rl, "chg_5d": chg5, "rotation": L.rotation_tag(r5, rl)}


def test_changes_close_to_close():
    c = [100, 101, 102, 103, 104, 110]
    ch = L.changes(c)
    assert ch["chg_1d"] == round((110 / 104 - 1) * 100, 2)
    assert ch["chg_3d"] == round((110 / 102 - 1) * 100, 2)
    assert ch["chg_5d"] == 10.0


def test_changes_too_little_history_is_none():
    assert L.changes([100, 101, 102]) == {"chg_1d": 0.99, "chg_3d": None, "chg_5d": None}


def test_rank_desc_largest_first_none_stays_none_ties_keep_order():
    r = L.rank_desc({"A": 1.0, "B": 5.0, "C": None, "D": 1.0})
    assert r == {"A": 2, "B": 1, "C": None, "D": 3}


def test_long_rank_passers_first_then_breadth():
    def row(etf, a50, passes, rank=None):
        return {"etf": etf, "breadth": {"above_50": a50},
                "strength": {"breadth": passes, "trend": passes, "leadership": passes, "rank": rank}}
    rows = [row("XLC", 55, False), row("XLV", 53, True, 1), row("XLRE", 38, False), row("XLE", None, False),
            row("XLK", 34, False)]
    lr = L.long_rank(rows)
    # Health Care passes the first two steps of the strong test, so it is first even with less breadth than Communication
    assert lr == {"XLV": 1, "XLC": 2, "XLRE": 3, "XLK": 4, "XLE": 5}


def test_long_rank_two_passers_keep_the_tests_order():
    rows = [{"etf": "A", "breadth": {"above_50": 70}, "strength": {"breadth": True, "trend": True, "leadership": True, "rank": 1}},
            {"etf": "B", "breadth": {"above_50": 60}, "strength": {"breadth": True, "trend": True, "leadership": True, "rank": 2}},
            {"etf": "C", "breadth": {"above_50": 90}, "strength": {"breadth": True, "trend": False, "leadership": True}}]
    assert L.long_rank(rows) == {"A": 1, "B": 2, "C": 3}


def test_rotation_tags():
    assert L.rotation_tag(1, 6) == "rising"      # top 3 short, outside top 3 long
    assert L.rotation_tag(3, 4) == "rising"
    assert L.rotation_tag(3, 3) is None          # top 3 on both
    assert L.rotation_tag(9, 1) == "fading"      # top 3 long, outside top 5 short
    assert L.rotation_tag(6, 3) == "fading"
    assert L.rotation_tag(5, 1) is None          # still in the 5-day top 5
    assert L.rotation_tag(4, 8) is None
    assert L.rotation_tag(None, 1) is None and L.rotation_tag(1, None) is None


def test_rotation_flag_on_when_the_longer_leader_fades():
    # 17 Dec: money in technology for days, Health Care first on the longer rank but 9th on five days
    secs = [_sec("Technology", 1, 5, 6.2), _sec("Communication", 2, 4, 3.1), _sec("Industrials", 3, 2, 2.0),
            _sec("Health Care", 9, 1, -0.7), _sec("Real Estate", 4, 3, 1.0)]
    r = L.rotation(secs)
    assert r["flag"] is True
    assert r["fading"] == ["Health Care"] and r["rising"] == ["Technology", "Communication"]
    assert r["text"].startswith("Money is rotating: Technology leads the last 5 days (+6.2%)")
    assert "Health Care, first on the longer rank, is 9th (-0.7%)" in r["text"]
    assert "falling least" not in r["text"]


def test_rotation_flag_off_when_only_a_lower_leader_fades():
    secs = [_sec("Technology", 1, 5, 2.0), _sec("Health Care", 4, 1, 0.5), _sec("Communication", 8, 2, -1.0),
            _sec("Real Estate", 2, 3, 1.0), _sec("Energy", 3, 9, 0.9)]
    r = L.rotation(secs)
    assert r["flag"] is False
    assert r["fading"] == ["Communication"]
    assert r["text"].startswith("No rotation at the top: Health Care, first on the longer rank, is 4th")
    assert "Communication, second on the longer rank, is 8th" in r["text"]
    assert "Technology (1st)" in r["text"] and "Energy (3rd)" in r["text"]


def test_rotation_all_down_says_falling_least():
    secs = [_sec("Real Estate", 1, 3, -1.0), _sec("Technology", 3, 5, -2.7), _sec("Health Care", 7, 1, -4.1),
            _sec("Communication", 2, 2, -2.3)]
    r = L.rotation(secs)
    assert r["flag"] is True and "falling least" in r["text"]


def test_rotation_not_read_is_loud():
    r = L.rotation([_sec("Technology", 1, None)], long_ok=False, why_not="data.json is not there")
    assert r["flag"] is False and r["text"] == "Rotation not read: data.json is not there."


def test_sector_list_matches_the_sectors_tab():
    import brief
    assert L.SECTORS == brief.SECTORS


def _panel(n=10):
    dates = pd.bdate_range("2026-12-01", periods=n)
    rows = []
    for i, (etf, _) in enumerate(L.SECTORS):
        for j, d in enumerate(dates):
            rows.append({"date": d, "ticker": etf, "close": 100 + j * (i - 5) * 0.1})
    return pd.DataFrame(rows)


def test_build_without_data_json_is_partial_and_says_why():
    doc = L.build(_panel(), None)
    assert doc["status"] == "PARTIAL"
    assert "longer rank not read" in doc["reason"]
    assert len(doc["sectors"]) == 11 and all(s["rank_long"] is None for s in doc["sectors"])
    assert doc["rotation"]["flag"] is False and doc["rotation"]["text"].startswith("Rotation not read")
    # the biggest 5-day gain is Materials (the last fund, steepest rise)
    assert doc["leaders_short"][0] == "Materials" and len(doc["leaders_short"]) == 3
    for key in ("status", "reason", "as_of", "built_at", "sectors", "themes", "leaders_short", "rotation"):
        assert key in doc


def test_build_with_no_prices_is_unavailable():
    doc = L.build(None, None)
    assert doc["status"] == "UNAVAILABLE" and doc["reason"] and doc["sectors"] == []


def test_build_reads_the_longer_rank_from_data_json():
    p = _panel()
    as_of = str(p["date"].max())[:10]
    rows = [{"etf": e, "name": n, "breadth": {"above_50": 90 - i * 5},
             "strength": {"breadth": i == 0, "trend": i == 0, "leadership": i == 0, "rank": 1 if i == 0 else None, "strong": i == 0}}
            for i, (e, n) in enumerate(L.SECTORS)]
    data = {"meta": {"session": as_of}, "brief": {"status": "OK", "sectors": {"rows": rows}}}
    doc = L.build(p, data)
    by = {s["etf"]: s for s in doc["sectors"]}
    assert by["XLK"]["rank_long"] == 1 and by["XLK"]["strong"] is True
    assert by["XLK"]["rotation"] == "fading"           # Technology falls steepest in the fake panel
    assert doc["rotation"]["flag"] is True
    # a longer rank from another close is refused, loudly
    data["meta"]["session"] = "2026-11-01"
    doc2 = L.build(p, data)
    assert all(s["rank_long"] is None for s in doc2["sectors"]) and "2026-11-01" in doc2["reason"]
