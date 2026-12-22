"""AQEv2 Entry Scanner: the four entry patterns, graded on the AQEv2 price file (PM, 1 Dec 2026).

    VCP (volatility contraction), High tight flag, Undercut and rally (swing low, EMA9/21, trendline, support
    gap), Episodic pivot (day one and delayed), plus two long-only risk warnings (parabolic, failed leader).

Ported line for line from the archived setup graders (branch archive/aqe-v1, src/valen/setups.py); the thresholds
below are copied from that version's spec and are FROZEN. A pattern carries no odds of its own: each name's odds are
its AQEv2 scan rank's.
Every grader returns a checklist (each rule, the measured value, PASS / FAIL / NOT_YET / INFO) and a status
derived from it, never a score:

    TRIGGERED   every rule passes and the trigger happened on the latest bar
    READY       every rule passes, waiting on the trigger
    WATCH       the structure is there, a required rule is not met yet
    PAST_PIVOT  the trigger already happened on an earlier bar
    FAILED      a no-partial-credit rule broke; the reason is in `fails`

Pivot and stop are LEVELS; AQEv2 sizes nothing and decides nothing. Pure functions of daily OHLCV (+ SPY closes,
earnings dates, the stock's 12-month strength rank and whether it sits in a leading theme). No file or network access.
"""

from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

# ---- frozen thresholds (copied from the archived spec) ----
HB_EP_EARNINGS_EXPANSION_PCT = 4.0
HB_EP_GAP_MIN_PCT = 10.0
HB_EP_STOP_MAX_ATR = 1.5
HB_EP_VOLUME_MULT = 3.0
HB_EXPANSION_BIGGER_THAN_BARS = 5
HB_EXPANSION_CLOSE_TOP_FRAC = 0.30
HB_EXPANSION_MIN_PCT = 4.0
IMPL_FL_NO_RECOVERY_SESSIONS = 5   # his text says "within a few sessions" (HSP 99): the 5 is ours, not his
HB_FL_SUPPORT_TESTS = 3
HB_HTF_FLAG_IDEAL_MAX_PCT = 20.0
HB_HTF_FLAG_MAX_BARS = 40
HB_HTF_FLAG_MAX_PCT = 25.0
HB_HTF_FLAG_MIN_BARS = 15
HB_HTF_MAX_FLAG_NUMBER = 2
HB_HTF_POLE_MAX_BARS = 40
HB_HTF_POLE_MIN_PCT = 90.0
HB_MAX_UP_DAYS_INTO_TRIGGER = 2
HB_MAX_YOUNG_BASE = 3
HB_PARA_MIN_RUN_PCT = 50.0
HB_PARA_MIN_UP_STREAK = 3
HB_UNR_STOP_MAX_ATR = 1.0
HB_VCP_LAST_PULLBACK_MAX_PCT = 10.0
HB_VCP_MIN_RUN_PCT = 30.0
IMPL_EP_FALLING_KNIFE_PCT = -25.0
IMPL_EP_FIRST_GAP_LOOKBACK = 126
IMPL_EP_NEGLECT_BARS = 63
IMPL_EP_NEGLECT_MAX_RUN_PCT = 25.0
IMPL_EP_OVERHEAD_PCT = 15.0
IMPL_EP_WINDOW = 10
IMPL_FL_DOWN_ON_UP_FRAC = 0.5
IMPL_FL_LOOKBACK = 30
IMPL_FL_MIN_CHECKS = 3
IMPL_FL_RED_DAYS_MIN = 2
IMPL_FL_RED_DAY_PCT = -3.0
IMPL_FL_RED_DAY_VOL_MULT = 1.5
IMPL_FL_SUPPORT_BAND_PCT = 3.0
IMPL_GAP_LOOKBACK = 120
IMPL_GAP_MAX_LEVELS = 2
IMPL_GAP_MIN_PCT = 3.0
IMPL_GAP_VOL_MULT = 1.5
IMPL_HTF_POLE_MIN_BARS = 10
IMPL_HTF_POLE_R2 = 0.80
IMPL_HTF_SPIKE_MAX_SHARE = 0.35
IMPL_MAUR_MIN_UNDERCUT_ATR = 0.10
IMPL_PARA_FAR_ATR_MULT = 7.5
IMPL_PARA_RUN_BARS = 20
IMPL_PULLBACK_ZIGZAG_PCT = 5.0
IMPL_RUN_CLEAN_R2 = 0.70
IMPL_TREND_LOOKBACK = 60
IMPL_TREND_MIN_SEPARATION = 5
IMPL_UNR_MIN_UNDERCUT_ATR = 0.25
IMPL_UNR_PIVOT_SIDE = 3
IMPL_UNR_RS_RANK_MIN = 80.0   # "Top 20% of the market at minimum" (PB 227); was 70
IMPL_UNR_SUPPORT_LOOKBACK = 40
IMPL_UNR_WINDOW = 10
IMPL_VCP_BASE_LOOKBACK = 120
IMPL_VCP_MIN_BASE_BARS = 10
IMPL_VCP_RUN_LOOKBACK = 120
IMPL_VCP_SHRINK_RATIO = 0.75
IMPL_VCP_ZIGZAG_PCT = 2.5
PM_UNR_DAILY_EMA_SPANS = (9, 21)
PM_UNR_STOP_BUFFER_PCT = (1.25, 3.5)
# ---- conformance to his text (18 Dec 2026). INFORMATION ONLY where his text gives no number ("ours" below) ----
UNR_RECLAIM_CLOSE_TOP_FRAC = HB_EXPANSION_CLOSE_TOP_FRAC   # reclaim day closes in the top 30% of its range (U&R checklist)
VCP_NARROW_MIN_DAYS = 3            # "three or more narrow days" (PB 436; MB 60)
VCP_NARROW_LOOKBACK = 10           # ours: the sessions searched for them (his text gives none)
VCP_NARROW_AVG_BARS = 20           # ours: narrow = range under its 20-day average range (his text gives none)
VCP_HALVES_RATIO = 0.6             # ours: "depth roughly halves" (VCP checklist; PB 435) read as each pullback <= 0.6 of the one before
EP_SHARES_MIN = 1_000_000          # ours: "millions of actual shares in one day" (PB 592) gives no floor

PASS, FAIL, NOT_YET, INFO = "PASS", "FAIL", "NOT_YET", "INFO"

TRIGGERED, READY, WATCH, PAST_PIVOT, FAILED = (
    "TRIGGERED", "READY", "WATCH", "PAST_PIVOT", "FAILED")
WARNING, CRACKED, BROKEN = "WARNING", "CRACKED", "BROKEN"

STATUS_ORDER = [TRIGGERED, READY, BROKEN, CRACKED, WARNING, WATCH, PAST_PIVOT, FAILED]


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def _check(rule: str, value, result: str, hard: bool = False) -> dict:
    return {"rule": rule, "value": value, "result": result, "hard": hard}


def _r(x, nd=2):
    if x is None:
        return None
    try:
        f = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else round(f, nd)


def _pct(x):
    return None if x is None else f"{x:.1f}%"


def _sma(a: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(a), np.nan)
    if len(a) >= n:
        c = np.cumsum(np.insert(a.astype(float), 0, 0.0))
        out[n - 1:] = (c[n:] - c[:-n]) / n
    return out


def _atr(h, l, c, n=14) -> np.ndarray:
    """Wilder ATR, the house formula."""
    prev = np.concatenate([[c[0]], c[:-1]])
    tr = np.maximum(h - l, np.maximum(abs(h - prev), abs(l - prev)))
    out = np.full(len(c), np.nan)
    if len(c) < n:
        return out
    out[n - 1] = tr[:n].mean()
    for i in range(n, len(c)):
        out[i] = (out[i - 1] * (n - 1) + tr[i]) / n
    return out


def _r2_log(closes: np.ndarray) -> float | None:
    """R^2 of log(close) vs time -- how straight a climb is. 1.0 = a ruler."""
    y = np.log(closes[closes > 0])
    if len(y) < 3:
        return None
    x = np.arange(len(y))
    c = np.corrcoef(x, y)[0, 1]
    return None if np.isnan(c) else float(c * c)


def zigzag(high: np.ndarray, low: np.ndarray, pct: float, start: int = 0) -> list[tuple]:
    """Alternating swing pivots [(pos, price, 'H'|'L', confirmed)], starting at
    `start` treated as a high. The final pivot is provisional (unconfirmed):
    it is the running extreme since the last reversal."""
    th = pct / 100.0
    n = len(high)
    if start >= n:
        return []
    piv = [(start, float(high[start]), "H", True)]
    mode, ext_i, ext_p = "H", start, float(high[start])
    for i in range(start + 1, n):
        if mode == "H":
            if high[i] > ext_p:
                ext_i, ext_p = i, float(high[i])
            elif low[i] <= ext_p * (1 - th):
                piv[-1] = (ext_i, ext_p, "H", True)
                mode, ext_i, ext_p = "L", i, float(low[i])
                piv.append((ext_i, ext_p, "L", False))
        else:
            if low[i] < ext_p:
                ext_i, ext_p = i, float(low[i])
                piv[-1] = (ext_i, ext_p, "L", False)
            elif high[i] >= ext_p * (1 + th):
                piv[-1] = (ext_i, ext_p, "L", True)
                mode, ext_i, ext_p = "H", i, float(high[i])
                piv.append((ext_i, ext_p, "H", False))
        if mode == "H" and len(piv) > 1:
            piv[-1] = (ext_i, ext_p, "H", False)
    return piv


# ---- THE base counter (ONE for the VCP, flag, undercut-and-rally and Momentum Breakout graders and the no-buy list; 19 Dec) ----
# His text: "I buy during the 1st, 2nd or 3rd base. A 4th base is late in the run" (PB 389, PB 980; MB 58). How to count a base is not
# in his material. The count is #233's own base rule (mb_read, MB 56): a newer top is a NEW base on top of an older one only if price
# ran 30% or more into it from the low after the older top. Before 19 Dec the counter took every 10% swing as a base (PANW read base #10).
BASE_RUN_PCT = 30.0           # MB 56 "Prior pole - big move >=30% into the base" (the same rule mb_read uses)
ADVANCE_LOOKBACK = 252        # ours: the advance starts at the lowest low of about the last 12 months (252 sessions) ...
                              # ... or, when market_v2.stage_arrays reads the stock in Stage 2, at the lowest low of the week its
                              # Stage 2 began (ours: the first of the two rising weeks that confirmed it)


def stage2_start(dates, close, end: int | None = None) -> int | None:
    """Index of the first session of the week the stock's current Stage 2 began (market_v2.stage_arrays: ONE stage rule), or None
    when the stock is not in a confirmed Stage 2 at `end` (or has too little history)."""
    end = len(close) if end is None else end
    if dates is None or end < 160:
        return None
    try:
        import market_v2 as MV   # the desk's ONE stage rule
    except ImportError:
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        import market_v2 as MV
    d = pd.to_datetime(pd.Series(dates[:end]))
    wk = d.dt.strftime("%G-%V").to_numpy()
    last_i = np.flatnonzero(np.r_[wk[1:] != wk[:-1], True])           # the last session of each week
    first_i = np.r_[0, last_i[:-1] + 1]
    if len(last_i) < 35:
        return None
    _, conf = MV.stage_arrays(np.asarray(close[:end], float)[last_i])
    if not (len(conf) and conf[-1] == 2):
        return None
    k = len(conf) - 1
    while k > 0 and conf[k - 1] == 2:
        k -= 1
    k = max(0, k - 1)                                                  # the first of the two rising weeks that confirmed it (ours)
    return int(first_i[k])


def advance_origin(low: np.ndarray, end: int, s2: int | None = None) -> tuple[int, str]:
    """Where the current advance starts (ours): the lowest low of the week Stage 2 began when s2 is given, else the lowest low of
    about the last 12 months. -> (index, how, in words)."""
    if s2 is not None and s2 < end:
        wk_end = min(end, s2 + 5)
        o = s2 + int(np.argmin(low[s2:wk_end]))
        return o, "the start of its Stage 2 (market_v2.stage_arrays)"
    lo0 = max(0, end - ADVANCE_LOOKBACK)
    return lo0 + int(np.argmin(low[lo0:end])), "its lowest low of the last 12 months"


def base_chain(high: np.ndarray, low: np.ndarray, end: int, origin: int, top: int | None = None) -> list[tuple]:
    """The bases of the advance from `origin`, oldest first: [(top index, low index the run started from, run %)].
    A top = a high that held as a ceiling for MB_BASE_MIN_BARS sessions after it (the base length mb_tops asks for) and is the highest of
    the MB_BASE_MIN_BARS sessions before it. It is a base when price ran BASE_RUN_PCT or more into it: from the origin's low for the first,
    from the lowest low after the previous base's top for every later one (mb_read's base-on-base rule). `top` = the base a grader is
    grading: always read as a top, and the chain stops there."""
    m = MB_BASE_MIN_BARS
    last = (end - 1) if top is None else top
    chain: list[tuple] = []
    for k in range(origin + 1, last + 1):
        if k != top:
            if k + m > end - 1:
                break
            if not (high[k] > float(np.max(high[k + 1:k + 1 + m])) and high[k] >= float(np.max(high[max(origin, k - m):k]))):
                continue
        a = chain[-1][0] + 1 if chain else origin
        lo_i = a + int(np.argmin(low[a:k + 1]))
        run = (high[k] / low[lo_i] - 1) * 100 if low[lo_i] > 0 else 0.0
        if run >= BASE_RUN_PCT:
            chain.append((k, lo_i, run))
    return chain


def count_bases(high: np.ndarray, low: np.ndarray, end: int | None = None, top: int | None = None, origin: int | None = None,
                s2: int | None = None) -> int:
    """Which base of the current advance price is in now (1 = the first): THE base counter (see BASE_RUN_PCT).
    origin = where the advance starts (default advance_origin(low, end, s2)); top = the base a grader is grading. A graded top that is not
    a new base by the 30% rule is part of the latest counted base. Never less than 1."""
    end = len(high) if end is None else end
    if origin is None:
        origin, _ = advance_origin(low, end, s2)
    return max(1, len(base_chain(high, low, end, origin, top)))


def expansion_day(o, h, l, c, v, i: int) -> dict:
    """The 4% expansion day, (the VCP trigger)."""
    prev_c = c[i - 1]
    chg = (c[i] / prev_c - 1) * 100 if prev_c else None
    rng = h[i] - l[i]
    rng_pct = rng / prev_c * 100 if prev_c else None    # his "range expands 4% or more" (PB 436, MB 69); the divisor is ours
    prior = h[i - HB_EXPANSION_BIGGER_THAN_BARS:i] - l[i - HB_EXPANSION_BIGGER_THAN_BARS:i]
    pos_in_range = (c[i] - l[i]) / rng if rng > 0 else 0.0
    ups = 0
    j = i - 1
    while j > 0 and c[j] > c[j - 1]:
        ups += 1
        j -= 1
    checks = [
        _check("Day's range expands ≥ 4% (high to low, over the prior close; the divisor is ours)", _pct(rng_pct),
               PASS if rng_pct is not None and rng_pct >= HB_EXPANSION_MIN_PCT else FAIL),
        _check("Close change on the day (information)", _pct(chg), INFO),
        _check("Bar bigger than the last 5", _r(rng),
               PASS if len(prior) and rng > prior.max() else FAIL),
        _check("Closes in the top 30% of its range", f"{pos_in_range:.0%}",
               PASS if pos_in_range >= 1 - HB_EXPANSION_CLOSE_TOP_FRAC else FAIL),
        _check("Volume above the day before", None, PASS if v[i] > v[i - 1] else FAIL),
        _check("No more than 2 up-days into it", ups,
               PASS if ups <= HB_MAX_UP_DAYS_INTO_TRIGGER else FAIL),
    ]
    return {"ok": all(x["result"] == PASS for x in checks), "checks": checks}


def _status(checks: list[dict], triggered: bool, past: bool = False) -> tuple[str, list[str]]:
    fails = [f'{x["rule"]}: {x["value"]}' if x["value"] is not None else x["rule"]
             for x in checks if x["result"] == FAIL]
    if any(x["result"] == FAIL and x["hard"] for x in checks):
        return FAILED, fails
    if past:
        return PAST_PIVOT, fails
    if any(x["result"] in (FAIL, NOT_YET) for x in checks):
        return WATCH, fails
    return (TRIGGERED if triggered else READY), fails


def _grade(piece, setup, status, fails, checks, pivot=None, stop=None, note=None, **extra):
    g = {"piece": piece, "setup": setup, "status": status,
         "pivot": _r(pivot), "stop": _r(stop), "checks": checks, "fails": fails}
    if note:
        g["note"] = note
    g.update(extra)
    return g


class Bars:
    """Arrays for one ticker, oldest first."""

    def __init__(self, df: pd.DataFrame):
        df = df.sort_values("date")
        self.dates = pd.to_datetime(df["date"]).dt.date.to_numpy()
        self.o = df["open"].to_numpy(float)
        self.h = df["high"].to_numpy(float)
        self.l = df["low"].to_numpy(float)
        self.c = df["close"].to_numpy(float)
        self.v = df["volume"].to_numpy(float)
        self.n = len(df)
        cs = pd.Series(self.c)
        self.ema = {n: cs.ewm(span=n, adjust=False).mean().to_numpy()
                    for n in PM_UNR_DAILY_EMA_SPANS}
        self.sma10 = _sma(self.c, 10)
        self.sma20 = _sma(self.c, 20)
        self.sma50 = _sma(self.c, 50)
        self.atr = _atr(self.h, self.l, self.c)
        self.vol50 = _sma(self.v, 50)
        self._s2 = {}

    def bases(self, end: int | None = None, top: int | None = None) -> int:
        """THE base counter on these bars (count_bases), counted from the start of the advance (Stage 2 start, else the 12-month low)."""
        end = self.n if end is None else end
        if end not in self._s2:
            self._s2[end] = stage2_start(self.dates, self.c, end)
        return count_bases(self.h, self.l, end=end, top=top, s2=self._s2[end])

    def rising(self, ma: np.ndarray, i: int, back: int = 5) -> bool:
        return bool(i - back >= 0 and not np.isnan(ma[i]) and not np.isnan(ma[i - back])
                    and ma[i] > ma[i - back])

    def falling(self, ma: np.ndarray, i: int, back: int = 5) -> bool:
        return bool(i - back >= 0 and not np.isnan(ma[i]) and not np.isnan(ma[i - back])
                    and ma[i] < ma[i - back])


# ---------------------------------------------------------------------------
# 08 — VCP 
# ---------------------------------------------------------------------------

def grade_vcp(b: Bars) -> dict | None:
    t = b.n - 1
    if b.n < max(IMPL_VCP_BASE_LOOKBACK, 60):
        return None
    lo = t - IMPL_VCP_BASE_LOOKBACK
    hi_pos = lo + int(np.argmax(b.h[lo:t]))            # base high, excluding today
    if t - hi_pos < IMPL_VCP_MIN_BASE_BARS:
        return None
    r0 = max(0, hi_pos - IMPL_VCP_RUN_LOOKBACK)
    run_lo_pos = r0 + int(np.argmin(b.l[r0:hi_pos + 1]))
    run_pct = (b.h[hi_pos] / b.l[run_lo_pos] - 1) * 100
    if run_pct < HB_VCP_MIN_RUN_PCT:
        return None                                     # no Stage 1: not a VCP candidate

    piv = zigzag(b.h[:t + 1], b.l[:t + 1], IMPL_VCP_ZIGZAG_PCT, start=hi_pos)
    pairs = []
    for k in range(len(piv) - 1):
        if piv[k][2] == "H" and piv[k + 1][2] == "L":
            hpos, hp = piv[k][0], piv[k][1]
            lpos, lp = piv[k + 1][0], piv[k + 1][1]
            pairs.append((hpos, hp, lpos, lp, (hp - lp) / hp * 100))
    if len(pairs) < 2:
        return None                                     # "one quiet week" is not a VCP

    depths = [p[4] for p in pairs]
    last_h_pos, pivot, last_l_pos, last_low, last_depth = pairs[-1]
    base_no = b.bases(end=t + 1, top=hi_pos)   # THE base counter (19 Dec)

    shrinking = all(depths[k] <= depths[k - 1] * IMPL_VCP_SHRINK_RATIO
                    for k in range(1, len(depths)))
    if not shrinking:
        return None                                     # "without pullbacks that get
                                                        # smaller, it is just a range"
    vol_by_pair = [b.v[p[0]:p[2] + 1].mean() for p in pairs]
    dry = vol_by_pair[-1] == min(vol_by_pair) and vol_by_pair[-1] < b.v[hi_pos:t + 1].mean()
    lows = [p[3] for p in pairs]
    higher_lows = all(lows[k] > lows[k - 1] for k in range(1, len(lows)))
    riding = all(b.c[t] > ma[t] and b.rising(ma, t) for ma in (b.sma10, b.sma20, b.sma50))
    run_r2 = _r2_log(b.c[run_lo_pos:hi_pos + 1])
    mas = [b.sma10[t], b.sma20[t], b.sma50[t]]
    converge = (max(mas) / min(mas) - 1) * 100 if min(mas) > 0 else None
    inside = any(b.h[i] <= b.h[i - 1] and b.l[i] >= b.l[i - 1] for i in range(t - 2, t + 1))
    # his pre-trigger reads (PB 436; MB 60, 64): information only, the narrow-day measure is ours
    rngs = b.h - b.l
    avg_rng = pd.Series(rngs).rolling(VCP_NARROW_AVG_BARS).mean().shift(1).to_numpy()
    end = t if (b.c[t] > pivot and b.c[t - 1] <= pivot) else t + 1   # the bars before the trigger (today's, or tomorrow's)
    narrow_n = int(sum(1 for i in range(max(1, end - VCP_NARROW_LOOKBACK), end) if np.isfinite(avg_rng[i]) and rngs[i] < avg_rng[i]))
    d1 = end - 1
    day_before = bool((np.isfinite(avg_rng[d1]) and rngs[d1] < avg_rng[d1]) or b.c[d1] < b.c[d1 - 1])
    halves = all(depths[k] <= depths[k - 1] * VCP_HALVES_RATIO for k in range(1, len(depths)))

    exp = expansion_day(b.o, b.h, b.l, b.c, b.v, t)
    broke_today = b.c[t] > pivot and b.c[t - 1] <= pivot
    broke_before = bool(np.any(b.c[last_l_pos:t] > pivot))

    checks = [
        _check("Stage 1: run of ≥ 30% into the base", _pct(run_pct), PASS, hard=True),
        _check("Stage 1: clean, steady run (not a zig-zag)", _r(run_r2),
               PASS if run_r2 is not None and run_r2 >= IMPL_RUN_CLEAN_R2 else FAIL),
        _check("Stage 1: young trend — 1st, 2nd or 3rd base", f"base #{base_no}",
               PASS if base_no <= HB_MAX_YOUNG_BASE else FAIL, hard=True),
        _check("Stage 2: each pullback clearly shallower",
               " -> ".join(f"{d:.0f}%" for d in depths),
               PASS if shrinking else FAIL, hard=True),
        _check("Stage 2: last pullback ≤ 10%", _pct(last_depth),
               PASS if last_depth <= HB_VCP_LAST_PULLBACK_MAX_PCT else NOT_YET),
        _check("Stage 2: volume quietest in the final pullback", None, PASS if dry else FAIL),
        _check("Stage 2: higher lows into the buy point", None, PASS if higher_lows else FAIL),
        _check("Stage 2: riding rising 10/20/50-day lines", None, PASS if riding else FAIL),
        _check("Extra: inside bar before the trigger", "yes" if inside else "no", INFO),
        _check("Info: 3 or more narrow days before the trigger (PB 436; MB 60; narrow = range under its 20-day average, "
               "searched over the last 10 sessions: ours)", f"{narrow_n} narrow day{'s' if narrow_n != 1 else ''}"
               + (" - yes" if narrow_n >= VCP_NARROW_MIN_DAYS else " - no"), INFO),
        _check("Info: the day before the trigger narrow or down (PB 436; MB 64)", "yes" if day_before else "no", INFO),
        _check("Info: depth roughly halves each pullback (VCP checklist; 'roughly' read as 0.6 or less of the one before: ours)",
               " -> ".join(f"{d:.0f}%" for d in depths) + (" - yes" if halves else " - no"), INFO),
        _check("Extra: 10/20/50-day lines converging", _pct(converge), INFO),
    ]
    trig = [dict(x, rule="Stage 3: " + x["rule"]) for x in exp["checks"]]
    if broke_today:
        checks += trig
    status, fails = _status(checks, triggered=broke_today and exp["ok"],
                            past=broke_before and not broke_today)
    stop = b.l[t] if status == TRIGGERED else last_low
    return _grade("08", "VCP", status, fails, checks, pivot=pivot, stop=stop,
                  base_number=base_no, pullbacks_pct=[_r(d, 1) for d in depths],
                  note=("Expansion day on the latest bar; stop = that day's low." if status == TRIGGERED
                        else "Until the expansion day arrives, this is a watchlist name."))


# ---------------------------------------------------------------------------
# 09 — High tight flag . No partial credit.
# ---------------------------------------------------------------------------

def grade_htf(b: Bars) -> dict | None:
    t = b.n - 1
    if b.n < 120:
        return None
    lo = t - (HB_HTF_FLAG_MAX_BARS + 20)
    hi_pos = lo + int(np.argmax(b.h[lo:t]))            # pole high, excluding today
    p0 = max(0, hi_pos - HB_HTF_POLE_MAX_BARS)
    pole_lo_pos = p0 + int(np.argmin(b.l[p0:hi_pos + 1]))
    pole_high = b.h[hi_pos]
    pole_pct = (pole_high / b.l[pole_lo_pos] - 1) * 100
    if pole_pct < HB_HTF_POLE_MIN_PCT:
        return None                                     # "the pole is a measured number"

    pole_bars = hi_pos - pole_lo_pos
    flag_bars = t - hi_pos
    seg = b.c[pole_lo_pos:hi_pos + 1]
    lr = np.diff(np.log(seg[seg > 0]))
    total = float(np.log(pole_high / b.l[pole_lo_pos]))
    spike = float(lr.max() / total) if len(lr) and total > 0 else 1.0
    r2 = _r2_log(seg)
    flag_low = float(b.l[hi_pos + 1:t + 1].min()) if flag_bars else pole_high
    depth = (pole_high - flag_low) / pole_high * 100
    fl_v = b.v[hi_pos + 1:t + 1]
    half = len(fl_v) // 2
    fading = len(fl_v) >= 4 and fl_v[half:].mean() < fl_v[:half].mean()
    quieter = len(fl_v) > 0 and fl_v.mean() < b.v[pole_lo_pos:hi_pos + 1].mean()
    rng = b.h[hi_pos + 1:t + 1] - b.l[hi_pos + 1:t + 1]
    narrowing = len(rng) >= 10 and rng[-5:].mean() < rng.mean()
    flag_no = b.bases(end=t + 1, top=hi_pos)   # THE base counter (19 Dec)

    if flag_bars < HB_HTF_FLAG_MIN_BARS:
        dur = NOT_YET
    elif flag_bars <= HB_HTF_FLAG_MAX_BARS:
        dur = PASS
    else:
        dur = FAIL
    broke_today = b.c[t] > pole_high and b.c[t - 1] <= pole_high
    broke_before = bool(np.any(b.c[hi_pos + 1:t] > pole_high))
    rising_vol = b.v[t] > b.v[t - 1] and not np.isnan(b.vol50[t]) and b.v[t] > b.vol50[t]

    checks = [
        _check("Pole: ~a double (≥ 90%) in ≤ 8 weeks",
               f"{pole_pct:.0f}% in {pole_bars} sessions",
               PASS if pole_bars <= HB_HTF_POLE_MAX_BARS else FAIL, hard=True),
        _check("Pole is a staircase, not a near-vertical blow-off", f"{pole_bars} sessions",
               PASS if pole_bars >= IMPL_HTF_POLE_MIN_BARS else FAIL, hard=True),
        _check("Pole is not one big spike day", f"biggest day = {spike:.0%} of the pole",
               PASS if spike <= IMPL_HTF_SPIKE_MAX_SHARE else FAIL, hard=True),
        _check("Pole climbs steadily (~45 degrees)", _r(r2),
               PASS if r2 is not None and r2 >= IMPL_HTF_POLE_R2 else FAIL),
        _check("Flag is shallow: ≤ 20-25% off the pole high", _pct(depth),
               PASS if depth <= HB_HTF_FLAG_MAX_PCT else FAIL, hard=True),
        _check("Flag is brief: 3-5 weeks, not much past 8", f"{flag_bars} sessions", dur,
               hard=(dur == FAIL)),
        _check("Flag is tight: volume fading through it", None, PASS if fading else FAIL),
        _check("Flag is quieter than the pole", None, PASS if quieter else FAIL),
        _check("Narrow days into the buy point", None, PASS if narrowing else FAIL),
        _check("First or second flag of the run", f"flag #{flag_no}",
               PASS if flag_no <= HB_HTF_MAX_FLAG_NUMBER else FAIL, hard=True),
        _check("Trend that built the pole still intact (above 50-day)", None,
               PASS if b.c[t] > b.sma50[t] else FAIL, hard=True),
    ]
    if broke_today:
        checks.append(_check("Trigger: break above the PATTERN HIGH on rising volume",
                             _r(b.c[t]), PASS if rising_vol else FAIL))
    status, fails = _status(checks, triggered=broke_today and rising_vol,
                            past=broke_before and not broke_today)
    if depth > HB_HTF_FLAG_IDEAL_MAX_PCT and status != FAILED:
        fails.append(f"Flag {depth:.0f}% deep: inside the 25% limit but past the 20% ideal")
    stop = b.l[t] if status == TRIGGERED else flag_low
    return _grade("09", "High tight flag", status, fails, checks, pivot=pole_high, stop=stop,
                  pole_pct=_r(pole_pct, 1), flag_depth_pct=_r(depth, 1), flag_sessions=flag_bars,
                  note="There is no partial credit: a flag that rounds out or cuts deep is gone.")


# ---------------------------------------------------------------------------
# 09b — Momentum breakout, Valen's method AS WRITTEN (PM, 18 Dec 2026: "Follow his").
# Sits ALONGSIDE the high tight flag (09): his playbook calls the high tight flag "the fast version" of it (PB 406, 478).
# Sources, cited on every constant: MB = his Model Book "Momentum Breakout" checklist (Add to the Model Book form,
# lines 55-73 of the extracted text); PB = his playbook text (line numbers of the extracted text).
# A rule his material names WITHOUT a number is shown as a reading (INFO), never a gate. Where the daily bars need a
# way to measure one of his rules, the measure is marked "measure: AQEv2" in the check's text.
# ---------------------------------------------------------------------------
MB_POLE_MIN_PCT = 30.0        # MB 56 "Prior pole - big move >=30% into the base"; PB 435 "First a big move, 30% or more"
MB_POLE_MAX_BARS = 40         # pole window: his example ran ~7 weeks (PB 482, APPS mid-May to 6 Jul); the archived
                              # handbook's pole is "<= 8 weeks" (HB_HTF_POLE_MAX_BARS). His MB checklist gives no window.
                              # Ours: the window is the longer of 40 sessions and the base's own length (a long rest can
                              # follow a long run; MB 56 "big move >=30% into the base" names no time).
MB_BASE_MIN_BARS = 5          # base length: NOT a rule in his material (ours: at least a week of rest). His examples:
                              # "rests for a week or two" (PB 478), "three and a half weeks" (PB 482), "five weeks" (PB 336).
MB_BASE_LOOKBACK = 130        # ours, 18 Dec fix: how far back a base's top may sit (about 6 months). His text sets NO maximum
                              # length for a momentum breakout base ("A strong stock rests in a base, then clears the top of
                              # it", PB 406), so the reading is long enough not to miss a long base (BB: 13 Jul to 27 Nov).
                              # Was 25 sessions, which made BB's 5-month base invisible.
MB_PAST_LOOKBACK = 10         # ours: after a base's line is crossed, how many sessions the grade keeps naming that base
                              # (PAST_PIVOT) instead of reading nothing. 18 Dec fix: BB read "no base" on the days it broke out.
MB_NARROW_MIN = 3             # MB 60 "Tightening series - >=3 visibly narrow-range days pre-trigger"; PB 436
MB_TRIGGER_RANGE_PCT = 4.0    # MB 69 "Day-1 range expansion >=4%"; PB 436 "the range expands 4% or more"
MB_TRIGGER_BIGGER_THAN = 5    # MB 69 "bar visibly bigger than last 5-10" (the shorter count, 5)
MB_MAX_UP_DAYS = 2            # MB 70 "<=2 up-days before the trigger (not buying day 3)"
MB_CLOSE_TOP = 0.70           # MB 71 "Closed >=70% of the day's range"; PB 436 "the close lands in the top 30%"
MB_STRETCH_ATR = 4.0          # PB 979 no-buy: "4 or more daily ranges above the 50-day"
MB_PAST_BUY_PCT = 5.0         # PB 979 no-buy: "or more than 5% past the buy point"
MB_STOP_MAX_ATR = 1.0         # PB 985 no-buy: "The stop is more than one daily range away"; PB 388 "At 100%, I skip"
MB_LOD_BEST_ATR = 0.65        # PB 388 "I want it under 60-70% when I buy, for the best results" (a reading)
MB_HL_BARS = 3                # the OLD higher-lows reading (variant "last3"): the last 3 sessions' lows each higher than the
                              # one before. It failed BB's flag on 14 Dec (10.50, 10.30, 10.54) and was chosen after reading
                              # PANW's chart, so it is no longer the default.
MB_HL_TURN = 2                # "Higher lows forming into the pivot" (MB 63) has no measure in his text. Ours (default, 18 Dec
                              # fix): the base's lowest low is at least 2 sessions old and today's low is above the low of two
                              # sessions back: lows turning up into the pivot. Variants "halves" and "last3" are measured too.
MB_EXEC_DOLLAR_VOL = 1e9      # PB 220 Execution List: "Ideally these trade more than $1 billion a day" (a reading)
MB_SOURCES = {
    "pole": "MB 56; PB 435", "pole_linear": "MB 57 (no number in his material)", "young": "MB 58; PB 389, PB 980",
    "narrow": "MB 60; PB 436", "dry": "MB 61; PB 390, PB 508", "orderly": "MB 62 (no number in his material)",
    "higher_lows": "MB 63; PB 436", "day_before": "MB 64; PB 436", "inside": "MB 65 (bonus)", "converge": "MB 66 (bonus); PB 436",
    "surf": "MB 67", "pivot": "PB 407, PB 478 (the line across the flag highs)", "stop": "PB 419, PB 477, PB 662 (low of the day or the swing low)",
    "stretch": "PB 979", "one_range": "PB 985, PB 388",
}


def mb_trendline(h: np.ndarray, top: int, t: int) -> tuple[float, float]:
    """His buy line (PB 478: "the trendline drawn across the flag highs, not a horizontal level"): from the top of the
    base, the falling line that no later high in the base rises above. Returns (slope per session, its value on the
    NEXT session). Highs that do not fall give a flat line at the top of the base (PB 407 "the top of the base")."""
    js = np.arange(top + 1, t + 1)
    slope = float(np.max((h[js] - h[top]) / (js - top))) if len(js) else 0.0
    slope = min(slope, 0.0)
    return slope, float(h[top] + slope * (t + 1 - top))


def mb_tops(h: np.ndarray, t: int) -> list[int]:
    """Candidate tops of a base on the close of session t, newest first: every high in the last MB_BASE_LOOKBACK sessions
    (at least MB_BASE_MIN_BARS before t) that no later high, today included, has exceeded. The newest is the innermost
    base (a flag), the older ones the bases it sits on (base on base)."""
    a = max(0, t - MB_BASE_LOOKBACK)
    z = t - MB_BASE_MIN_BARS
    if z < a:
        return []
    seg = h[a:t + 1]
    later = np.maximum.accumulate(seg[::-1])[::-1]          # max of seg[k:], k = 0..
    nxt = np.append(later[1:], -np.inf)                       # max of the highs after k
    ks = np.flatnonzero(seg[:z - a + 1] > nxt[:z - a + 1])
    return [int(a + k) for k in ks[::-1]]


def _mb_pole(l: np.ndarray, h: np.ndarray, top: int, t: int) -> tuple[int, float]:
    win = max(MB_POLE_MAX_BARS, t - top)
    p0 = max(0, top - win)
    lo = p0 + int(np.argmin(l[p0:top + 1]))
    return lo, ((h[top] / l[lo] - 1) * 100 if l[lo] > 0 else 0.0)


def mb_read(o, h, l, c, v, sma10, sma20, sma50, atr, vol50, t: int, hl_measure: str = "turn") -> dict | None:
    """The night-before read of his Momentum Breakout checklist on the close of session t (index into the arrays).
    The base graded is the newest one with a prior move of 30%+ into it (MB 56): a flag on top of a long base when price
    ran 30%+ off the long base's low into the flag, otherwise the long base itself (ours, see the chain below); the older
    bases it sits on are reported as `outer`. None when no base in the last MB_BASE_LOOKBACK sessions has a 30%+ move into it. Pure: no bar after t."""
    if t < MB_POLE_MAX_BARS + MB_BASE_MIN_BARS + 5 or t >= len(c):
        return None
    # Bases nest, oldest first: the outermost top needs a 30%+ move into it; a later top is a NEW base on top of it only
    # if price ran 30%+ into it from the low after the outer top (the flag on top of a base). A later top without that
    # run is a lower high inside the same base (its highs make the buy line). Ours: his text has no base-on-base rule.
    chain = []
    for k in mb_tops(h, t)[::-1]:
        if not chain:
            lo_k, pp = _mb_pole(l, h, k, t)
        else:
            q = chain[-1][0]
            lo_k = q + 1 + int(np.argmin(l[q + 1:k + 1]))
            pp = (h[k] / l[lo_k] - 1) * 100 if l[lo_k] > 0 else 0.0
        if pp >= MB_POLE_MIN_PCT:
            chain.append((k, lo_k, pp))
    if not chain:
        return None
    top, pole_lo, pole_pct = chain[-1]
    outer = [{"top": k, "top_high": round(float(h[k]), 2), "sessions": t - k, "pole_pct": round(pp, 1),
              "depth_pct": round((1 - float(np.min(l[k + 1:t + 1])) / float(h[k])) * 100, 1)} for k, _, pp in chain[-2::-1]]
    base_len = t - top
    rng = h - l
    base = slice(top + 1, t + 1)
    base_rng = float(np.mean(rng[base]))
    narrow = int(np.sum(rng[base] < base_rng))
    first, second = slice(top + 1, top + 1 + base_len // 2), slice(top + 1 + base_len // 2, t + 1)
    hl_halves = float(np.min(l[second])) > float(np.min(l[first]))
    lows = l[t - MB_HL_BARS + 1:t + 1]
    hl_last3 = bool(np.all(np.diff(lows) > 0))
    low_pos = top + 1 + int(np.argmin(l[top + 1:t + 1]))
    hl_turn = bool(t - low_pos >= MB_HL_TURN and l[t] > l[t - MB_HL_TURN])
    higher_lows = {"last3": hl_last3, "halves": hl_halves}.get(hl_measure, hl_turn)
    depth = (1 - float(l[low_pos]) / float(h[top])) * 100
    v_top = vol50[top] if np.isfinite(vol50[top]) else np.nan
    dry = bool(np.isfinite(v_top) and v_top > 0 and float(np.mean(v[base])) < v_top)
    day_before = bool(c[t] < c[t - 1] or rng[t] < base_rng)
    rising = lambda ma: bool(t >= 5 and np.isfinite(ma[t]) and np.isfinite(ma[t - 5]) and ma[t] > ma[t - 5])  # noqa: E731
    surf = all(np.isfinite(m[t]) and c[t] > m[t] and rising(m) for m in (sma10, sma20, sma50))
    inside = any(h[i] <= h[i - 1] and l[i] >= l[i - 1] for i in range(t - 1, t + 1))
    mas = [sma10[t], sma20[t], sma50[t]]
    converge = (max(mas) / min(mas) - 1) * 100 if all(np.isfinite(mas)) and min(mas) > 0 else None
    big_red = int(np.sum((c[base] < o[base]) & (rng[base] > 1.5 * base_rng)))
    seg = c[pole_lo:top + 1]
    pole_r2 = _r2_log(seg)
    slope, line_next = mb_trendline(h, top, t)
    a = float(atr[t]) if np.isfinite(atr[t]) else None
    stretch = (c[t] - sma50[t]) / a if a and np.isfinite(sma50[t]) else None
    low_swing = (float(np.min(lows)) if hl_measure == "last3" else float(np.min(l[second])) if hl_measure == "halves"
                 else float(np.min(l[max(top + 1, t - 4):t + 1])))   # ours: the lowest low of the last 5 sessions of the base
    checks = [
        _check(f"Prior pole: a move of {MB_POLE_MIN_PCT:.0f}% or more into the base [{MB_SOURCES['pole']}]",
               f"{pole_pct:.0f}% in {top - pole_lo} sessions", PASS, hard=True),
        _check(f"Pole linear: clean advance, no whipsaw [{MB_SOURCES['pole_linear']}]", _r(pole_r2), INFO),
        _check(f"Young trend: 1st to 3rd base [{MB_SOURCES['young']}] (count: ours, THE base counter: a new base needs a 30% run into it "
               "from the low after the older top, MB 56, counted from the start of the advance; the fourth-base no-buy reads it)", None, INFO),
        _check(f"Tightening: {MB_NARROW_MIN} or more narrow days in the base [{MB_SOURCES['narrow']}] "
               "(measure: AQEv2, narrow = range under the base's average range)", narrow,
               PASS if narrow >= MB_NARROW_MIN else FAIL),
        _check(f"Volume drying up in the base [{MB_SOURCES['dry']}] (measure: AQEv2, base average under the 50-day "
               "average at the top)", None, PASS if dry else FAIL),
        _check(f"Orderly base, no big red bars [{MB_SOURCES['orderly']}]", f"{big_red} red bars over 1.5x the base's range", INFO),
        _check(f"Higher lows into the pivot [{MB_SOURCES['higher_lows']}] (measure: ours, " +
               (f"the last {MB_HL_BARS} sessions' lows each higher than the one before)" if hl_measure == "last3" else
                "the low of the base's second half above the low of its first half)" if hl_measure == "halves" else
                f"the base's lowest low {t - low_pos} sessions old and today's low above the low {MB_HL_TURN} sessions back)"),
               None, PASS if higher_lows else FAIL),
        _check("Base: length, depth, and the bases it sits on [his text gives no number for a momentum breakout base]",
               f"{base_len} sessions, {depth:.0f}% deep" + ("; on top of " + "; ".join(
                   f"a {x['sessions']}-session base from {x['top_high']:.2f} ({x['depth_pct']:.0f}% deep)" for x in outer[:2])
                   if outer else ""), INFO),
        _check(f"Day before the trigger: narrow or down [{MB_SOURCES['day_before']}] (measure: AQEv2, a lower close or a "
               "range under the base's average)", None, PASS if day_before else NOT_YET),
        _check(f"Inside bar right before the trigger [{MB_SOURCES['inside']}]", None, INFO),
        _check(f"10/20/50-day lines converging [{MB_SOURCES['converge']}]", _pct(converge), INFO),
        _check(f"Surfing the rising 10/20/50-day lines into the pivot [{MB_SOURCES['surf']}] (measure: AQEv2, above each, "
               "each higher than 5 sessions ago)", None, PASS if surf else FAIL),
        _check(f"Not stretched: under {MB_STRETCH_ATR:g} daily ranges above the 50-day [{MB_SOURCES['stretch']}]",
               _r(stretch), PASS if stretch is not None and stretch < MB_STRETCH_ATR else FAIL),
    ]
    return {"top": top, "base_len": base_len, "pole_lo": pole_lo, "pole_pct": round(pole_pct, 1), "depth_pct": round(depth, 1),
            "outer": outer, "hl_turn": hl_turn, "low_pos": low_pos,
            "top_high": round(float(h[top]), 2), "trend_slope": round(slope, 4), "trigger_next": round(line_next, 2),
            "swing_low": round(low_swing, 2), "stop_swing": round(low_swing - 0.01, 2), "atr": None if a is None else round(a, 3),
            "stretch_atr": None if stretch is None else round(stretch, 2), "narrow_days": narrow, "dry": dry,
            "higher_lows": higher_lows, "hl_halves": hl_halves, "hl_last3": hl_last3, "day_before": day_before, "surf": surf, "inside": inside,
            "converge_pct": None if converge is None else round(converge, 2), "big_red": big_red,
            "pole_r2": None if pole_r2 is None else round(pole_r2, 3), "checks": checks,
            "ready": all(x["result"] in (PASS, INFO) for x in checks)}


def mb_trigger_day(o, h, l, c, v, atr, t: int, line: float) -> dict:
    """His trigger-day checklist (MB 69-73) on session t, the day price trades through the buy line `line`. Read at
    that day's close; the entry itself is the opening-range break with the low of the day as the stop (PB 477)."""
    rng = h[t] - l[t]
    rng_pct = rng / c[t - 1] * 100 if c[t - 1] else None
    prior = h[t - MB_TRIGGER_BIGGER_THAN:t] - l[t - MB_TRIGGER_BIGGER_THAN:t]
    ups, j = 0, t - 1
    while j > 0 and c[j] > c[j - 1]:
        ups += 1
        j -= 1
    pos = (c[t] - l[t]) / rng if rng > 0 else 0.0
    entry = max(float(o[t]), line)
    lod = (entry - l[t]) / atr[t - 1] if np.isfinite(atr[t - 1]) and atr[t - 1] > 0 else None
    return {"checks": [
        _check(f"Range expansion of {MB_TRIGGER_RANGE_PCT:g}% or more [MB 69; PB 436]", _pct(rng_pct),
               PASS if rng_pct is not None and rng_pct >= MB_TRIGGER_RANGE_PCT else FAIL),
        _check(f"Bar bigger than the last {MB_TRIGGER_BIGGER_THAN} [MB 69]", _r(rng), PASS if len(prior) and rng > prior.max() else FAIL),
        _check(f"No more than {MB_MAX_UP_DAYS} up days before the trigger [MB 70]", ups, PASS if ups <= MB_MAX_UP_DAYS else FAIL),
        _check(f"Closed in the top {100 - MB_CLOSE_TOP * 100:.0f}% of the day's range [MB 71; PB 436]", f"{pos:.0%}",
               PASS if pos >= MB_CLOSE_TOP else FAIL),
        _check("Volume above the day before [MB 72; PB 436]", None, PASS if v[t] > v[t - 1] else FAIL),
        _check("Gapped up on the trigger day [MB 73]", None, INFO),
        _check(f"Not more than {MB_PAST_BUY_PCT:g}% past the buy point [PB 979]", _pct((entry / line - 1) * 100),
               PASS if entry <= line * (1 + MB_PAST_BUY_PCT / 100) else FAIL),
        _check(f"Stop (the low of the day) within one daily range [{MB_SOURCES['one_range']}]", _r(lod),
               PASS if lod is not None and lod <= MB_STOP_MAX_ATR else FAIL),
    ], "entry": entry, "lod_atr": None if lod is None else round(lod, 2), "range_pct": None if rng_pct is None else round(rng_pct, 2)}


def grade_momentum_breakout(b: Bars) -> dict | None:
    """His Momentum Breakout (MB 55-73) on the latest close. READY = the base checklist is met and the name waits for
    its trigger: the buy line for the next session (PB 220: "The setup is complete and waiting for a trigger"; "I write
    the trigger and the stop the night before"). TRIGGERED = today traded through the line set on yesterday's close.
    The stop is the low of the trigger day (PB 477), or the swing low (PB 662); skip if more than one daily range away."""
    t = b.n - 1
    if t < 2:
        return None
    args = (b.o, b.h, b.l, b.c, b.v, b.sma10, b.sma20, b.sma50, b.atr, b.vol50)
    prev = mb_read(*args, t - 1)
    if prev is not None and prev["ready"] and b.h[t] > prev["trigger_next"]:
        _mb_base_no(b, prev, t)
        td = mb_trigger_day(b.o, b.h, b.l, b.c, b.v, b.atr, t, prev["trigger_next"])
        checks = prev["checks"] + [dict(x, rule="Trigger day: " + x["rule"]) for x in td["checks"]]
        status, fails = _status(checks, triggered=True)
        return _grade("09b", "Momentum breakout", status, fails, checks, pivot=prev["trigger_next"], stop=b.l[t] - 0.01,
                      top_of_base=prev["top_high"], base_sessions=prev["base_len"] + 1, pole_pct=prev["pole_pct"],
                      swing_stop=prev["stop_swing"], lod_atr=td["lod_atr"], sources=MB_SOURCES, base_number=prev["base_number"],
                      note="Traded through the buy line today; stop = the low of the day (PB 477).")
    r = mb_read(*args, t)
    brk = _mb_recent_break(b, args, t)
    if r is None:
        if brk is None:
            return None
        past = (b.c[t] / brk["line"] - 1) * 100
        return _grade("09b", "Momentum breakout", PAST_PIVOT, [], brk["checks"], pivot=brk["line"], stop=None,
                      top_of_base=brk["top_high"], base_sessions=brk["base_len"], pole_pct=brk["pole_pct"],
                      swing_stop=brk["stop_swing"], recent_break=brk["info"], sources=MB_SOURCES,
                      note=(f"Broke out of its base on {brk['info']['date']} through the line {brk['line']:.2f} (the night before "
                            f"it read {brk['info']['status_before']}); now {past:+.1f}% from the line."))
    _mb_base_no(b, r, t + 1)
    status, fails = _status(r["checks"], triggered=False)
    note = ("Base complete, waiting for its trigger: the buy line for the next session. Stop: the low of the trigger day, skip "
            "if that low is more than one daily range under the line (lod_floor); or the swing low." if status == READY
            else "Base forming: a checklist item is not met yet.")
    if brk is not None and brk["top"] < r["top"]:
        note += (f" It broke out of its earlier base (top {brk['top_high']:.2f}) on {brk['info']['date']} through that base's "
                 f"line {brk['line']:.2f}; this read is the new base that formed after it, top {r['top_high']:.2f}.")
    elif brk is not None and brk["top"] == r["top"]:
        note += (f" Price traded through an earlier line of this same base on {brk['info']['date']} (line {brk['line']:.2f}) "
                 "and is still under its top; the line is redrawn on the base's highs.")
    elif brk is not None:
        note += (f" It already broke out of an inner base on {brk['info']['date']} (line {brk['line']:.2f}, top "
                 f"{brk['top_high']:.2f}, {brk['info']['status_before']} the night before); this read is the older base "
                 f"under it, top {r['top_high']:.2f}.")
    return _grade("09b", "Momentum breakout", status, fails, r["checks"], pivot=r["trigger_next"], stop=r["stop_swing"],
                  top_of_base=r["top_high"], base_sessions=r["base_len"], pole_pct=r["pole_pct"], swing_stop=r["stop_swing"],
                  depth_pct=r["depth_pct"], outer_bases=r["outer"], recent_break=None if brk is None else brk["info"], base_number=r["base_number"],
                  atr=r["atr"], lod_floor=None if r["atr"] is None else round(r["trigger_next"] - MB_STOP_MAX_ATR * r["atr"], 2),
                  sources=MB_SOURCES, note=note)


def _mb_base_no(b: Bars, r: dict, end: int) -> None:
    """The graded base's number from THE base counter, written into the read and its young-trend check (a reading; the fourth-base
    no-buy, PB 980, reads the same number)."""
    r["base_number"] = b.bases(end=end, top=r["top"])
    for c in r["checks"]:
        if c["rule"].startswith("Young trend"):
            c["value"] = f"base #{r['base_number']}"


def _mb_recent_break(b: Bars, args: tuple, t: int) -> dict | None:
    """The latest base (inside MB_PAST_LOOKBACK sessions) whose buy line was traded through, and price still above that
    base's lowest low: so a breakout day never reads as "no base". Today's own break is handled by the trigger path."""
    for k in range(t - 2, max(0, t - 1 - MB_PAST_LOOKBACK), -1):
        rk = mb_read(*args, k)
        if rk is None or not b.h[k + 1] > rk["trigger_next"]:
            continue
        if b.c[t] <= b.l[rk["low_pos"]]:
            return None                                          # fell back through the base: the breakout failed
        st, _ = _status(rk["checks"], triggered=False)
        return {"line": rk["trigger_next"], "top": rk["top"], "top_high": rk["top_high"], "base_len": rk["base_len"], "pole_pct": rk["pole_pct"],
                "stop_swing": rk["stop_swing"], "checks": rk["checks"],
                "info": {"date": str(b.dates[k + 1]), "line": rk["trigger_next"], "status_before": st,
                         "top_of_base": rk["top_high"], "base_sessions": rk["base_len"]}}
    return None


# ---------------------------------------------------------------------------
# 10 — Undercut and rally 
# ---------------------------------------------------------------------------

def _swing_lows(low: np.ndarray, a: int, z: int, side: int) -> list[int]:
    out = []
    for i in range(max(a, side), min(z, len(low) - side)):
        if low[i] == low[i - side:i + side + 1].min():
            out.append(i)
    return out


def _reclaim_checks(b: Bars, r_i: int | None, u: int) -> list[dict]:
    """His reclaim-day checks (U&R checklist; PB 347, 982): volume expansion on the reclaim day, a close in the top 30%
    of its range, and higher lows after the undercut into the reclaim. NOT_YET until the reclaim happens. How a higher
    low is read is ours: the reclaim day's low sits above the lowest low between the undercut and the reclaim."""
    if r_i is None:
        return [_check("Volume expansion on the reclaim day (above the day before)", None, NOT_YET),
                _check("Reclaim day closes in the top 30% of its range", None, NOT_YET),
                _check("Higher lows after the undercut, into the reclaim", None, NOT_YET)]
    rng = b.h[r_i] - b.l[r_i]
    pos = (b.c[r_i] - b.l[r_i]) / rng if rng > 0 else 0.0
    lo_pos = u + int(np.argmin(b.l[u:r_i + 1]))
    hl = lo_pos < r_i and b.l[r_i] > b.l[lo_pos]
    vr = b.v[r_i] / b.v[r_i - 1] if b.v[r_i - 1] > 0 else None
    return [_check("Volume expansion on the reclaim day (above the day before)", None if vr is None else f"{vr:.1f}x the day before",
                   PASS if vr is not None and vr > 1 else FAIL),
            _check("Reclaim day closes in the top 30% of its range", f"{pos:.0%}",
                   PASS if pos >= 1 - UNR_RECLAIM_CLOSE_TOP_FRAC else FAIL),
            _check("Higher lows after the undercut, into the reclaim", f"reclaim-day low {b.l[r_i]:.2f} vs undercut low {b.l[lo_pos]:.2f}",
                   PASS if hl else FAIL)]


def grade_unr(b: Bars, rs_rank: float | None = None, in_theme: bool | None = None) -> dict | None:
    t = b.n - 1
    if b.n < 80:
        return None
    if not (b.c[t] > b.sma50[t] and b.rising(b.sma50, t)):
        return None                                     # a broken stock, not a pullback
    win0 = t - IMPL_UNR_WINDOW + 1
    sw = _swing_lows(b.l, t - IMPL_UNR_SUPPORT_LOOKBACK, win0 - 1, IMPL_UNR_PIVOT_SIDE)
    if not sw:
        return None
    sup_pos = sw[-1]
    level = float(b.l[sup_pos])
    atr = b.atr[t]
    if np.isnan(atr):
        return None
    under = [i for i in range(win0, t + 1)
             if b.l[i] < level - IMPL_UNR_MIN_UNDERCUT_ATR * atr]
    if not under:
        return None                                     # no real dip = no shakeout
    u_pos = under[0]
    pull_low_pos = u_pos + int(np.argmin(b.l[u_pos:t + 1]))
    pull_low = float(b.l[pull_low_pos])
    reclaim_today = b.c[t] > level and (b.c[t - 1] <= level or b.l[t] < level)
    # An earlier reclaim only counts if price is STILL above the level --
    # a reclaim that fell back under is no reclaim.
    reclaim_before = (bool(np.any(b.c[u_pos:t] > level)) and b.c[t] > level
                      and not reclaim_today)
    pb_no = b.bases(end=t + 1)   # THE base counter (19 Dec): the base the pullback sits in
    top_pos = max(0, u_pos - 20) + int(np.argmax(b.h[max(0, u_pos - 20):u_pos + 1]))
    down_vol = b.v[top_pos:pull_low_pos + 1].mean()
    dry = not np.isnan(b.vol50[top_pos]) and down_vol < b.vol50[top_pos]
    entry = max(level, b.c[t])
    stop_dist = entry - pull_low
    mas_up = b.rising(b.ema[9], t) and b.rising(b.ema[21], t)     # his lines: EMA 9 and 21 (U&R checklist; PB 387)
    rs_ok = None if rs_rank is None else rs_rank >= IMPL_UNR_RS_RANK_MIN
    r_i = t if reclaim_today else (u_pos + int(np.flatnonzero(b.c[u_pos:t] > level)[0]) if reclaim_before else None)

    checks = [
        _check("Short-term lines still rising (EMA9 and EMA21)", None, PASS if mas_up else FAIL),
        _check("Price still above the longer average (50-day)", _r(b.sma50[t]),
               PASS if b.c[t] > b.sma50[t] else FAIL, hard=True),
        _check("Young trend: 1st, 2nd or 3rd base (PB 389, 980; THE base counter: a new base needs a 30% run into it, MB 56)", f"base #{pb_no}",
               PASS if pb_no <= HB_MAX_YOUNG_BASE else FAIL, hard=True),
        _check("Volume drying up on the way down", None, PASS if dry else FAIL),
        _check("A real dip below the prior low", f"low {pull_low:.2f} under {level:.2f}", PASS),
        _check("Then a real reclaim (close back above)", _r(b.c[t]),
               PASS if (reclaim_today or reclaim_before) else NOT_YET),
        _check("Stop at the pullback low, under one daily range",
               f"{stop_dist:.2f} vs daily range {atr:.2f}" if not np.isnan(atr) else None,
               PASS if not np.isnan(atr) and stop_dist <= HB_UNR_STOP_MAX_ATR * atr else FAIL,
               hard=True),
        *_reclaim_checks(b, r_i, u_pos),
        _check("Relative strength still holding", _r(rs_rank, 0),
               INFO if rs_ok is None else (PASS if rs_ok else FAIL)),
        _check("Group still being bought (in-theme)", None,
               INFO if in_theme is None else (PASS if in_theme else FAIL)),
    ]
    status, fails = _status(checks, triggered=reclaim_today, past=reclaim_before)
    return _grade("10", "Undercut and rally", status, fails, checks, pivot=level, stop=pull_low,
                  note=("Reclaim on the latest bar." if status == TRIGGERED else
                        "I buy nothing while price is still falling. The reclaim is the signal."))


# ---------------------------------------------------------------------------
# 10b — Undercut and rally against the OTHER reference levels (PM 2026-10-06)
#       moving averages (daily EMA8/10/21, SMA50, weekly EMA9), support gaps,
#       round numbers. Same shape as the swing-low undercut-and-rally, one grade
#       per reference level that was actually undercut in the window.
# ---------------------------------------------------------------------------

def _trendline(b: Bars) -> np.ndarray | None:
    """Rising trendline support: the straight line through the last two
    confirmed swing lows (the later one HIGHER, at least
    IMPL_TREND_MIN_SEPARATION sessions apart, inside IMPL_TREND_LOOKBACK),
    as a per-bar array so a project-forward value exists for today. None when
    there are not two such lows."""
    t = b.n - 1
    sw = _swing_lows(b.l, t - IMPL_TREND_LOOKBACK, t - IMPL_UNR_PIVOT_SIDE,
                     IMPL_UNR_PIVOT_SIDE)
    if len(sw) < 2:
        return None
    i2 = sw[-1]
    i1 = next((i for i in reversed(sw[:-1]) if i2 - i >= IMPL_TREND_MIN_SEPARATION), None)
    if i1 is None or b.l[i2] <= b.l[i1]:
        return None
    slope = (b.l[i2] - b.l[i1]) / (i2 - i1)
    return b.l[i1] + slope * (np.arange(b.n + 1) - i1)       # n+1: today's projected value


def _support_gaps(b: Bars, win0: int) -> list[float]:
    """Bottoms of recent gap-up windows (the prior day's high) that held as
    support until the undercut window: opened >= IMPL_GAP_MIN_PCT over the
    prior high on >= IMPL_GAP_VOL_MULT x normal volume, and no close beneath
    the level since, before `win0`. Most recent first."""
    t = b.n - 1
    out = []
    for i in range(t - 1, max(1, t - IMPL_GAP_LOOKBACK), -1):
        prev_hi = b.h[i - 1]
        if prev_hi <= 0 or np.isnan(b.vol50[i - 1]):
            continue
        gap = (b.l[i] / prev_hi - 1.0) * 100.0
        if gap < IMPL_GAP_MIN_PCT or b.v[i] < IMPL_GAP_VOL_MULT * b.vol50[i - 1]:
            continue
        if i + 1 < win0 and np.any(b.c[i + 1:win0] < prev_hi):
            continue                                    # support already given up
        if prev_hi >= b.c[t] * 1.0001 and not np.any(b.l[win0:t + 1] < prev_hi):
            continue
        out.append(float(prev_hi))
        if len(out) >= IMPL_GAP_MAX_LEVELS:
            break
    return out


def _grade_level_unr(b: Bars, name: str, kind: str, ref: np.ndarray, win0: int, atr: float,
                     rs_rank, in_theme) -> dict | None:
    """One reference level (per-bar array `ref`), undercut inside the window
    then reclaimed. None when the level was never really undercut."""
    t = b.n - 1
    thr = IMPL_MAUR_MIN_UNDERCUT_ATR * atr
    under = [i for i in range(win0, t + 1) if b.l[i] < ref[i] - thr]
    if not under:
        return None
    u = under[0]
    pull_low = float(b.l[u:t + 1].min())
    level = float(ref[t])
    reclaim_today = b.c[t] > ref[t] and (b.c[t - 1] <= ref[t - 1] or b.l[t] < ref[t] - thr)
    reclaim_before = (bool(np.any(b.c[u:t] > ref[u:t])) and b.c[t] > ref[t]
                      and not reclaim_today)
    pb_no = b.bases(end=t + 1)   # THE base counter (19 Dec): the base the pullback sits in
    top = max(0, u - 20) + int(np.argmax(b.h[max(0, u - 20):u + 1]))
    low_pos = u + int(np.argmin(b.l[u:t + 1]))
    dry = not np.isnan(b.vol50[top]) and b.v[top:low_pos + 1].mean() < b.vol50[top]
    stop_dist = max(level, b.c[t]) - pull_low
    rs_ok = None if rs_rank is None else rs_rank >= IMPL_UNR_RS_RANK_MIN
    r_i = t if reclaim_today else (u + int(np.flatnonzero(b.c[u:t] > ref[u:t])[0]) if reclaim_before else None)
    lo_b, hi_b = PM_UNR_STOP_BUFFER_PCT
    checks = [
        _check("EMA21 still rising", _r(b.ema[21][t]), PASS if b.rising(b.ema[21], t) else FAIL,
               hard=True),
        _check("Young trend: 1st, 2nd or 3rd base (PB 389, 980; THE base counter: a new base needs a 30% run into it, MB 56)", f"base #{pb_no}",
               PASS if pb_no <= HB_MAX_YOUNG_BASE else FAIL, hard=True),
        _check("Volume drying up on the way down", None, PASS if dry else FAIL),
        _check(f"A real dip below {name}", f"low {pull_low:.2f} under {level:.2f}", PASS),
        _check("Then a real reclaim (close back above)", _r(b.c[t]),
               PASS if (reclaim_today or reclaim_before) else NOT_YET),
        _check("Stop at the undercut low, under one daily range",
               f"{stop_dist:.2f} vs daily range {atr:.2f}",
               PASS if stop_dist <= HB_UNR_STOP_MAX_ATR * atr else FAIL, hard=True),
        *_reclaim_checks(b, r_i, u),
        _check("Buffer-stop zone, 1.25%–3.5% under the level (reference only)",
               f"{level * (1 - hi_b / 100):.2f}–{level * (1 - lo_b / 100):.2f}", INFO),
        _check("Relative strength still holding", _r(rs_rank, 0),
               INFO if rs_ok is None else (PASS if rs_ok else FAIL)),
        _check("Group still being bought (in-theme)", None,
               INFO if in_theme is None else (PASS if in_theme else FAIL)),
    ]
    status, fails = _status(checks, triggered=reclaim_today, past=reclaim_before)
    return _grade("10", f"Undercut and rally — {name}", status, fails, checks,
                  pivot=level, stop=pull_low, ref_kind=kind, ref_name=name,
                  note=("Reclaim on the latest bar." if status == TRIGGERED else
                        ""
                        "The reclaim is the signal."))


def grade_unr_levels(b: Bars, rs_rank: float | None = None,
                     in_theme: bool | None = None) -> list[dict]:
    """The four support types, each graded when undercut and reclaimed:
    gaps, horizontal support is the swing-low grade above, trendline
    support, and the key moving averages EMA9 / EMA21. Empty list = none is
    undercut-and-rally-shaped right now (FAILED shapes are not recorded for
    these looser levels -- see below)."""
    t = b.n - 1
    if b.n < 80 or np.isnan(b.atr[t]):
        return []
    if not b.rising(b.ema[21], t):
        return []                                       # "Uptrend, rising EMAs"
    win0 = t - IMPL_UNR_WINDOW + 1
    atr = float(b.atr[t])
    refs: list[tuple[str, str, np.ndarray]] = []
    for n in PM_UNR_DAILY_EMA_SPANS:
        refs.append((f"Daily EMA{n}", "ma", b.ema[n]))
    tl = _trendline(b)
    if tl is not None:
        refs.append(("Trendline", "trend", tl[:b.n]))
    for g in _support_gaps(b, win0):
        refs.append((f"support gap {g:.2f}", "gap", np.full(b.n, g)))
    out = []
    for name, kind, ref in refs:
        if np.any(np.isnan(ref[win0 - 1:])):
            continue
        g = _grade_level_unr(b, name, kind, ref, win0, atr, rs_rank, in_theme)
        # Only a LIVE shape is recorded for these looser levels. A stock pokes
        # its EMA9 constantly; a FAILED grade there (stop wider than a daily
        # range, an old trend) is the usual case, not a finding. The
        # own swing-low U&R still records its FAILED grades. "No grade" here
        # means "not undercut-and-rally-shaped", the same as for any other setup.
        if g and g["status"] != FAILED:
            out.append(g)
    return out


# ---------------------------------------------------------------------------
# 11 — Episodic pivot , day one + the Delayed EP
# ---------------------------------------------------------------------------

def _is_earnings_day(d: date, prev: date | None, earnings: set) -> bool:
    return d in earnings or (prev is not None and prev in earnings)


def grade_ep(b: Bars, earnings_dates: set | None = None) -> dict | None:
    t = b.n - 1
    if b.n < 140:
        return None
    earn = earnings_dates or set()
    g = None
    for i in range(t, t - IMPL_EP_WINDOW, -1):
        gap = (b.o[i] / b.c[i - 1] - 1) * 100
        chg = (b.c[i] / b.c[i - 1] - 1) * 100
        rpct = (b.h[i] - b.l[i]) / b.c[i - 1] * 100     # "4%+ earnings-day range expansion" (EP checklist); divisor ours
        is_e = _is_earnings_day(b.dates[i], b.dates[i - 1], earn)
        if gap >= HB_EP_GAP_MIN_PCT or (is_e and rpct >= HB_EP_EARNINGS_EXPANSION_PCT):
            g = (i, gap, chg, is_e, rpct)
            break
    if g is None:
        return None
    gi, gap, chg, is_e, rpct = g
    pre = gi - 1
    n0 = pre - IMPL_EP_NEGLECT_BARS
    ret_pre = (b.c[pre] / b.c[n0] - 1) * 100
    f0 = max(1, gi - IMPL_EP_FIRST_GAP_LOOKBACK)
    prior_gaps = [i for i in range(f0, gi)
                  if (b.o[i] / b.c[i - 1] - 1) * 100 >= HB_EP_GAP_MIN_PCT]
    vmult = b.v[gi] / b.vol50[pre] if b.vol50[pre] else None
    rng = b.h[gi] - b.l[gi]
    upper = rng > 0 and (b.c[gi] - b.l[gi]) / rng >= 0.5
    holds = upper and b.c[gi] > b.h[pre]
    atr_pre = b.atr[pre]
    day_stop = b.o[gi] - b.l[gi]     # from the gap-day open: the daily stand-in for his opening-range entry (PB 591)
    stop_fits = not np.isnan(atr_pre) and day_stop <= HB_EP_STOP_MAX_ATR * atr_pre
    y0 = max(0, pre - 252)
    prior_high = float(b.h[y0:gi].max())
    over = (prior_high / b.c[gi] - 1) * 100
    clear = over <= 0 or over > IMPL_EP_OVERHEAD_PCT

    checks = [
        _check("Neglect before it: no big run in the prior 3 months", _pct(ret_pre),
               PASS if ret_pre <= IMPL_EP_NEGLECT_MAX_RUN_PCT else FAIL, hard=True),
        _check("Out of an orderly base, not a falling knife", _pct(ret_pre),
               PASS if ret_pre >= IMPL_EP_FALLING_KNIFE_PCT else FAIL, hard=True),
        _check("The first surprise: no gap like it in 6 months", len(prior_gaps),
               PASS if not prior_gaps else FAIL, hard=True),
        _check("The gap: a price gap of 10% or more" if not earn else "The gap: ≥ 10%, or a ≥ 4% day's range on an earnings day",
               f"gapped {gap:.1f}%, range {rpct:.1f}%, close {chg:+.1f}%" + (" (earnings)" if is_e else ""), PASS),
        _check("Info: millions of actual shares on the gap day (PB 592; the 1 million floor is ours)",
               f"{b.v[gi] / 1e6:.1f} million shares" + (" - yes" if b.v[gi] >= EP_SHARES_MIN else " - no"), INFO),
        _check("Volume that proves it: ≥ 3x normal", None if vmult is None else f"{vmult:.1f}x",
               PASS if vmult is not None and vmult >= HB_EP_VOLUME_MULT else FAIL, hard=True),
        _check("It holds the gap: upper part of range, above the prior day", None,
               PASS if holds else FAIL, hard=True),
        _check("Clear air overhead (no 1-year high within 15% above)", _pct(over),
               PASS if clear else FAIL),
        _check("Catalyst", "earnings day" if is_e else
               "a price gap only (PM 19 Dec: news doesn't factor)" if not earn else "technical fingerprint only — AQE has no news feed",
               PASS if is_e else INFO),
    ]
    gap_high, gap_low = float(b.h[gi]), float(b.l[gi])
    if gi == t:
        checks.append(_check("A stop that fits: day's low within 1.5 daily ranges of the open",
                             f"{day_stop:.2f} vs ATR {atr_pre:.2f}",
                             PASS if stop_fits else NOT_YET))
        status, fails = _status(checks, triggered=stop_fits)
        note = ("Gap day is the latest bar. Day-one entry is the opening-range high, stop the "
                "day's low." if stop_fits else
                "Gap too big to size against the day's low: wait for the Delayed EP -- the first "
                "constructive pause, trigger = reclaim of the gap-day high.")
        return _grade("11", "Episodic pivot", status, fails, checks,
                      pivot=gap_high, stop=gap_low, gap_day=str(b.dates[gi]), note=note)

    after_low = float(b.l[gi + 1:t + 1].min())
    held = after_low > gap_low
    checks.append(_check("Delayed EP: pause holds above the gap-day low",
                         f"pause low {after_low:.2f} vs {gap_low:.2f}",
                         PASS if held else FAIL, hard=True))
    reclaim_today = b.c[t] > gap_high and b.c[t - 1] <= gap_high
    reclaim_before = bool(np.any(b.c[gi + 1:t] > gap_high))
    pause_low = float(b.l[t]) if reclaim_today else after_low
    stop_ok = not np.isnan(b.atr[t]) and (gap_high - pause_low) <= HB_EP_STOP_MAX_ATR * b.atr[t]
    checks.append(_check("A stop that fits (pause low within 1.5 daily ranges)",
                         f"{gap_high - pause_low:.2f} vs ATR {b.atr[t]:.2f}",
                         PASS if stop_ok else FAIL))
    status, fails = _status(checks, triggered=reclaim_today,
                            past=reclaim_before and not reclaim_today)
    return _grade("11", "Episodic pivot (delayed)", status, fails, checks,
                  pivot=gap_high, stop=pause_low, gap_day=str(b.dates[gi]),
                  note="Delayed EP: trigger = reclaim of the gap-day high, stop = the day's low.")


# ---------------------------------------------------------------------------
# 12 — Parabolic / failed leader: LONG-ONLY RISK WARNINGS 
# ---------------------------------------------------------------------------

def warn_parabolic(b: Bars) -> dict | None:
    """Parabolic risk warning on a long, his book's definition with ALL its conditions (PM, 18 Dec 2026): the v1
    proposal's transcription of the handbook (docs/AQE_VALEN_HOUSE_SETUPS_PROPOSAL.md line 98, branch archive/aqe-v1):
    a vertical run of 50-100% in days to weeks, 3-5+ up days in a row, far above all rising averages, and the first
    crack (a big red bar). It fires only when all four are present; before 18 Dec either the streak or the stretch was
    enough, which flagged strong leaders that had not cracked. "Far above" has no number in that line; the number used
    is his own stretch line, 4 daily ranges above the 50-day (PB 979)."""
    t = b.n - 1
    if b.n < 60:
        return None
    r0 = t - IMPL_PARA_RUN_BARS
    lo_pos = r0 + int(np.argmin(b.l[r0:t + 1]))
    hi_pos = max(lo_pos, t - 5) + int(np.argmax(b.h[max(lo_pos, t - 5):t + 1]))
    run = (b.h[hi_pos] / b.l[lo_pos] - 1) * 100
    if run < HB_PARA_MIN_RUN_PCT or hi_pos <= lo_pos:
        return None
    streak, j = 0, hi_pos
    while j > 0 and b.c[j] > b.c[j - 1]:
        streak += 1
        j -= 1
    ext = ((b.c[hi_pos] - b.sma50[hi_pos]) / b.atr[hi_pos]
           if not np.isnan(b.atr[hi_pos]) and b.atr[hi_pos] else None)
    above_rising = all(not np.isnan(m[hi_pos]) and b.c[hi_pos] > m[hi_pos] and b.rising(m, hi_pos)
                       for m in (b.sma10, b.sma20, b.sma50))
    far = above_rising and ext is not None and ext >= MB_STRETCH_ATR
    crack = (b.c[t] < b.o[t] and b.c[t] < b.c[t - 1]
             and not np.isnan(b.atr[t]) and (b.h[t] - b.l[t]) >= b.atr[t])
    checks = [
        _check("Vertical run: 50-100% in days to weeks [v1 proposal line 98]",
               f"{run:.0f}% in {hi_pos - lo_pos} sessions", PASS),
        _check("3-5+ up days in a row into the top [v1 proposal line 98]", streak,
               PASS if streak >= HB_PARA_MIN_UP_STREAK else FAIL),
        _check(f"Far above all rising averages: above the rising 10/20/50-day lines and {MB_STRETCH_ATR:g}+ daily "
               "ranges over the 50-day [v1 proposal line 98; PB 979]", _r(ext, 1), PASS if far else FAIL),
        _check("First crack: a big red bar on the latest session [v1 proposal line 98]", None, PASS if crack else FAIL),
    ]
    if not all(x["result"] == PASS for x in checks):
        return None
    return _grade("12", "Parabolic — risk warning on a long", CRACKED, [], checks,
                  note="All four of his conditions: a vertical run, an up-day streak, far above rising averages, and the "
                       "first crack. A risk flag on a long, never a short call.")


def warn_failed_leader(b: Bars, spy_close: pd.Series | None = None) -> dict | None:
    t = b.n - 1
    if b.n < 260:
        return None
    y0 = t - 252
    hi_pos = y0 + int(np.argmax(b.h[y0:t + 1]))
    lo52 = float(b.l[y0:t + 1].min())
    was_leader = t - hi_pos <= 126 and (b.h[hi_pos] / lo52 - 1) * 100 >= 50
    if not was_leader or b.c[t] >= b.sma50[t]:
        return None
    L0 = t - IMPL_FL_LOOKBACK
    chg = (b.c[1:] / b.c[:-1] - 1) * 100
    red = sum(1 for i in range(L0, t + 1)
              if chg[i - 1] <= IMPL_FL_RED_DAY_PCT and not np.isnan(b.vol50[i - 1])
              and b.v[i] >= IMPL_FL_RED_DAY_VOL_MULT * b.vol50[i - 1])
    roll = (b.c[t] < b.sma10[t] and b.c[t] < b.sma20[t] and b.c[t] < b.sma50[t]
            and b.falling(b.sma10, t) and b.falling(b.sma20, t) and not b.rising(b.sma50, t))
    k = IMPL_FL_NO_RECOVERY_SESSIONS
    no_recovery = bool(np.all(b.c[t - k + 1:t + 1] < b.sma50[t - k + 1:t + 1]))
    down_on_up = None
    if spy_close is not None and len(spy_close):
        s = spy_close.copy()
        s.index = pd.to_datetime(s.index).date
        sret = s.pct_change()
        ups = downs = 0
        for i in range(t - 19, t + 1):
            d = b.dates[i]
            if d in sret.index and sret[d] > 0:
                ups += 1
                if b.c[i] < b.c[i - 1]:
                    downs += 1
        down_on_up = downs / ups if ups else None
    s0 = t - 60
    support = float(b.l[s0:t].min())
    band = support * (1 + IMPL_FL_SUPPORT_BAND_PCT / 100)
    tests = len([i for i in _swing_lows(b.l, s0, t, 2) if b.l[i] <= band])
    rng = b.h[t] - b.l[t]
    broke = (b.c[t] < support and b.v[t] > b.v[t - 1] and rng > 0
             and (b.c[t] - b.l[t]) / rng <= HB_EXPANSION_CLOSE_TOP_FRAC
             and not np.isnan(b.atr[t]) and rng >= b.atr[t])
    checks = [
        _check("Selling at the top: big red high-volume days", red,
               PASS if red >= IMPL_FL_RED_DAYS_MIN else FAIL),
        _check("Averages roll over: below 10/20/50, lines turning down", None,
               PASS if roll else FAIL),
        _check("50-day lost, no recovery within 5 sessions", None,
               PASS if no_recovery else FAIL),
        _check("Down on days the market is up",
               None if down_on_up is None else f"{down_on_up:.0%}",
               INFO if down_on_up is None else
               (PASS if down_on_up >= IMPL_FL_DOWN_ON_UP_FRAC else FAIL)),
        _check("Level wears out: 3+ tests of the same support", tests,
               PASS if tests >= HB_FL_SUPPORT_TESTS else FAIL),
        _check("Breakdown: closes below support on a bigger down bar", _r(support),
               PASS if broke else NOT_YET),
    ]
    met = sum(1 for x in checks[:5] if x["result"] == PASS)
    if met < IMPL_FL_MIN_CHECKS and not broke:
        return None
    return _grade("12", "Failed leader — risk warning on a long", BROKEN if broke else WARNING,
                  [], checks, stop=None, pivot=support,
                  note="A risk flag on a long, never a short call.")


# ---------------------------------------------------------------------------
# entry points
# ---------------------------------------------------------------------------

def grade_ticker(df: pd.DataFrame, *, rs_rank: float | None = None,
                 in_theme: bool | None = None, earnings_dates: set | None = None,
                 spy_close: pd.Series | None = None) -> list[dict]:
    """Every setup grade + warning one ticker earns. Empty list = none of
    the five shapes is present, which is a real answer."""
    if df is None or len(df) < 60:
        return []
    b = Bars(df)
    out = []
    for fn, kw in ((grade_vcp, {}), (grade_htf, {}), (grade_momentum_breakout, {}),
                   (grade_unr, {"rs_rank": rs_rank, "in_theme": in_theme}),
                   (grade_unr_levels, {"rs_rank": rs_rank, "in_theme": in_theme}),
                   (grade_ep, {"earnings_dates": earnings_dates}),
                   (warn_parabolic, {}), (warn_failed_leader, {"spy_close": spy_close})):
        try:
            g = fn(b, **kw)
        except Exception as exc:  # noqa: BLE001 -- one grader never blanks the others
            g = {"piece": "?", "setup": fn.__name__, "status": "ERROR", "error": str(exc),
                 "checks": [], "fails": []}
        for one in (g if isinstance(g, list) else [g]):
            if one:
                one["as_of"] = str(b.dates[-1])
                out.append(one)
    out.sort(key=lambda g: STATUS_ORDER.index(g["status"]) if g["status"] in STATUS_ORDER else 99)
    return out


def grade_universe(panel: pd.DataFrame, rows: list[dict], *,
                   earnings: dict[str, list[str]] | None = None,
                   in_theme_tickers: set[str] | None = None,
                   spy_close: pd.Series | None = None) -> dict[str, list[dict]]:
    """{ticker: grades} for every row's ticker present in `panel`. A ticker
    absent from the panel is ABSENT from the result (not graded), never an
    empty list (graded, nothing found)."""
    earnings = earnings or {}
    want = {r.get("ticker") for r in rows if r.get("ticker")}
    rs = {r.get("ticker"): r.get("rs_rank_pct") for r in rows}
    sub = panel[panel["ticker"].isin(want)]
    out: dict[str, list[dict]] = {}
    for tk, df in sub.groupby("ticker", sort=False):
        e = {date.fromisoformat(d[:10]) for d in earnings.get(tk, []) if d}
        out[tk] = grade_ticker(
            df.tail(400), rs_rank=rs.get(tk),
            in_theme=None if in_theme_tickers is None else tk in in_theme_tickers,
            earnings_dates=e, spy_close=spy_close)
    return out
