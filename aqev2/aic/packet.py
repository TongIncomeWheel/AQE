"""AIC data packet (AQEv2). One packet per session, built from v2 desk files only.

    python aqev2/aic/packet.py [YYYY-MM-DD]      (default: the session in dist/scan.json)

In scope (PM 2 Dec 2026): every Daily Scan Main + Watch name, plus every Entry Scanner stock that clears the
Set-up layer (layers.setup.ok; a Momentum breakout still forming, with no other set-up, is left out: 22 Dec 2026), plus (PM 17 Dec 2026) every name of the Leadership pass (entry_scanner.json `leadership_pass`:
the strong stocks of the short-term leading sector funds and theme baskets, daily_scan/leadership.py). Union, de-duplicated,
each name tagged with where it came from. A missing or failed Leadership pass makes the packet PARTIAL (LOUD), never FAILED.
Writes aqev2/aic/runs/<session>/packet.json (everything) and slices/<voice>.json (only that voice's fields).
Inputs (all v2): dist/scan.json, dist/entry_scanner.json, dist/sector_query.json, dist/stage_weather.json,
dist/house_view.json, dist/data.json. No v1 file. A missing input is LOUD: status + reason, names flagged.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
DIST = HERE.parent / "dist"
VOICES = ["oneil", "minervini", "livermore", "elder-lens", "seow", "raschke", "wyckoff"]
QA = "steenbarger"
STAGE = {1: "Basing", 2: "Rising trend", 3: "Topping", 4: "Falling trend"}


def load(name):
    p = DIST / name
    if not p.exists():
        return None, f"{name} is missing"
    try:
        return json.loads(p.read_text(encoding="utf-8")), None
    except Exception as e:  # noqa: BLE001
        return None, f"{name} unreadable: {e}"


# ---------- indicators, computed from the chart bars the desk already draws (100 sessions) ----------
def ema(a, n):
    k = 2 / (n + 1)
    out, v = [], None
    for x in a:
        v = x if v is None else x * k + v * (1 - k)
        out.append(v)
    return out


def r2(x, d=2):
    return None if x is None else round(float(x), d)


def sma(a, n):
    return sum(a[-n:]) / n if len(a) >= n else None


def indicators(c):
    o, h, l, cl, v = c["o"], c["h"], c["l"], c["c"], c["v"]
    n = len(cl)
    if n < 60:
        return {}
    px = cl[-1]
    out = {}
    # trend position
    for k, key in (("vs_20d_pct", "s20"), ("vs_50d_pct", "s50"), ("vs_200d_pct", "s200")):
        s = c.get(key, [None])[-1]
        out[k] = r2((px / s - 1) * 100, 1) if s else None
    out["ret_20d_pct"] = r2((px / cl[-21] - 1) * 100, 1)
    out["ret_63d_pct"] = r2((px / cl[-64] - 1) * 100, 1) if n > 64 else None
    hi20, lo20 = max(h[-21:-1]), min(l[-21:-1])          # the 20 sessions BEFORE today
    hi50, lo50 = max(h[-50:]), min(l[-50:])
    out.update(high_20d=r2(hi20), low_20d=r2(lo20), high_50d=r2(hi50), low_50d=r2(lo50), high_100d=r2(max(h)),
               pos_in_50d_range_pct=r2((px - lo50) / (hi50 - lo50) * 100, 0) if hi50 > lo50 else None,
               from_100d_high_pct=r2((px / max(h) - 1) * 100, 1),
               closed_above_20d_high=bool(px > hi20), closed_below_20d_low=bool(px < lo20))
    # ATR 14
    tr = [max(h[i] - l[i], abs(h[i] - cl[i - 1]), abs(l[i] - cl[i - 1])) for i in range(1, n)]
    atr = sum(tr[-14:]) / 14
    out["atr_14d"] = r2(atr, 3)
    out["atr_pct"] = r2(atr / px * 100, 1)
    # volume
    v50 = sum(v[-51:-1]) / 50
    out["volume_today_x"] = r2(v[-1] / v50, 1) if v50 else None
    out["volume_5d_x"] = r2(sum(v[-5:]) / 5 / v50, 1) if v50 else None
    up = sum(v[i] for i in range(n - 20, n) if cl[i] >= o[i])
    dn = sum(v[i] for i in range(n - 20, n) if cl[i] < o[i])
    out["up_down_volume_20d"] = r2(up / dn, 2) if dn else None
    # Elder impulse: 13-EMA slope + MACD-histogram slope; colour per bar, last 5
    e13 = ema(cl, 13)
    macd = [a - b for a, b in zip(ema(cl, 12), ema(cl, 26))]
    sig = ema(macd, 9)
    hist = [a - b for a, b in zip(macd, sig)]
    cols = []
    for i in range(n - 5, n):
        s_up, h_up = e13[i] > e13[i - 1], hist[i] > hist[i - 1]
        cols.append("green" if s_up and h_up else "red" if (not s_up and not h_up) else "blue")
    out["impulse_last5"] = cols
    out["ema13_rising"] = bool(e13[-1] > e13[-2])
    out["macd_hist_rising"] = bool(hist[-1] > hist[-2])
    # force index (2-day EMA of change x volume): sign and whether it just turned
    fi = ema([(cl[i] - cl[i - 1]) * v[i] for i in range(1, n)], 2)
    out["force2_positive"] = bool(fi[-1] > 0)
    out["force2_turned_up_today"] = bool(fi[-1] > 0 >= fi[-2])
    # CMF 20 (fund flow proxy)
    num = den = 0.0
    for i in range(n - 20, n):
        rng = h[i] - l[i]
        mfm = ((cl[i] - l[i]) - (h[i] - cl[i])) / rng if rng else 0
        num += mfm * v[i]
        den += v[i]
    out["cmf_20d"] = r2(num / den, 2) if den else None
    # CCI 14
    tp = [(h[i] + l[i] + cl[i]) / 3 for i in range(n)]
    m = sum(tp[-14:]) / 14
    md = sum(abs(x - m) for x in tp[-14:]) / 14
    out["cci_14d"] = r2((tp[-1] - m) / (0.015 * md), 0) if md else None
    # stochastic 14,3 (fast %K, %D = 3-bar average)
    ks = []
    for i in range(n - 3, n):
        hh, ll = max(h[i - 13:i + 1]), min(l[i - 13:i + 1])
        ks.append((cl[i] - ll) / (hh - ll) * 100 if hh > ll else 50)
    out["stoch_k_14"], out["stoch_d_3"] = r2(ks[-1], 0), r2(sum(ks) / 3, 0)
    # ADX 14 (Wilder)
    pdm = [max(h[i] - h[i - 1], 0) if (h[i] - h[i - 1]) > (l[i - 1] - l[i]) else 0 for i in range(1, n)]
    mdm = [max(l[i - 1] - l[i], 0) if (l[i - 1] - l[i]) > (h[i] - h[i - 1]) else 0 for i in range(1, n)]

    def wild(a):
        s = sum(a[:14])
        res = [s]
        for x in a[14:]:
            s = s - s / 14 + x
            res.append(s)
        return res
    t14, p14, m14 = wild(tr), wild(pdm), wild(mdm)
    dx = []
    for a, b, c2 in zip(t14, p14, m14):
        pi, mi = 100 * b / a if a else 0, 100 * c2 / a if a else 0
        dx.append(100 * abs(pi - mi) / (pi + mi) if pi + mi else 0)
    adx = sum(dx[:14]) / 14 if len(dx) >= 14 else None
    if adx is not None:
        for x in dx[14:]:
            adx = (adx * 13 + x) / 14
    out["adx_14d"] = r2(adx, 0)
    # narrow-range days (today's range the narrowest of the last 4 / 7)
    rg = [h[i] - l[i] for i in range(n)]
    out["nr4"] = bool(rg[-1] <= min(rg[-4:]))
    out["nr7"] = bool(rg[-1] <= min(rg[-7:]))
    # Wyckoff-style reads from bars: spring / upthrust vs the prior 20-day range, 20-day VWAP
    out["spring_today"] = bool(l[-1] < lo20 and cl[-1] > lo20)
    out["upthrust_today"] = bool(h[-1] > hi20 and cl[-1] < hi20)
    vw = sum(tp[i] * v[i] for i in range(n - 20, n)) / max(1, sum(v[-20:]))
    out["vwap_20d"] = r2(vw)
    out["vs_vwap_20d_pct"] = r2((px / vw - 1) * 100, 1)
    rg_pos = (cl[-1] - l[-1]) / (h[-1] - l[-1]) * 100 if h[-1] > l[-1] else 50
    out["close_in_day_range_pct"] = r2(rg_pos, 0)
    out["range_today_x_atr"] = r2((h[-1] - l[-1]) / atr, 1)
    out["bars_last10"] = [f"{o[i]:g} {h[i]:g} {l[i]:g} {cl[i]:g} {int(v[i])}" for i in range(n - 10, n)]
    return out


# which fields each voice may read (its own lens). Common identity fields go to everyone.
COMMON = ["ticker", "name", "sector", "industry", "close", "from", "scan", "levels", "missing", "leadership_pass"]
MENU = {
    "oneil": ["leadership", "trend", "stage", "themes", "chart_scans", "ind", "volume", "entry_checks_summary"],
    "minervini": ["trend", "stage", "leadership", "entry", "ind_minervini", "volume"],
    "livermore": ["ind_livermore", "entry", "trend", "stage"],
    "elder-lens": ["ind_elder", "stage", "trend_short"],
    "seow": ["ind_seow", "leadership", "stage", "trend", "entry"],
    "raschke": ["ind_raschke", "trend_short", "entry"],
    "wyckoff": ["ind_wyckoff", "stage", "entry", "volume"],
    "steenbarger": ["leadership", "trend", "stage", "themes", "chart_scans", "entry", "volume", "ind_elder", "ind_seow",
                    "ind_raschke", "ind_wyckoff", "ind_livermore", "ind_minervini", "entry_checks_summary", "ind", "trend_short"],
}
IND_KEYS = {
    "ind": ["vs_20d_pct", "vs_50d_pct", "vs_200d_pct", "ret_20d_pct", "ret_63d_pct", "from_100d_high_pct", "atr_pct"],
    "volume": ["volume_today_x", "volume_5d_x", "up_down_volume_20d", "cmf_20d"],
    "ind_minervini": ["vs_20d_pct", "vs_50d_pct", "vs_200d_pct", "high_20d", "low_20d", "high_50d", "from_100d_high_pct",
                      "atr_pct", "nr4", "nr7", "range_today_x_atr", "closed_above_20d_high"],
    "ind_livermore": ["high_20d", "high_50d", "high_100d", "low_20d", "low_50d", "from_100d_high_pct", "closed_above_20d_high",
                      "closed_below_20d_low", "vs_50d_pct", "ret_20d_pct", "ret_63d_pct", "volume_today_x", "atr_14d", "atr_pct",
                      "bars_last10"],
    "ind_elder": ["impulse_last5", "ema13_rising", "macd_hist_rising", "force2_positive", "force2_turned_up_today",
                  "vs_20d_pct", "vs_50d_pct", "ret_20d_pct", "high_20d", "low_20d", "atr_14d"],
    "ind_seow": ["cci_14d", "cmf_20d", "vs_20d_pct", "vs_50d_pct", "ret_63d_pct", "ret_20d_pct", "closed_above_20d_high", "high_20d",
                 "high_50d", "from_100d_high_pct", "volume_today_x", "atr_14d", "atr_pct"],
    "ind_raschke": ["adx_14d", "stoch_k_14", "stoch_d_3", "high_20d", "low_20d", "nr4", "nr7", "range_today_x_atr", "atr_14d",
                    "closed_above_20d_high", "closed_below_20d_low", "ret_20d_pct", "vs_20d_pct", "bars_last10"],
    "ind_wyckoff": ["pos_in_50d_range_pct", "high_50d", "low_50d", "high_20d", "low_20d", "spring_today", "upthrust_today",
                    "vwap_20d", "vs_vwap_20d_pct", "close_in_day_range_pct", "range_today_x_atr", "volume_today_x", "volume_5d_x",
                    "up_down_volume_20d", "cmf_20d", "vs_50d_pct", "atr_14d", "bars_last10"],
    "trend_short": ["vs_20d_pct", "vs_50d_pct", "ret_20d_pct", "atr_pct"],
}


def forming_only(r: dict) -> bool:
    """A Momentum breakout still forming (WATCH) and no other set-up on the name: not a set-up for the committee yet (22 Dec 2026: 660 names)."""
    if not r["layers"]["setup"]["ok"]:
        return False
    fams = r.get("setups_all") or [{"family": r.get("setup"), "status": r.get("setup_status")}]
    return all(x.get("family") == "Momentum breakout" and x.get("status") == "WATCH" for x in fams)


def build(session=None):
    scan, e1 = load("scan.json")
    es, e2 = load("entry_scanner.json")
    sq, e3 = load("sector_query.json")
    sw, e4 = load("stage_weather.json")
    hv, e5 = load("house_view.json")
    dd, e6 = load("data.json")
    errs = {k: v for k, v in dict(scan=e1, entry_scanner=e2, sector_query=e3, stage_weather=e4, house_view=e5, data=e6).items() if v}
    status, reason = "OK", None
    if e1 or e2:
        status, reason = "FAILED", "No committee without its names: " + "; ".join(x for x in (e1, e2) if x)
        return {"status": status, "reason": reason, "errors": errs}
    ses = session or scan["session"]
    if es.get("session") != scan.get("session"):
        errs["session_mismatch"] = f"Daily Scan is {scan.get('session')}, Entry Scanner is {es.get('session')}"
        status, reason = "PARTIAL", errs["session_mismatch"]
    if errs and status == "OK":
        status, reason = "PARTIAL", "Some context is missing: " + "; ".join(errs.values()) + ". Voices are told which per-name fields are absent."

    # the Leadership pass (PM 17 Dec): a third source of names, built inside the Entry Scanner run
    lp = es.get("leadership_pass")
    lp_rows = {}
    if not lp:
        errs["leadership_pass"] = "the Leadership pass is not in entry_scanner.json (built before the pass existed): its names are not in scope"
    elif lp.get("status") == "FAILED":
        errs["leadership_pass"] = f"the Leadership pass failed, so its names are not in scope: {lp.get('reason')}"
    else:
        lp_rows = {r["ticker"]: r for r in lp.get("rows") or []}
    if "leadership_pass" in errs:
        status, reason = "PARTIAL", "; ".join(x for x in (reason, errs["leadership_pass"]) if x)

    # context tables
    members = {}
    sec_info = {}
    for s in (sq or {}).get("sectors", []):
        sec_info[s["etf"]] = {"name": s["name"], "assessment": s.get("assessment"), "stage": s.get("stage")}
        for m in s["members"]:
            members[m["ticker"]] = dict(m, _etf=s["etf"])
    by_stage = (sw or {}).get("by_ticker", {}) or {}
    plans = {p["ticker"]: p for p in (scan.get("playbook") or {}).get("plans", [])}
    pick_set = {p["ticker"]: p for p in (scan.get("picks") or {}).get("picks", [])}
    ES = {r["ticker"]: r for r in es["rows"]}

    names = {}
    for r in scan["rows"]:
        names[r["ticker"]] = {"scan_row": r}
    forming = {r["ticker"] for r in es["rows"] if forming_only(r)}
    for r in es["rows"]:
        if r["layers"]["setup"]["ok"] and r["ticker"] not in forming:
            names.setdefault(r["ticker"], {})["es_row"] = r
    for t in lp_rows:
        names.setdefault(t, {})["lp_row"] = lp_rows[t]
    for t in names:                                    # a scan name may also be an Entry Scanner row (any layer): show it
        if t in ES and "es_row" not in names[t]:
            names[t]["es_any"] = ES[t]

    out = []
    for t, x in names.items():
        sr, er, lr = x.get("scan_row"), x.get("es_row"), x.get("lp_row")
        base = sr or er or lr
        miss = []
        frm = []
        if sr:
            frm.append(f"Daily Scan {sr['list']} list, rank {sr['rank']} ({sr['setup']})")
        if er:
            frm.append(f"Entry Scanner set-up: {er['setup']}, {er['setup_status'].lower() if er.get('setup_status') else 'status n/a'}; clears {er['cleared']} of 6 layers")
        if lr:
            frm.append("Leadership pass: in " + ", ".join(f"the {g['name']} {g['kind']}" for g in lr.get("groups") or [])
                       + ", a short-term leading group")
        rec = {"ticker": t, "name": base.get("name"), "sector": base.get("sector"), "industry": base.get("industry"),
               "close": base.get("close"), "from": frm, "in_lists": {"scan": bool(sr), "entry_scanner": bool(er), "leadership": bool(lr)}}
        if lr:
            rec["leadership_pass"] = {"groups": [g["name"] for g in lr.get("groups") or []], "chg_3d_pct": lr.get("chg_3d"), "chg_5d_pct": lr.get("chg_5d"),
                                      "sp500_chg_3d_pct": ((lp or {}).get("spy") or {}).get("chg_3d"), "levels_from": (lr.get("levels") or {}).get("source"),
                                      "why": lr.get("why")}
        if sr:
            rec["scan"] = {k: sr.get(k) for k in ("list", "rank", "setup", "rise15", "drop10", "best", "worst", "atr_pct", "rsi", "gain_12m_pct",
                                                   "from_52wk_high_pct", "pullback_atr", "bull_div_count", "slope_30wk", "day_change_pct",
                                                   "industry_rank", "rs_rank", "accum_rank", "reason")}
            if t in pick_set:
                pk = pick_set[t]
                rec["scan"]["top_pick"] = {"rise15": pk["rise15"], "drop10": pk["drop10"], "backdrop_read": pk.get("backdrop_read"), "ev_finder": pk.get("ev_finder")}
        # levels (buy / stop) from the scan or the Entry Scanner; never sizes
        lv = {}
        if er and er.get("entry") is not None:
            lv.update(buy_trigger=er["entry"], stop=er["stop"], stop_in_daily_ranges=er.get("stop_atr"), stop_limit_daily_ranges=er.get("stop_limit"),
                      risk_to_stop_pct=er.get("risk_pct"), source="Entry Scanner")
        if t in plans:
            p = plans[t]
            lv.update(scan_next_open_skip_above=p["skip_above"], scan_better_below=p["better_below"], scan_limit=p["limit"],
                      scan_stop_if_open_at_close=p["stop_if_open_at_close"], scan_plus15_mark=p["plus15"], scan_two_r_mark=p["two_r"],
                      scan_check=p["check_by"])
        if sr and not t in plans:
            lv.update(scan_plus15_mark=round(sr["close"] * 1.15, 2), scan_minus10_mark=round(sr["close"] * 0.90, 2))
        L = (lr or {}).get("levels") or {}
        if L.get("source") == "Desk standard levels":     # the pass's own levels (an Entry Scanner set-up's are above already)
            lv.update(leadership_breakout_close_above=L["breakout"], leadership_21d_average=L["ma21"], leadership_21d_role=L["ma21_role"],
                      leadership_stop_close_below_50d=L["stop"], leadership_stop_pct=L.get("stop_pct"))
        elif L.get("source") == "Entry Scanner set-up" and "buy_trigger" not in lv:
            lv.update(buy_trigger=L["buy"], stop=L["stop"], risk_to_stop_pct=L.get("stop_pct"), source="Entry Scanner")
        rec["levels"] = lv
        # Entry Scanner readings
        if er:
            rec["entry"] = {"setup": er["setup"], "status": er.get("setup_status"), "pivot": er.get("pivot"), "cleared_layers": er["cleared"],
                            "layers_cleared": {k: v["ok"] for k, v in er["layers"].items()},
                            "set_up_why": er["layers"]["setup"]["why"], "entry_and_risk_why": er["layers"]["entry"]["why"],
                            "catalyst_why": er["layers"]["catalyst"]["why"], "leader_why": er["layers"]["leader"]["why"],
                            "held_back_by": er["failed"], "no_buy_list": er.get("no_buy"), "warnings": er.get("warnings"),
                            "triggered_today": er.get("triggered"), "volume_ok": er.get("volume_ok"), "rs_rank": er.get("rs_rank"), "note": er.get("note")}
            rec["entry_checks_summary"] = [f"{c['rule']}: {c['value']} -> {c['result']}" for c in er.get("checks", []) if c["result"] in ("PASS", "FAIL", "WARN")][:10]
        elif x.get("es_any"):
            a = x["es_any"]
            rec["entry"] = {"setup": a.get("setup"), "status": a.get("setup_status"), "cleared_layers": a["cleared"], "held_back_by": a["failed"],
                            "no_buy_list": a.get("no_buy"), "warnings": a.get("warnings"), "note": "also on the Entry Scanner list, no set-up there"}
        m = members.get(t)
        if m:
            rec["leadership"] = {"rs_12m_rank_pct": m.get("rs"), "chg_1w_pct": m.get("chg_1w"), "chg_1m_pct": m.get("chg_1m"), "chg_3m_pct": m.get("chg_3m"),
                                 "ytd_pct": m.get("ytd"), "from_52wk_high_pct": m.get("from_high"), "mcap_b": m.get("mcap_b")}
            rec["trend"] = {"vs_50d_pct": m.get("vs_50d"), "vs_200d_pct": m.get("vs_200d"), "trend_template_checks_passed": m.get("tt_checks"),
                            "trend_template_passes": m.get("tt_pass"), "trend_template_misses": m.get("tt_missing")}
            rec["themes"] = {"names": m.get("themes"), "a_leading_theme": m.get("theme_lead")}
            rec["chart_scans"] = m.get("chart_scans")
            si = sec_info.get(m["_etf"], {})
            rec["sector_context"] = f"{si.get('name')}: short-term {si.get('assessment')}, weekly stage {si.get('stage')}"
            rec["held"] = m.get("held")
        else:
            miss.append("Sector drill-down row (trend template, 12-month strength, themes)")
        st = by_stage.get(t)
        if st:
            rec["stage"] = {"weekly_stage_now": STAGE.get(st[0]), "weeks_in_stage": st[1], "this_week_reads": STAGE.get(st[2])}
        else:
            miss.append("weekly stage")
        ch = ((scan.get("charts") or {}).get(t)) or ((es.get("charts") or {}).get(t))
        if ch:
            rec["_ind"] = indicators(ch)
        else:
            miss.append("price bars")
        rec["missing"] = miss
        out.append(rec)
    out.sort(key=lambda r: (0 if r["in_lists"]["scan"] else 1, (r.get("scan") or {}).get("rank") or 999, r["ticker"]))

    # market backdrop shared by all voices
    wk = (dd or {}).get("weather") or {}
    mkt = {}
    if wk:
        passed = [c for c in wk.get("checks", []) if c.get("pass") is True]
        mkt["weather"] = {"word": (es.get("weather") or {}).get("word"), "signals_good": (es.get("weather") or {}).get("passed"),
                          "signals_known": (es.get("weather") or {}).get("known"), "headline": (es.get("weather") or {}).get("headline")}
    if sw:
        mkt["stage_weather"] = {"headline": sw.get("headline"), "distribution_days": sw.get("tail"),
                                "market": [{"symbol": m["symbol"], "stage": m.get("stage_name"), "weeks": m.get("weeks"), "distribution_days_25": m.get("dist_days")} for m in sw.get("market", [])]}
    if (scan.get("picks") or {}).get("backdrop"):
        b = scan["picks"]["backdrop"]
        mkt["scan_backdrop"] = {"state": b["state"], "read": b["read"], "pct_stocks_above_50d": b["b50"], "spy_vs_200d_pct": b["spy_vs_200_pct"]}
    mkt["strong_sectors"] = [f"{s['name']}: {s['label']}" for s in (es.get("sectors") or []) if s.get("side") == "strong"]
    mkt["weak_sectors"] = [f"{s['name']}: {s['label']}" for s in (es.get("sectors") or []) if s.get("side") == "weak"]
    mkt["strong_themes"] = [f"{t['name']} (rank {t['rank']}, {'leading' if t.get('leading') else 'not leading'})" for t in (es.get("themes") or []) if t.get("side") == "strong"]
    mkt["weak_themes"] = [f"{t['name']} (rank {t['rank']})" for t in (es.get("themes") or []) if t.get("side") == "weak"]
    mkt["top_picks_today"] = [p["ticker"] for p in (scan.get("picks") or {}).get("picks", [])]
    if hv and (hv.get("days") or {}):
        d = hv["days"][sorted(hv["days"])[-1]]
        mkt["house_view"] = {"for_session": d.get("for_session"), "outlook": d.get("outlook"), "headline": d.get("headline")}
    mkt["entry_scanner_headline"] = es.get("headline")
    if lp and lp.get("status") != "FAILED":
        mkt["leadership_pass"] = {"headline": lp.get("headline"), "leading_sectors": lp.get("leading_sectors"), "leading_themes": lp.get("leading_themes"),
                                  "rotation": (lp.get("rotation") or {}).get("text"), "source_note": lp.get("reason")}

    return {"status": status, "reason": reason, "errors": errs, "session": ses, "built_at": datetime.now(ZoneInfo("Asia/Singapore")).strftime("%Y-%m-%d %H:%M SGT"),
            "scope": {"daily_scan": sum(1 for r in out if r["in_lists"]["scan"]),
                      "entry_scanner_setup": sum(1 for r in out if r["in_lists"]["entry_scanner"]),
                      "both": sum(1 for r in out if r["in_lists"]["scan"] and r["in_lists"]["entry_scanner"]),
                      "leadership_pass": sum(1 for r in out if r["in_lists"]["leadership"]),
                      "leadership_only": sum(1 for r in out if r["in_lists"]["leadership"] and not (r["in_lists"]["scan"] or r["in_lists"]["entry_scanner"])),
                      "names": len(out),
                      "forming_left_out": sum(1 for t in forming if t not in names),
                      "rule": "Daily Scan Main + Watch, plus Entry Scanner stocks that clear the Set-up layer (a Momentum breakout still forming, with no "
                              "other set-up, is left out), plus the Leadership pass "
                              "(the strong stocks of the short-term leading sector funds and theme baskets); union, de-duplicated"},
            "market": mkt, "names": out}


def slice_for(packet, voice):
    menu = MENU[voice]
    keys = set(COMMON) | set(menu)
    ind_keys = set()
    for g in menu:
        ind_keys |= set(IND_KEYS.get(g, []))
    names = []
    for r in packet["names"]:
        o = {k: v for k, v in r.items() if k in keys and k != "_ind"}
        if "_ind" in r:
            o["readings"] = {k: v for k, v in r["_ind"].items() if k in ind_keys}
        names.append(o)
    if voice == QA:
        for o in names:
            (o.get("readings") or {}).pop("bars_last10", None)
    return {"voice": voice, "session": packet["session"], "status": packet["status"], "reason": packet["reason"], "market": packet["market"],
            "scope": packet["scope"], "odds_meaning": "scan.rise15 / scan.drop10 = chance within 20 trading days of a +15% rise / a -10% fall, measured from the next open, frozen backtest ladder",
            "trend_template_note": "trend_template_checks_passed is out of 8",
            "bars_last10_format": "each bar is 'open high low close volume', oldest to newest, last 10 sessions", "names": names}


def main():
    ses = sys.argv[1] if len(sys.argv) > 1 else None
    pk = build(ses)
    if pk["status"] == "FAILED":
        print("PACKET FAILED:", pk["reason"])
        sys.exit(2)
    d = HERE / "runs" / pk["session"]
    (d / "slices").mkdir(parents=True, exist_ok=True)
    (d / "packet.json").write_text(json.dumps(pk, ensure_ascii=False, indent=1), encoding="utf-8")
    for v in VOICES + [QA]:
        (d / "slices" / f"{v}.json").write_text(json.dumps(slice_for(pk, v), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    CH = 25
    for v in VOICES + [QA]:
        sl = slice_for(pk, v)
        dv = d / "slices" / v
        dv.mkdir(exist_ok=True)
        for old in dv.glob("*.json"):
            old.unlink()
        head = {k: x for k, x in sl.items() if k != "names"}
        head["chunks"] = (len(sl["names"]) + CH - 1) // CH
        (dv / "market.json").write_text(json.dumps(head, ensure_ascii=False, indent=1), encoding="utf-8")
        for i in range(head["chunks"]):
            part = sl["names"][i * CH:(i + 1) * CH]
            (dv / f"chunk{i + 1:02d}.json").write_text(json.dumps({"voice": v, "chunk": i + 1, "of": head["chunks"], "names": part}, ensure_ascii=False, separators=(",\n", ":")), encoding="utf-8")
    sz = {v: (d / "slices" / f"{v}.json").stat().st_size // 1024 for v in VOICES + [QA]}
    print(f"packet {pk['session']} {pk['status']}: {pk['scope']['names']} names ({pk['scope']['daily_scan']} scan, {pk['scope']['entry_scanner_setup']} entry set-up, {pk['scope']['both']} both, {pk['scope']['leadership_pass']} leadership pass, {pk['scope']['leadership_only']} of them only there); slices KB {sz}")
    if pk["scope"]["forming_left_out"]:
        print(f"left out: {pk['scope']['forming_left_out']} names whose only set-up is a Momentum breakout still forming")
    if pk["reason"]:
        print("NOTE:", pk["reason"])


if __name__ == "__main__":
    main()
