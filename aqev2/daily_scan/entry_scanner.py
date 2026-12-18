"""AQEv2 Entry Scanner: the Playbook's six layers, rebuilt on AQEv2 data (PM, 1 Dec 2026). Since 4 Dec the catalyst layer is a
bonus, not a gate: five gates (Weather, groups, leader, set-up, entry) decide the funnel; a catalyst ranks a name higher.

    python aqev2/daily_scan/entry_scanner.py [YYYY-MM-DD]      (repo root; default = the latest session in the price file)

PM 1 Dec 2026 (via the conductor): ONE tab, "Entry Scanner". It is the archived Playbook rebuilt on v2 data and has
nothing to do with the AQEv2 scan or the backtest (no scan gate, no scan odds). It walks the Playbook's six layers in order:

    1 Macro and Weather   the desk's ONE Weather reading (dist/data.json weather_one)
    2 Sectors and themes  the stock sits in a strong sector (the desk's ONE strong-sector test, market_v2.sector_funnel,
                          PM 5 Dec) or one of the 5 weakest sectors (share of members above their 50-day), or a leading theme
                          (the Theme leaders flag) or one of the 5 weakest theme baskets (1-month strength rank); labelled with where it came from
                          or a strong industry (the desk's strong-industry test; "I hunt inside the top 10 industry
                          groups", PB 182). His two scans (growth, top gainers; growth.py, PB 216, 234-250) add names
                          to the list; on their own they do not clear this layer.
    3 Leaders             above both its 50- and 150-day lines, AND strength of 80 or more on each of 1, 3 and 6
                          months (PB 227-228; 90 shows as a leader, PB 277), within 15% of the 52-week high (PB 238),
                          and closing above the 50-day EMA (PB 217)
    4 Catalyst            a fresh reason in the last 10 sessions: a gap of 10%+ or a 4%+ day's range on an earnings
                          date (the episodic-pivot catalyst test), or sales and earnings growth speeding up against a
                          year ago (PB 320-323)
    5 Set-up              tight coil (VCP), high tight flag, undercut and rally, episodic pivot: triggered, ready or
                          forming (daily_scan/setups.py, ported line for line from the archived graders)
    6 Entry and risk      the archived entry order, "trigger, then volume confirmation, then stop" (src/valen/execution.py,
                          entry_sequence, handbook piece 13), each set-up by its OWN grader (src/valen/setups.py):
                            trigger  = the grade is TRIGGERED on the latest bar (VCP: close through the pivot on an
                                       expansion day; flag: close above the pole high; undercut and rally: the reclaim;
                                       episodic pivot: the gap day or a reclaim of the gap-day high)
                            volume   = VCP "volume above the day before" (expansion_day); flag "break above the pattern high
                                       on rising volume"; undercut and rally "volume drying up on the way down"; episodic
                                       pivot "volume >= 3x normal" (HB_EP_VOLUME_MULT = 3.0)
                            stop     = the set-up's own stop: VCP the trigger-day low, flag the trigger-day low (else the
                                       flag low); undercut and rally the undercut low; episodic pivot the gap-day low. Each at
                                       most one daily range away ("The stop is more than one daily range away", PB 985), the
                                       episodic pivot 1.5 (its own checklist; the 1.0 vs 1.5 conflict is the PM's to rule)
                          then the no-buy list (PB 975-985): below the 200-day; stretched 4.0 daily ranges or more above
                          the 50-day, or more than 5% past the buy point (PB 979); a fourth base or later (PB 980);
                          earnings within 5 sessions; sector weak; theme weak (every theme basket it belongs to is
                          trending down). (The market reading risk off was on this list; the PM ruled 19 Dec: "Drop weather as
                          block". The Weather is shown as context and holds nothing.)
                          Parabolic / failed-leader warnings (piece 12) and the AQEv2 possible-takeover check are shown
                          beside the no-buy list, not on it.
                          Shares at the PM's 1R ($620) are arithmetic, never a size.

Every stock shows the layers it clears and one sentence on why it is here. Writes aqev2/dist/entry_scanner.json + .js
and aqev2/daily_scan/archive_entry_scanner/<date>.json. Inputs are AQEv2 only (price file, stock list, dist/data.json,
FMP earnings calendar); nothing read from aegis/output. A missing input is LOUD in `inputs`.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
AQ = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(AQ))
import setups as SU  # noqa: E402
import weekly_ma as WM  # noqa: E402
import tags as TG  # noqa: E402  (industry ranking, shared with the Daily Scan's chips)
import leader_ticks as LT  # noqa: E402  (the four yes/no readings, one definition with the Daily Scan, PM 7 Dec)
import weekend_scan as WS  # noqa: E402  (the daily routine's gates and buckets on this list, PM 7 Dec)
import leadership as LP  # noqa: E402  (the leadership pass: short-term leading groups, PM 17 Dec)
import growth as GR  # noqa: E402  (his growth and top-gainers scans, his earnings read; Valen conformance 18 Dec)
import execution_list as EL  # noqa: E402  (Valen's night-before Execution List for his Momentum Breakout, PM 18 Dec)

PANEL = AQ / "data" / "panel_daily.parquet"
UNIVERSE = AQ / "data" / "universe.json"
DATA = AQ / "dist" / "data.json"
EARN_CACHE = AQ / "data" / "earnings_calendar.json"
OUT = AQ / "dist" / "entry_scanner.json"
ARCH = HERE / "archive_entry_scanner"
SGT = ZoneInfo("Asia/Singapore")
FMP = "https://financialmodelingprep.com/stable"
CHART_BARS = 100

# ---- the Playbook's rules (archived spec values; frozen) ----
TOP_N = 5                       # the 5 weakest sectors / themes (strong = the desk-wide tests, not a top N)
CATALYST_WINDOW = 10            # sessions searched for the catalyst (IMPL_EP_WINDOW)
CATALYST_GAP = 0.10             # a 10%+ gap (HB_EP_GAP_MIN_PCT)
CATALYST_EARN_DAY = 0.04        # or a 4%+ day's RANGE on an earnings date (EP checklist: "earnings-day range expansion"; divisor ours)
# Each set-up's stop limit, in daily ranges. His no-buy list: "The stop is more than one daily range away" (PB 985), for every
# trade. The episodic pivot keeps its own checklist's 1.5 (EP png; handbook) until the PM rules on 1.0 vs 1.5.
STOP_LIMITS = {"Undercut and rally": 1.0, "Episodic pivot": 1.5, "VCP": 1.0, "High tight flag": 1.0,
               "Momentum breakout": SU.MB_STOP_MAX_ATR}   # his: skip a stop more than one daily range away (PB 985)
VOL_RULE = {   # the exact volume check each grader applies (rule text prefix in setups.py checklists)
    "VCP": "Stage 3: Volume above the day before", "High tight flag": "Trigger: break above the PATTERN HIGH",
    "Undercut and rally": "Volume expansion on the reclaim day", "Episodic pivot": "Volume that proves it",
    "Momentum breakout": "Trigger day: Volume above the day before"}
ENTRY_RULES = {   # plain words for each set-up's trigger, volume test and stop, as its archived grader defines them
    "VCP": {"trigger": "a close through the last pullback's high on an expansion day (a 4%+ range, bigger than the last 5 bars, close in the top 30% of the range)",
            "volume": "volume above the day before, on the trigger day",
            "stop": "the low of the trigger day"},
    "High tight flag": {"trigger": "a close above the pole high",
                        "volume": "rising volume on the break: above the day before and above the 50-day average",
                        "stop": "the trigger day's low (before it, the flag's low)"},
    "Undercut and rally": {"trigger": "a close back above the undercut level (the reclaim)",
                           "volume": "volume above the day before on the reclaim day (his volume expansion)",
                           "stop": "the undercut low"},
    "Episodic pivot": {"trigger": "the gap day itself, or a later close above the gap-day high (delayed)",
                       "volume": "gap-day volume at least 3 times normal",
                       "stop": "the gap day's low (delayed: the pause low)"},
    "Momentum breakout": {"trigger": "a break of the line across the base highs (Valen: PB 407, 478)",
                          "volume": "volume above the day before on the trigger day (MB 72)",
                          "stop": "the low of the trigger day, or the swing low; skip if more than one daily range away (PB 477, 662, 985)"},
}
# Valen's Momentum Breakout (setups.grade_momentum_breakout, PM 18 Dec: "Follow his") is a candidate for a row's best set-up (19 Dec, the
# conductor's re-run of the end-to-end replay on the draft branch for the PM's merge decision): a READY or WATCH read counts as a set-up like
# the others, so the trigger book (triggers/sources.py) and the funnel see it. Its level is his buy line (PB 407, 478) and its stop is his stop
# (PB 477, 662, 985): the swing low when it is within one daily range of the line, else the skip floor one range under the line (a trigger
# day whose low is under it is skipped, PB 985).
MB_IN_BEST = True
STRETCH_ATR = 4.0               # no-buy: 4+ daily ranges above the 50-day (PB 979, 650)
PAST_BUY_PCT = 5.0              # no-buy: more than 5% past the buy point (PB 979)
FOURTH_BASE = 4                 # no-buy: a fourth base or later (PB 980, 389); bases counted by THE base counter, setups.count_bases (a new base
                                # needs a 30% run into it from the low after the older top, MB 56; counted from the start of the advance: ours)
RS_FLOOR, RS_LEADER = 80.0, 90.0   # "Top 20% of the market at minimum, top 10% preferred" (PB 227); a leader has 90+ (PB 277)
RS_LEADER_WINDOWS = ("1m", "3m", "6m")   # "One month, three months, six months" (PB 228)
NEAR_HIGH_PCT = 15.0            # "Within 15% of the 52-week high" (PB 238)
EARN_SESSIONS = 5               # no-buy: earnings within 5 sessions (NO_BUY_EARNINGS_WITHIN_SESSIONS). UNWIRED: PM 19 Dec: news doesn't factor
NEWS_OUT = True                 # PM 19 Dec 00:38 SGT: "I am sure news doesn't factor. That's emotional noise". No earnings, news or catalyst input
                                # in the method: the catalyst bonus (10% gap / 4% earnings-day range / earnings speeding up), his growth scan
                                # (earnings and sales growth) as a way in, the earnings-day route of the episodic pivot and the earnings no-buy
                                # are kept in the code, unwired. The episodic pivot's PRICE gap (10%+ on 3x volume) stays.
PIN_GAP, PIN_RANGE_ATR, PIN_VOL = 0.10, 0.35, 3.0   # possible takeover: 10%+ gap on 3x volume, then a pinned range
SETUP_LIVE = ("TRIGGERED", "READY", "WATCH")
WARN = ("WARNING", "CRACKED", "BROKEN")
STATUS_WORDS = {"TRIGGERED": "triggered today", "READY": "ready, waiting for the trigger", "WATCH": "forming",
                "PAST_PIVOT": "past the buy point"}
LAYERS = [("weather", "Macro and Weather", "Is the market paying for buys?"),
          ("groups", "Sectors and themes", "Is it in one of the strongest sectors, themes or industries?"),
          ("leader", "Leaders", "Is it a leader: above its 50- and 150-day lines and its 50-day EMA, strength 80+ on 1, 3 and 6 months, "
                                "within 15% of its 52-week high?"),
          ("catalyst", "Catalyst (a bonus)", "Is there a fresh reason for buyers: a 10%+ gap or a 4%+ earnings-day range in the last 10 sessions, "
                                             "or sales and earnings growth speeding up? "
                                             "A bonus, not a gate (PM 4 Dec): it ranks a name higher but a name without one still passes."),
          ("setup", "Set-up", "Is it in a tight coil, high tight flag, undercut and rally, episodic pivot, or a moving-average set-up "
                              "(lines bunched, 10-week crossing soon, undercut and rally on a weekly line)?"),
          ("entry", "Entry and risk", "Has the set-up triggered today, with its volume test passed, its own stop inside its own limit, and nothing on the no-buy list?")]
PATTERNS = {
    "VCP": "Tight coil (VCP): after a run of 30% or more, each pullback in the base is shallower and quieter than the last. "
           "Buy point: a close through the last pullback's high on a strong day; stop: that day's low.",
    "High tight flag": "High tight flag: roughly doubled in eight weeks or less, then a shallow, quiet rest (no more than 25% "
                       "off the high). Buy point: a break above the high on rising volume.",
    "Undercut and rally": "Undercut and rally: in a rising trend, a dip below a support level (a prior low, the 9- or 21-day "
                          "average, a trendline or a gap) and a close back above it. Buy point: the reclaim; stop: the dip's low.",
    "Episodic pivot": "Episodic pivot: the first big surprise after months of quiet: a gap of 10% or more (or a 4%+ day on "
                      "earnings) on three times normal volume that holds. Buy point: the gap day, or a later reclaim of the gap-day high.",
    "Momentum breakout": "Momentum breakout (Valen, as written): after a move of 30% or more, a base of narrow, quiet days with "
                         "higher lows, riding the rising 10/20/50-day lines. Buy point: a break of the line across the base highs; "
                         "stop: the low of that day, skipped if more than one daily range away.",
}


# moving-average set-ups (PM 4 Dec: one Entry Scanner; the weekly-lines work is set-up types in layer 5), see weekly_ma.py
STOP_LIMITS.update(WM.STOP_LIMITS)
VOL_RULE.update(WM.VOL_RULE)
ENTRY_RULES.update(WM.ENTRY_RULES)
PATTERNS.update(WM.PATTERNS)
# strong industry: the desk's one test, read from data.json stock_industries (PM 6 Dec); no cut-off here


GATES = ("weather", "groups", "leader", "setup", "entry")   # the catalyst is a bonus, not a gate (PM 4 Dec 2026)


def family(s: str) -> str:
    for f in ("Undercut and rally", "Episodic pivot", "Lines bunched", "Crossing soon", "Momentum breakout"):
        if s.startswith(f):
            return f
    return "UnR on a weekly line" if s.startswith("UnR on the") else s


def earnings_calendar(session: date) -> tuple[dict, dict]:
    """{ticker: [iso dates]} 30 days back to 21 days ahead; FMP one week per call (4,000-row cap). LOUD on failure."""
    try:
        if EARN_CACHE.exists():
            c = json.loads(EARN_CACHE.read_text(encoding="utf-8"))
            if c.get("session") == str(session):
                return c["dates"], {"status": "OK", "names": len(c["dates"])}
    except Exception:  # noqa: BLE001
        pass
    import os
    import requests
    key = os.environ.get("FMP_API_KEY") or "proxy-injected"
    out, fails = {}, []
    d0, d1 = session - timedelta(days=30), session + timedelta(days=21)
    while d0 <= d1:
        e = min(d0 + timedelta(days=6), d1)
        try:
            r = requests.get(f"{FMP}/earnings-calendar", params={"from": d0.isoformat(), "to": e.isoformat()},
                             headers={"apikey": key}, timeout=30)
            r.raise_for_status()
            for x in r.json() or []:
                if x.get("symbol") and x.get("date"):
                    out.setdefault(x["symbol"], []).append(x["date"][:10])
        except Exception as exc:  # noqa: BLE001
            fails.append(f"{d0}: {type(exc).__name__}")
        d0 = e + timedelta(days=1)
        time.sleep(0.25)
    if fails and not out:
        return {}, {"status": "UNAVAILABLE", "reason": "earnings calendar not read: " + "; ".join(fails)}
    try:
        EARN_CACHE.write_text(json.dumps({"session": str(session), "dates": out}), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    st = {"status": "PARTIAL" if fails else "OK", "names": len(out)}
    if fails:
        st["reason"] = f"{len(fails)} week(s) of the earnings calendar not read"
    return out, st


def groups(d: dict, uni: dict) -> tuple[dict, list, list, dict]:
    """Strong sectors = the desk's ONE strong-sector test (brief.sectors.strong_etfs, market_v2.sector_funnel, PM 5 Dec);
    weak sectors = the 5 with the lowest share of members above their 50-day (never a strong one); strong themes =
    every LEADING basket (the Theme leaders tab's own flag, PM 6 Dec); weak themes = the 5 weakest by 1-month strength
    rank, never a leading one.
    -> ({ticker: [origin dicts]}, sector table, theme table, sector word by fund)."""
    sx = (d.get("brief") or {}).get("sectors") or {}
    rows = sx.get("rows") or []
    sec = sorted([r for r in rows if (r.get("breadth") or {}).get("above_50") is not None],
                 key=lambda r: -r["breadth"]["above_50"])
    strong_e = list(sx.get("strong_etfs") or [])
    bs = sorted((d.get("themes") or {}).get("baskets") or [], key=lambda b: (-(b.get("rs_1m") or 0), -(b.get("thrust") or 0)))
    by_e = {r["etf"]: r for r in sec}
    pick_s = [("strong", i + 1, by_e[e]) for i, e in enumerate(strong_e) if e in by_e] + \
             [("weak", i + 1, r) for i, r in enumerate([r for r in sec[::-1] if r["etf"] not in strong_e][:TOP_N])]
    lead = [b for b in bs if b.get("leading")]
    pick_t = [("strong", i + 1, b) for i, b in enumerate(lead)] + \
             [("weak", i + 1, b) for i, b in enumerate([b for b in bs[::-1] if not b.get("leading")][:TOP_N])]

    def sec_label(side, n, r):
        # plain rank from the top, and what the group counts as (PM, 2 Dec: no "5th weakest ... but still strong")
        a50 = r["breadth"]["above_50"]
        if side == "strong":
            return (f"a strong sector: {a50:.0f}% of its stocks above their 50-day, the fund in a rising trend, "
                    f"strength against the S&P 500 rising (the desk's strong-sector test)")
        pos = len(sec) - n + 1
        return f"ranked {pos} of {len(sec)} sectors, {a50:.0f}% of its stocks above their 50-day; bottom five, so a weak group"
    origin = {}
    for side, n, r in pick_s:
        for t, v in uni.items():
            if v.get("gics_etf") == r["etf"]:
                origin.setdefault(t, []).append({"kind": "sector", "name": r["name"], "side": side, "rank": n,
                                                 "label": sec_label(side, n, r)})
    for side, n, b in pick_t:
        for t in b.get("members") or []:
            if t in uni:
                origin.setdefault(t, []).append({"kind": "theme", "name": b.get("display_name") or b.get("name"), "side": side, "rank": n,
                                                 "label": (f"a leading theme (Theme leaders): trending up, 1-month strength {b.get('rs_1m')} of 100"
                                                           if side == "strong" else
                                                           f"ranked {len(bs) - n + 1} of {len(bs)} themes on 1-month strength "
                                                           f"(strength score {b.get('rs_1m')} of 100); bottom five, so a weak group")})
    sec_tab = [{"side": s, "rank": n, "name": r["name"], "etf": r["etf"], "above_50": r["breadth"]["above_50"], "label": sec_label(s, n, r),
                "assessment": r.get("assessment"), "stage": r.get("stage")} for s, n, r in pick_s]
    th_tab = [{"side": s, "rank": n, "name": b.get("display_name") or b.get("name"), "rs_1m": b.get("rs_1m"),
               "bullish": b.get("bullish"), "leading": b.get("leading"), "n": b.get("n_names")} for s, n, b in pick_t]
    word = {r["etf"]: r.get("assessment") for r in rows}
    return origin, sec_tab, th_tab, word


def _chart(df: pd.DataFrame) -> dict:
    g = df.tail(CHART_BARS)
    full = df["close"].astype(float)
    r2 = lambda s: [None if pd.isna(x) else round(float(x), 2) for x in s]
    return {"d": [str(pd.Timestamp(x).date()) for x in g["date"]], "o": r2(g["open"]), "h": r2(g["high"]),
            "l": r2(g["low"]), "c": r2(g["close"]), "v": [None if pd.isna(x) else int(x) for x in g["volume"]],
            "s20": r2(full.rolling(20).mean().tail(CHART_BARS)), "s50": r2(full.rolling(50).mean().tail(CHART_BARS)),
            "s200": r2(full.rolling(200).mean().tail(CHART_BARS))}


def _origin_words(o: list) -> str:
    def one(x):
        return f"the {x['name']} {x['kind']} ({x.get('label') or x['side'] + ' #' + str(x['rank'])})"
    return "; ".join(one(x) for x in o)


def run(day: str | None = None) -> dict:
    t0 = time.time()
    uni = json.loads(UNIVERSE.read_text(encoding="utf-8"))["tickers"]
    d = json.loads(DATA.read_text(encoding="utf-8"))
    wo = d.get("weather_one") or {}
    word = wo.get("word")
    origin, sec_tab, th_tab, sec_word = groups(d, uni)
    themes_down = {t for b in (d.get("themes") or {}).get("baskets") or [] if not b.get("bullish") for t in b.get("members") or []}
    themes_up = {t for b in (d.get("themes") or {}).get("baskets") or [] if b.get("bullish") for t in b.get("members") or []}
    p = pd.read_parquet(PANEL)
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    D = pd.Timestamp(day) if day else p.loc[p["ticker"].isin(set(uni)), "date"].max()
    p = p[p["date"] <= D]
    spy = p[p["ticker"] == "SPY"].set_index("date")["close"].astype(float)
    allb = p[p["ticker"].isin(set(uni))].sort_values(["ticker", "date"])
    last = allb.groupby("ticker").tail(1).set_index("ticker")
    yr = allb[allb["date"] <= D - pd.Timedelta(days=365)].groupby("ticker").tail(1).set_index("ticker")["close"]
    rs = ((last["close"] / yr.reindex(last.index) - 1).rank(pct=True) * 100).to_dict()   # 12-month: kept as rs_rank (Triggers read it)
    # his strength: 1, 3 and 6 months (PB 227-228), plus 9 months for his top-gainers scan (PB 243-250)
    W = {k: allb.pivot_table(index="date", columns="ticker", values=k, aggfunc="last") for k in ("close", "high", "low", "volume")}
    rsw = GR.strength(W["close"])
    gainers = GR.top_gainers(W["close"], W["high"], W["low"], W["volume"], rsw)
    reads, fund_st = GR.load_reads([t for t in uni if t in W["close"].columns], D.date())
    growth_names = GR.growth_scan(W["close"], W["high"], W["volume"], rsw, reads)
    # layer 2 also passes on a strong industry (PB 182; the desk's strong-industry test, PM 6 Dec)
    si0 = d.get("stock_industries") or {}
    si_strong = sorted([r for r in (si0.get("rows") or []) if r.get("strong")], key=lambda r: -(r.get("gain_6m_pct") or 0))
    ind_rank = {r["name"]: i + 1 for i, r in enumerate(si_strong)}
    for t, v in uni.items():
        r_ = next((r for r in si_strong if r["name"] == v.get("industry")), None)
        if r_:
            origin.setdefault(t, []).append({"kind": "industry", "name": r_["name"], "side": "strong", "rank": ind_rank[r_["name"]],
                                             "label": f"a strong industry: {r_.get('above_50')}% of its stocks above their 50-day, average "
                                                      f"6-month gain {r_.get('gain_6m_pct')}% (the desk's strong-industry test)"})
    for t, w in gainers.items():
        origin.setdefault(t, []).append({"kind": "scan", "name": "top-gainers", "side": "scan", "rank": None,
                                         "label": "his scan: strength over 90 on the " + ", ".join(w) + " window" + ("s" if len(w) > 1 else "")})
    for t in ([] if NEWS_OUT else growth_names):   # (unwired: PM 19 Dec: news doesn't factor; the earnings-growth scan is kept, not used)
        g_ = reads[t]
        origin.setdefault(t, []).append({"kind": "scan", "name": "growth", "side": "scan", "rank": None,
                                         "label": f"his scan: earnings {g_['eps_q']:+.0f}% and sales {g_['sales_q']:+.0f}% on a year ago, "
                                                  f"three-year earnings growth {g_['eps_3y']:.0f}% a year"})
    lead_themes = {t for b in (d.get("themes") or {}).get("baskets") or [] if b.get("leading") for t in b.get("members") or []}
    earn, earn_st = earnings_calendar(D.date())
    # each sector fund's distance from its 52-week high and low: his "bounce off the lows" read (PB 171, 978) as information
    etf_pos = {}
    for e_, g_ in p[p["ticker"].isin({v.get("gics_etf") for v in uni.values()})].groupby("ticker"):
        g_ = g_.sort_values("date").tail(252)
        if len(g_) >= 200:
            c_, h_, l_ = float(g_["close"].iloc[-1]), float(g_["high"].max()), float(g_["low"].min())
            etf_pos[e_] = ((1 - c_ / h_) * 100, (c_ / l_ - 1) * 100)
    one_r = (d.get("journal") or {}).get("one_r_usd") or 620.0
    sessions = sorted(allb["date"].unique())

    def sessions_until(iso: str) -> int | None:
        e = date.fromisoformat(iso)
        if e <= D.date():
            return None
        return int(np.busday_count(D.date(), e))   # trading days ahead (weekdays; holidays ignored)

    rows, charts, ma_charts = [], {}, {}
    try:  # the Daily Scan's four yes/no readings (PM 7 Dec), same helper, on the last close; a failure is LOUD in status
        ticks, ticks_err = LT.latest(allb, spy, D), None
    except Exception as e:  # noqa: BLE001
        ticks, ticks_err = {}, f"{type(e).__name__}: {e}"
    tick_blank = {k: None for k in (*LT.KEYS, "dollar_vol_m")}
    # strong industries = the desk's ONE strong-industry test (market_v2.industry_funnel via data.json stock_industries, PM 6 Dec)
    si = d.get("stock_industries") or {}
    si_rows = [r for r in (si.get("rows") or []) if r.get("strong")]
    strong_ind = {r["name"] for r in si_rows}
    counts = {"in_groups": len(origin), "graded": 0, "missing_prices": 0}
    for tk, df in allb[allb["ticker"].isin(set(origin))].groupby("ticker", sort=False):
        if df["date"].iloc[-1] != D or len(df) < 60:
            counts["missing_prices"] += 1
            continue
        df = df.tail(400)
        H, L, C, O, V = (df[k].to_numpy(float) for k in ("high", "low", "close", "open", "volume"))
        atr = SU._atr(H, L, C)
        a = float(atr[-1]) if np.isfinite(atr[-1]) else None
        close = float(C[-1])
        s20, s50, s150, s200 = (float(np.mean(C[-n:])) if len(C) >= n else None for n in (20, 50, 150, 200))
        info = uni.get(tk) or {}
        o = origin[tk]
        e_dates = earn.get(tk, [])
        eset = {date.fromisoformat(x) for x in e_dates if x}
        rs3 = {k: (float(rsw[k][tk]) if k in rsw and tk in rsw[k].index and np.isfinite(rsw[k][tk]) else None) for k in GR.RS_WINDOWS}
        his = [rs3[k] for k in RS_LEADER_WINDOWS]
        rs_min = min(his) if all(x is not None for x in his) else None    # his three periods must agree (PB 228)
        grades = SU.grade_ticker(df, rs_rank=rs_min, in_theme=tk in lead_themes, earnings_dates=set() if NEWS_OUT else eset, spy_close=spy)   # (PM 19 Dec: no earnings route)
        counts["graded"] += 1
        unr_live = [g for g in grades if g.get("status") in SETUP_LIVE and family(g.get("setup", "")) == "Undercut and rally"]
        mag, mach, badges = WM.ma_grades(df, unr_live[0] if unr_live else None)
        grades = list(grades) + mag
        live = [g for g in grades if g.get("status") in SETUP_LIVE]
        order = {"TRIGGERED": 0, "READY": 1, "WATCH": 2}
        live.sort(key=lambda g: (order[g["status"]], -(g.get("pivot") or 0)))
        mbg = next((g for g in grades if g.get("setup") == "Momentum breakout"), None)
        best_pool = live if MB_IN_BEST else [g for g in live if g.get("setup") != "Momentum breakout"]
        best = best_pool[0] if best_pool else None
        warns = [g for g in grades if g.get("status") in WARN]
        G = {}
        # 1 weather (market-wide)
        # his Green / Yellow / Amber (PB 73, 86, 89) is said as context: PM ruled 19 Dec, "Drop weather as block" (it never fails the layer)
        G["weather"] = {"ok": True, "why": {"RISK ON": "Risk on", "NEUTRAL": "Neutral: be choosy (his Yellow: about half exposure, PB 86)",
                                            "RISK OFF": "Risk off (context only: the Weather never blocks, PM 19 Dec)"}.get(word, "Weather not read")}
        # 2 groups: strong side clears it; weak side is shown, labelled, and does not clear it
        strong = [x for x in o if x["side"] == "strong"]
        G["groups"] = {"ok": bool(strong), "why": "in " + _origin_words(o)}
        # 3 leaders
        lines_ok = s50 is not None and s150 is not None and close > s50 and close > s150
        ema50 = float(pd.Series(C).ewm(span=50, adjust=False).mean().iloc[-1]) if len(C) >= 50 else None
        hi52 = float(np.max(H[-252:]))
        off_hi = (close / hi52 - 1) * 100 if hi52 > 0 else None
        lead_parts = [("above its 50-day ({:.2f}) and 150-day ({:.2f}) lines".format(s50, s150) if lines_ok else
                       "not above both its 50- and 150-day lines" if s150 is not None else "under 150 sessions of history", lines_ok),
                      (f"above its 50-day EMA ({ema50:.2f})" if ema50 and close > ema50 else "not above its 50-day EMA",
                       bool(ema50 and close > ema50)),
                      (("strength " + "/".join("?" if rs3[k] is None else f"{rs3[k]:.0f}" for k in RS_LEADER_WINDOWS) + " on 1/3/6 months"
                        + (f" (80+ on all three" + ("; 90+, a leader)" if rs_min is not None and rs_min >= RS_LEADER else ")")
                           if rs_min is not None and rs_min >= RS_FLOOR else " (needs 80+ on all three)")), rs_min is not None and rs_min >= RS_FLOOR),
                      ((f"{-off_hi:.1f}% under its 52-week high" if off_hi is not None else "52-week high not read")
                       + ("" if off_hi is not None and off_hi >= -NEAR_HIGH_PCT else f" (needs within {NEAR_HIGH_PCT:g}%)"),
                       off_hi is not None and off_hi >= -NEAR_HIGH_PCT)]
        lead = all(ok for _, ok in lead_parts)
        G["leader"] = {"ok": lead, "why": "; ".join(w for w, _ in lead_parts)}
        # 4 catalyst: last 10 sessions. UNWIRED (PM 19 Dec: news doesn't factor): it no longer ranks or passes anything
        cat = None
        for i in ([] if NEWS_OUT else range(len(C) - 1, max(1, len(C) - 1 - CATALYST_WINDOW), -1)):
            gap = O[i] / C[i - 1] - 1
            chg = C[i] / C[i - 1] - 1
            rngp = (H[i] - L[i]) / C[i - 1]
            dd = pd.Timestamp(df["date"].iloc[i]).date()
            prev = pd.Timestamp(df["date"].iloc[i - 1]).date()
            on_e = dd in eset or prev in eset
            if gap >= CATALYST_GAP or (on_e and rngp >= CATALYST_EARN_DAY):
                cat = (f"{'earnings day' if on_e else 'gap'} on {dd:%a %d %b}: opened {gap * 100:+.0f}%, a {rngp * 100:.0f}% range, "
                       f"closed {chg * 100:+.0f}% on the day")
                break
        er = reads.get(tk)
        if cat is None and er and er.get("accelerating") and not NEWS_OUT:   # his second reason: growth speeding up (PB 320-323); unwired, PM 19 Dec
            cat = (f"earnings speeding up: sales {er['sales_q']:+.0f}% after {er['sales_q_prev']:+.0f}%, earnings {er['eps_q']:+.0f}% "
                   f"after {er['eps_q_prev']:+.0f}% against a year ago (quarter to {er['quarter']})")
        G["catalyst"] = {"ok": cat is not None, "why": cat or ("not read: PM 19 Dec, news doesn't factor (the catalyst bonus is off)" if NEWS_OUT else
                                                             "no 10%+ gap, no 4%+ earnings-day range in the last 10 sessions, "
                                                             "and sales and earnings growth not both speeding up" + ("" if er else " (earnings not read)"))}
        # 5 set-up
        G["setup"] = {"ok": best is not None, "why": (f"{best['setup']}, " + (best.get("note") or "").rstrip(".").lower()
                                                     if best and family(best["setup"]) == "Crossing soon" else
                                                     f"{best['setup']}, {STATUS_WORDS[best['status']]}" if best else "no set-up shape on the chart")}
        # 6 entry and risk: the archived entry order (src/valen/execution.py, piece 13): trigger, then volume, then stop;
        # then the archived no-buy list (src/valen/selection.py no_buy_flags). Each set-up uses its OWN volume test and
        # its OWN stop and limit, exactly as its grader in src/valen/setups.py (ported in daily_scan/setups.py).
        fam = family(best["setup"]) if best else None
        if best and fam == "Momentum breakout" and best.get("pivot") and best["status"] != "TRIGGERED":
            # his stop (PB 477, 662, 985): the swing low when it sits within one daily range of the line; else the skip floor (the day's
            # low may not be more than one range under the line). The entry is his line, for the next session (a falling trendline: a
            # close above the next session's value is not a trigger). A close already UNDER the floor (more than one range under the line)
            # cannot give a trigger day whose low is within one range: then the swing low is the stop, and its range from the line is
            # reported (the stop-range limit holds a cross), never a floor above the price that would read as a broken level.
            entry = float(best["pivot"])
            sw, fl = best.get("swing_stop"), best.get("lod_floor")
            if sw is not None and (fl is None or sw >= fl):
                stop = float(sw)
            elif fl is not None and close > fl:
                stop = float(fl)
            else:
                stop = float(sw) if sw is not None and sw < close else None
        elif best and best.get("pivot") and best.get("stop"):
            entry, stop = max(float(best["pivot"]), close), float(best["stop"])
        else:
            entry, stop = close, None
        mult = (entry - stop) / a if (a and stop is not None and entry > stop) else None
        trig_ok = bool(best and best["status"] == "TRIGGERED")
        vchk = [c for c in (best.get("checks") or []) if c["rule"].startswith(VOL_RULE[fam])] if best else []
        vol_ok = bool(vchk) and all(c["result"] == "PASS" for c in vchk)
        cap = STOP_LIMITS.get(fam)
        stop_ok = stop is not None and mult is not None and (cap is None or mult <= cap)
        nob = []   # the archived no-buy list, six flags, in its own order
        if s200 is not None and close < s200:
            nob.append("below its 200-day line")
        ext = (close - s50) / a if a and s50 else None
        if ext is not None and ext >= STRETCH_ATR:
            nob.append(f"{ext:.1f} daily ranges stretched above its 50-day (limit {STRETCH_ATR:g}; at the close, a preview)")   # the Triggers check at the entry decides (PB 986)
        past = (close / float(best["pivot"]) - 1) * 100 if best and best.get("pivot") else None
        if past is not None and past > PAST_BUY_PCT:
            nob.append(f"{past:.1f}% past the buy point {float(best['pivot']):.2f} (limit {PAST_BUY_PCT:g}%; at the close, a preview)")
        # THE base counter (setups.count_bases, 19 Dec): the graded base's own number when a grader read one (the Momentum Breakout's
        # first, else the best set-up's), else the base price is in now; counted from the start of the advance
        base_no = next((g.get("base_number") for g in ([mbg] if mbg and mbg.get("status") in SETUP_LIVE else []) + ([best] if best else [])
                        if g.get("base_number")), None)
        if base_no is None:
            base_no = SU.count_bases(H, L, s2=SU.stage2_start(pd.to_datetime(df["date"]).dt.date.to_numpy(), C))
        if base_no >= FOURTH_BASE:
            nob.append(f"late in the run: base #{base_no} (a fourth base or later)")
        ahead = sorted(x for x in (sessions_until(e) for e in e_dates) if x is not None)
        if ahead and ahead[0] <= EARN_SESSIONS and not NEWS_OUT:   # (unwired: PM 19 Dec, news doesn't factor)
            nob.append(f"earnings in {ahead[0]} session{'s' if ahead[0] != 1 else ''}")
        if sec_word.get(info.get("gics_etf")) == "WEAK":
            nob.append(f"its sector ({info.get('gics_sector_name')}) is weak")
        if tk in themes_down and tk not in themes_up:
            nob.append("its themes are all trending down")
        # (the market reading risk off is no longer a no-buy: PM ruled 19 Dec, "Drop weather as block"; the Weather layer says it as context)
        # warnings shown beside the no-buy list, not on it (the archive keeps them separate: piece 12 + AQEv2's takeover check)
        warn_txt = [w["setup"].split(" — ")[0].lower() + " warning" for w in warns]
        for i in range(len(C) - 1, max(51, len(C) - 1 - CATALYST_WINDOW), -1):
            if not (np.isfinite(atr[i - 1]) and atr[i - 1] > 0):
                continue
            g0, v50 = O[i] / C[i - 1] - 1, float(np.mean(V[i - 50:i]))
            if g0 >= PIN_GAP and (H[i] - L[i]) <= PIN_RANGE_ATR * atr[i - 1] and v50 > 0 and V[i] >= PIN_VOL * v50:
                warn_txt.append(f"possible takeover: price pinned after a {g0 * 100:.0f}% gap on {V[i] / v50:.0f}x volume "
                                f"on {pd.Timestamp(df['date'].iloc[i]):%a %d %b}")
                break
        info_txt = []
        if info.get("gics_etf") in etf_pos:
            oh, ol = etf_pos[info["gics_etf"]]
            info_txt.append(f"its sector fund {info['gics_etf']} is {oh:.0f}% under its 52-week high and {ol:.0f}% above its 52-week low "
                            "(his 'bounce off the lows' read; his text gives no number, so it is shown, not a no-buy)")
        if not best:
            why = "no set-up, so no buy point to trigger"
        else:
            parts = [("1 Trigger: " + (f"the buy point {best['pivot']:.2f} was hit today" if trig_ok else
                                       ("not yet: waiting for a close above the gap-day high" if "delayed" in best["setup"] else
                                        f"not yet: waiting for {ENTRY_RULES[fam]['trigger']}") + f" ({best['pivot']:.2f})")),
                     ("2 Volume: " + (ENTRY_RULES[fam]["volume"] + (" - passed" if vol_ok else " - not met") if vchk else
                                      ENTRY_RULES[fam]["volume"] + " - not read until the trigger day")),
                     ("3 Stop: " + (f"{stop:.2f}, {ENTRY_RULES[fam]['stop']}" + (f", {mult:.2f} daily ranges below the buy"
                      + (f" (limit {cap:g})" if cap else " (no limit for this set-up)") if mult is not None else "")
                                    if stop is not None else "no stop level"))]
            parts.append("4 No-buy list: " + ("; ".join(nob) if nob else "clear"))
            why = " | ".join(parts)
        if warn_txt:
            why += " | Also note: " + "; ".join(warn_txt)
        if info_txt:
            why += " | For information: " + "; ".join(info_txt)
        e_ok = trig_ok and vol_ok and stop_ok and not nob
        G["entry"] = {"ok": e_ok, "why": why}
        n = sum(1 for k, *_ in LAYERS if G[k]["ok"])            # of the 6 layers, the catalyst bonus included
        n_g = sum(1 for k in GATES if G[k]["ok"])               # of the 5 gates
        failed = [lbl for k, lbl, _ in LAYERS if k in GATES and not G[k]["ok"]]
        # one sentence: why it is here
        sent = f"{tk} is in {_origin_words(o)}"
        sent += (". It is a leader (above its 50- and 150-day lines and its 50-day EMA, strength 80+ on 1, 3 and 6 months, within "
                 f"{NEAR_HIGH_PCT:g}% of its 52-week high)" if lead else
                 ". It is not a leader (" + "; ".join(w for w, ok in lead_parts if not ok) + ")")
        if best:
            sent += f". Its set-up is {family(best['setup']).lower()} (" + ((best.get("note") or "").rstrip(".").lower()
                                                                if fam == "Crossing soon" else STATUS_WORDS[best["status"]]) + ")"
        if cat:
            sent += f". Catalyst: {cat.split(':')[0]}"
        if badges:
            sent += ". " + "; ".join(b[0].upper() + b[1:] for b in badges)
        sent += "."
        rows.append({"setups_all": [{"setup": g["setup"], "family": family(g["setup"]), "status": g["status"]} for g in live],
                     "momentum_breakout": None if not mbg else {k: mbg.get(k) for k in (
                         "status", "pivot", "stop", "top_of_base", "base_sessions", "pole_pct", "swing_stop", "lod_floor", "atr",
                         "lod_atr", "fails", "checks", "note")},
                     "ma": best.get("ma") if best else None, "badges": badges,
                     "strong_any": bool(strong) or info.get("industry") in strong_ind,
                     "ticker": tk, "name": info.get("name"), "sector": info.get("gics_sector_name"), "industry": info.get("industry"),
                     "close": round(close, 2), "origin": o, "cleared": n, "failed": failed,
                     "side": "strong" if strong else ("weak" if any(x["side"] == "weak" for x in o) else "scan"),
                     "gates_cleared": n_g, "catalyst": cat is not None,
                     "layers": G, "why": sent, "setup": best["setup"] if best else None,
                     "setup_status": best["status"] if best else None, "pivot": best.get("pivot") if best else None,
                     "checks": best.get("checks") if best else None, "note": best.get("note") if best else None,
                     "entry": round(entry, 2) if best else None, "stop": round(stop, 2) if stop is not None else None,
                     "stop_atr": None if mult is None else round(mult, 2), "stop_limit": cap,
                     "risk_pct": round((entry - stop) / entry * 100, 1) if stop is not None and entry > stop else None,
                     "shares_at_1r": int(one_r // (entry - stop)) if stop is not None and entry > stop else None,
                     "no_buy": nob, "warnings": warn_txt, "triggered": trig_ok, "volume_ok": vol_ok if best else None,
                     "rs_rank": None if rs.get(tk) is None or not np.isfinite(rs[tk]) else round(float(rs[tk])),
                     "rs_1m": None if rs3["1m"] is None else round(rs3["1m"]), "rs_3m": None if rs3["3m"] is None else round(rs3["3m"]),
                     "rs_6m": None if rs3["6m"] is None else round(rs3["6m"]), "rs_9m": None if rs3["9m"] is None else round(rs3["9m"]),
                     "rs_min": None if rs_min is None else round(rs_min), "rs_leader": bool(rs_min is not None and rs_min >= RS_LEADER),
                     "off_high_pct": None if off_hi is None else round(off_hi, 1), "base_number": base_no,
                     "earnings_read": er, "info": info_txt,
                     "group_rank": min([x["rank"] for x in o if x["side"] == "strong" and x.get("rank")] or [None]),
                     **ticks.get(tk, tick_blank)})
        if mach and any(family(g.get("setup", "")) in WM.FAMILIES for g in live):
            ma_charts[tk] = mach
        if best or cat:  # every set-up and every catalyst stock gets a daily chart (PM 2 Dec). Moving-average set-ups also draw their
            # weekly (or 10/20/50-day) chart from entry_scanner_ma.js; their daily chart is kept too because the AIC packet reads its
            # price-structure readings (20-day high, stochastic, volume, impulse) from these bars (7 Dec: 66 of 157 had none)
            charts[tk] = _chart(df)
    # his order (PB 218): the strongest groups first, then the biggest average dollar volume; after gates cleared and the
    # catalyst bonus (PM 4 Dec). "Best group rank" = the stock's best rank among its strong sectors, themes and industries (ours)
    rows.sort(key=lambda r: (-r["gates_cleared"], not r["catalyst"], r["group_rank"] or 999, -(r.get("dollar_vol_m") or 0)))
    # set-up counts by type (every live set-up a stock has, not only its best one), and the moving-average ones by status
    fams = list(ENTRY_RULES)
    ma_counts = {f: {"stocks": sum(1 for r in rows if any(x["family"] == f for x in r["setups_all"])),
                     "strong": sum(1 for r in rows if r["side"] == "strong" and any(x["family"] == f for x in r["setups_all"])),
                     "by_status": {st: sum(1 for r in rows if any(x["family"] == f and x["status"] == st for x in r["setups_all"])) for st in SETUP_LIVE}}
                 for f in fams}
    # desk-wide strong group (PM 4-6 Dec): a strong sector or a leading theme (layer 2), or an industry in the top 30%
    st_tk = {t for t, o in origin.items() if any(x["side"] == "strong" for x in o)}
    st_tk |= {t for t, v in uni.items() if v.get("industry") in strong_ind}
    # strong sector only (PM 5 Dec): the desk's one strong-sector test; the Triggers' undercut-and-rally watch reads this list
    ss_e = [x["etf"] for x in sec_tab if x["side"] == "strong"]
    strong_sector = {"definition": "in a strong sector: at least half its stocks above their 50-day, the sector fund in a rising trend "
                                   "with strength against the S&P 500 rising, and in the top 5 of those on breadth",
                     "sectors": [x["name"] for x in sec_tab if x["side"] == "strong"],
                     "tickers": sorted(t for t, v in uni.items() if v.get("gics_etf") in ss_e)}
    strong_group = {"definition": "in a strong sector (the desk's strong-sector test), a leading theme (Theme leaders) or a strong industry "
                                  "(the desk's strong-industry test: half its stocks above the 50-day and an average 6-month gain in the top 30%)",
                    "industries": [{"name": r["name"], "gain_6m_pct": r["gain_6m_pct"], "n": r["n"], "above_50": r["above_50"]} for r in si_rows],
                    "industries_status": si.get("status") or "MISSING", "industries_reason": si.get("reason"),
                    "tickers": sorted(st_tk)}
    # the funnel, in the Playbook's order
    steps = [{"label": "Stocks in the strong sectors, leading themes and strong industries, in his growth and top-gainers scans, "
                       "and in the 5 weakest sectors and 5 weakest themes", "count": len(rows)}]
    # the funnel runs through the five gates; the catalyst is a bonus shown on each step (PM 4 Dec 2026)
    alive = rows
    for k, lbl in (("groups", "...in a strong sector, theme or industry"), ("leader", "...that are leaders"), ("setup", "...in a set-up"),
                   ("entry", "...triggered today with volume, a stop that fits the set-up, and nothing on the no-buy list")):
        alive = [r for r in alive if r["layers"][k]["ok"]]
        steps.append({"label": lbl, "count": len(alive), "catalyst": sum(1 for r in alive if r["catalyst"])})
    five = len(alive)
    steps.append({"label": f"...the Weather reads {(word or 'not read').title()}: context only, it holds nothing (PM ruled 19 Dec)", "count": len(alive),
                  "catalyst": sum(1 for r in alive if r["catalyst"])})
    short = [r["ticker"] for r in rows if r["gates_cleared"] == len(GATES)]
    near = [r for r in rows if r["gates_cleared"] == len(GATES) - 1]
    setups_n = sum(1 for r in rows if r["setup"])
    head = (f"{len(short)} stock{'s clear' if len(short) > 1 else ' clears'} all five gates today: {', '.join(short)}. " if short
            else "No stock clears all five gates today. ")
    if near:
        by = {}
        for r in near:
            by.setdefault(r["failed"][0], []).append(r["ticker"])
        head += "One gate short: " + "; ".join(f"{len(v)} held back by {k.lower()} ({', '.join(v[:12])}{', ...' if len(v) > 12 else ''})" for k, v in by.items()) + ". "
    head += (f"The Weather reads {(word or 'not read').title()} ({wo.get('passed', '?')} of {wo.get('known', '?')} market signals good). "
             f"{setups_n} of the {len(rows):,} stocks in the strongest and weakest groups and his two scans show a set-up.")
    layers = [{"key": k, "name": lbl, "asks": ask, "gate": k in GATES,
               "answer": ({"RISK ON": "Risk on: the market is paying for buys", "NEUTRAL": "Neutral: be choosy; only the best set-ups",
                           "RISK OFF": "Risk off: said as context, it never blocks (PM ruled 19 Dec)"}.get(word, "Weather not read") if k == "weather" else
                          f"{sum(1 for r in rows if r['layers'][k]['ok']):,} of {len(rows):,} stocks clear it")} for k, lbl, ask in LAYERS]
    missing = [(k, s) for k, s in (("earnings", earn_st), ("earnings growth (statements)", fund_st)) if s.get("status") != "OK"]
    if not word:
        missing.append(("weather", {"reason": "the Weather reading is missing from dist/data.json"}))
    if ticks_err:
        missing.append(("four tick columns", {"reason": f"could not be read ({ticks_err})"}))
    doc = {"status": "PARTIAL" if missing else "OK", "reason": "; ".join(f"{k}: {s.get('reason')}" for k, s in missing) or None,
           "session": str(D.date()), "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"), "headline": head,
           "weather": {"word": word, "passed": wo.get("passed"), "known": wo.get("known"), "headline": wo.get("headline")},
           "sectors": sec_tab, "themes": th_tab, "layers": layers, "funnel": steps, "shortlist": short, "rows": rows,
           "charts": charts, "patterns": PATTERNS, "one_r_usd": one_r, "counts": counts,
           "entry_rules": ENTRY_RULES, "stop_limits": STOP_LIMITS,
           "ma_setups": {"rules": WM.RULES, "counts": ma_counts,
                         "cross_badges": {"stocks": sum(1 for r in rows if r["badges"]),
                                          "up": sum(1 for r in rows if any("above" in b for b in r["badges"])),
                                          "down": sum(1 for r in rows if any("below" in b for b in r["badges"]))}},
           "strong_group": strong_group, "strong_sector": strong_sector,
           "leader_ticks": {"status": "FAILED" if ticks_err else "OK", "reason": ticks_err, "labels": LT.LABELS,
                            "definitions": LT.DEFS, "counts": {k: sum(1 for r in rows if r.get(k)) for k in LT.KEYS}},
           "rules": {"stretch_atr": STRETCH_ATR, "stretch_from": "50-day", "past_buy_pct": PAST_BUY_PCT, "fourth_base": FOURTH_BASE,
                     "rs_floor": RS_FLOOR, "rs_leader": RS_LEADER, "rs_windows": list(RS_LEADER_WINDOWS), "near_high_pct": NEAR_HIGH_PCT,
                     "earnings_sessions": EARN_SESSIONS, "catalyst_window": CATALYST_WINDOW,
                     "weather_passes": ["RISK ON", "NEUTRAL"]},
           "his_scans": {"top_gainers": sorted(gainers), "growth": growth_names, "growth_status": fund_st.get("status"),
                         "rules": {"top_gainers": "average dollar volume over $50M, daily range over 3.5%, price over $3, strength over 90 on "
                                                  "the 1-, 3-, 6- or 9-month window (PB 246-250)",
                                   "growth": "earnings this quarter up 25%+, three-year earnings growth 25%+, sales this quarter up 25%+, "
                                             "6-month strength 80+, within 15% of the 52-week high, volume over 100K, price over $10 (PB 234-239)",
                                   "ours": "20-session averages; strength = percentile of the window's return across the stock list; "
                                           "three-year growth = trailing-four-quarter EPS against three years earlier, as a yearly rate"}},
           "inputs": {"earnings": earn_st, "weather": {"status": "OK" if word else "UNAVAILABLE"}, "earnings_growth": fund_st},
           "limits": ["The layers and the entry rules are the archived Playbook's, run on the AQEv2 price file; thresholds are not tuned. "
                      "Five are gates; the catalyst is a bonus (PM 4 Dec).",
                      "Catalyst reads prices, the earnings calendar and quarterly statements (no news feed): a 10%+ gap, a 4%+ day's range on an "
                      "earnings date, or sales and earnings growth both speeding up against a year ago. "
                      "It is a bonus, not a gate (PM 4 Dec): it ranks a name higher.",
                      "Strong sectors are the desk's one strong-sector test (half the stocks above the 50-day, the fund in a rising "
                      "trend with strength against the S&P 500 rising, top 5 of those); weak sectors are the 5 with the lowest share "
                      "above the 50-day; strong themes are the Theme leaders' leading themes, weak themes the 5 lowest on 1-month strength. Stocks from the weakest groups are shown and labelled; they do not clear layer 2.",
                      "Shares at your 1R are arithmetic on your own $%s, never a size." % f"{one_r:,.0f}"]}
    try:  # the daily routine's gates and buckets on this same list, with each name's set-up from these rows (PM 7 Dec)
        doc["weekend_scan"] = WS.build(rows, allb, spy, D, uni, d)
    except Exception as e:  # LOUD, never silent
        doc["weekend_scan"] = {"status": "FAILED", "session": str(D.date()),
                               "reason": f"The daily routine tab could not be built: {type(e).__name__}: {e}"}
    try:  # the leadership pass (PM 17 Dec): the short-term leading groups -> their strong names -> fresh levels (leadership.py)
        doc["leadership_pass"] = LP.build(p, D, d, rows, charts, _chart, LP._load(AQ / "dist" / "sector_query.json"), LP.lead_file(),
                                          LP._load(AQ / "dist" / "scan.json"))
    except Exception as e:  # LOUD, never silent
        doc["leadership_pass"] = {"status": "FAILED", "session": str(D.date()),
                                  "reason": f"The leadership pass could not be built: {type(e).__name__}: {e}"}
    doc["seconds"] = round(time.time() - t0, 1)
    try:  # Valen's night-before Execution List for his Momentum Breakout (PM 18 Dec): research, not armed
        ex = EL.build(rows, doc["session"])
    except Exception as e:  # noqa: BLE001
        ex = {"status": "FAILED", "session": doc["session"], "reason": f"Execution List not built: {type(e).__name__}: {e}", "names": []}
    doc["execution_list"] = {k: ex.get(k) for k in ("status", "session", "count", "clean", "headline", "reason")}
    EL.write(ex, AQ / "dist")
    OUT.write_text(json.dumps(doc, separators=(",", ":"), default=str), encoding="utf-8")
    body = json.dumps(doc, separators=(",", ":"), default=str)
    (AQ / "dist" / "entry_scanner.js").write_text("window.AQE_ES=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    # the weekly-line charts go in their own file (entry_scanner_ma.js, window.AQE_ESMA) so the main file stays small
    (AQ / "dist" / "entry_scanner_ma.js").write_text("window.AQE_ESMA=" + json.dumps({"session": doc["session"], "charts": ma_charts},
                                                     separators=(",", ":")).replace("</", "<\\/") + ";\n", encoding="utf-8")
    ARCH.mkdir(parents=True, exist_ok=True)
    rec = {k: v for k, v in doc.items() if k not in ("charts", "strong_group", "strong_sector", "weekend_scan", "leadership_pass")}  # own archives
    rec["rows"] = [{k: r[k] for k in ("ticker", "cleared", "gates_cleared", "catalyst", "failed", "setup", "setup_status", "side",
                                      "setups_all", "strong_any", "badges")} for r in rows]
    (ARCH / f"{doc['session']}.json").write_text(json.dumps(rec, separators=(",", ":"), default=str), encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = run(sys.argv[1] if len(sys.argv) > 1 else None)
    print(f"entry scanner {d['session']}: {d['headline']} · {d['status']} · {d['seconds']}s")
