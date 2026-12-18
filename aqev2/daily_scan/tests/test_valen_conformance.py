"""Valen conformance (18 Dec 2026): the Entry Scanner and its graders read as his text says."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2]))
import entry_scanner as ES  # noqa: E402
import growth as GR  # noqa: E402
import setups as SU  # noqa: E402
import weekly_ma as WM  # noqa: E402

PANEL = HERE.parents[2] / "data" / "panel_daily.parquet"


def bars(o, h, l_, c, v):
    n = len(c)
    return SU.Bars(pd.DataFrame({"date": pd.bdate_range("2025-01-01", periods=n), "open": o, "high": h, "low": l_, "close": c, "volume": v}))


def test_expansion_day_reads_the_range_not_the_close():
    n = 12
    o = np.full(n, 100.0); h = np.full(n, 101.0); l_ = np.full(n, 99.0); c = np.full(n, 100.0); v = np.full(n, 1e6)
    o[-1], h[-1], l_[-1], c[-1], v[-1] = 99.0, 104.5, 99.0, 104.0, 2e6      # range 5.5% of the prior close, close +4%
    o[-1], c[-1] = 99.5, 101.0                                              # close only +1%: still a 4%+ range day
    x = SU.expansion_day(o, h, l_, c, v, n - 1)
    rng = next(k for k in x["checks"] if k["rule"].startswith("Day's range expands"))
    assert rng["result"] == SU.PASS
    assert any(k["rule"].startswith("Close change") and k["result"] == SU.INFO for k in x["checks"])


def test_stop_limits_one_range_and_the_ep_keeps_its_own():
    for f in ("VCP", "High tight flag", "Undercut and rally", "Lines bunched", "Crossing soon", "UnR on a weekly line"):
        assert ES.STOP_LIMITS[f] == 1.0, f
    assert ES.STOP_LIMITS["Episodic pivot"] == 1.5
    assert ES.STRETCH_ATR == 4.0 and ES.PAST_BUY_PCT == 5.0 and ES.FOURTH_BASE == 4
    assert ES.RS_FLOOR == 80.0 and ES.RS_LEADER == 90.0 and ES.RS_LEADER_WINDOWS == ("1m", "3m", "6m") and ES.NEAR_HIGH_PCT == 15.0
    assert SU.IMPL_UNR_RS_RANK_MIN == 80.0
    assert hasattr(SU, "IMPL_FL_NO_RECOVERY_SESSIONS") and not hasattr(SU, "HB_FL_NO_RECOVERY_SESSIONS")


def test_reclaim_day_checks_and_the_volume_rule_text_match():
    n = 30
    c = np.full(n, 50.0); o = c.copy(); h = c + 0.5; l_ = c - 0.5; v = np.full(n, 1e6)
    l_[25], c[25], h[25] = 47.0, 48.0, 49.0                     # the undercut low
    l_[26], o[26], h[26], c[26], v[26] = 47.8, 48.2, 51.0, 50.9, 2e6   # reclaim: higher low, close near the high, more volume
    b = bars(o, h, l_, c, v)
    ck = SU._reclaim_checks(b, 26, 24)
    assert [x["result"] for x in ck] == [SU.PASS, SU.PASS, SU.PASS]
    assert ck[0]["rule"].startswith(ES.VOL_RULE["Undercut and rally"]) and ck[0]["rule"].startswith(WM.VOL_RULE["UnR on a weekly line"])
    v[26] = 0.5e6
    assert SU._reclaim_checks(bars(o, h, l_, c, v), 26, 24)[0]["result"] == SU.FAIL
    assert [x["result"] for x in SU._reclaim_checks(b, None, 24)] == [SU.NOT_YET] * 3
    assert SU._reclaim_checks(b, 25, 24)[2]["result"] == SU.FAIL     # same-day undercut and reclaim: no higher low yet


def _rec(eps, rev, filed="2026-01-01"):
    q = [{"date": f"2026-{12 - i:02d}-01" if i < 12 else f"2025-{24 - i:02d}-01", "filingDate": filed, "eps": e, "revenue": r}
         for i, (e, r) in enumerate(zip(eps, rev))]
    return {"income": q}


def test_earnings_read_growth_speeding_up_and_point_in_time():
    eps = [2.0, 1.5, 1.2, 1.0, 1.0, 1.0, 1.0, 1.0]       # newest first: +100% after +50%
    rev = [200, 150, 120, 110, 100, 100, 100, 100]
    g = GR.earnings_read(_rec(eps, rev), date(2026, 12, 18))
    assert g["eps_q"] == 100.0 and g["eps_q_prev"] == 50.0 and g["sales_q"] == 100.0 and g["accelerating"] is True
    slow = GR.earnings_read(_rec([1.2, 1.5] + eps[2:], [110, 150] + rev[2:]), date(2026, 12, 18))
    assert slow["accelerating"] is False
    neg = GR.earnings_read(_rec([-0.5, -0.8] + [-1.0] * 6, rev), date(2026, 12, 18))
    assert neg["eps_q"] is None and neg["accelerating"] is None          # no percentage on a negative base
    assert GR.earnings_read(_rec(eps, rev, filed="2027-01-01"), date(2026, 12, 18)) is None   # not filed yet


def test_top_gainers_needs_his_liquidity_range_price_and_90_strength():
    idx = pd.bdate_range("2025-01-01", periods=200)
    cols = {f"S{k}": np.linspace(10, 10 + k * 0.2, 200) for k in range(20)}       # 20 slow risers
    cols["A"] = np.linspace(10, 40, 200)                                       # the strongest, $10 to $40
    cols["P"] = np.linspace(0.5, 2.9, 200)                                     # strong but under $3 at the close
    C = pd.DataFrame(cols, index=idx)
    H, L = C * 1.03, C * 0.99                                                  # about a 4% daily range
    V = pd.DataFrame(1e8, index=idx, columns=C.columns)
    rs = GR.strength(C)
    got = GR.top_gainers(C, H, L, V, rs)
    assert "A" in got and "P" not in got and "S1" not in got
    V2 = V.copy(); V2["A"] = 1e5                                               # about $3m a day: under his $50M
    assert "A" not in GR.top_gainers(C, H, L, V2, rs)
    assert "A" not in GR.top_gainers(C, C * 1.01, C * 0.99, V, rs)             # a 2% daily range: under his 3.5%


@pytest.mark.skipif(not PANEL.exists(), reason="price file not on this machine")
def test_mrna_19_aug_day_one_stop_fits_from_the_open():
    p = pd.read_parquet(PANEL, filters=[("ticker", "==", "MRNA")])
    p["date"] = pd.to_datetime(p["date"])
    df = p[p["date"] <= "2026-08-19"].sort_values("date").tail(400)
    if df["date"].iloc[-1] != pd.Timestamp("2026-08-19"):
        pytest.skip("MRNA 19 Aug not in the price file")
    g = SU.grade_ep(SU.Bars(df))
    fit = next(x for x in g["checks"] if x["rule"].startswith("A stop that fits"))
    assert fit["result"] == SU.PASS                            # was NOT_YET when measured from the close (his PB 591 example)
    assert any(x["rule"].startswith("Info: millions of actual shares") for x in g["checks"])
