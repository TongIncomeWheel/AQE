"""The four yes/no readings (daily_scan/leader_ticks.py, PM 7 Dec 2026) and the daily routine's buckets (weekend_scan.py).
Synthetic prices only; no network, no price file."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import leader_ticks as LT  # noqa: E402
import weekend_scan as WS  # noqa: E402

N = 300
DATES = pd.bdate_range("2025-01-01", periods=N)


def panel(series: dict, vol: dict | None = None) -> pd.DataFrame:
    rows = []
    for t, c in series.items():
        for d, x in zip(DATES[-len(c):], c):
            rows.append({"ticker": t, "date": d, "close": float(x), "high": float(x) * 1.01, "volume": (vol or {}).get(t, 1e6)})
    return pd.DataFrame(rows)


def spy_series():
    # the market rises to a peak at day 200, then falls 20% by the end
    up = np.linspace(100, 150, 200)
    down = np.linspace(150, 120, N - 200)
    return pd.Series(np.r_[up, down], index=DATES)


def test_four_readings():
    spy = spy_series()
    lead = np.r_[np.linspace(50, 100, 200), np.linspace(100, 95, N - 200)]     # off its price high, but far stronger than SPY
    climb = np.linspace(20, 80, N)                                                # steady new highs in price and strength
    young = np.linspace(10, 12, 100)                                              # 100 sessions: too little history for the highs
    b = panel({"LEAD": lead, "CLIMB": climb, "YOUNG": young}, vol={"LEAD": 6e6, "CLIMB": 1e6, "YOUNG": 1e6})
    out = LT.latest(b, spy, DATES[-1])
    assert out["LEAD"]["rs_new_high"] is True and out["LEAD"]["rs_leads"] is True
    assert out["CLIMB"]["rs_new_high"] is True and out["CLIMB"]["rs_leads"] is False   # price at its high too: not 'leads'
    assert out["CLIMB"]["stacked"] is True and out["LEAD"]["stacked"] is False          # LEAD's 10-day is under its 20-day
    assert out["LEAD"]["dollar_vol_big"] is True and round(out["LEAD"]["dollar_vol_m"]) == round(np.mean(lead[-50:]) * 6)
    assert out["CLIMB"]["dollar_vol_big"] is False
    assert out["YOUNG"]["rs_new_high"] is None and out["YOUNG"]["rs_leads"] is None    # never a 'no' for missing history
    assert out["YOUNG"]["stacked"] is True


def test_latest_matches_full_history():
    spy = spy_series()
    rng = np.random.default_rng(7)
    s = {f"T{i}": 50 * np.exp(np.cumsum(rng.normal(0.001, 0.02, N))) for i in range(6)}
    b = panel(s, vol={k: 3e6 for k in s})
    C, V, S = LT.wide(b, spy)
    full = LT.on_day(LT.frames(C, V, S), DATES[-1])
    assert full == LT.latest(b, spy, DATES[-1])


def test_past_record_counts_and_sentence():
    spy = spy_series()
    rng = np.random.default_rng(3)
    s = {f"T{i}": 50 * np.exp(np.cumsum(rng.normal(0.002, 0.02, N))) for i in range(8)}
    b = panel(s, vol={k: 3e6 for k in s})
    C, V, S = LT.wide(b, spy)
    F = LT.frames(C, V, S)
    pool = pd.DataFrame(True, index=C.index, columns=C.columns)
    pr = LT.past_record(F, C, {"eligible": pool}, years=1)
    rec = pr["pools"]["eligible"]["ticks"]["stacked"]
    assert rec["with"]["n"] + rec["without"]["n"] <= pr["pools"]["eligible"]["all"]["n"]
    assert pr["pools"]["eligible"]["all"]["n"] > 0
    assert LT.sentence(rec).startswith("Over the last 2 years, eligible stocks with this tick were higher 20 sessions later")


def test_buckets_in_order():
    assert WS.bucket(True, True, True, True, True) == 1      # leads wins over in gear
    assert WS.bucket(True, True, True, True, False) == 2
    assert WS.bucket(True, True, True, False, False) == 3
    assert WS.bucket(True, True, False, True, False) == 0     # passes the gates, fits no bucket
    assert WS.bucket(False, True, True, True, True) is None   # fails the 50 > 150-day gate
    assert WS.bucket(True, None, True, True, True) is None    # dollar volume not read: never a pass


def test_changes_against_previous_snapshot():
    prev = {"session": "2026-12-03", "rows": [{"ticker": "A", "bucket": 3}, {"ticker": "B", "bucket": 1}]}
    now = [{"ticker": "A", "bucket": 1}, {"ticker": "C", "bucket": 2}]
    ch = WS.changes(now, prev)
    assert [x["ticker"] for x in ch["in"]] == ["C"] and [x["ticker"] for x in ch["out"]] == ["B"]
    assert ch["moved"] == [{"ticker": "A", "from": 3, "to": 1}]
    assert WS.changes(now, None)["status"] == "FIRST"
