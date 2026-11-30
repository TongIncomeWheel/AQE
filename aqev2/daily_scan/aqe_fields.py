"""AQEv2 -- the AQE readings the Daily Scan needs, ported VERBATIM from AQE v1 (branch archive/aqe-v1).

The scan spec (AQE Backtest and Scoring Review, approved 30 Nov 2026) was measured on these exact formulas, so
they are copied line for line, not rewritten. Source of every function is cited; only imports changed.

  rs_spy_score_v2   v1 src/engines/structure.py  (RS vs SPY over 60 sessions, banded 0-15; NaN stays NaN)
  accum_score_v2    v1 src/engines/flow.py       (A/D line over 60 bars, 10- vs 20-bar linreg slopes, banded 0-7.5)
  fip_quality_v2    v1 src/engines/pipeline_rank.py (frog-in-the-pan quality 0-100, spike exclusion as of every bar)
  div_bull_count    v1 src/engines/divergence.py (bullish divergence on RSI/MFI/CMF/MACD/OBV, confirmed pivots)
  slope_30wk        v1 src/stages/classify.py::stage_series slope_pct on completed weekly (Friday) bars

Helpers sma/ema/wilder_rma/true_range/rsi/linreg_*/obv are v1 src/engines/utils.py.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


# ---------------------------------------------------------------- v1 src/engines/utils.py
def sma(x: pd.Series, n: int) -> pd.Series:
    return x.rolling(n, min_periods=n).mean()


def ema(x: pd.Series, n: int) -> pd.Series:
    return x.ewm(span=n, adjust=False).mean()


def wilder_rma(x: pd.Series, n: int) -> pd.Series:
    arr = x.to_numpy(dtype=float)
    out = np.full_like(arr, np.nan, dtype=float)
    if len(arr) < n:
        return pd.Series(out, index=x.index)
    first_window = arr[:n]
    if np.isnan(first_window).any():
        return x.ewm(alpha=1.0 / n, adjust=False).mean()
    out[n - 1] = first_window.mean()
    alpha = 1.0 / n
    for i in range(n, len(arr)):
        prev, cur = out[i - 1], arr[i]
        out[i] = prev if np.isnan(cur) else alpha * cur + (1.0 - alpha) * prev
    return pd.Series(out, index=x.index)


def rsi(x: pd.Series, n: int = 14) -> pd.Series:
    delta = x.diff()
    avg_gain = wilder_rma(delta.clip(lower=0.0), n)
    avg_loss = wilder_rma((-delta).clip(lower=0.0), n)
    out = 100.0 - 100.0 / (1.0 + avg_gain / avg_loss.replace(0.0, np.nan))
    return out.where(~((avg_loss == 0.0) & (avg_gain > 0.0)), 100.0)


def linreg_slope(x: pd.Series, n: int) -> pd.Series:
    arr = x.to_numpy(dtype=float)
    out = np.full_like(arr, np.nan, dtype=float)
    if n <= 1 or len(arr) < n:
        return pd.Series(out, index=x.index)
    from numpy.lib.stride_tricks import sliding_window_view
    xs = np.arange(n, dtype=float)
    x_dev = xs - xs.mean()
    win = sliding_window_view(arr, n)
    slope = win @ x_dev / (x_dev * x_dev).sum()
    slope[np.isnan(win).any(axis=1)] = np.nan
    out[n - 1:] = slope
    return pd.Series(out, index=x.index)


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    return (np.sign(close.diff()).fillna(0.0) * volume).cumsum()


# ---------------------------------------------------------------- rs_spy_score_v2 (v1 structure.py)
def rs_spy_score_v2(close: pd.Series, spy_close: pd.Series) -> pd.Series:
    """close and spy_close aligned on the same dates."""
    stock_perf = (close - close.shift(60)) / close.shift(60).replace(0.0, np.nan) * 100.0
    bench_perf = (spy_close - spy_close.shift(60)) / spy_close.shift(60).replace(0.0, np.nan) * 100.0
    rs = stock_perf - bench_perf
    s = pd.Series(0.0, index=close.index)
    s = s.where(~(rs > -3), 3.0)
    s = s.where(~(rs > 0), 6.0)
    s = s.where(~(rs > 2), 10.0)
    s = s.where(~(rs > 5), 12.0)
    return s.where(~(rs > 10), 15.0).where(rs.notna(), np.nan)


# ---------------------------------------------------------------- accum_score_v2 (v1 flow.py)
def accum_score_v2(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> pd.Series:
    nonzero_rng = (high != low) & ~((close == high) & (close == low))
    ad_raw = (((2.0 * close - low - high) / (high - low).replace(0.0, np.nan)) * volume).where(nonzero_rng, 0.0).fillna(0.0)
    ad = ad_raw.rolling(60, min_periods=60).sum()
    slope_s, slope_l = linreg_slope(ad, 10), linreg_slope(ad, 20)
    rising = slope_s > 0
    steady = rising & (slope_l != 0)
    s = pd.Series(0.0, index=close.index)
    s = s.where(~rising, 1.5)
    s = s.where(~(steady & (slope_s > slope_l - 0.15 * slope_l.abs())), 3.0)
    s = s.where(~(steady & (slope_s > slope_l)), 5.5)
    return s.where(~(steady & (slope_s > slope_l + 0.10 * slope_l.abs())), 7.5)


# ---------------------------------------------------------------- fip_quality_v2 (v1 pipeline_rank.py)
def _fip_step_score(raw: float) -> float:
    if raw > 0.10:
        return 10.0
    if raw > 0.0:
        return 30.0
    if raw >= -0.05:
        return 60.0
    if raw >= -0.10:
        return 80.0
    return 100.0


def _fip_spike_asof(close, daily_ret, lookback=252, spike_return_threshold=0.30, spike_min_age_bars=126,
                    spike_confirm_drawdown=0.30, spike_exclusion_window=21):
    px = close.to_numpy(dtype=float)
    dr = daily_ret.to_numpy(dtype=float)
    n = len(px)
    excluded = np.zeros(n, dtype=bool)
    raw = np.full(n, np.nan)
    qual = np.full(n, np.nan)
    if n < lookback:
        return excluded, raw, qual
    cand, peak = [], {}
    for g in range(20, n):
        base = px[g - 20]
        if base == 0 or np.isnan(base) or np.isnan(px[g]):
            continue
        if abs((px[g] - base) / base) < spike_return_threshold:
            continue
        pk = np.nanmax(px[g - 20: g + 1])
        if pk == 0:
            continue
        cand.append(g)
        peak[g] = pk
    if not cand:
        return excluded, raw, qual
    cand_arr = np.asarray(cand)
    for t in range(lookback - 1, n):
        s0 = t - (lookback - 1)
        lo, hi = s0 + 20, s0 + (lookback - spike_min_age_bars)
        a, b = np.searchsorted(cand_arr, lo, "left"), np.searchsorted(cand_arr, hi, "right")
        found = None
        for g in cand_arr[a:b]:
            sub = px[g + 1: t + 1]
            if len(sub) == 0:
                continue
            if (peak[g] - np.nanmin(sub)) / peak[g] >= spike_confirm_drawdown:
                found = int(g)
                break
        if found is None:
            continue
        es, ee = max(s0, found - spike_exclusion_window), min(t, found + spike_exclusion_window)
        win = dr[s0: t + 1].copy()
        win[es - s0: ee - s0 + 1] = np.nan
        inc = win[~np.isnan(win)]
        if len(inc) == 0:
            continue
        pp, pn = float((inc > 0).mean()), float((inc < 0).mean())
        r = (pn - pp) * float(np.sign(np.prod(1.0 + inc) - 1.0))
        q = _fip_step_score(r)
        if np.nanmax(np.abs(dr[t - 4: t + 1])) > 0.08:
            q = max(0.0, q - 30.0)
        excluded[t], raw[t], qual[t] = True, r, q
    return excluded, raw, qual


def fip_quality_v2(close: pd.Series) -> pd.Series:
    daily_ret = close.pct_change()
    lookback = 252
    pct_positive = (daily_ret > 0).astype(float).rolling(lookback, min_periods=lookback).mean()
    pct_negative = (daily_ret < 0).astype(float).rolling(lookback, min_periods=lookback).mean()
    cum_ret_sign = np.sign((close / close.shift(lookback) - 1.0).fillna(0.0))
    fip_raw = (pct_negative - pct_positive) * cum_ret_sign
    q = pd.Series(50.0, index=close.index)
    q = q.where(~(fip_raw > 0.10), 10.0)
    q = q.where(~((fip_raw > 0.0) & (fip_raw <= 0.10)), 30.0)
    q = q.where(~((fip_raw >= -0.05) & (fip_raw <= 0.0)), 60.0)
    q = q.where(~((fip_raw >= -0.10) & (fip_raw < -0.05)), 80.0)
    q = q.where(~(fip_raw < -0.10), 100.0)
    spike_penalty = (daily_ret.abs().rolling(5, min_periods=1).max() > 0.08).astype(float) * 30.0
    q = (q - spike_penalty).clip(lower=0.0, upper=100.0)
    ex, _raw, q_ex = _fip_spike_asof(close, daily_ret, lookback)
    q = q.where(~pd.Series(ex, index=close.index), pd.Series(q_ex, index=close.index))
    warm = close.shift(252).notna() & pct_positive.notna()
    return q.where(warm, np.nan)


# ---------------------------------------------------------------- div_bull_count (v1 divergence.py)
_OSC_ORDER = ("rsi", "mfi", "cmf", "macd", "obv")


def _confirmed_pivots(series: pd.Series, left: int, right: int, mode: str) -> list[int]:
    n = len(series)
    if n < left + right + 1:
        return []
    arr = series.to_numpy(dtype=float)
    pivots = []
    for i in range(left, n - right):
        window = arr[i - left: i + right + 1]
        if np.isnan(window).any():
            continue
        center = arr[i]
        is_extreme = center <= window.min() if mode == "low" else center >= window.max()
        if is_extreme and np.sum(window == center) == 1:
            pivots.append(i)
    return pivots


def _mfi(high, low, close, volume, n=14):
    typical = (high + low + close) / 3.0
    mf = typical * volume
    delta = typical.diff()
    pos_mf = mf.where(delta > 0, 0.0).rolling(n, min_periods=n).sum()
    neg_mf = mf.where(delta <= 0, 0.0).rolling(n, min_periods=n).sum()
    return 100.0 - 100.0 / (1.0 + (pos_mf / neg_mf.replace(0.0, np.nan)).fillna(1.0))


def _cmf(high, low, close, volume, n=20):
    rng = (high - low).replace(0.0, np.nan)
    mfv = (((close - low) - (high - close)) / rng).fillna(0.0) * volume
    vol_sum = volume.rolling(n, min_periods=n).sum().replace(0.0, np.nan)
    return (mfv.rolling(n, min_periods=n).sum() / vol_sum).fillna(0.0)


def div_bull_count(daily: pd.DataFrame, pivot_left=5, pivot_right=5, max_span=60, min_span=5, fresh_bars=10):
    """Bullish divergence count on the trailing 150 bars (v1 compute_divergence, bull half). None = could not read."""
    if daily is None or len(daily) < 40:
        return None
    d = daily.tail(150).reset_index(drop=True)
    high, low, close, volume = (d[c].astype(float) for c in ("high", "low", "close", "volume"))
    n = len(d)
    osc = {"rsi": rsi(close, 14), "mfi": _mfi(high, low, close, volume, 14), "cmf": _cmf(high, low, close, volume, 20),
           "macd": ema(close, 12) - ema(close, 26), "obv": obv(close, volume)}
    lows = _confirmed_pivots(low, pivot_left, pivot_right, "low")
    if len(lows) < 2:
        return 0
    p1, p2 = lows[-2], lows[-1]
    fresh = (n - 1 - p2) <= (fresh_bars + pivot_right)
    if not (min_span <= p2 - p1 <= max_span and fresh and low.iloc[p2] < low.iloc[p1]):
        return 0
    return sum(1 for k in _OSC_ORDER if pd.notna(osc[k].iloc[p1]) and pd.notna(osc[k].iloc[p2]) and osc[k].iloc[p2] > osc[k].iloc[p1])


# ---------------------------------------------------------------- slope_30wk (v1 stages/classify.py + spec.py)
WS_MA_WEEKS, IMPL_SLOPE_LOOKBACK_WEEKS = 30, 4


def slope_30wk(daily: pd.DataFrame, day: pd.Timestamp):
    """30-week SMA slope (%) over 4 weeks on completed Friday weeks up to `day` (stage_series slope_pct)."""
    w = daily.set_index("date").resample("W-FRI").agg({"high": "max", "low": "min", "close": "last"}).dropna()
    w = w[w.index <= day]
    ma = w["close"].astype(float).rolling(WS_MA_WEEKS, min_periods=WS_MA_WEEKS).mean()
    s = (ma / ma.shift(IMPL_SLOPE_LOOKBACK_WEEKS) - 1.0) * 100.0
    return float(s.iloc[-1]) if len(s) and pd.notna(s.iloc[-1]) else None
