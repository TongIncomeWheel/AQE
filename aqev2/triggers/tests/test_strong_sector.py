"""The desk's ONE strong-sector test (market_v2.sector_funnel, PM 5 Dec 2026): breadth, then the fund's trend and
leadership, then the top 5 of the survivors on breadth. No network."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import market_v2 as MV  # noqa: E402


def row(e, a50, stage=2, rsu=True):
    return {"etf": e, "name": e, "above_50": a50, "stage": stage, "rs": 1.0, "rs_rising": rsu}


def test_all_three_steps_must_pass():
    f = MV.sector_funnel([row("A", 81, stage=3), row("B", 77), row("C", 74), row("D", 65, stage=4),
                          row("E", 61, rsu=False), row("F", 23), row("G", 55, stage=None), row("H", None)])
    assert f["strong"] == ["B", "C"]
    by = f["by_etf"]
    assert "topping" in by["A"]["why"] and "falling" in by["E"]["why"] and "only 23%" in by["F"]["why"]
    assert by["G"]["why"].startswith("the fund's stage") and by["H"]["why"] == "breadth not read"
    assert [s["count"] for s in f["steps"]] == [6, 2, 2]


def test_top_five_cap_and_order():
    f = MV.sector_funnel([row(str(i), 90 - i) for i in range(8)])
    assert f["strong"] == ["0", "1", "2", "3", "4"]
    assert f["by_etf"]["5"]["strong"] is False and "outside the top 5" in f["by_etf"]["5"]["why"]


def test_exactly_half_passes_breadth_and_none_can_be_strong():
    assert MV.sector_funnel([row("A", 50.0)])["strong"] == ["A"]
    assert MV.sector_funnel([row("A", 49.9)])["strong"] == []
