"""AQEv2 Daily Scan: the LIVE TRACK RECORD (PM, 2 Dec 2026). Do the frozen backtest odds hold live?

    python aqev2/daily_scan/track.py      (repo root; run by build.py right after the scan)

Reads every archived scan (daily_scan/archive/<date>.json, Main AND Watch rows, plus that day's Top picks) and measures each
signal exactly as the backtest did (pack/AQEv2_build_spec.md): entry = the next session's open; over the 20 sessions starting
with the entry day, did the high reach +15% of the entry, did the low reach -10%, and which came first.

    Open        fewer than 20 sessions since the entry (still running; an early hit is shown but the case is not closed)
    Hit +15%    the high reached +15% first (or only)
    Hit -10%    the low reached -10% first (or only)
    Both        both inside the window; `first` says which came first, or "same day" when one day's range touched both
    Neither     20 sessions passed and neither mark was touched

A name on the scan several days running counts once per day, as the backtest counted it; a "first appearance only" view is
reported too, so repeats cannot flatter the result. Compared per rank with the FROZEN ladder (scan_spec.LADDER), and Top
picks with their backdrop-adjusted odds. Never changes the frozen odds: it only measures them.
Writes aqev2/dist/track.json and folds a copy into dist/scan.json + scan.js under "track" (the page reads it there).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
AQ = HERE.parent
sys.path.insert(0, str(HERE))
import scan_spec as S  # noqa: E402

PANEL = AQ / "data" / "panel_daily.parquet"
ARCH = HERE / "archive"
OUT = AQ / "dist" / "track.json"
SCAN = AQ / "dist" / "scan.json"
SGT = ZoneInfo("Asia/Singapore")
WINDOW, UP, DOWN = 20, 0.15, 0.10
START = "2026-11-18"


# ---- the verdict: is the live result consistent with the backtest, or luck? (PM 2 Dec: a FLAG, NOT A GATE) ----
# Display only. It never removes, hides, re-ranks or re-grades a stock and never touches the frozen odds, Top picks,
# the playbook or the Entry Scanner.
MIN_CLOSED = 10          # fewer closed 20-session windows than this: "Too early to tell"
RESAMPLES = 10_000       # resamples of whole scan DATES (stocks on one day move together)
SEED = 20261202          # fixed, so the same data always gives the same range
RANGE = 0.90             # the "normal luck" range: the middle 90%
Z90 = 1.6449


def luck_range(by_date: list[tuple[int, int]]) -> tuple[float, float]:
    """90% range (in %) for a live hit rate, from (hits, cases) per scan date. Resamples whole dates with replacement,
    10,000 times with a fixed seed; widened to at least the plain binomial (Wilson) range, so a record drawn from only a
    few dates is never read as tighter than independent cases would be."""
    h = np.array([x[0] for x in by_date], float)
    n = np.array([x[1] for x in by_date], float)
    N, k = n.sum(), h.sum()
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(n), size=(RESAMPLES, len(n)))
    rates = h[idx].sum(1) / np.maximum(n[idx].sum(1), 1)
    lo_b, hi_b = np.quantile(rates, [(1 - RANGE) / 2, 1 - (1 - RANGE) / 2])
    p = k / N
    den = 1 + Z90 ** 2 / N
    mid = (p + Z90 ** 2 / (2 * N)) / den
    half = Z90 * np.sqrt(p * (1 - p) / N + Z90 ** 2 / (4 * N * N)) / den
    return round(min(lo_b, mid - half) * 100, 1), round(max(hi_b, mid + half) * 100, 1)


RANGES = HERE / "pack" / "track_ranges.json"   # research/track_ranges.py: normal swing of runs of consecutive scan days
_RANGES = None


def history_swing(group: str, measure: str, days: int):
    """Middle-90% swing (points) for a live record spanning `days` scan days, from our own history: runs of consecutive
    scan days, because neighbouring days share one market regime (single-day resampling held only 29% of the other half
    of history; runs hold about 74%). None if the file or the group is missing."""
    global _RANGES
    if _RANGES is None:
        try:
            _RANGES = json.loads(RANGES.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            _RANGES = {}
    sw = (((_RANGES.get("groups") or {}).get(group) or {}).get("swing") or {}).get(measure) or {}
    ks = sorted(int(k) for k, v in sw.items() if v)
    if not ks:
        return None
    k = max([x for x in ks if x <= days] or [ks[0]])
    return sw[str(k)][0], sw[str(k)][1], k


def group_of(rank) -> str:
    for g, rs in {"Flush": [1, 2, 6], "Retrace Ready": [3, 4, 7], "Momentum high Money flow": [5], "Momentum high Ready": [8],
                  "Coil": [9], "Retrace Building": [10], "Momentum high Watch and Building": [11, 12]}.items():
        if rank in rs:
            return g
    return "All set-ups"


def verdict(cases: list[dict], exp_up: float | None, exp_dn: float | None, group: str = "All set-ups") -> dict:
    """One plain verdict for a group of signals against the backtest's % for the same group."""
    closed = [c for c in cases if c.get("full_window")]
    n = len(closed)
    if n < MIN_CLOSED:
        return {"word": "Too early to tell", "closed": n,
                "sentence": (f"{n} of {len(cases)} signals have finished their 20 sessions; at least {MIN_CLOSED} are needed "
                             f"before the live result says anything.")}
    by = {}
    for c in closed:
        d = by.setdefault(c["date"], [0, 0, 0])
        d[0] += c.get("up_day") is not None
        d[1] += c.get("down_day") is not None
        d[2] += 1
    k_up, k_dn = sum(v[0] for v in by.values()), sum(v[1] for v in by.values())
    up_pct, dn_pct = round(k_up / n * 100), round(k_dn / n * 100)
    if exp_up is None or exp_dn is None:
        return {"word": "No backtest figure", "closed": n, "rise15_pct": up_pct, "drop10_pct": dn_pct,
                "sentence": f"{k_up} of {n} reached +15% and {k_dn} of {n} fell 10%; this group has no backtest figure to compare."}
    # the normal range: the backtest's % plus the normal swing of a run of this many scan days in our own history,
    # never narrower than the plain range for this many independent cases (or the live record's own date resampling)
    rng_note = "from runs of the same length in our own history"
    sw_up, sw_dn = history_swing(group, "up", len(by)), history_swing(group, "dn", len(by))
    w_up, w_dn = luck_range([(v[0], v[2]) for v in by.values()]), luck_range([(v[1], v[2]) for v in by.values()])
    if sw_up and sw_dn:
        up_lo = round(max(0, min(exp_up + sw_up[0], exp_up - (up_pct - w_up[0]))), 1)
        up_hi = round(min(100, max(exp_up + sw_up[1], exp_up + (w_up[1] - up_pct))), 1)
        dn_lo = round(max(0, min(exp_dn + sw_dn[0], exp_dn - (dn_pct - w_dn[0]))), 1)
        dn_hi = round(min(100, max(exp_dn + sw_dn[1], exp_dn + (w_dn[1] - dn_pct))), 1)
    else:   # no history file: centre the live record's own range on the backtest (LOUD in the sentence)
        rng_note = "from the live record alone (the history file was not read)"
        up_lo, up_hi = exp_up - (up_pct - w_up[0]), exp_up + (w_up[1] - up_pct)
        dn_lo, dn_hi = exp_dn - (dn_pct - w_dn[0]), exp_dn + (w_dn[1] - dn_pct)
    worse = [x for x in (up_pct < up_lo and f"{up_lo - up_pct:.0f} points fewer reached +15% than normal luck allows",
                         dn_pct > dn_hi and f"{dn_pct - dn_hi:.0f} points more fell 10% than normal luck allows") if x]
    better = [x for x in (up_pct > up_hi and f"{up_pct - up_hi:.0f} points more reached +15% than normal luck allows",
                          dn_pct < dn_lo and f"{dn_lo - dn_pct:.0f} points fewer fell 10% than normal luck allows") if x]
    word = "Worse than the backtest" if worse else "Better than the backtest" if better else "In line with the backtest"
    days = len(by)
    sent = (f"{k_up} of {n} reached +15% ({up_pct}%); the backtest expects {exp_up:.0f}%. {k_dn} of {n} fell 10% ({dn_pct}%); "
            f"the backtest expects {exp_dn:.0f}%. With {n} cases from {days} scan day{'s' if days != 1 else ''}, normal luck spans "
            f"about {up_lo:.0f}% to {up_hi:.0f}% for the rise and {dn_lo:.0f}% to {dn_hi:.0f}% for the drop ({rng_note}), so this is "
            + ("worse: " + "; ".join(worse) if worse else "better: " + "; ".join(better) if better else "in line") + ".")
    return {"word": word, "closed": n, "days": days, "rise15_pct": up_pct, "drop10_pct": dn_pct,
            "rise_range": [up_lo, up_hi], "drop_range": [dn_lo, dn_hi], "sentence": sent}


def measure(bars: pd.DataFrame, sig: pd.Timestamp) -> dict:
    """One signal: entry at the next session's open, then the 20 sessions from the entry day."""
    after = bars[bars.index > sig].head(WINDOW)
    if after.empty:
        return {"status": "Waiting", "sessions": 0}
    entry = float(after["open"].iloc[0])
    up_lvl, dn_lvl = entry * (1 + UP), entry * (1 - DOWN)
    up_day = next((i for i, h in enumerate(after["high"]) if h >= up_lvl), None)
    dn_day = next((i for i, lo in enumerate(after["low"]) if lo <= dn_lvl), None)
    n = len(after)
    best = float(after["high"].max()) / entry - 1
    worst = float(after["low"].min()) / entry - 1
    first = None
    if up_day is not None and dn_day is not None:
        first = "+15%" if up_day < dn_day else "-10%" if dn_day < up_day else "same day"
    full = n >= WINDOW
    if not full:
        status = "Open"           # the window is still running; an early touch is kept in up_day / down_day
    elif up_day is not None and dn_day is not None:
        status = "Both"
    elif up_day is not None:
        status = "Hit +15%"
    elif dn_day is not None:
        status = "Hit -10%"
    else:
        status = "Neither"
    return {"status": status, "first": first, "sessions": n, "full_window": full,
            "entry": round(entry, 2), "entry_date": str(after.index[0].date()),
            "up_day": None if up_day is None else up_day + 1, "down_day": None if dn_day is None else dn_day + 1,
            "best_pct": round(best * 100, 1), "worst_pct": round(worst * 100, 1)}

def run() -> dict:
    files = sorted(f for f in ARCH.glob("*.json") if f.stem >= START)
    if not files:
        raise SystemExit("track record: no archived scans in daily_scan/archive/")
    p = pd.read_parquet(PANEL, columns=["ticker", "date", "open", "high", "low", "close", "volume"])
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    ladder = {r[0]: {"setup": r[1], "list": r[2], "rise15": r[3], "drop10": r[4]} for r in S.LADDER}
    sigs, picks = [], []
    for f in files:
        doc = json.loads(f.read_text(encoding="utf-8"))
        for r in doc.get("rows") or []:
            sigs.append({"date": f.stem, "ticker": r["ticker"], "rank": r["rank"], "list": r["list"], "setup": r["setup"]})
        for k in ((doc.get("picks") or {}).get("picks") or []):
            picks.append({"date": f.stem, "ticker": k["ticker"], "rank": k.get("rank"), "setup": k.get("setup"),
                          "rise15": k.get("rise15"), "drop10": k.get("drop10")})
    want = {s["ticker"] for s in sigs} | {k["ticker"] for k in picks}
    by = {t: g.set_index("date").sort_index() for t, g in p[p["ticker"].isin(want)].groupby("ticker")}
    seen = set()
    for s in sigs:
        b = by.get(s["ticker"])
        s.update(measure(b, pd.Timestamp(s["date"])) if b is not None else {"status": "No prices", "sessions": 0})
        s["first_appearance"] = s["ticker"] not in seen
        seen.add(s["ticker"])
    for k in picks:
        b = by.get(k["ticker"])
        k.update(measure(b, pd.Timestamp(k["date"])) if b is not None else {"status": "No prices", "sessions": 0})

    # charts for the per-signal list (conductor 2 Dec): one series per stock, from 15 sessions before its first signal
    # to the end of its last window, with the 20/50/200-day averages; the page slices each signal's window from it
    charts = {}
    r2 = lambda v: [None if pd.isna(x) else round(float(x), 2) for x in v]
    for t, b in by.items():
        ds = [pd.Timestamp(x["date"]) for x in sigs + picks if x["ticker"] == t]
        if not ds:
            continue
        full = b.copy()
        for n in (20, 50, 200):
            full[f"s{n}"] = full["close"].rolling(n).mean()
        lo_i = max(0, full.index.searchsorted(min(ds)) - 15)
        hi_i = min(len(full), full.index.searchsorted(max(ds)) + WINDOW + 1)
        g = full.iloc[lo_i:hi_i]
        charts[t] = {"d": [str(x.date()) for x in g.index], "o": r2(g["open"]), "h": r2(g["high"]), "l": r2(g["low"]),
                     "c": r2(g["close"]), "v": [None if pd.isna(x) else int(x) for x in g["volume"]],
                     "s20": r2(g["s20"]), "s50": r2(g["s50"]), "s200": r2(g["s200"])}

    def tally(rows):
        closed = [r for r in rows if r.get("full_window")]
        up = sum(1 for r in closed if r["up_day"] is not None)
        dn = sum(1 for r in closed if r["down_day"] is not None)
        n = len(closed)
        return {"signals": len(rows), "closed": n, "open": len(rows) - n,
                "rise15_pct": None if not n else round(up / n * 100), "drop10_pct": None if not n else round(dn / n * 100),
                "early_up": sum(1 for r in rows if not r.get("full_window") and r.get("up_day") is not None),
                "early_down": sum(1 for r in rows if not r.get("full_window") and r.get("down_day") is not None)}

    by_rank = []
    for rk, L in sorted(ladder.items()):
        rows = [s for s in sigs if s["rank"] == rk]
        if not rows:
            continue
        t, t1 = tally(rows), tally([s for s in rows if s["first_appearance"]])
        by_rank.append({"rank": rk, "setup": L["setup"], "list": L["list"], "ladder_rise15": L["rise15"],
                        "ladder_drop10": L["drop10"], "all": t, "first_only": t1,
                        "verdict": verdict(rows, L["rise15"], L["drop10"], group_of(rk))})
    all_t, first_t, pick_t = tally(sigs), tally([s for s in sigs if s["first_appearance"]]), tally(picks)
    # the backtest's expectation for the closed cases (weighted by rank), so the live % has a like-for-like comparison
    closed = [s for s in sigs if s.get("full_window")]
    base = closed or sigs   # the backtest's expectation for the same mix of ranks (closed cases once any close)
    exp_up = round(sum(ladder[s["rank"]]["rise15"] for s in base) / len(base)) if base else None
    exp_dn = round(sum(ladder[s["rank"]]["drop10"] for s in base) / len(base)) if base else None
    pk_base = [k for k in picks if k.get("full_window")] or picks
    pk_up = round(sum(k["rise15"] or 0 for k in pk_base) / len(pk_base)) if pk_base else None
    pk_dn = round(sum(k["drop10"] or 0 for k in pk_base) / len(pk_base)) if pk_base else None
    v_all = verdict(sigs, exp_up, exp_dn)
    v_pick = verdict(picks, pk_up, pk_dn)
    first_close = min((pd.Timestamp(s["date"]) for s in sigs), default=None)
    sess = sorted(p["date"].unique())
    last = pd.Timestamp(sess[-1])
    if all_t["closed"] >= MIN_CLOSED:
        head = (f"{v_all['word']}: after {all_t['closed']} closed signals, set-ups reached +15% {all_t['rise15_pct']}% of the time "
                f"against {exp_up}% in the backtest, and fell 10% {all_t['drop10_pct']}% of the time against {exp_dn}%. ")
    elif all_t["closed"]:
        head = (f"Too early to tell: only {all_t['closed']} signals have finished their 20 sessions (at least {MIN_CLOSED} needed). ")
    else:
        # when the first 20-session window closes: the 20th session after the first signal's entry day
        n_done = max((s.get("sessions") or 0) for s in sigs)
        left = WINDOW - n_done
        eta = (last + pd.offsets.BDay(left)).date() if left > 0 else last.date()
        head = (f"No signal has finished its 20-session window yet: the first, from the {first_close:%d %b} scan, closes around "
                f"{eta:%d %b}. ")
    head += (f"Running so far: {all_t['signals']} signals from {len(files)} scans; {all_t['early_up']} have already touched +15% "
             f"and {all_t['early_down']} have already touched -10% inside their window. Samples stay small until many windows close.")
    doc = {"status": "OK", "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"), "prices_to": str(last.date()),
           "scans": [f.stem for f in files], "headline": head, "all": all_t, "first_only": first_t,
           "expected": {"rise15": exp_up, "drop10": exp_dn}, "by_rank": by_rank, "verdict_all": v_all, "verdict_picks": v_pick,
           "verdict_rule": ("Each verdict compares the live share that reached "
                            "+15% and fell 10% with the backtest's. The normal range of luck is the middle 90% of what runs of the "
                            "same number of scan days did in our own history (neighbouring days share one market, so whole runs "
                            "of days are used, not single stocks), and never narrower than the plain range for that many cases. "
                            "Fewer than 10 finished windows: too early to tell. Even in our own history about 1 stretch in 4 "
                            "fell outside this range, because markets change between periods: read a Worse or Better flag as a "
                            "reason to look, not a conclusion."),
           "picks": {**pick_t, "expected_rise15": pk_up, "expected_drop10": pk_dn, "rows": picks}, "signals": sigs, "charts": charts,
           "rules": {"window": WINDOW, "up": UP * 100, "down": DOWN * 100,
                     "entry": "the next session's open; the window is the 20 sessions starting with the entry day"},
           "note": ("A name on the scan several days running counts once per day, as in the backtest; the first-appearance "
                    "view counts each name once. The frozen odds are never changed by this record.")}
    OUT.write_text(json.dumps(doc, separators=(",", ":"), default=str), encoding="utf-8")
    try:  # the page reads the record inside scan.js (no new file to publish)
        sc = json.loads(SCAN.read_text(encoding="utf-8"))
        sc["track"] = doc
        SCAN.write_text(json.dumps(sc, indent=1), encoding="utf-8")
        body = json.dumps(sc, separators=(",", ":"))
        (AQ / "dist" / "scan.js").write_text("window.AQE_SCAN=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print(f"track record: written, but not folded into scan.json ({type(exc).__name__}: {exc})", file=sys.stderr)
    return doc


if __name__ == "__main__":
    d = run()
    print(f"track record: {d['headline']}")
