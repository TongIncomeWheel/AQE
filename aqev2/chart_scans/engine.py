"""AQEv2 Chart scans -- the engine. One code path for the live weekly run and the measurement.

Everything is point-in-time: a scan evaluated at day t reads only bars up to t, swing points only once they are
confirmed (k bars later), weekly bars only once the week is complete, and fundamentals only once filed. That is
what lets research/measure.py replay the same functions over history without peeking.

Each scan function: f(T, t, w) -> dict | None, where T is one stock's context, t the daily index, w the index of
the last complete week. A hit returns: reason (one plain sentence), detail (a few readings), and drawing
instructions for the page (levels, lines, a series, a zone) in the chart's own coordinates.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

import spec as S


# ---------------------------------------------------------------- basic indicators (causal)
def sma(a, n):
    return pd.Series(a).rolling(n, min_periods=n).mean().to_numpy()


def std(a, n):
    return pd.Series(a).rolling(n, min_periods=n).std(ddof=0).to_numpy()


def wilder(a, n):
    return pd.Series(a).ewm(alpha=1 / n, adjust=False, min_periods=n).mean().to_numpy()


def true_range(h, l, c):
    pc = np.r_[np.nan, c[:-1]]
    return np.nanmax(np.vstack([h - l, np.abs(h - pc), np.abs(l - pc)]), axis=0)


def rsi(c, n=14):
    d = np.diff(c, prepend=np.nan)
    up, dn = wilder(np.where(d > 0, d, 0.0), n), wilder(np.where(d < 0, -d, 0.0), n)
    with np.errstate(divide="ignore", invalid="ignore"):
        return 100 - 100 / (1 + up / dn)


def pivots(x, k, kind):
    """True where x[i] is the highest (lowest) of the k bars either side. Usable only from bar i+k."""
    s = pd.Series(x)
    r = s.rolling(2 * k + 1, center=True, min_periods=2 * k + 1)
    ext = r.max() if kind == "high" else r.min()
    return (s == ext).to_numpy() & ~np.isnan(ext.to_numpy())


# ---------------------------------------------------------------- stage (same rule as aqev2/market_v2.stage, as a series)
def stage_series(wc):
    """Confirmed weekly stage per week: the one rule in aqev2/market_v2.stage_arrays (no second copy)."""
    import market_v2 as MV  # aqev2/ is on the path for every caller (run.py, measure.py, sector_query.py)
    return MV.stage_arrays(wc)[1]


# ---------------------------------------------------------------- one stock's context
class Ctx:
    def __init__(self, ticker, df, spy_close, rs_pct, r63_pct, fund=None, live_last_partial=False):
        """df: one stock's daily bars sorted by date (date, open, high, low, close, volume).
        spy_close / rs_pct / r63_pct: arrays aligned to df's dates. fund: fundamentals record or None."""
        self.ticker = ticker
        self.date = df["date"].to_numpy()
        self.o, self.h, self.l, self.c = (df[k].to_numpy(float) for k in ("open", "high", "low", "close"))
        self.v = df["volume"].to_numpy(float)
        h, l, c, v = self.h, self.l, self.c, self.v
        self.n = len(c)
        self.s20, self.s50, self.s150, self.s200 = sma(c, 20), sma(c, 50), sma(c, 150), sma(c, 200)
        self.atr = sma(true_range(h, l, c), 14)
        self.vol50 = sma(v, 50)
        self.rsl = c / spy_close
        self.rs_pct, self.r63_pct = rs_pct, r63_pct
        self.ph, self.pl = pivots(h, S.PIV_D, "high"), pivots(l, S.PIV_D, "low")
        tp = (h + l + c) / 3
        self.cpv, self.cv = np.nancumsum(tp * v), np.nancumsum(v)
        # weekly bars (weeks ending Friday); a week's end is its last trading day
        wk = pd.to_datetime(pd.Series(self.date)).dt.to_period("W-FRI")
        codes, uniq = pd.factorize(wk, sort=True)
        self.wk_of_day = codes
        g = pd.DataFrame({"g": codes, "o": self.o, "h": h, "l": l, "c": c, "v": v, "i": np.arange(self.n)}).groupby("g")
        self.wo, self.wh, self.wl, self.wc = (g[k].first() if k == "o" else g[k].max() if k == "h" else
                                              g[k].min() if k == "l" else g[k].last() for k in "ohlc")
        self.wo, self.wh, self.wl, self.wc = (x.to_numpy(float) for x in (self.wo, self.wh, self.wl, self.wc))
        self.wv = g["v"].sum().to_numpy(float)
        self.wend = g["i"].max().to_numpy()
        self.wdate = self.date[self.wend]
        wc = self.wc
        self.s50w, self.s30w, self.s20w = sma(wc, 50), sma(wc, 30), sma(wc, 20)
        self.sd20w = std(wc, 20)
        self.watr = sma(true_range(self.wh, self.wl, wc), 14)
        self.watr20 = sma(true_range(self.wh, self.wl, wc), 20)
        self.e20w = pd.Series(wc).ewm(span=20, adjust=False, min_periods=20).mean().to_numpy()
        self.wrsi = rsi(wc, 14)
        self.wph, self.wpl = pivots(self.wh, S.PIV_W, "high"), pivots(self.wl, S.PIV_W, "low")
        self.stage = stage_series(wc)
        self.live_last_partial = live_last_partial
        self.fund = fund
        self._fund_series()

    def week_index(self, t):
        """Last complete week as of day t. The week holding t counts only if t is its last trading day
        (and, in the live run, only if t is a Friday: a midweek build never reads a half-built week)."""
        w = self.wk_of_day[t]
        if t == self.wend[w] and not (self.live_last_partial and t == self.n - 1
                                      and pd.Timestamp(self.date[t]).weekday() != 4):
            return w
        return w - 1

    # ------------------------------------------------ fundamentals: P/E and revenue growth, point in time
    def _fund_series(self):
        self.pe = None
        self.q = None
        f = self.fund
        if not f or not f.get("income"):
            return
        q = pd.DataFrame(f["income"])
        need = {"date", "filingDate", "revenue", "netIncome", "shares"}
        if not need.issubset(q.columns):
            return
        q = q.dropna(subset=["date", "filingDate"]).copy()
        q["date"] = pd.to_datetime(q["date"])
        q["filingDate"] = pd.to_datetime(q["filingDate"])
        q = q.sort_values("date").drop_duplicates("date").reset_index(drop=True)
        if len(q) < 5:
            return
        # share splits: a quarter-on-quarter jump of 40%+ in diluted shares is a split; rescale older quarters
        sh = q["shares"].astype(float).to_numpy()
        adj = sh.copy()
        f_ = 1.0
        for i in range(len(sh) - 2, -1, -1):
            if sh[i] > 0 and sh[i + 1] > 0:
                r = sh[i + 1] / sh[i]
                if r > 1.4 or r < 0.7:
                    f_ *= r
            adj[i] = sh[i] * f_
        q["sh_adj"] = adj
        q["ni_ttm"] = q["netIncome"].astype(float).rolling(4, min_periods=4).sum()
        q["eps_ttm"] = q["ni_ttm"] / q["sh_adj"]
        rev = q["revenue"].astype(float)
        q["yoy"] = rev / rev.shift(4) - 1
        # quarters must be consecutive for 4-back comparisons; drop where the gap is not ~a year
        gap = (q["date"] - q["date"].shift(4)).dt.days
        q.loc[(gap < 330) | (gap > 400), "yoy"] = np.nan
        self.q = q
        # daily eps known as of each day (by filing date)
        d = pd.to_datetime(pd.Series(self.date))
        fil = q.dropna(subset=["eps_ttm"]).sort_values("filingDate")
        if not len(fil):
            return
        idx = np.searchsorted(fil["filingDate"].to_numpy(), d.to_numpy(), side="right") - 1
        eps = np.where(idx >= 0, fil["eps_ttm"].to_numpy()[np.clip(idx, 0, None)], np.nan)
        with np.errstate(divide="ignore", invalid="ignore"):
            self.pe = np.where(eps > 0, self.c / eps, np.nan)
        self.eps_known = eps

    def quarters_as_of(self, t):
        if self.q is None:
            return None
        return self.q[self.q["filingDate"] <= pd.Timestamp(self.date[t])]


# ---------------------------------------------------------------- line fitting through swing points
def fit_line(idx, val, bars, end, atrv, upper, min_span):
    """Best line through two swing points such that no bar from the first point to `end` pokes through it by
    more than BREACH_ATR. Score = touches, then the latest second point. Returns (i0, p0, slope, touches) or None."""
    best, bs = None, None
    tol, br = S.TOL_ATR * atrv, S.BREACH_ATR * atrv
    m = len(idx)
    for a in range(m):
        for b in range(a + 1, m):
            i, j = idx[a], idx[b]
            if j - i < min_span:
                continue
            sl = (val[b] - val[a]) / (j - i)
            xs = np.arange(i, end + 1)
            line = val[a] + sl * (xs - i)
            seg = bars[i:end + 1]
            if upper and np.any(seg > line + br):
                continue
            if not upper and np.any(seg < line - br):
                continue
            later = idx[a:]
            tch = int(np.sum(np.abs(val[a:] - (val[a] + sl * (later - i))) <= tol))
            sc = (tch, j)
            if bs is None or sc > bs:
                best, bs = (i, val[a], sl, tch), sc
    return best


def _piv_in(mask, vals, lo, hi_conf, k):
    """Swing points with index in [lo, hi_conf - k] (confirmed by hi_conf)."""
    ii = np.flatnonzero(mask[lo:max(lo, hi_conf - k + 1)]) + lo
    return ii, vals[ii]


# ---------------------------------------------------------------- formatting helpers for reasons
def p0(x):
    return f"{x:,.0f}"


def p2(x):
    return f"{x:,.2f}"


def pct(x, nd=0):
    return f"{x * 100:+.{nd}f}%"


# ================================================================= the scans
def leader_50w(T, t, w):
    if w < 60 or np.isnan(T.s50w[w]) or np.isnan(T.watr[w]):
        return None
    s, a = T.s50w, T.watr[w]
    if not s[w] > s[w - 10]:
        return None
    rs_lo = max(0, t - 126)
    rs_max = np.nanmax(T.rs_pct[rs_lo:t + 1]) if t > rs_lo else np.nan
    if not (rs_max >= S.L50_RS_MAX):
        return None
    stretch = np.nanmax(T.wc[w - 26:w - 2] / s[w - 26:w - 2])
    if not stretch >= S.L50_STRETCH:
        return None
    if not (T.wl[w] <= s[w] + S.L50_TOUCH_WATR * a and T.wc[w] >= s[w] - S.L50_HOLD_WATR * a):
        return None
    prior = T.wl[w - 26:w - 1] - (s[w - 26:w - 1] + S.L50_TOUCH_WATR * T.watr[w - 26:w - 1])
    if np.any(prior <= 0):
        return None  # not the first test in six months
    return {"reason": f"Led the market (12-month strength reached the top {max(1, round(100 - rs_max))}% in the last six months) and ran "
                      f"{(stretch - 1) * 100:.0f}% above its 50-week average; this week it came back to that rising average at "
                      f"{p2(s[w])} for the first time in six months and closed at {p2(T.wc[w])}.",
            "detail": {"50-week average": round(s[w], 2), "Most stretched above it": f"{(stretch - 1) * 100:.0f}%",
                       "Close vs average": pct(T.wc[w] / s[w] - 1, 1)},
            "draw": {"tf": "W", "series": [{"k": "s50w", "t": "50-week", "col": "var(--goldb)"}],
                     "levels": [{"t": "50-week", "p": round(s[w], 2), "col": "var(--goldb)"}]}}


def _avwap(T, a, t):
    return (T.cpv[t] - (T.cpv[a - 1] if a else 0)) / (T.cv[t] - (T.cv[a - 1] if a else 0))


def avwap_test(T, t, w):
    if t < 260 or np.isnan(T.atr[t]):
        return None
    atr = T.atr[t]
    anchors = []
    lo252 = t - 251 + int(np.nanargmin(T.l[t - 251:t + 1]))
    anchors.append(("the 52-week low", lo252))
    lo_all = int(np.nanargmin(T.l[:t + 1]))
    if lo_all < lo252 - 60:
        anchors.append(("the 3-year low", lo_all))
    gb = None
    for b in range(t - 20, max(51, t - 126), -1):
        if T.o[b] / T.c[b - 1] - 1 >= S.AV_GAP and T.v[b] >= S.AV_GAP_VOL * T.vol50[b - 1]:
            gb = b
            break
    if gb is not None:
        anchors.insert(0, (f"the {pd.Timestamp(T.date[gb]).strftime('%-d %b %Y')} gap up", gb))
    kinds = {a: ("Earnings-style gap" if "gap" in n else "3-year low" if "3-year" in n else "52-week low") for n, a in anchors}
    for name, a in anchors:
        if t - a < S.AV_MIN_AGE:
            continue
        cp = T.cpv[a:t + 1] - (T.cpv[a - 1] if a else 0)
        cv = T.cv[a:t + 1] - (T.cv[a - 1] if a else 0)
        with np.errstate(divide="ignore", invalid="ignore"):
            av = cp / cv
        if not av[-1] > av[-11]:
            continue
        tol = S.AV_TOUCH_ATR * atr
        q0 = len(av) - 5 - S.AV_QUIET
        if q0 < 5:
            continue
        quiet = slice(q0, len(av) - 5)
        ll, cc = T.l[a:t + 1], T.c[a:t + 1]
        if np.any(ll[quiet] <= av[quiet] + tol):
            continue  # touched it within the six weeks before this one: not a first test
        if not np.nanmax(cc[quiet] - av[quiet]) >= S.AV_CLEAR_ATR * atr:
            continue  # never pulled clear of it
        if not np.any(T.l[t - 4:t + 1] <= av[-5:] + tol):
            continue
        if not T.c[t] >= av[-1] - tol:
            continue
        tb = t - 4 + int(np.argmin(T.l[t - 4:t + 1] - av[-5:]))
        return {"reason": f"The average price paid since {name} (now {p2(av[-1])}, rising) was tested on "
                          f"{pd.Timestamp(T.date[tb]).strftime('%-d %b')} (low {p2(T.l[tb])} against the line at {p2(av[tb - t - 1])}), the first "
                          f"test since price pulled clear of it; the stock has held and closed at {p2(T.c[t])}, {pct(T.c[t] / av[-1] - 1, 1)} above the line.",
                "anchor_kind": kinds[a], "sub": [kinds[a]],
                "detail": {"Anchor": name, "Anchored VWAP": round(av[-1], 2), "Close vs VWAP": pct(T.c[t] / av[-1] - 1, 1),
                           "Line started": f"{t - a} sessions ago"},
                "draw": {"tf": "D", "avwap": {"anchor": str(pd.Timestamp(T.date[a]).date()), "t": "VWAP from " + name.replace("the ", "")},
                         "levels": [{"t": "VWAP", "p": round(av[-1], 2), "col": "var(--blue)"}]}}
    return None


def stage2_reentry(T, t, w):
    if w < 40 or np.isnan(T.stage[w]) or T.stage[w] != 2:
        return None
    run = 0
    while w - run >= 0 and T.stage[w - run] == 2:
        run += 1
    if run > 2:
        return None
    prev = T.stage[w - run] if w - run >= 0 else np.nan
    if prev not in (1, 3):
        return None
    pr = 0
    while w - run - pr >= 0 and T.stage[w - run - pr] == prev:
        pr += 1
    vr = T.wv[w] / np.nanmean(T.wv[w - 10:w]) if w >= 10 else np.nan
    what = "a topping pause (Stage 3)" if prev == 3 else "a base (Stage 1)"
    return {"reason": f"Back in a rising trend (Stage 2) {'this week' if run == 1 else 'last week'} after {pr} weeks in {what}: "
                      f"weekly close {p2(T.wc[w])} is {pct(T.wc[w] / T.s30w[w] - 1, 1)} above a rising 30-week average"
                      f"{f', on {vr:.1f} times the usual weekly volume' if np.isfinite(vr) else ''}.",
            "detail": {"Came from": f"Stage {int(prev)} for {pr} weeks", "30-week average": round(T.s30w[w], 2),
                       "Week's volume vs 10-week": f"{vr:.1f}x" if np.isfinite(vr) else "–"},
            "draw": {"tf": "W", "series": [{"k": "s30w", "t": "30-week", "col": "var(--purple)"}]}}


def stage4_breakdown(T, t, w):
    """Mirror of stage2_reentry: the weekly chart has just turned to Stage 4 (falling trend) in the last 2 weeks."""
    if w < 40 or np.isnan(T.stage[w]) or T.stage[w] != 4:
        return None
    run = 0
    while w - run >= 0 and T.stage[w - run] == 4:
        run += 1
    if run > 2:
        return None
    prev = T.stage[w - run] if w - run >= 0 else np.nan
    if prev not in (1, 3):
        return None
    pr = 0
    while w - run - pr >= 0 and T.stage[w - run - pr] == prev:
        pr += 1
    what = "a topping pause (Stage 3)" if prev == 3 else "a base that failed (Stage 1)"
    return {"reason": f"Turned to a falling trend (Stage 4) {'this week' if run == 1 else 'last week'} after {pr} weeks in {what}: "
                      f"weekly close {p2(T.wc[w])} is {pct(T.wc[w] / T.s30w[w] - 1, 1)} from a falling 30-week average.",
            "detail": {"Came from": f"Stage {int(prev)} for {pr} weeks", "30-week average": round(T.s30w[w], 2)},
            "draw": {"tf": "W", "series": [{"k": "s30w", "t": "30-week", "col": "var(--purple)"}]}}


def trendline_break(T, t, w, lookback=None):
    lb = lookback or S.TL_LOOKBACK
    if t < lb + 10 or np.isnan(T.atr[t]):
        return None
    end = t - S.RECENT_DAYS
    lo = end - lb
    ii, vv = _piv_in(T.ph, T.h, lo, end, S.PIV_D)
    if len(ii) < 2:
        return None
    a0 = int(np.argmax(vv))  # start from the highest swing high in the window: a falling line
    ii, vv = ii[a0:], vv[a0:]
    if len(ii) < 2:
        return None
    fit = fit_line(ii, vv, T.h, end, T.atr[end], True, S.TL_MIN_SPAN)
    if not fit or fit[2] >= 0:
        return None
    i0, p_, sl, tch = fit
    line = lambda x: p_ + sl * (x - i0)
    brk = None
    for b in range(end + 1, t + 1):
        if T.c[b] > line(b) and T.c[b - 1] <= line(b - 1):
            brk = b
            break
    if brk is None or not T.c[t] > line(t):
        return None
    vr = T.v[brk] / T.vol50[brk - 1]
    if not vr >= S.TL_VOL:
        return None
    return {"reason": f"Broke a falling trendline ({tch} touches since {pd.Timestamp(T.date[i0]).strftime('%-d %b')}) on "
                      f"{pd.Timestamp(T.date[brk]).strftime('%-d %b')} with {vr:.1f} times the 50-day volume; the line is now "
                      f"{p2(line(t))} and the close {p2(T.c[t])}.",
            "touches": int(tch), "sub": ["4+ touches" if tch >= 4 else f"{tch} touches"],
            "detail": {"Touches": tch, "Break day volume": f"{vr:.1f}x", "Line today": round(line(t), 2),
                       "Line started": f"{t - i0} sessions ago"},
            "draw": {"tf": "D", "lines": [{"d0": str(pd.Timestamp(T.date[i0]).date()), "p0": round(p_, 2),
                                           "d1": str(pd.Timestamp(T.date[t]).date()), "p1": round(line(t), 2),
                                           "t": "Trendline", "col": "var(--ink)"}]}}


def _triangle(dates, o, h, l, c, ph, pl, atr, e, look, min_len, flat, recent, k):
    if e < look + 5 or np.isnan(atr[e]):
        return None
    lo = e - look
    hi_i, hi_v = _piv_in(ph, h, lo, e, k)
    lo_i, lo_v = _piv_in(pl, l, lo, e, k)
    if len(hi_i) < 2 or len(lo_i) < 2:
        return None
    end = e - recent  # the last `recent` bars may break out
    av = atr[end]
    up = fit_line(hi_i, hi_v, h, end, av, True, 4)
    dn = fit_line(lo_i, lo_v, l, end, av, False, 4)
    if not up or not dn:
        return None
    (ui, up_, us, ut), (di, dp_, ds, dt) = up, dn
    if ut < 2 or dt < 2 or max(ut, dt) < 3 or ut + dt < S.TRI_MIN_TOUCHES:
        return None
    st = min(ui, di)
    if e - st < min_len:
        return None
    U = lambda x: up_ + us * (x - ui)
    D = lambda x: dp_ + ds * (x - di)
    w0, wn = U(st) - D(st), U(end) - D(end)
    if not (w0 >= 2 * av and 0 < wn <= S.TRI_SQUEEZE * w0):
        return None
    su, sd = us / av, ds / av
    if not su < sd:
        return None  # not converging
    if abs(su) <= flat and sd > flat:
        kind = "Ascending triangle"
    elif su < -flat and abs(sd) <= flat:
        kind = "Descending triangle"
    elif su < -flat and sd > flat:
        kind = "Symmetrical triangle"
    elif su < sd < -flat:
        kind = "Falling wedge"
    elif flat < su < sd:
        kind = "Rising wedge"
    else:
        return None
    status = None
    for b in range(end + 1, e + 1):
        if c[b] > U(b) and c[b - 1] <= U(b - 1):
            status = ("broke up", b)
        elif c[b] < D(b) and c[b - 1] >= D(b - 1):
            status = ("broke down", b)
    if status is None:
        apex = ui + (dp_ + ds * (ui - di) - up_) / (us - ds)  # where the two lines meet
        if D(e) <= c[e] <= U(e) and (e - st) >= S.TRI_LATE * (apex - st):
            status = ("forming", None)
        else:
            return None
    elif status[0] == "broke up" and not c[e] > U(e):
        return None
    elif status[0] == "broke down" and not c[e] < D(e):
        return None
    return kind, status, (ui, up_, us, ut), (di, dp_, ds, dt), st, U, D


def _tri_out(T, res, dates, e, tf, c):
    kind, (stt, b), (ui, up_, us, ut), (di, dp_, ds, dt), st, U, D = res
    ds_ = lambda i: str(pd.Timestamp(dates[i]).date())
    when = "" if b is None else f" on {pd.Timestamp(dates[b]).strftime('%-d %b')}"
    tail = (f"price {p2(c[e])} sits between {p2(D(e))} and {p2(U(e))}, the range now {(U(e) - D(e)) / (U(st) - D(st)) * 100:.0f}% "
            f"of its starting width" if stt == "forming" else
            f"closed {p2(c[e])}, {'above the upper line' if stt == 'broke up' else 'below the lower line'} ({p2(U(e) if stt == 'broke up' else D(e))})")
    return {"reason": f"{kind} on the {'weekly' if tf == 'W' else 'daily'} chart since {pd.Timestamp(dates[st]).strftime('%b %Y')} "
                      f"({ut} touches on top, {dt} below), {stt}{when}: {tail}.",
            "status": stt, "kind": kind, "touches": int(min(ut, dt)), "sub": [stt],
            "detail": {"Pattern": kind, "Status": stt, "Upper line": round(U(e), 2), "Lower line": round(D(e), 2)},
            "draw": {"tf": tf, "lines": [
                {"d0": ds_(ui), "p0": round(up_, 2), "d1": ds_(e), "p1": round(U(e), 2), "t": "Upper", "col": "var(--g)"},
                {"d0": ds_(di), "p0": round(dp_, 2), "d1": ds_(e), "p1": round(D(e), 2), "t": "Lower", "col": "var(--g)"}]}}


def triangle_d(T, t, w):
    res = _triangle(T.date, T.o, T.h, T.l, T.c, T.ph, T.pl, T.atr, t, S.TRI_LOOK_D, S.TRI_MIN_LEN_D, S.FLAT_D,
                    S.RECENT_DAYS, S.PIV_D)
    return _tri_out(T, res, T.date, t, "D", T.c) if res else None


def triangle_w(T, t, w):
    if w < S.TRI_LOOK_W + 5:
        return None
    sl = slice(0, w + 1)
    res = _triangle(T.wdate[sl], T.wo[sl], T.wh[sl], T.wl[sl], T.wc[sl], T.wph[sl], T.wpl[sl], T.watr[sl], w,
                    S.TRI_LOOK_W, S.TRI_MIN_LEN_W, S.FLAT_W, S.RECENT_WEEKS, S.PIV_W)
    if res:
        # weekly swing points need k later weeks: _piv_in already limits to confirmed ones (index <= w - k)
        return _tri_out(T, res, T.wdate, w, "W", T.wc)
    return None


def volume_gap(T, t, w, window=None):
    win = window or S.VG_WINDOW
    if t < max(260, win + 8) or np.isnan(T.atr[t]):
        return None
    atr = T.atr[t]
    if not (T.c[t] > T.s20[t] and T.c[t] > T.c[t - 5]):
        return None
    lo_, hi_ = T.l[t - win + 1:t + 1], T.h[t - win + 1:t + 1]
    vv = T.v[t - win + 1:t + 1]
    bmin, bmax = np.nanmin(lo_), np.nanmax(hi_)
    if not bmax > bmin:
        return None
    e = np.linspace(bmin, bmax, S.VG_BINS + 1)
    rng = np.maximum(hi_ - lo_, 1e-9)[:, None]
    ov = np.clip(np.minimum(hi_[:, None], e[None, 1:]) - np.maximum(lo_[:, None], e[None, :-1]), 0, None) / rng
    prof = np.nansum(ov * vv[:, None], axis=0)
    thin = prof < S.VG_THIN * np.median(prof)
    cb = min(S.VG_BINS - 1, int((T.c[t] - bmin) / (bmax - bmin) * S.VG_BINS))
    s = cb if thin[cb] else (cb + 1 if cb + 1 < S.VG_BINS and thin[cb + 1] and e[cb + 1] - T.c[t] <= 0.75 * atr else None)
    if s is None:
        return None
    j = s
    while j + 1 < S.VG_BINS and thin[j + 1]:
        j += 1
    zlo, zhi = max(e[s], T.c[t]) if s == cb else e[s], e[j + 1]
    if j + 1 >= S.VG_BINS or zhi - zlo < S.VG_MIN_ATR * atr:
        return None  # a "gap" that runs to the top of the range is just new highs, not an air pocket
    return {"reason": f"Rising (above its 20-day average, up {pct(T.c[t] / T.c[t - 5] - 1, 1)} this week) into a thin-volume band "
                      f"from {p2(e[s])} to {p2(zhi)} where little stock changed hands over the last year; heavier trading "
                      f"resumes near {p2(zhi)}, {pct(zhi / T.c[t] - 1, 0)} above the close.",
            "detail": {"Thin band": f"{p2(e[s])} to {p2(zhi)}", "Room to the top of the band": pct(zhi / T.c[t] - 1, 0),
                       "Band height": f"{(zhi - e[s]) / atr:.1f} ATRs"},
            "draw": {"tf": "D", "zones": [{"lo": round(e[s], 2), "hi": round(zhi, 2), "t": "Thin volume"}],
                     "levels": [{"t": "Band top", "p": round(zhi, 2), "col": "var(--g)"}]}}


def squeeze_50w(T, t, w):
    if w < 60 or np.isnan(T.s50w[w]) or np.isnan(T.watr20[w]):
        return None

    def on(i):
        if np.isnan(T.sd20w[i]) or np.isnan(T.e20w[i]) or np.isnan(T.watr20[i]):
            return False
        return (T.s20w[i] + 2 * T.sd20w[i] < T.e20w[i] + S.SQ_KC * T.watr20[i]
                and T.s20w[i] - 2 * T.sd20w[i] > T.e20w[i] - S.SQ_KC * T.watr20[i])
    run = 0
    while w - run >= 0 and on(w - run):
        run += 1
    if run < S.SQ_WEEKS:
        return None
    s = T.s50w
    if not (s[w] > s[w - 10] and abs(T.wc[w] - s[w]) <= S.SQ_NEAR_WATR * T.watr[w]):
        return None
    return {"reason": f"Weekly price swings have been unusually narrow for {run} weeks (Bollinger bands inside the Keltner channel), "
                      f"right at the rising 50-week average ({p2(s[w])}, close {pct(T.wc[w] / s[w] - 1, 1)} from it): "
                      f"a move usually follows; the direction is not known yet.",
            "detail": {"Weeks squeezed": run, "50-week average": round(s[w], 2), "Close vs average": pct(T.wc[w] / s[w] - 1, 1)},
            "draw": {"tf": "W", "series": [{"k": "s50w", "t": "50-week", "col": "var(--goldb)"}]}}


def weekly_div(T, t, w):
    if w < S.DV_LOOK_W + 20:
        return None
    ii, vv = _piv_in(T.wpl, T.wl, w - S.DV_LOOK_W, w, S.PIV_W)
    if len(ii) < 2:
        return None
    i2, i1 = ii[-1], None
    for k in range(len(ii) - 2, -1, -1):
        if i2 - ii[k] >= 4:
            i1 = ii[k]
            break
    if i1 is None or w - i2 > S.DV_FRESH_W:
        return None
    r1, r2 = T.wrsi[i1], T.wrsi[i2]
    if not (T.wl[i2] < T.wl[i1] and r2 >= r1 + S.DV_RSI_GAIN and r2 < S.DV_RSI_MAX and T.wc[w] > T.wl[i2]):
        return None
    d = lambda i: str(pd.Timestamp(T.wdate[i]).date())
    return {"reason": f"Weekly low of {p2(T.wl[i2])} ({pd.Timestamp(T.wdate[i2]).strftime('%-d %b')}) undercut the {p2(T.wl[i1])} low of "
                      f"{pd.Timestamp(T.wdate[i1]).strftime('%-d %b')}, but weekly RSI rose from {r1:.0f} to {r2:.0f}: selling is losing force. "
                      f"Now {p2(T.wc[w])}, weekly RSI {T.wrsi[w]:.0f}.",
            "detail": {"Lows": f"{p2(T.wl[i1])} then {p2(T.wl[i2])}", "Weekly RSI at the lows": f"{r1:.0f} then {r2:.0f}",
                       "Weekly RSI now": round(T.wrsi[w], 0)},
            "draw": {"tf": "W", "lines": [{"d0": d(i1), "p0": round(T.wl[i1], 2), "d1": d(i2), "p1": round(T.wl[i2], 2),
                                           "t": "Lower low", "col": "var(--g)"}],
                     "levels": [{"t": "Low", "p": round(T.wl[i2], 2), "col": "var(--red)"}]}}


def trend_template(T, t, w):
    if t < 260:
        return None
    c, s50, s150, s200 = T.c[t], T.s50[t], T.s150[t], T.s200[t]
    lo, hi = np.nanmin(T.l[t - 251:t + 1]), np.nanmax(T.h[t - 251:t + 1])
    ok = (c > s150 and c > s200 and s150 > s200 and s200 > T.s200[t - 21] and s50 > s150 and s50 > s200 and c > s50
          and c >= 1.3 * lo and c >= 0.75 * hi and T.rs_pct[t] >= S.TT_RS)
    if not ok:
        return None
    return {"reason": f"All eight trend checks pass: {pct(c / lo - 1, 0)} off its 52-week low, {pct(c / hi - 1, 0)} from the high, "
                      f"averages stacked 50 over 150 over 200-day, 12-month strength in the top {max(1, round(100 - T.rs_pct[t]))}%.",
            "detail": {"From 52-week high": pct(c / hi - 1, 0), "Off 52-week low": pct(c / lo - 1, 0), "12-month strength": round(T.rs_pct[t])},
            "list_only": True}


def quarter_top10(T, t, w):
    if t < 70 or not T.r63_pct[t] >= S.Q90:
        return None
    return {"reason": f"Up {pct(T.c[t] / T.c[t - 63] - 1, 0)} over the last 63 trading days: the top {max(1, round(100 - T.r63_pct[t]))}% of the list.",
            "detail": {"63-day gain": pct(T.c[t] / T.c[t - 63] - 1, 0), "Percentile": round(T.r63_pct[t])}, "list_only": True}


def rs_new_high(T, t, w):
    if t < 60 or np.isnan(T.s50[t]) or not T.c[t] > T.s50[t]:
        return None
    r = T.rsl
    if np.isnan(r[t - 35:t + 1]).any():
        return None
    if not np.max(r[t - 4:t + 1]) > np.max(r[t - 34:t - 4]):
        return None
    return {"reason": f"Its line against the S&P 500 made a new 30-day high this week; price {p2(T.c[t])}, "
                      f"{pct(T.c[t] / T.s50[t] - 1, 0)} above its 50-day average, {pct(T.c[t] / T.c[t - 21] - 1, 0)} over the last month.",
            "detail": {"Month gain": pct(T.c[t] / T.c[t - 21] - 1, 0), "Above 50-day": pct(T.c[t] / T.s50[t] - 1, 0)},
            "list_only": True}


def floors(T, w):
    """Price floors on the weekly chart as of week w: 3+ swing lows within 2% (or 0.6 weekly ATR) of each other,
    spread over 26+ weeks, with no weekly close clearly below between the first touch and two weeks ago."""
    if w < 60 or np.isnan(T.watr[w]):
        return []
    ii, vv = _piv_in(T.wpl, T.wl, max(0, w - S.FB_LOOK_W), w - 2, S.PIV_W)
    out = []
    used = set()
    for a in np.argsort(vv):
        if a in used:
            continue
        band = max(0.02 * vv[a], 0.6 * T.watr[w])
        mem = [k for k in range(len(ii)) if abs(vv[k] - vv[a]) <= band]
        if len(mem) < S.FB_MIN_TOUCH or ii[mem[-1]] - ii[mem[0]] < S.FB_MIN_SPAN_W:
            continue
        fl = float(np.median(vv[mem]))
        held = T.wc[ii[mem[0]]:w - 1] >= fl - 0.3 * T.watr[w]
        if not held.all():
            continue
        used.update(mem)
        out.append({"floor": fl, "touches": len(mem), "first": int(ii[mem[0]]), "last": int(ii[mem[-1]])})
    return out


def floor_break(T, t, w):
    for f in floors(T, w):
        fl, a = f["floor"], 0.3 * T.watr[w]
        if T.wc[w] < fl - a and (T.wc[w - 1] >= fl - a or (T.wc[w - 1] < fl - a and T.wc[w - 2] >= fl - a)):
            ath = np.nanmax(T.h[:t + 1])
            return {"reason": f"Broke a floor near {p2(fl)} that held {f['touches']} times since "
                              f"{pd.Timestamp(T.wdate[f['first']]).strftime('%b %Y')}: weekly close {p2(T.wc[w])}, "
                              f"{pct(T.wc[w] / fl - 1, 1)} below it; {pct(T.c[t] / ath - 1, 0)} from its high of the last three years.",
                    "floor": round(fl, 2),
                    "detail": {"Floor": round(fl, 2), "Times it held": f["touches"], "From 3-year high": pct(T.c[t] / ath - 1, 0)},
                    "draw": {"tf": "W", "levels": [{"t": "Floor", "p": round(fl, 2), "col": "var(--red)"}]}}
    return None


def near_floor(T, t, w):
    """Held-book view only: the nearest floor under a held name, when it is within 1 weekly ATR."""
    best = None
    for f in floors(T, w):
        gap = (T.wc[w] - f["floor"]) / T.watr[w]
        if 0 <= gap <= 1.0 and (best is None or gap < best[0]):
            best = (gap, f)
    if not best:
        return None
    f = best[1]
    return {"floor": round(f["floor"], 2), "touches": f["touches"], "gap_watr": round(best[0], 2),
            "reason": f"Weekly close {p2(T.wc[w])} is {best[0]:.1f} weekly ATR above a floor near {p2(f['floor'])} that held "
                      f"{f['touches']} times."}


def value_low(T, t, w, need_estimate=True):
    if T.pe is None or np.isnan(T.pe[t]):
        return None
    hist = T.pe[:t + 1]
    hist = hist[~np.isnan(hist)]
    if len(hist) < S.VAL_MIN_DAYS:
        return None
    pc = float(np.mean(hist <= T.pe[t]))
    if pc > S.VAL_PCTL:
        return None
    q = T.quarters_as_of(t)
    if q is None or not len(q) or not np.isfinite(q["yoy"].iloc[-1]) or q["yoy"].iloc[-1] <= 0:
        return None
    yoy = float(q["yoy"].iloc[-1])
    eps = float(T.eps_known[t])
    est_txt, est = "", None
    if need_estimate:
        est = (T.fund or {}).get("eps_next_fy")
        if est is None or not est > eps:
            return None
        est_txt = f"; analysts expect earnings per share of {p2(est)} next fiscal year against {p2(eps)} over the last twelve months"
    return {"reason": f"Trailing P/E {T.pe[t]:.1f}, in the lowest {max(1, round(pc * 100))}% of its last three years "
                      f"(range {np.min(hist):.1f} to {np.max(hist):.1f}); revenue up {yoy * 100:.0f}% on a year ago{est_txt}.",
            "detail": {"P/E now": round(T.pe[t], 1), "3-year P/E range": f"{np.min(hist):.1f} to {np.max(hist):.1f}",
                       "Revenue vs a year ago": f"{yoy * 100:+.0f}%", "EPS last 12 months": round(eps, 2),
                       "EPS forecast next year": round(est, 2) if est else "–"},
            "draw": {"tf": "W", "pe": True, "rev": True}}


def revenue_accel(T, t, w):
    q = T.quarters_as_of(t)
    if q is None or len(q) < 7:
        return None
    g = q["yoy"].to_numpy()[-3:]
    if np.isnan(g).any() or not (g[2] > g[1] > g[0] and g[2] >= S.RA_MIN_GROWTH):
        return None
    if (pd.Timestamp(T.date[t]) - q["filingDate"].iloc[-1]).days > S.RA_FRESH_DAYS:
        return None
    lab = [pd.Timestamp(x).strftime("%b %Y") for x in q["date"].iloc[-3:]]
    return {"reason": f"Revenue growth on a year ago has risen three quarters running: {g[0] * 100:.0f}%, {g[1] * 100:.0f}%, then "
                      f"{g[2] * 100:.0f}% (quarters to {lab[0]}, {lab[1]}, {lab[2]}).",
            "detail": {"Growth, three quarters": f"{g[0] * 100:.0f}% → {g[1] * 100:.0f}% → {g[2] * 100:.0f}%",
                       "Latest quarter filed": str(q["filingDate"].iloc[-1].date())},
            "draw": {"tf": "W", "rev": True}}


FUNCS = {"leader_50w": leader_50w, "avwap_test": avwap_test, "stage2_reentry": stage2_reentry, "stage4_breakdown": stage4_breakdown,
         "trendline_break": trendline_break, "triangle_d": triangle_d, "triangle_w": triangle_w,
         "volume_gap": volume_gap, "squeeze_50w": squeeze_50w, "weekly_div": weekly_div,
         "trend_template": trend_template, "quarter_top10": quarter_top10, "rs_new_high": rs_new_high,
         "floor_break": floor_break, "value_low": value_low, "revenue_accel": revenue_accel}
WEEKLY_KEYS = {x[0] for x in S.SCANS if x[2] == "Weekly"}


# ---------------------------------------------------------------- cross-section: strength percentiles
def strength_panels(bars: pd.DataFrame) -> pd.DataFrame:
    """Per date, every stock's 12-month weighted strength percentile (40% last quarter, 20% each earlier quarter)
    and its 63-day gain percentile. bars: ticker, date, close (already limited to the stock list)."""
    w = bars.pivot(index="date", columns="ticker", values="close").sort_index()
    r = lambda n: w / w.shift(n) - 1
    score = 0.4 * r(63) + 0.2 * r(126) + 0.2 * r(189) + 0.2 * r(252)
    rs = score.rank(axis=1, pct=True) * 100
    q = r(63).rank(axis=1, pct=True) * 100
    return rs, q
