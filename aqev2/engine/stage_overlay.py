"""Stage overlay for "Where the money is" (PM 30 Nov 2026: stages are an overlay on the money tabs, not a tab).

One stage rule for all of AQEv2: `aqev2/market_v2.py` (weekly close against the 30-week average, completed Friday
weeks, a change needs two weeks in a row). This module only applies it:

  group funds   the fund's own stage and weeks in it
  themes        the stage of the theme's equal-weight index (same index the theme engine ranks), plus the share of
                its members in a rising trend (stage 2) and in a falling trend (stage 4)
  leader rows   each stock's stage, weeks in it, and the eight trend-template checks (the rule in
                `aqev2/sector_query.py::trend_checks`, with 12-month strength ranked across the AQEv2 stock list)

Pure over the daily panel. Never raises: anything it cannot read is None with a reason, never a guessed stage.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

AQ = Path(__file__).resolve().parents[1]


def _mv():
    import market_v2 as MV  # aqev2/market_v2.py (aqev2/ is on sys.path in build.py)
    return MV


def _trend_checks():
    """sector_query.trend_checks, loaded by file so its own `import engine` (chart_scans) cannot clash with this
    package. Returns None if it cannot be loaded; the template column then shows as not read."""
    try:
        spec = importlib.util.spec_from_file_location("aqev2_sector_query_tt", AQ / "sector_query.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.trend_checks
    except Exception:  # noqa: BLE001
        return None


def _frames(panel: pd.DataFrame, tickers) -> dict[str, pd.DataFrame]:
    want = set(tickers)
    sub = panel[panel["ticker"].isin(want)][["date", "ticker", "open", "high", "low", "close", "volume"]].copy()
    sub["date"] = pd.to_datetime(sub["date"])
    return {t: d.set_index("date").sort_index().drop(columns="ticker").astype(float) for t, d in sub.groupby("ticker", sort=False)}


def _stage(MV, df) -> dict:
    try:
        st = MV.stage(df)
    except Exception as exc:  # noqa: BLE001
        return {"stage": None, "stage_name": None, "weeks_in_stage": None, "stage_reason": f"{type(exc).__name__}: {exc}"}
    if st.get("status") != "OK":
        return {"stage": None, "stage_name": None, "weeks_in_stage": None, "stage_reason": st.get("reason")}
    return {"stage": st["stage"], "stage_name": st["stage_name"], "weeks_in_stage": st["weeks_in_stage"],
            "stage_changing": bool(st.get("change_in_progress"))}


def _strength_now(panel: pd.DataFrame) -> pd.Series:
    """12-month weighted strength percentile (40% last quarter, 20% each earlier quarter) across the AQEv2 stock
    list on the latest date: the same formula as chart_scans/engine.py::strength_panels."""
    try:
        uni = set(json.loads((AQ / "data" / "universe.json").read_text(encoding="utf-8")).get("tickers") or {})
    except Exception:  # noqa: BLE001
        return pd.Series(dtype=float)
    w = panel[panel["ticker"].isin(uni)].pivot(index="date", columns="ticker", values="close").sort_index().tail(260)
    if len(w) < 253:
        return pd.Series(dtype=float)
    r = lambda n: w.iloc[-1] / w.iloc[-1 - n] - 1  # noqa: E731
    score = 0.4 * r(63) + 0.2 * r(126) + 0.2 * r(189) + 0.2 * r(252)
    return score.rank(pct=True) * 100


def _groups(panel: pd.DataFrame, tickers) -> dict[str, dict]:
    """{fund ticker: {stage, stage_name, weeks_in_stage, stage_changing | stage_reason}}"""
    MV = _mv()
    fr = _frames(panel, tickers)
    return {t: (_stage(MV, fr[t]) if t in fr else {"stage": None, "stage_name": None, "weeks_in_stage": None,
                                                     "stage_reason": "no prices in the AQEv2 price file"}) for t in tickers}


def _stocks(panel: pd.DataFrame, tickers) -> dict[str, dict]:
    """{ticker: stage fields + tt_n (checks passed of 8), tt_pass, tt_miss}"""
    MV, tc = _mv(), _trend_checks()
    fr = _frames(panel, tickers)
    rs = _strength_now(panel)
    out = {}
    for t in tickers:
        df = fr.get(t)
        if df is None or df.empty:
            out[t] = {"stage": None, "stage_name": None, "weeks_in_stage": None, "stage_reason": "no prices",
                      "tt_n": None, "tt_pass": None, "tt_miss": None}
            continue
        row = _stage(MV, df)
        if tc is None:
            row.update(tt_n=None, tt_pass=None, tt_miss=["trend-template rule could not be loaded"])
        elif t not in rs.index or not np.isfinite(rs.get(t, np.nan)):
            row.update(tt_n=None, tt_pass=None, tt_miss=["not on the AQEv2 stock list, so no 12-month strength rank"])
        else:
            n, ok, miss = tc(df["close"].to_numpy(float), df["low"].to_numpy(float), df["high"].to_numpy(float), float(rs[t]))
            row.update(tt_n=n, tt_pass=bool(ok) if n is not None else None, tt_miss=miss)
        out[t] = row
    return out


def _themes(panel: pd.DataFrame, baskets: list[dict], member_rows: dict[str, dict]) -> None:
    """Adds to each basket (in place): stage of its equal-weight index, and the share of members read in stage 2 /
    stage 4 (`stage2_pct`, `stage4_pct`, `stage_n` = members with a stage read)."""
    MV = _mv()
    from . import themes as T
    p = panel[["date", "ticker", "close"]].copy()
    p["date"] = pd.to_datetime(p["date"])
    piv = p.pivot_table(index="date", columns="ticker", values="close").sort_index()
    for b in baskets:
        s = T._index(piv, b.get("members") or [])
        b.update(_stage(MV, pd.DataFrame({"close": s})) if not s.empty else
                 {"stage": None, "stage_name": None, "weeks_in_stage": None, "stage_reason": "index not built"})
        st = [member_rows[m]["stage"] for m in b.get("members") or [] if (member_rows.get(m) or {}).get("stage")]
        n = len(st)
        b["stage_n"] = n
        b["stage2_pct"] = round(100 * sum(1 for x in st if x == 2) / n) if n else None
        b["stage4_pct"] = round(100 * sum(1 for x in st if x == 4) / n) if n else None


# ---------------------------------------------------------------- public: never raise (a build must not fail on the overlay)
def _none(reason):
    return {"stage": None, "stage_name": None, "weeks_in_stage": None, "stage_reason": reason}


def groups(panel, tickers) -> dict[str, dict]:
    try:
        return _groups(panel, tickers)
    except Exception as exc:  # noqa: BLE001
        return {t: _none(f"stage overlay failed: {type(exc).__name__}: {exc}") for t in tickers}


def stocks(panel, tickers) -> dict[str, dict]:
    try:
        return _stocks(panel, tickers)
    except Exception as exc:  # noqa: BLE001
        why = f"stage overlay failed: {type(exc).__name__}: {exc}"
        return {t: {**_none(why), "tt_n": None, "tt_pass": None, "tt_miss": [why]} for t in tickers}


def themes(panel, baskets, member_rows) -> None:
    try:
        _themes(panel, baskets, member_rows)
    except Exception as exc:  # noqa: BLE001
        for b in baskets:
            b.update(_none(f"stage overlay failed: {type(exc).__name__}: {exc}"), stage2_pct=None, stage4_pct=None, stage_n=None)
