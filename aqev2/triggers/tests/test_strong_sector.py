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


def test_industry_funnel_breadth_and_top_30pct():
    """The desk's ONE strong-industry test (PM 6 Dec): half the stocks above the 50-day AND an average 6-month gain in the
    top 30% of industries; industries need 3+ stocks."""
    import numpy as np
    import pandas as pd
    dates = pd.bdate_range("2026-01-01", periods=200)
    rows, uni = [], {}
    # 10 industries x 3 stocks; industry k gains k*5% over the window; industry 9 doubles, then drops 8% in the last
    # 10 sessions: still the best 6-month gain, but its stocks are under their 50-day
    for k in range(10):
        for j in range(3):
            t = f"I{k}S{j}"
            uni[t] = {"industry": f"Ind{k}"}
            path = np.linspace(100, 100 * (1 + 0.05 * k), 200) if k < 9 else np.linspace(100, 200, 200)
            if k == 9:
                path[-10:] = path[-11] * np.linspace(1, 0.92, 10)
            rows += [{"ticker": t, "date": d, "close": c} for d, c in zip(dates, path)]
    uni["LONE"] = {"industry": "Solo"}
    rows += [{"ticker": "LONE", "date": d, "close": 100 + i} for i, d in enumerate(dates)]
    f = MV.industry_funnel(pd.DataFrame(rows), uni)
    assert f["status"] == "OK" and len(f["rows"]) == 10                       # "Solo" has 1 stock: not ranked
    assert f["strong"] == ["Ind8", "Ind7", "Ind6"]                            # percentile 70+ of 10 = Ind9..Ind6; Ind9 fails breadth
    r9 = next(r for r in f["rows"] if r["name"] == "Ind9")
    assert r9["gain"] and not r9["breadth"] and "needs half" in r9["why"]
