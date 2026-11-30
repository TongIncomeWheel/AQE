"""AQEv2 -- EV Finder: a replica of a peer's weekly growth list (bear / base / bull, 3-year expected value).

    python aqev2/ev_finder.py            (repo root; no arguments)

Runs on the latest close and writes aqev2/dist/ev_finder.json plus a dated copy in
aqev2/archive/ev_finder/<price_date>_aqev2.json.

The method is Shian Pin's, as published with his 21 Nov 2026 list
(aqev2/archive/ev_finder/2026-11-21_published.json, `methodology`). Every number his write-up states is a
constant below under STATED and is never tuned. What his write-up does NOT define is ours: those live in
ASSUMPTIONS, each with a name, value and reason, ship in the output, and are the ONLY values the
calibration (aqev2/ev_calibrate.py) is allowed to move.

Readings only. No sizing, no recommendation. A missing source is LOUD: top-level status + reason, and
every check we could not run is listed in `checks_not_run`, never counted as passed.

Data: FMP only (stable API). Every raw FMP response is cached per ticker under aqev2/data/ev_cache/ so
reruns and the calibration do not refetch. SEC EDGAR full-text search is used for the going-concern and
8-K Item 4.02 checks (<= 8 requests a second, research User-Agent).
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
CACHE = DATA / "ev_cache"
DIST = HERE / "dist"
ARCHIVE = HERE / "archive" / "ev_finder"
PANEL = DATA / "panel_daily.parquet"
FMP = "https://financialmodelingprep.com/stable"
SGT = ZoneInfo("Asia/Singapore")
RATE_PER_SEC = float(os.environ.get("EV_RATE", "4.5"))
WORKERS = 8
FUND_TTL_DAYS = float(os.environ.get("EV_CACHE_DAYS", "7"))

# ------------------------------------------------------------------ STATED (his numbers, never tuned)
STATED = {
    "min_close": 5.0, "min_adv_63": 10e6, "min_mcap": 500e6, "min_history_days": 365,
    "exchanges": ("NYSE", "NASDAQ", "AMEX"),
    "routed_sectors": {"Energy", "Basic Materials", "Utilities", "Real Estate"},
    "routed_industry_prefix": ("Insurance", "Banks", "REIT"),
    "routed_industries_exact": {"Mortgage Finance", "Shell Companies"},
    "memory_storage": {"MU", "WDC", "STX", "SNDK"},
    "growth_rev_next_min": 0.10, "growth_cagr3_min": 0.12, "growth_quality_min": 40.0,
    "eps_growth_cap": 0.30, "eps_growth_rev_clip_pp": 0.05, "fade_target": 0.10,
    "exit_pe_lo": 12.0, "exit_pe_hi": 30.0, "bull_pe_vs_fwd": 1.10,
    "weights_earn": (0.25, 0.50, 0.25),
    "bear_growth_frac": 0.25, "bear_eps_cut": 0.15, "bear_eps_cut_fin": 0.30,
    "bear_pe_vs_base": 0.70, "bear_pe_vs_fwd": 0.80, "bear_pe_cap_fin": 8.0, "bear_ceiling": -0.10,
    "bear_div_share": 0.5,
    "trough_pe": {"Technology": 15, "Communication Services": 12, "Healthcare": 13, "Consumer Cyclical": 12,
                  "Consumer Defensive": 14, "Industrials": 13, "Financial Services": 8},
    "trough_pe_other": 12,
    "memory_pe_cap": 15.0,
    "rev_method_fpe_above": 100.0, "rev_method_min_growth": 0.15, "rev_dilution_min": 0.03,
    "weights_rev_profit": (0.35, 0.45, 0.20), "weights_rev_noprofit": (0.45, 0.40, 0.15),
    "rev_bear_multiple": 0.60,
    "exclude_pw_above": 0.50,
    "label_clears": 0.125, "label_marginal": 0.115, "high_bear_risk_below": -0.40,
    "rank_w_value": 50.0, "rank_w_quality": 35.0, "rank_w_downside": 15.0,
    "pen_low_conf": 5.0, "pen_stale": 5.0, "low_conf_analysts": 3,
    "top_n": 10, "per_sector_cap": 2,
    "sector_override": {"DAVE": "Financial Services", "PYPL": "Technology", "XYZ": "Technology", "FOUR": "Technology"},
    "inflation_add": 0.025,
}

# Deep cyclicals routed out (his list, mapped to FMP industry names).
DEEP_CYCLICAL_INDUSTRIES = {
    "Semiconductor Equipment & Materials", "Marine Shipping", "Airlines",
    "Auto - Manufacturers", "Auto Manufacturers", "Residential Construction",
    "Building Materials", "Agricultural - Machinery", "Agricultural Machinery",
    "Farm & Heavy Construction Machinery", "Lumber & Wood Production", "Paper, Lumber & Forest Products",
    "Paper & Paper Products", "Forest Products",
    "Oil & Gas Exploration & Production", "Oil & Gas Integrated", "Oil & Gas Midstream",
    "Oil & Gas Refining & Marketing", "Oil & Gas Equipment & Services", "Oil & Gas Drilling",
    "Oil & Gas Energy",
}

# ------------------------------------------------------------------ ASSUMPTIONS (ours; the only tunables)
# Values below are the calibrated finals (aqev2/ev_calibrate.py, as of 20 Nov 2026 vs his 447 names).
ASSUMPTIONS = {
    # (a) growth quality = growth score blended with a fundamentals score, 0-100
    "gq_w_growth": 0.60,            # share of growth score in growth quality (rest = fundamentals score)
    "gq_growth_full": 0.30,         # revenue growth (next FY / 3y CAGR) that scores 100
    "gq_w_next": 0.45, "gq_w_cagr": 0.30, "gq_w_consist": 0.25,
    "gq_w_piotroski": 0.40, "gq_w_altman": 0.30, "gq_w_margin": 0.30,
    # (b) bull case
    "bull_growth_add": 0.0,         # bull growth = base growth + this (still under the 30% cap)
    # (c) fade + faded growth -> exit P/E
    "fade_keep": 0.285,             # each later year keeps this share of the gap above 10%
    "pe_at_10pct": 18.0,            # exit P/E when faded growth is 10%
    "pe_per_pp": 1.0,               # exit P/E points per percentage point of faded growth above 10%
    # (d) memory / storage mid-cycle
    "memory_mid_margin": 0.20,      # mid-cycle net margin on consensus revenue
    # (e) revenue method
    "evs_at_10pct": 3.0,            # exit EV/sales at 10% faded revenue growth
    "evs_per_pp": 0.35,             # EV/sales points per pp of faded growth above 10%
    "evs_hi": 15.0,                 # exit EV/sales ceiling
    "evs_noprofit_haircut": 0.70,   # exit multiple x this when no consensus year shows a profit
    "rev_bull_multiple": 1.10,      # bull exit EV/sales vs base
    # (f) leverage / interest-coverage hard filter
    "lev_max_netdebt_ebitda": 5.0, "lev_min_int_cover": 1.5, "lev_min_runway_years": 1.0,
    # rank-score scaling (his weights, our scale)
    "value_lo": -0.10, "value_hi": 0.30, "down_lo": -0.90, "down_hi": -0.10,
}

ASSUMPTION_WHY = {
    "gq_w_growth": "(a) Growth quality = this share of a growth score + the rest from a fundamentals score; his write-up names both scores but not their make-up.",
    "gq_growth_full": "(a) Revenue growth (next FY consensus, or 3y CAGR) that earns a full 100 in the growth score; linear from 0.",
    "gq_w_next": "(a) Growth score weight on next-FY consensus revenue growth.",
    "gq_w_cagr": "(a) Growth score weight on 3-year revenue CAGR (FMP annual statements).",
    "gq_w_consist": "(a) Growth score weight on consistency: years of revenue growth out of the last 3.",
    "gq_w_piotroski": "(a) Fundamentals score weight on Piotroski F (0-9, FMP financial-scores).",
    "gq_w_altman": "(a) Fundamentals score weight on Altman Z (1.8 scores 0, 3.0 scores 100).",
    "gq_w_margin": "(a) Fundamentals score weight on latest annual operating margin (-10% scores 0, +30% scores 100).",
    "bull_growth_add": "(b) Bull growth = base growth + this, still capped at 30% and clipped to revenue + 5pp; bull P/E = band P/E of bull faded growth, capped at 1.10x forward P/E (stated).",
    "fade_keep": "(c) Fade: year 1 = base growth; each later year keeps this share of the gap above 10% (growth under 10% does not fade up). Fitted to his 13 capped names printing 14.1% / -26.1%.",
    "pe_at_10pct": "(c) Exit P/E from faded growth (year-4 growth): this at 10%, clipped to his 12x-30x band, then capped at forward P/E (base).",
    "pe_per_pp": "(c) Exit P/E points added per percentage point of faded growth above 10%.",
    "memory_mid_margin": "(d) Memory/storage (MU, WDC, STX, SNDK): exit earnings capped at this net margin on the mean consensus revenue of the current and next two fiscal years.",
    "evs_at_10pct": "(e) Revenue method: exit EV/sales at 10% faded revenue growth; never above today's forward EV/sales in the base case.",
    "evs_per_pp": "(e) Revenue method: exit EV/sales points per pp of faded growth above 10%.",
    "evs_hi": "(e) Revenue method: exit EV/sales ceiling.",
    "evs_noprofit_haircut": "(e) 'Path to profit' = any consensus year (current to +3) with positive EPS. Without one, exit EV/sales x this.",
    "rev_bull_multiple": "(e) Revenue-method bull exit EV/sales vs base (bull growth as (b)).",
    "lev_max_netdebt_ebitda": "(f) Leverage fail: net debt / EBITDA above this AND EBIT interest cover below lev_min_int_cover (non-financials).",
    "lev_min_int_cover": "(f) Interest-cover floor used with the leverage test above.",
    "lev_min_runway_years": "(f) EBITDA-negative names with net debt fail if cash covers less than this many years of operating loss.",
    "value_lo": "Rank score: value points scale linearly from this prob-weighted 3y return (0) ...",
    "value_hi": "... to this (full 50).",
    "down_lo": "Rank score: downside points scale linearly from this bear 3y total (0) ...",
    "down_hi": "... to this (full 15; -10% is the bear ceiling).",
}


# ------------------------------------------------------------------ FMP access + cache
class _Rate:
    def __init__(self, per_sec):
        self.gap, self.next, self.lock = 1.0 / per_sec, 0.0, threading.Lock()

    def wait(self):
        with self.lock:
            now = time.monotonic()
            t = max(now, self.next)
            self.next = t + self.gap
        time.sleep(max(0.0, t - now))


RATE = _Rate(RATE_PER_SEC)
S = requests.Session()
S.headers.update({"apikey": os.environ.get("FMP_API_KEY") or "proxy-injected", "User-Agent": "aqev2-ev-finder"})
CALLS = {"n": 0, "cache": 0}
OFFLINE = {"on": False}


def _get(path, params, tries=5):
    if OFFLINE["on"]:
        raise RuntimeError("offline: not in cache")
    for i in range(tries):
        RATE.wait()
        CALLS["n"] += 1
        try:
            r = S.get(f"{FMP}/{path}", params=params, timeout=40)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 ** i)
                continue
            if r.status_code in (401, 403):
                raise RuntimeError(f"FMP refused the key ({r.status_code})")
            if r.status_code == 402:
                raise RuntimeError(f"{path}: not on this FMP plan (402)")
            r.raise_for_status()
            return r.json()
        except requests.RequestException:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)
    raise RuntimeError(f"{path}: FMP kept answering 429/5xx")


def _cpath(kind, sym):
    return CACHE / kind / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', sym)}.json"


def cached(kind, sym, path, params, ttl_days=FUND_TTL_DAYS):
    """Raw FMP response for (kind, sym), from cache when younger than ttl_days."""
    p = _cpath(kind, sym)
    if p.exists():
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
            if OFFLINE["on"] or time.time() - doc["t"] < ttl_days * 86400:
                CALLS["cache"] += 1
                return doc["d"]
        except Exception:  # noqa: BLE001
            pass
    d = _get(path, params)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"t": time.time(), "d": d}), encoding="utf-8")
    return d


_PANEL = {"df": None, "tried": False}


def _panel_rows(sym):
    if not _PANEL["tried"]:
        _PANEL["tried"] = True
        try:
            import pandas as pd
            df = pd.read_parquet(PANEL, columns=["date", "ticker", "close", "volume"])
            df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
            _PANEL["df"] = {t: g[["date", "close", "volume"]].values.tolist() for t, g in df.groupby("ticker")}
        except Exception:  # noqa: BLE001
            _PANEL["df"] = {}
    return (_PANEL["df"] or {}).get(sym)


def prices(sym, need_date: str):
    """[[date, close, volume], ...] ascending, covering ~420 days back to need_date or later."""
    start = (date.fromisoformat(need_date) - timedelta(days=420)).isoformat()
    p = _cpath("price", sym)
    rows = None
    if p.exists():
        try:
            rows = json.loads(p.read_text(encoding="utf-8"))["d"]
        except Exception:  # noqa: BLE001
            rows = None
    if rows and rows[-1][0] >= need_date and rows[0][0] <= start:
        CALLS["cache"] += 1
        return rows
    pan = _panel_rows(sym)
    if pan and pan[-1][0] >= need_date and pan[0][0] <= start:
        rows = [r for r in pan if r[0] >= start]
    elif OFFLINE["on"]:
        if rows:
            return rows
        raise RuntimeError("offline: no prices")
    else:
        since = start
        if rows and rows[0][0] <= start:
            since = (date.fromisoformat(rows[-1][0]) - timedelta(days=7)).isoformat()
        got = _get("historical-price-eod/full", {"symbol": sym, "from": since})
        new = [[g["date"], g.get("close"), g.get("volume")] for g in (got or []) if g.get("date") and g.get("close")]
        old = {r[0]: r for r in (rows or []) if r[0] >= start}
        for r in new:
            old[r[0]] = r
        rows = [old[k] for k in sorted(old)]
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"t": time.time(), "d": rows}), encoding="utf-8")
    return rows


def pmap(fn, items, label):
    out, done, t0 = {}, 0, time.time()
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = {ex.submit(fn, it): it for it in items}
        for f in futs:
            it = futs[f]
            try:
                out[it] = f.result()
            except Exception as exc:  # noqa: BLE001
                out[it] = exc
            done += 1
            if done % 250 == 0:
                print(f"  {label}: {done}/{len(items)} ({time.time() - t0:.0f}s, {CALLS['n']} FMP calls)", flush=True)
    return out


# ------------------------------------------------------------------ EDGAR checks
EDGAR_UA = {"User-Agent": "aqev2 research (contact via repo owner)"}
EFTS = "https://efts.sec.gov/LATEST/search-index"


def _efts_all(q, forms, start, end):
    hits, frm = [], 0
    while True:
        time.sleep(0.13)
        r = requests.get(EFTS, params={"q": q, "forms": forms, "dateRange": "custom", "startdt": start,
                                       "enddt": end, "from": frm}, headers=EDGAR_UA, timeout=40)
        r.raise_for_status()
        js = r.json()
        h = js.get("hits", {}).get("hits", [])
        hits += h
        total = js.get("hits", {}).get("total", {}).get("value", 0)
        frm += len(h)
        if not h or frm >= min(total, 9900):
            break
    return hits


def edgar_flags(as_of: str):
    """{cik_int: {...}} for going-concern (latest ~13 months of 10-K) and 8-K Item 4.02 (2 years)."""
    kind = "edgar"
    p = CACHE / kind / f"flags_{as_of}.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    d = date.fromisoformat(as_of)
    gc, rs = {}, {}
    for phrase in ('"substantial doubt about its ability to continue as a going concern"',
                   '"substantial doubt about the Company\'s ability to continue as a going concern"'):
        for h in _efts_all(phrase, "10-K", (d - timedelta(days=395)).isoformat(), as_of):
            s = h["_source"]
            for c in s.get("ciks") or []:
                gc.setdefault(str(int(c)), s.get("file_date"))
    for h in _efts_all('"Item 4.02"', "8-K", (d - timedelta(days=730)).isoformat(), as_of):
        s = h["_source"]
        if "4.02" in (s.get("items") or []):
            for c in s.get("ciks") or []:
                rs.setdefault(str(int(c)), s.get("file_date"))
    r = requests.get("https://www.sec.gov/files/company_tickers.json", headers=EDGAR_UA, timeout=40)
    r.raise_for_status()
    tick = {v["ticker"].upper(): str(v["cik_str"]) for v in r.json().values()}
    out = {"going_concern": gc, "restatement": rs, "tickers": tick}
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out), encoding="utf-8")
    return out


# ------------------------------------------------------------------ helpers
def _f(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def _clip(x, lo, hi):
    return max(lo, min(hi, x))


def _lin(x, lo, hi):
    return _clip((x - lo) / (hi - lo), 0.0, 1.0) if hi != lo else 0.0


PLAIN = re.compile(r"^[A-Z]+$")
FUNDISH = re.compile(r"\b(Fund|ETF|ETN|Trust Units|Acquisition Corp|Acquisition Corporation)\b", re.I)


def is_financial(sector):
    return sector == "Financial Services"


# FMP's industries are coarser than the Yahoo ones his routing names; these ticker sets carry the Yahoo split.
SEMI_EQUIPMENT = {"AMAT", "LRCX", "KLAC", "ASML", "TER", "ENTG", "MKSI", "ONTO", "CAMT", "NVMI", "KLIC", "FORM",
                  "ACLS", "UCTT", "ICHR", "PLAB", "VECO", "ACMR", "COHU", "AEHR", "AXTI", "BRKS"}
HEAVY_MACHINERY = {"CAT", "DE", "AGCO", "CNH", "CNHI", "LNN", "OSK", "REVG", "PCAR", "TEX", "ALG", "MTW", "ASTE",
                   "HY", "WNC", "TITN"}
AIRLINES = {"ALGT", "CPA", "SKYW", "ULCC", "RYAAY", "AERO", "LTM", "CEA", "GOL", "SNCY", "AZUL", "MESA", "VLRS",
            "ALK", "LUV", "DAL", "UAL", "AAL", "JBLU"}
BUILDING_MATERIALS = {"VMC", "MLM", "CRH", "EXP", "JHX", "KNF", "USLM", "CX", "SUM", "TTAM", "LOMA", "AMRZ", "SMID"}
AIRLINE_NAME = re.compile(r"Airline|Air Lines|Airways", re.I)


def adj_sector(sym, sector, industry):
    """FMP sector moved to the Yahoo sector where FMP lumps differently (his sectors are Yahoo's)."""
    if industry == "Solar":
        return "Technology"
    if industry == "Construction Materials" and sym not in BUILDING_MATERIALS:
        return "Industrials"          # building products & equipment in Yahoo
    return sector


def routed_out(sym, sector, industry, name=""):
    if sym in STATED["memory_storage"]:
        return None
    ind = industry or ""
    if sector in STATED["routed_sectors"]:
        return f"sector {sector}"
    if any(ind.startswith(p) for p in STATED["routed_industry_prefix"]):
        return f"industry {ind}"
    if ind in STATED["routed_industries_exact"] or ind == "Financial - Mortgages":
        return f"industry {ind}"
    if ind in DEEP_CYCLICAL_INDUSTRIES or ind.startswith("Oil & Gas") or sym in SEMI_EQUIPMENT \
            or sym in HEAVY_MACHINERY or sym in AIRLINES or sym in BUILDING_MATERIALS \
            or (ind.startswith("Airlines") and AIRLINE_NAME.search(name or "")):
        return f"deep cyclical ({ind})"
    return None


# ------------------------------------------------------------------ per-name fundamentals view (as of a date)
def _fy_rows(est, is_rows):
    """Estimates sorted by FY end; current FY = first estimate year after the last reported annual."""
    rows = sorted([e for e in (est or []) if e.get("date")], key=lambda e: e["date"])
    last_rep = is_rows[0]["date"] if is_rows else None
    fut = [e for e in rows if last_rep is None or e["date"] > last_rep]
    return rows, fut


def growth_inputs(sym, as_of, est, inc):
    inc = [r for r in (inc or []) if (r.get("filingDate") or r.get("date") or "") <= as_of]
    inc.sort(key=lambda r: r["date"], reverse=True)
    rows, fut = _fy_rows(est, inc)
    g = {"inc": inc, "fut": fut}
    revs = [_f(r.get("revenue")) for r in inc]
    g["rev_ttm"] = revs[0] if revs else None
    g["currency"] = inc[0].get("reportedCurrency") if inc else None
    if len(revs) >= 4 and revs[3] and revs[3] > 0 and revs[0] and revs[0] > 0:
        g["cagr3"] = (revs[0] / revs[3]) ** (1 / 3) - 1
    else:
        g["cagr3"] = None
    ups = [1 for a, b in zip(revs[:3], revs[1:4]) if a is not None and b is not None and a > b]
    g["up_years"] = len(ups) if len(revs) >= 4 else (len(ups) if len(revs) >= 2 else None)
    g["n_up_den"] = min(3, max(0, len(revs) - 1))
    cur = fut[0] if len(fut) >= 1 else None
    nxt = fut[1] if len(fut) >= 2 else None
    g["cur"], g["nxt"] = cur, nxt
    if cur and nxt and _f(cur.get("revenueAvg")) and _f(cur["revenueAvg"]) > 0 and _f(nxt.get("revenueAvg")):
        g["rev_next_g"] = _f(nxt["revenueAvg"]) / _f(cur["revenueAvg"]) - 1
    else:
        g["rev_next_g"] = None
    return g


def growth_quality(g, scores, A):
    full = A["gq_growth_full"]
    parts = []
    if g.get("rev_next_g") is not None:
        parts.append((A["gq_w_next"], 100 * _lin(g["rev_next_g"], 0, full)))
    if g.get("cagr3") is not None:
        parts.append((A["gq_w_cagr"], 100 * _lin(g["cagr3"], 0, full)))
    if g.get("up_years") is not None and g.get("n_up_den"):
        parts.append((A["gq_w_consist"], 100 * g["up_years"] / g["n_up_den"]))
    gs = sum(w * v for w, v in parts) / sum(w for w, _ in parts) if parts else None
    fparts = []
    sc = scores[0] if isinstance(scores, list) and scores else {}
    pio, alt = _f(sc.get("piotroskiScore")), _f(sc.get("altmanZScore"))
    if pio is not None:
        fparts.append((A["gq_w_piotroski"], 100 * pio / 9))
    if alt is not None:
        fparts.append((A["gq_w_altman"], 100 * _lin(alt, 1.8, 3.0)))
    inc = g.get("inc") or []
    if inc and _f(inc[0].get("revenue")) and _f(inc[0].get("operatingIncome")) is not None:
        om = _f(inc[0]["operatingIncome"]) / _f(inc[0]["revenue"])
        fparts.append((A["gq_w_margin"], 100 * _lin(om, -0.10, 0.30)))
    fs = sum(w * v for w, v in fparts) / sum(w for w, _ in fparts) if fparts else None
    if gs is None and fs is None:
        return None, None, None
    if gs is None:
        return fs, None, fs
    if fs is None:
        return gs, gs, None
    return A["gq_w_growth"] * gs + (1 - A["gq_w_growth"]) * fs, gs, fs


def hard_filter(sym, sector, inc, bal, edg, A):
    """-> ('pass'|'partial'|'fail'|'insufficient', reason)."""
    if not inc or not bal:
        return "insufficient", "no annual income statement or balance sheet in FMP"
    partial = []
    if edg is None:
        partial.append("EDGAR checks not run")
    else:
        cik = edg["tickers"].get(sym) or (str(int(inc[0]["cik"])) if inc[0].get("cik") else None)
        if not cik:
            partial.append("no SEC CIK (EDGAR checks not run for this name)")
        else:
            cik = str(int(cik))
            if cik in edg["going_concern"]:
                return "fail", f"going-concern language in a 10-K filed {edg['going_concern'][cik]}"
            if cik in edg["restatement"]:
                return "fail", f"8-K Item 4.02 restatement filed {edg['restatement'][cik]}"
    if not is_financial(sector):
        i0, b0 = inc[0], bal[0]
        ebitda, ebit, intexp = _f(i0.get("ebitda")), _f(i0.get("ebit") or i0.get("operatingIncome")), _f(i0.get("interestExpense"))
        cash = _f(b0.get("cashAndShortTermInvestments")) or _f(b0.get("cashAndCashEquivalents")) or 0.0
        debt = _f(b0.get("totalDebt"))
        if debt is None:
            partial.append("total debt missing")
        else:
            nd = debt - cash
            if ebitda is not None and ebitda > 0:
                cover = (ebit / intexp) if (ebit is not None and intexp and intexp > 0) else None
                if nd / ebitda > A["lev_max_netdebt_ebitda"] and (cover is None or cover < A["lev_min_int_cover"]):
                    return "fail", f"net debt {nd / ebitda:.1f}x EBITDA with interest cover {'n/a' if cover is None else f'{cover:.1f}x'}"
            elif ebitda is not None and nd > 0:
                burn = -ebitda
                if burn > 0 and cash / burn < A["lev_min_runway_years"]:
                    return "fail", f"EBITDA negative, net debt, cash runway {cash / burn:.1f} years"
            elif ebitda is None:
                partial.append("EBITDA missing")
    return ("partial", "; ".join(partial)) if partial else ("pass", "")


# ------------------------------------------------------------------ valuation
def _path(g, A, n=3, add=0.0):
    """Year growths 1..n+1 (the n+1th is the faded growth that sets the exit multiple)."""
    out, gt = [], g + add
    for _ in range(n + 1):
        out.append(gt)
        if gt > STATED["fade_target"]:
            gt = STATED["fade_target"] + (gt - STATED["fade_target"]) * A["fade_keep"]
    return out


def _band_pe(gf, A):
    pe = A["pe_at_10pct"] + A["pe_per_pp"] * (gf - 0.10) * 100
    return _clip(pe, STATED["exit_pe_lo"], STATED["exit_pe_hi"])


def value_earnings(v, A):
    P, E0, E1 = v["price"], v["eps0"], v["eps1"]
    fpe = P / E1
    raw = (E1 / E0 - 1) if (E0 and E0 > 0) else v["rev_g"]
    g = min(raw, STATED["eps_growth_cap"], v["rev_g"] + STATED["eps_growth_rev_clip_pp"])
    g = max(g, 0.0)
    gb = min(g + A["bull_growth_add"], STATED["eps_growth_cap"], v["rev_g"] + STATED["eps_growth_rev_clip_pp"])
    fin = is_financial(v["sector"])
    mem = v["sym"] in STATED["memory_storage"]
    div = v.get("div3", 0.0) or 0.0
    trough = STATED["trough_pe"].get(v["sector"], STATED["trough_pe_other"])

    def gfac(path):
        return math.prod(1 + x for x in path[:3])

    pb = _path(g, A)
    pe_base = min(_band_pe(pb[3], A), fpe)
    pbu = _path(gb, A)
    pe_bull = min(_band_pe(pbu[3], A), STATED["bull_pe_vs_fwd"] * fpe)
    e_base, e_bull = E1 * gfac(pb), E1 * gfac(pbu)
    e_bear = E1 * (1 + STATED["bear_growth_frac"] * g) ** 3
    if mem and v.get("mid_eps"):
        cap = v["mid_eps"]
        e_base, e_bull, e_bear = min(e_base, cap), min(e_bull, cap), min(e_bear, cap)
        pe_base, pe_bull = min(pe_base, STATED["memory_pe_cap"]), min(pe_bull, STATED["memory_pe_cap"])
    e_bear *= 1 - (STATED["bear_eps_cut_fin"] if fin else STATED["bear_eps_cut"])
    pe_bear = min(STATED["bear_pe_vs_base"] * pe_base, trough, STATED["bear_pe_vs_fwd"] * fpe)
    if fin:
        pe_bear = min(pe_bear, STATED["bear_pe_cap_fin"])
    if mem:
        pe_bear = min(pe_bear, STATED["memory_pe_cap"])
    base = e_base * pe_base / P + div - 1
    bull = e_bull * pe_bull / P + div - 1
    bear = min(e_bear * pe_bear / P + STATED["bear_div_share"] * div - 1, STATED["bear_ceiling"])
    w = STATED["weights_earn"]
    return {"method": "Earnings (mid-cycle cap)" if mem else "Earnings", "base": base, "bull": bull, "bear": bear,
            "weights": w, "g": g, "fwd_pe": fpe, "exit_pe": pe_base, "equity_ok": True}


def value_revenue(v, A):
    P, S1 = v["price"], v["rev1"]
    shares = v["mcap"] / P
    nd = v["net_debt"]
    ev = v["mcap"] + nd
    m0 = ev / S1
    g = max(v["rev_g"], 0.0)
    dil = max(STATED["rev_dilution_min"], v.get("dil_hist") or 0.0)
    sh3 = shares * (1 + dil) ** 3

    def mband(gf):
        m = A["evs_at_10pct"] + A["evs_per_pp"] * (gf - 0.10) * 100
        m = _clip(m, 0.5, A["evs_hi"])
        return m if v["profit_path"] else m * A["evs_noprofit_haircut"]

    pb = _path(g, A)
    pbu = _path(g + A["bull_growth_add"], A)
    s_base = S1 * math.prod(1 + x for x in pb[:3])
    s_bull = S1 * math.prod(1 + x for x in pbu[:3])
    s_bear = S1 * (1 + STATED["bear_growth_frac"] * g) ** 3
    m_base = min(mband(pb[3]), m0)
    m_bull = min(mband(pbu[3]) * A["rev_bull_multiple"], m0 * A["rev_bull_multiple"])
    m_bear = STATED["rev_bear_multiple"] * m_base
    eq = {k: s * m - nd for k, s, m in (("base", s_base, m_base), ("bull", s_bull, m_bull), ("bear", s_bear, m_bear))}
    ok = all(x > 0 for x in eq.values())
    px = {k: (e / sh3 if e > 0 else 0.0) for k, e in eq.items()}
    base, bull = px["base"] / P - 1, px["bull"] / P - 1
    bear = min(px["bear"] / P - 1, STATED["bear_ceiling"])
    w = STATED["weights_rev_profit"] if v["profit_path"] else STATED["weights_rev_noprofit"]
    return {"method": "Revenue", "base": base, "bull": bull, "bear": bear, "weights": w, "g": g,
            "fwd_evs": m0, "exit_evs": m_base, "equity_ok": ok}


def label_of(pw, bear):
    lab = "CLEARS" if pw >= STATED["label_clears"] else ("MARGINAL" if pw >= STATED["label_marginal"] else "BELOW HURDLE")
    hb = bear < STATED["high_bear_risk_below"]
    return (lab + " + HIGH BEAR RISK") if hb else lab, hb


# ------------------------------------------------------------------ data gathering
def screener():
    rows = []
    for ex in STATED["exchanges"]:
        got = cached("screener", f"{ex}_{date.today().isoformat()}", "company-screener",
                     {"marketCapMoreThan": 300_000_000, "isEtf": "false", "isFund": "false", "exchange": ex,
                      "limit": 10000}, ttl_days=1)
        if not isinstance(got, list) or not got:
            raise RuntimeError(f"FMP screener returned nothing for {ex}")
        rows += got
    out = {}
    for x in rows:
        sym = str(x.get("symbol") or "").strip().upper()
        if not sym or x.get("isEtf") or x.get("isFund"):
            continue
        out[sym] = x
    return out


def latest_session():
    rows = cached("spy_latest", date.today().isoformat(), "historical-price-eod/full",
                  {"symbol": "SPY", "from": (date.today() - timedelta(days=10)).isoformat()}, ttl_days=0.25)
    return max(r["date"] for r in rows)


def gather(as_of: str):
    """Pull (or read from cache) everything the model needs. -> (records, funnel, notes)."""
    notes, checks_not_run = [], []
    scr = screener()
    cands = {}
    drop = {"not plain letters": 0, "fund / SPAC-like name": 0}
    for sym, x in scr.items():
        if not PLAIN.match(sym):
            drop["not plain letters"] += 1
            continue
        if FUNDISH.search(x.get("companyName") or "") or (x.get("industry") == "Shell Companies"):
            drop["fund / SPAC-like name"] += 1
            continue
        if (_f(x.get("price")) or 0) < STATED["min_close"] * 0.5:
            continue
        cands[sym] = x
    print(f"  screener: {len(scr)} names, {len(cands)} candidates after symbol/fund screen", flush=True)
    px = pmap(lambda s: prices(s, as_of), sorted(cands), "prices")
    uni, uwhy = {}, {}
    ufail = {"close < $5": 0, "63-session $ volume < $10m": 0, "market cap < $500m": 0,
                      "< 1 year of history": 0, "no price data": 0}
    for sym, x in cands.items():
        rows = px.get(sym)
        if isinstance(rows, Exception) or not rows:
            ufail["no price data"] += 1
            uwhy[sym] = "no price data"
            continue
        rows = [r for r in rows if r[0] <= as_of and r[1]]
        if not rows or rows[-1][0] < (date.fromisoformat(as_of) - timedelta(days=7)).isoformat():
            ufail["no price data"] += 1
            uwhy[sym] = "no recent price"
            continue
        close = float(rows[-1][1])
        if close < STATED["min_close"]:
            ufail["close < $5"] += 1
            uwhy[sym] = f"close {close:.2f} < $5"
            continue
        last63 = rows[-63:]
        adv = sum(float(r[1]) * float(r[2] or 0) for r in last63) / max(1, len(last63))
        if len(last63) < 63 or adv < STATED["min_adv_63"]:
            ufail["63-session $ volume < $10m"] += 1
            uwhy[sym] = f"63-session $ volume {adv / 1e6:.1f}m < $10m"
            continue
        now_px = _f(x.get("price")) or close
        mcap = (_f(x.get("marketCap")) or 0) * (close / now_px if now_px else 1)
        if mcap < STATED["min_mcap"]:
            ufail["market cap < $500m"] += 1
            uwhy[sym] = f"market cap {mcap / 1e6:.0f}m < $500m"
            continue
        if rows[0][0] > (date.fromisoformat(as_of) - timedelta(days=STATED["min_history_days"])).isoformat():
            ufail["< 1 year of history"] += 1
            uwhy[sym] = "< 1 year of history"
            continue
        uni[sym] = {"sym": sym, "name": x.get("companyName"), "sector": x.get("sector"), "industry": x.get("industry"),
                    "country": x.get("country"), "price": close, "mcap": mcap, "adv63": adv}
    print(f"  liquidity/size: {len(uni)} names", flush=True)

    def fund1(sym):
        inc = cached("income", sym, "income-statement", {"symbol": sym, "period": "annual", "limit": 5})
        bal = cached("balance", sym, "balance-sheet-statement", {"symbol": sym, "period": "annual", "limit": 2})
        return inc, bal

    f1 = pmap(fund1, sorted(uni), "statements")
    try:
        edg = edgar_flags(as_of)
        notes.append(f"EDGAR: {len(edg['going_concern'])} filers with going-concern language (10-K, ~13 months), "
                     f"{len(edg['restatement'])} with an 8-K Item 4.02 (2 years).")
    except Exception as exc:  # noqa: BLE001
        edg = None
        checks_not_run.append({"check": "Going-concern language (latest 10-K) and 8-K Item 4.02 restatements",
                               "why": f"SEC EDGAR full-text search failed: {exc}. Names are marked 'passed with partial data', never 'passed'."})
    return scr, cands, drop, ufail, uni, f1, edg, notes, checks_not_run, uwhy


def fund2(sym):
    est = cached("estimates", sym, "analyst-estimates", {"symbol": sym, "period": "annual", "limit": 10})
    sc = cached("scores", sym, "financial-scores", {"symbol": sym})
    return est, sc


def fund3(sym):
    return cached("ratios_ttm", sym, "ratios-ttm", {"symbol": sym})


# ------------------------------------------------------------------ the model (pure, given gathered data)
def model(as_of, uni, f1, f2, f3, edg, A=None):
    A = {**ASSUMPTIONS, **(A or {})}
    funnel = {"universe": 0, "passed_filters": 0, "after_routing": 0, "growth_pass": 0, "valued": 0,
              "excluded": {}, "ranked": 0}
    hf_counts = {"pass": 0, "partial": 0, "fail": 0, "insufficient": 0}
    fails, routed_counts, recs, excl, stage = {}, {}, [], [], {}
    for sym, u in uni.items():
        u = {**u, "sector": adj_sector(sym, u["sector"], u["industry"])}
        got = f1.get(sym)
        if isinstance(got, Exception) or got is None:
            inc, bal = [], []
        else:
            inc, bal = got
        inc = [r for r in (inc or []) if (r.get("filingDate") or r.get("date") or "") <= as_of]
        bal = [r for r in (bal or []) if (r.get("filingDate") or r.get("date") or "") <= as_of]
        inc.sort(key=lambda r: r["date"], reverse=True)
        bal.sort(key=lambda r: r["date"], reverse=True)
        if not inc or not (_f(inc[0].get("revenue")) or 0) > 0:
            stage[sym] = "universe: no trailing revenue > 0 in FMP statements"
            continue                                   # universe rule: trailing revenue > 0
        funnel["universe"] += 1
        st, why = hard_filter(sym, u["sector"], inc, bal, edg, A)
        hf_counts[st] += 1
        if st in ("fail", "insufficient"):
            fails[sym] = f"{st}: {why}"
            stage[sym] = f"hard filter {st}: {why}"
            continue
        funnel["passed_filters"] += 1
        r = routed_out(sym, u["sector"], u["industry"], u.get("name"))
        if r:
            key = "deep cyclical" if r.startswith("deep") else r
            routed_counts[key] = routed_counts.get(key, 0) + 1
            stage[sym] = f"routed out: {r}"
            continue
        funnel["after_routing"] += 1
        got2 = f2.get(sym)
        if got2 is None or isinstance(got2, Exception):
            excl.append((sym, "no analyst estimates (FMP)"))
            continue
        est, sc = got2
        g = growth_inputs(sym, as_of, est, inc)
        gq, gs, fs = growth_quality(g, sc, A)
        rg_ok = (g["rev_next_g"] is not None and g["rev_next_g"] >= STATED["growth_rev_next_min"]) or \
                (g["cagr3"] is not None and g["cagr3"] >= STATED["growth_cagr3_min"])
        if not (rg_ok and gq is not None and gq >= STATED["growth_quality_min"]):
            stage[sym] = (f"growth test: next-FY rev growth {g['rev_next_g'] if g['rev_next_g'] is None else round(g['rev_next_g'], 3)}, "
                          f"3y CAGR {g['cagr3'] if g['cagr3'] is None else round(g['cagr3'], 3)}, growth quality "
                          f"{gq if gq is None else round(gq, 1)}")
            continue
        funnel["growth_pass"] += 1
        recs.append((sym, u, inc, bal, est, sc, g, gq, gs, fs, st))
    rows = []
    for sym, u, inc, bal, est, sc, g, gq, gs, fs, st in recs:
        cur, nxt = g["cur"], g["nxt"]
        pens, conf = [], "normal"
        # data check: non-USD estimates
        cur_ccy = g.get("currency") or "USD"
        if cur_ccy != "USD":
            excl.append((sym, f"estimates not in US dollars (reports in {cur_ccy})"))
            continue
        if not cur or not nxt or not _f(nxt.get("revenueAvg")) or g["rev_next_g"] is None:
            excl.append((sym, "no usable current/next fiscal-year consensus"))
            continue
        rev_g = g["rev_next_g"]
        eps0, eps1 = _f(cur.get("epsAvg")), _f(nxt.get("epsAvg"))
        n_an = min(int(nxt.get("numAnalystsEps") or 0), int(nxt.get("numAnalystsRevenue") or 0)) or \
            int(nxt.get("numAnalystsRevenue") or 0)
        b0 = bal[0]
        cash = _f(b0.get("cashAndShortTermInvestments")) or _f(b0.get("cashAndCashEquivalents")) or 0.0
        nd = (_f(b0.get("totalDebt")) or 0.0) - cash
        eq_book = _f(b0.get("totalStockholdersEquity"))
        rt = f3.get(sym)
        dps = None
        if isinstance(rt, list) and rt:
            dps = _f(rt[0].get("dividendPerShareTTM"))
        v = {"sym": sym, "sector": u["sector"], "price": u["price"], "mcap": u["mcap"], "eps0": eps0, "eps1": eps1,
             "rev_g": rev_g, "rev1": _f(nxt["revenueAvg"]), "net_debt": nd,
             "div3": 3 * dps / u["price"] if dps and dps > 0 else 0.0}
        shs = [_f(r.get("weightedAverageShsOutDil")) for r in inc]
        if len(shs) >= 2 and shs[0] and shs[min(3, len(shs) - 1)]:
            k = min(3, len(shs) - 1)
            v["dil_hist"] = (shs[0] / shs[k]) ** (1 / k) - 1
        v["profit_path"] = any((_f(e.get("epsAvg")) or 0) > 0 for e in g["fut"][:4])
        if sym in STATED["memory_storage"]:
            rv = [_f(e.get("revenueAvg")) for e in g["fut"][:3] if _f(e.get("revenueAvg"))]
            sh = u["mcap"] / u["price"]
            v["mid_eps"] = A["memory_mid_margin"] * (sum(rv) / len(rv)) / sh if rv else None
        fpe = (u["price"] / eps1) if (eps1 and eps1 > 0) else None
        if fpe is None or fpe > STATED["rev_method_fpe_above"]:
            if rev_g >= STATED["rev_method_min_growth"]:
                val = value_revenue(v, A)
                if not (eps1 and eps1 > 0):
                    conf = "low"
                    pens.append({"points": -STATED["pen_low_conf"], "why": "loss-making revenue-method name"})
            elif fpe is None:
                excl.append((sym, "loss-maker with consensus revenue growth under 15%"))
                continue
            else:
                val = value_earnings(v, A)
        else:
            val = value_earnings(v, A)
        if n_an < STATED["low_conf_analysts"] and conf != "low":
            conf = "low"
            pens.append({"points": -STATED["pen_low_conf"], "why": f"fewer than 3 analysts ({n_an})"})
        wb, wm, wu = val["weights"]
        tot = wb * val["bear"] + wm * val["base"] + wu * val["bull"]
        if 1 + tot <= 0 or not val["equity_ok"] or (eq_book is not None and eq_book <= 0 and val["method"] == "Revenue"):
            excl.append((sym, "non-positive equity in a scenario"))
            continue
        pw = (1 + tot) ** (1 / 3) - 1
        if pw > STATED["exclude_pw_above"]:
            excl.append((sym, f"implausible output (expected return {pw:.0%} > 50%)"))
            continue
        lab, hb = label_of(pw, val["bear"])
        vp = STATED["rank_w_value"] * _lin(pw, A["value_lo"], A["value_hi"])
        qp = STATED["rank_w_quality"] * gq / 100
        dp = STATED["rank_w_downside"] * _lin(val["bear"], A["down_lo"], A["down_hi"])
        score = vp + qp + dp + sum(p["points"] for p in pens)
        rows.append({"ticker": sym, "name": u["name"], "sector": u["sector"], "industry": u["industry"],
                     "price": round(u["price"], 2),
                     "pw_3y_return": pw, "bear_3y_total": val["bear"], "base_3y_total": val["base"],
                     "bull_3y_total": val["bull"], "next_fy_rev_growth": rev_g, "valuation_method": val["method"],
                     "label": lab, "high_bear_risk": hb, "rank_score": score, "value_pts": vp, "quality_pts": qp,
                     "downside_pts": dp, "penalties": pens, "growth_quality": gq, "growth_score": gs,
                     "fundamentals_score": fs, "confidence": conf, "analysts": n_an,
                     "filter_status": "passed" if st == "pass" else "passed with partial data",
                     "fwd_pe": val.get("fwd_pe"), "exit_pe_base": val.get("exit_pe"),
                     "fwd_ev_sales": val.get("fwd_evs"), "exit_ev_sales_base": val.get("exit_evs"),
                     "base_growth": val["g"], "weights": list(val["weights"])})
    funnel["valued"] = len(rows) + sum(1 for _, r in excl if r.startswith(("implausible", "non-positive")))
    rows.sort(key=lambda r: (-r["rank_score"], r["ticker"]))
    cnt, slot = {}, 0
    for i, r in enumerate(rows, 1):
        r["raw_rank"] = i
        sec = STATED["sector_override"].get(r["ticker"], r["sector"])
        r["slot"] = None
        if slot < STATED["top_n"] and cnt.get(sec, 0) < STATED["per_sector_cap"]:
            cnt[sec] = cnt.get(sec, 0) + 1
            slot += 1
            r["slot"] = slot
    ex_by = {}
    for _, why in excl:
        key = re.sub(r" \(.*\)$", "", why)
        ex_by[key] = ex_by.get(key, 0) + 1
    funnel["excluded"] = ex_by
    funnel["ranked"] = len(rows)
    detail = {"hard_filter": hf_counts, "hard_filter_fails": fails, "routed": routed_counts,
              "excluded_names": dict(excl), "stage": stage}
    return rows, funnel, detail


# ------------------------------------------------------------------ reference rows
def reference(res):
    """SPY / QQQ: 1 / trailing P/E + 2.5% inflation. FMP gives no fund P/E or holdings on this plan, so the
    P/E is a PROXY: cap-weighted (sum of market caps / sum of latest-annual net income) over the 500 largest
    US-domiciled names in our scanned set (SPY) and the 100 largest Nasdaq-listed non-financials (QQQ)."""
    as_of, out = res["as_of"], []
    scr = res.get("scr") or {}
    pool = []
    for sym, u in res["uni"].items():
        got = res["f1"].get(sym)
        if isinstance(got, Exception) or not got or not got[0]:
            continue
        inc = sorted([r for r in got[0] if (r.get("filingDate") or r["date"]) <= as_of], key=lambda r: r["date"], reverse=True)
        if not inc or (inc[0].get("reportedCurrency") or "USD") != "USD":
            continue
        ni = _f(inc[0].get("netIncome"))
        if ni is None:
            continue
        x = scr.get(sym, {})
        pool.append((u["mcap"], ni, u.get("country"), (x.get("exchangeShortName") or x.get("exchange") or ""), u["sector"]))
    defs = {"SPY": ([p for p in pool if p[2] == "US"], 500, "500 largest US-domiciled names"),
            "QQQ": ([p for p in pool if p[3].upper() == "NASDAQ" and p[4] != "Financial Services"], 100,
                    "100 largest Nasdaq-listed non-financials")}
    for etf, (cands, n, what) in defs.items():
        top = sorted(cands, key=lambda p: -p[0])[:n]
        if len(top) < n * 0.9:
            out.append({"name": etf, "rate": None, "status": "UNAVAILABLE",
                        "how": f"Not available: only {len(top)} names to build the P/E proxy from."})
            continue
        pe = sum(p[0] for p in top) / sum(p[1] for p in top)
        out.append({"name": etf, "rate": 1 / pe + STATED["inflation_add"], "trailing_pe": round(pe, 2), "basis": "proxy",
                    "how": f"1 / trailing P/E of {pe:.2f} = {1 / pe:.2%}, plus 2.5% inflation. PROXY P/E: FMP gives no fund "
                           f"P/E or holdings on this plan, so it is total market cap / total latest-annual net income of the "
                           f"{what} in the scanned set, as of {as_of}."})
    try:
        r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTB3", timeout=40,
                         headers={"User-Agent": "aqev2 research"})
        r.raise_for_status()
        obs = [ln.split(",") for ln in r.text.strip().splitlines()[1:]]
        obs = [(d, float(x)) for d, x in obs if x not in (".", "") and d <= as_of]
        d, x = obs[-1]
        out.append({"name": "3-month T-bill", "rate": x / 100,
                    "how": f"FRED DTB3 (discount basis), observation {d}."})
    except Exception as exc:  # noqa: BLE001
        out.append({"name": "3-month T-bill", "rate": None, "status": "UNAVAILABLE", "how": f"FRED DTB3 not read: {exc}."})
    return out


# ------------------------------------------------------------------ run
def run(as_of=None, A=None, offline=False):
    OFFLINE["on"] = offline
    t0 = time.time()
    as_of = as_of or latest_session()
    print(f"EV Finder: price date {as_of}", flush=True)
    scr, cands, drop, ufail, uni, f1, edg, notes, cnr, uwhy = gather(as_of)
    # estimates + scores only for names past filters + routing (cheap pre-pass of the model)
    pre = [s for s, u in uni.items() if not routed_out(s, adj_sector(s, u["sector"], u["industry"]), u["industry"], u.get("name"))
           and not isinstance(f1.get(s), Exception) and f1.get(s) and f1[s][0]]
    f2 = pmap(fund2, sorted(pre), "estimates+scores")
    # ratios-ttm (dividends) only for names that could pass the growth test
    need3 = []
    for s in pre:
        got = f2.get(s)
        if isinstance(got, Exception) or not got:
            continue
        g = growth_inputs(s, as_of, got[0], f1[s][0])
        if (g["rev_next_g"] or -1) >= 0.10 or (g["cagr3"] or -1) >= 0.12:
            need3.append(s)
    f3 = pmap(fund3, sorted(need3), "ratios-ttm")
    rows, funnel, detail = model(as_of, uni, f1, f2, f3, edg, A)
    return {"as_of": as_of, "rows": rows, "funnel": funnel, "detail": detail, "notes": notes, "checks_not_run": cnr,
            "uni": uni, "f1": f1, "scr": scr, "f2": f2, "f3": f3, "edg": edg, "drop": drop, "ufail": ufail,
            "uwhy": uwhy, "cands": cands, "seconds": time.time() - t0, "calls": dict(CALLS)}


CHECKS_ALWAYS_NOT_RUN = [
    {"check": "Repair of a broken +1-year EPS row (year-ago figure vs current-year estimate > 25%)",
     "why": "FMP's annual estimates carry no year-ago column, so the test cannot be made. No EPS figure is repaired; the low-confidence penalty for repairs is never applied."},
    {"check": "Stale-data penalty (Yahoo data older than a week)",
     "why": "Not applicable as written: every FMP estimate here is pulled in the same run (or cached under 7 days). FMP gives no per-estimate date, so a stale consensus inside FMP cannot be detected."},
]


def _r(x, n=4):
    return None if x is None else round(x, n)


def to_output(res, A=None):
    A = {**ASSUMPTIONS, **(A or {})}
    rows = res["rows"]
    items = []
    for r in rows:
        items.append({
            "slot": r["slot"], "raw_rank": r["raw_rank"], "ticker": r["ticker"], "name": r["name"],
            "sector": r["sector"], "industry": r["industry"], "price": r["price"],
            "pw_3y_return": _r(r["pw_3y_return"]), "bear_3y_total": _r(r["bear_3y_total"]),
            "base_3y_total": _r(r["base_3y_total"]), "bull_3y_total": _r(r["bull_3y_total"]),
            "next_fy_rev_growth": _r(r["next_fy_rev_growth"]), "valuation_method": r["valuation_method"],
            "label": r["label"], "high_bear_risk": r["high_bear_risk"], "rank_score": _r(r["rank_score"], 2),
            "value_pts": _r(r["value_pts"], 2), "quality_pts": _r(r["quality_pts"], 2),
            "downside_pts": _r(r["downside_pts"], 2), "penalties": r["penalties"],
            "growth_quality": _r(r["growth_quality"], 1), "growth_score": _r(r["growth_score"], 1),
            "fundamentals_score": _r(r["fundamentals_score"], 1), "confidence": r["confidence"],
            "analysts": r["analysts"], "filter_status": r["filter_status"], "base_growth": _r(r["base_growth"]),
            "fwd_pe": _r(r["fwd_pe"], 2), "exit_pe_base": _r(r["exit_pe_base"], 2),
            "fwd_ev_sales": _r(r["fwd_ev_sales"], 2), "exit_ev_sales_base": _r(r["exit_ev_sales_base"], 2),
            "weights_bear_base_bull": r["weights"]})
    labels = {}
    for r in rows:
        labels[r["label"]] = labels.get(r["label"], 0) + 1
    cnr = list(res["checks_not_run"]) + CHECKS_ALWAYS_NOT_RUN
    status, reason = "OK", ""
    if res["edg"] is None:
        status, reason = "PARTIAL", "SEC EDGAR checks (going concern, restatements) did not run; see checks_not_run."
    if not rows:
        status, reason = "UNAVAILABLE", "No names were ranked: the data pull failed or every name was filtered out."
    out = {
        "status": status, "reason": reason or "Full run. Two checks in his method cannot be reproduced from FMP; see checks_not_run.",
        "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"), "price_date": res["as_of"],
        "note": "Analysis, not advice. A replica of a peer's growth screen (bear/base/bull, 3-year expected value) on FMP data. Readings only: no sizing, no recommendation.",
        "funnel": res["funnel"],
        "funnel_detail": {"symbol_screen_dropped": res["drop"], "universe_rule_fails": res["ufail"],
                          "hard_filter": res["detail"]["hard_filter"], "routed_out": res["detail"]["routed"],
                          "order": "universe -> hard filters -> sector routing -> growth tests -> valuation -> data checks -> ranked (his order)."},
        "labels": labels,
        "reference": reference(res),
        "assumptions": [{"name": k, "value": A[k], "why": ASSUMPTION_WHY.get(k, "")} for k in ASSUMPTIONS],
        "stated_rules": "Every number in his write-up (filters, caps, clips, P/E bands, troughs, weights, labels, rank weights, sector cap) is used as stated; see STATED in aqev2/ev_finder.py.",
        "checks_not_run": cnr,
        "data_notes": res["notes"] + [
            "Data source: FMP (stable API) for prices, statements, consensus, scores; his run used Yahoo Finance, so estimates and sectors can differ.",
            "Fiscal years: 'current' = the first consensus year after the last reported annual statement; 'next' = the one after (Yahoo's 0y / +1y).",
            "Forward P/E = last close / next-fiscal-year consensus EPS.",
            "Non-US-dollar estimates: any name whose statements are not reported in USD is excluded (FMP estimates carry no currency field).",
            "Dividends: 3 x trailing-12-month dividend per share (FMP ratios-ttm), full in base/bull, half in bear.",
            "Excluded counts include data checks; names excluded keep their reason in excluded_names."],
        "excluded_names": res["detail"]["excluded_names"],
        "hard_filter_fails": res["detail"]["hard_filter_fails"],
        "run_stats": {"seconds": round(res["seconds"]), "fmp_calls": res["calls"]["n"], "cache_hits": res["calls"]["cache"]},
        "items": items,
    }
    return out


def main() -> int:
    try:
        res = run()
    except Exception as exc:  # noqa: BLE001
        doc = {"status": "UNAVAILABLE", "reason": f"EV Finder run failed: {exc}",
               "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"), "items": []}
        DIST.mkdir(parents=True, exist_ok=True)
        (DIST / "ev_finder.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
        print(doc["reason"], file=sys.stderr)
        return 1
    out = to_output(res)
    DIST.mkdir(parents=True, exist_ok=True)
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    txt = json.dumps(out, indent=1)
    (DIST / "ev_finder.json").write_text(txt, encoding="utf-8")
    (ARCHIVE / f"{res['as_of']}_aqev2.json").write_text(txt, encoding="utf-8")
    f = out["funnel"]
    print(f"EV Finder {out['status']}: universe {f['universe']} -> filters {f['passed_filters']} -> routing "
          f"{f['after_routing']} -> growth {f['growth_pass']} -> valued {f['valued']} -> ranked {f['ranked']} "
          f"({out['run_stats']['seconds']}s, {out['run_stats']['fmp_calls']} FMP calls)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
