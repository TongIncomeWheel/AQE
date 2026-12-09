"""Fear and greed scoring (aqev2/fear_greed.py): the range position, its direction, the bands and the VIX words."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import fear_greed as FG  # noqa: E402


def test_position_top_and_bottom_of_range():
    s = pd.Series(range(300), dtype=float)
    assert FG.position(s, True)[0] == 100.0          # today is the year's high: greed
    assert FG.position(s, False)[0] == 0.0           # reversed (VIX): the year's high is fear
    lo = pd.Series(list(range(300, 0, -1)), dtype=float)
    assert FG.position(lo, True)[0] == 0.0


def test_position_uses_only_one_year():
    s = pd.Series([1000.0] + [float(i % 10) for i in range(299)])  # the old spike sits outside the 252-session window
    sc, low, high, _ = FG.position(s, True)
    assert high == 9.0 and low == 0.0 and sc == round((s.iloc[-1] - 0) / 9 * 100, 1)


def test_too_little_history_is_missing():
    assert FG.position(pd.Series([1.0] * 50), True)[0] is None


def test_bands_and_vix_words():
    assert [FG.band(x) for x in (0, 24.9, 25, 44.9, 45, 55.9, 56, 75.9, 76, 100)] == [
        "Extreme fear", "Extreme fear", "Fear", "Fear", "Neutral", "Neutral", "Greed", "Greed", "Extreme greed", "Extreme greed"]
    assert [FG.vix_word(x) for x in (12, 15, 19.9, 20, 29.9, 30, 45)] == ["calm", "normal", "normal", "nervous", "nervous", "fearful", "fearful"]
