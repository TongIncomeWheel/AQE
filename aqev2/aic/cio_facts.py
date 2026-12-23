"""CIO facts for the AIC write-up (PM, 23 Dec 2026: "still don't give enough cio commentary, it's just rule reading").

Code counts, the Chair writes. For each ADVANCE name this works out what the voices never say, so the CIO view can be about
the trade and not about the checklists:
  business   what the company is and how fast it grows (last reported quarter; a business fact, never news or an earnings date)
  payoff     buy level, stop, the risk between them, the room to the old high in multiples of that risk
  overlap    how it moves with the market and with every name already held (60 sessions of daily moves, by rank so that one day cannot fake it), and with the other picks
  record     what every earlier ADVANCE name has done since its committee close, beside the S&P 500 over the same days

    python aqev2/aic/run.py facts <date>    -> runs/<date>/cio_facts.json

The Chair may set the levels it argues from in runs/<date>/cio_levels.json: {"GCT": {"buy": 69.31, "stop": 65.65}}. Every figure must
already be printed in the packet. A missing source is LOUD: status + reason, and the part is null.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PANEL = ROOT / "data" / "panel_daily.parquet"
WINDOW = 60          # sessions of daily moves behind each correlation


def _r(x, n=2):
    return None if x is None or x != x else round(float(x), n)


def default_levels(name: dict) -> dict:
    L = name.get("levels") or {}
    return {"buy": L.get("buy_trigger") or L.get("leadership_breakout_close_above"), "stop": L.get("stop") or L.get("leadership_21d_average")}


def payoff(buy, stop, close, high, day_range) -> dict | None:
    """The trade as arithmetic. Room is to the old high; none left means it would be trading in clear air."""
    if not buy or not stop or stop >= buy:
        return None
    risk = buy - stop
    room = max(0.0, (high or 0) - buy)
    return {"buy": buy, "stop": stop, "risk_pct": _r(risk / buy * 100, 1), "risk_in_daily_ranges": _r(risk / day_range, 1) if day_range else None,
            "old_high": high, "room_to_high_r": _r(room / risk, 1), "clear_air": room < 0.5 * risk, "to_buy_pct": _r((buy / close - 1) * 100, 1)}


def growth(quarters: list[dict]) -> dict | None:
    """Last reported quarter against the same quarter a year before (needs five quarters)."""
    q = sorted(quarters, key=lambda x: x["date"], reverse=True)
    if len(q) < 5 or not q[4].get("revenue") or not q[0].get("revenue"):
        return None
    return {"quarter": q[0]["date"], "revenue_growth_pct": _r((q[0]["revenue"] / q[4]["revenue"] - 1) * 100, 0),
            "operating_margin_pct": _r(q[0].get("operatingIncome", 0) / q[0]["revenue"] * 100, 0)}


def record(closes, archives: list[dict], session: str) -> dict:
    """Every ADVANCE name of an earlier run, close of that run to the close of `session`."""
    rows = []
    for a in archives:
        s = str(a["session"])[:10]
        if s >= session or s not in closes.index:
            continue
        for n in a["names"]:
            t = n["ticker"]
            if n["verdict"] != "ADVANCE" or t not in closes:
                continue
            c0, c1 = closes.at[s, t], closes.at[session, t]
            if c0 != c0 or c1 != c1:
                continue
            rows.append({"session": s, "ticker": t, "votes": n["counts"]["ADVANCE"], "since_pct": _r((c1 / c0 - 1) * 100, 1),
                         "sp500_pct": _r((closes.at[session, "SPY"] / closes.at[s, "SPY"] - 1) * 100, 1),
                         "sessions": int(closes.index.get_loc(session) - closes.index.get_loc(s))})
    k = len(rows)
    return {"rows": rows, "picks": k, "up": sum(r["since_pct"] > 0 for r in rows), "beat_sp500": sum(r["since_pct"] > r["sp500_pct"] for r in rows),
            "average_pct": _r(sum(r["since_pct"] for r in rows) / k, 1) if k else None,
            "average_sp500_pct": _r(sum(r["sp500_pct"] for r in rows) / k, 1) if k else None}


def build(ses: str, packet: dict, adv: list[str], levels: dict | None = None, held: list[str] | None = None, fetch=None) -> dict:
    import pandas as pd
    why = []
    P = pd.read_parquet(PANEL, columns=["date", "ticker", "close", "high"])
    P["date"] = P["date"].astype(str).str[:10]
    if held is None:
        try:
            hb = json.loads((ROOT / "dist" / "triggers.json").read_text(encoding="utf-8")).get("held_book") or {}
            held = sorted({n["ticker"] for n in hb["names"]})
        except Exception as e:  # noqa: BLE001
            held = []
            why.append(f"held book not read ({type(e).__name__}): overlap with it is missing")
    arch = [json.loads(f.read_text(encoding="utf-8")) for f in sorted((HERE / "archive").glob("*.json"))]
    keep = set(adv) | set(held) | {"SPY", "QQQ"} | {n["ticker"] for a in arch for n in a["names"] if n["verdict"] == "ADVANCE"}
    P = P[P["ticker"].isin(keep) & (P["date"] <= ses)]
    C, H = (P.pivot_table(index="date", columns="ticker", values=v) for v in ("close", "high"))
    if ses not in C.index:
        return {"status": "MISSING", "reason": f"the price file has no {ses} session", "session": ses, "names": {}, "record": None}
    corr = C.pct_change(fill_method=None).iloc[-WINDOW:].corr(method="spearman", min_periods=40)   # ranks: one big day cannot fake an overlap
    pk = {n["ticker"]: n for n in packet["names"]}
    names = {}
    for t in adv:
        n = pk[t]
        lv = (levels or {}).get(t) or default_levels(n)
        hi = _r(H[t].iloc[-252:].max()) if t in H else None
        cr = (lambda a, b: _r(corr.at[a, b]) if a in corr and b in corr else None)
        w = {h: cr(t, h) for h in held if h != t}
        biz = None
        try:
            biz = growth(fetch("income-statement", {"symbol": t, "period": "quarter", "limit": 5}) or [])
            if biz is None:
                why.append(f"{t}: growth not known (fewer than five quarters)")
        except Exception as e:  # noqa: BLE001
            why.append(f"{t}: growth not read ({type(e).__name__})")
        names[t] = {"held": t in held, "sector": n.get("sector"), "industry": n.get("industry"), "business": biz,
                    "payoff": payoff(lv["buy"], lv["stop"], n["close"], hi, (n.get("_ind") or {}).get("atr_14d")),
                    "moves_with": {"sp500": cr(t, "SPY"), "nasdaq100": cr(t, "QQQ"), "held": w, "picks": {o: cr(t, o) for o in adv if o != t}}}
    return {"status": "PARTIAL" if why else "OK", "reason": "; ".join(why) or None, "session": ses, "window_sessions": WINDOW, "held": held,
            "names": names, "record": record(C, arch, ses)}


def fmp(path, params):
    sys.path.insert(0, str(ROOT))
    import feed
    return feed._get(path, params)
