"""AQEv2 Chart scans -- the weekly run.

    python aqev2/chart_scans/run.py            (repo root) runs only when a weekly run is due
    python aqev2/chart_scans/run.py --force    runs now (run_weekly_scan.bat)
    python aqev2/chart_scans/run.py --no-fund  skips the FMP fundamentals refresh (uses the cache)

Due = no chart scans yet, or the latest closed session is a Friday not yet scanned, or the last run is over
7 days old. The Build data & refresh button calls this every build, so the PM gets a fresh run each Friday close
without doing anything.

Inputs: aqev2/data/panel_daily.parquet + universe.json (feed), aqev2/data/fund_cache/ (fundamentals.py),
aqev2/dist/data.json (held book from the Aegis journal), chart_scans/odds.json (research/measure.py).
Writes aqev2/dist/chart_scans.json + chart_scans.js (the page) and chart_scans/archive/<date>.json.
LOUD: a missing input or a scan that fails is named in `status` / the scan's own `status`, never an empty list.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
AQ = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(1, str(AQ))
import spec as S  # noqa: E402
import engine as EN  # noqa: E402
import fundamentals as FU  # noqa: E402

PANEL = AQ / "data" / "panel_daily.parquet"
UNIVERSE = AQ / "data" / "universe.json"
OUT = AQ / "dist" / "chart_scans.json"
ODDS = HERE / "odds.json"
ARCH = HERE / "archive"
SGT = ZoneInfo("Asia/Singapore")
CHART_D, CHART_W = 110, 104


def load_panel():
    uni = json.loads(UNIVERSE.read_text(encoding="utf-8"))["tickers"]
    p = pd.read_parquet(PANEL)
    p["date"] = pd.to_datetime(p["date"]).astype("datetime64[ns]")
    from sessions import last_closed_session  # never a part-day bar
    p = p[p["date"] <= pd.Timestamp(last_closed_session())]
    spy = p[p["ticker"] == "SPY"].set_index("date")["close"].astype(float).sort_index()
    bars = p[p["ticker"].isin(set(uni))].sort_values(["ticker", "date"]).reset_index(drop=True)
    return uni, bars, spy


def contexts(bars, spy, rs, q, fund, live=True):
    for t, df in bars.groupby("ticker", sort=False):
        df = df.dropna(subset=["close"]).reset_index(drop=True)
        if len(df) < 120:
            continue
        d = df["date"]
        sp = spy.reindex(d).to_numpy(float)
        r1 = rs[t].reindex(d).to_numpy(float) if t in rs else np.full(len(d), np.nan)
        r2 = q[t].reindex(d).to_numpy(float) if t in q else np.full(len(d), np.nan)
        try:
            yield t, EN.Ctx(t, df, sp, r1, r2, fund.get(t), live_last_partial=live)
        except Exception as e:  # noqa: BLE001
            yield t, e


def due(session: str) -> bool:
    if not OUT.exists():
        return True
    try:
        last = json.loads(OUT.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return True
    if last.get("session") == session:
        return False
    if pd.Timestamp(session).weekday() == 4:
        return True
    return (pd.Timestamp(session) - pd.Timestamp(last.get("session", "2000-01-01"))).days > 7


def _js(o):
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if not np.isfinite(o) else round(float(o), 2)
    if isinstance(o, np.bool_):
        return bool(o)
    return str(o)


def _r(a):
    return [None if (x is None or not np.isfinite(x)) else round(float(x), 2) for x in a]


def chart(T, t, w, tf):
    if tf == "D":
        a = max(0, t - CHART_D + 1)
        sl = slice(a, t + 1)
        return {"tf": "D", "start": a, "d": [str(pd.Timestamp(x).date()) for x in T.date[sl]],
                "o": _r(T.o[sl]), "h": _r(T.h[sl]), "l": _r(T.l[sl]), "c": _r(T.c[sl]),
                "v": [int(x) if np.isfinite(x) else None for x in T.v[sl]],
                "s20": _r(T.s20[sl]), "s50": _r(T.s50[sl]), "s200": _r(T.s200[sl])}
    a = max(0, w - CHART_W + 1)
    sl = slice(a, w + 1)
    out = {"tf": "W", "start": a, "d": [str(pd.Timestamp(x).date()) for x in T.wdate[sl]],
           "o": _r(T.wo[sl]), "h": _r(T.wh[sl]), "l": _r(T.wl[sl]), "c": _r(T.wc[sl]),
           "v": [int(x) if np.isfinite(x) else None for x in T.wv[sl]],
           "s50w": _r(T.s50w[sl]), "s30w": _r(T.s30w[sl])}
    if T.pe is not None:
        out["pe"] = _r(T.pe[T.wend[sl]])
    q = T.quarters_as_of(t)
    if q is not None and len(q):
        prev = None
        rv = []
        for _, r in q.tail(12).iterrows():
            y = None if not np.isfinite(r["yoy"]) else round(float(r["yoy"]) * 100, 1)
            rv.append({"q": str(r["date"].date()), "filed": str(r["filingDate"].date()), "rev_b": round(float(r["revenue"]) / 1e9, 2),
                       "yoy": y, "faster": None if (y is None or prev is None) else y > prev})
            prev = y if y is not None else prev
        out["rev"] = rv
    return out


def resolve_draw(T, t, w, draw, ch):
    """Turn a hit's drawing (dates, anchors) into the chart's own coordinates."""
    out = {"levels": draw.get("levels", []), "zones": draw.get("zones", []), "series": [], "lines": []}
    idx = {d: i for i, d in enumerate(ch["d"])}
    for s in draw.get("series", []):
        out["series"].append({"t": s["t"], "col": s["col"], "v": ch.get(s["k"])})
    if "avwap" in draw:
        a = int(np.searchsorted(T.date, np.datetime64(draw["avwap"]["anchor"])))
        av = (T.cpv[a:t + 1] - (T.cpv[a - 1] if a else 0)) / (T.cv[a:t + 1] - (T.cv[a - 1] if a else 0))
        full = np.full(t + 1, np.nan)
        full[a:] = av
        out["series"].append({"t": draw["avwap"]["t"], "col": "var(--blue)", "v": _r(full[ch["start"]:t + 1])})
    dates = T.date if ch["tf"] == "D" else T.wdate
    for L in draw.get("lines", []):
        i0 = int(np.searchsorted(dates, np.datetime64(L["d0"]))) - ch["start"]
        i1 = int(np.searchsorted(dates, np.datetime64(L["d1"]))) - ch["start"]
        out["lines"].append({"x0": i0, "p0": L["p0"], "x1": i1, "p1": L["p1"], "t": L["t"], "col": L["col"]})
    if draw.get("pe"):
        out["pe"] = True
    if draw.get("rev"):
        out["rev"] = True
    return out


def odds_doc():
    if not ODDS.exists():
        return None
    try:
        return json.loads(ODDS.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


STAGE = {1: "basing (Stage 1)", 2: "rising trend (Stage 2)", 3: "topping (Stage 3)", 4: "falling trend (Stage 4)"}


def held_profile(T, t, w, meta):
    """One held name, read the same way every week: trend, moves, distance from highs and floors."""
    c = float(T.c[t])
    st = None if w < 0 or np.isnan(T.stage[w]) else int(T.stage[w])
    run_ = 0
    while st is not None and w - run_ >= 0 and T.stage[w - run_] == st:
        run_ += 1
    fl = [f for f in EN.floors(T, w) if f["floor"] < T.wc[w]] if w >= 60 else []
    nf = max(fl, key=lambda f: f["floor"]) if fl else None
    ch = lambda n: None if t < n else round((c / float(T.c[t - n]) - 1) * 100, 1)
    vs = lambda a: None if not np.isfinite(a[t]) else round((c / float(a[t]) - 1) * 100, 1)
    return {"ticker": T.ticker, "name": meta.get("name"), "sector": meta.get("gics_sector_name"), "close": round(c, 2),
            "chg_1w": ch(5), "chg_1m": ch(21), "chg_3m": ch(63), "vs_50d": vs(T.s50), "vs_200d": vs(T.s200),
            "from_high": round((c / float(np.nanmax(T.h[:t + 1])) - 1) * 100, 1),
            "rs": None if not np.isfinite(T.rs_pct[t]) else int(round(T.rs_pct[t])),
            "stage": st, "stage_weeks": run_, "stage_text": STAGE.get(st, "stage not read"),
            "floor": None if not nf else round(nf["floor"], 2), "floor_touches": None if not nf else nf["touches"],
            "floor_gap_pct": None if not nf else round((c / nf["floor"] - 1) * 100, 1),
            "floor_gap_watr": None if not nf else round((T.wc[w] - nf["floor"]) / T.watr[w], 1)}


def held_cards(held, profiles, scans, uni):
    on = {}
    for s in scans:
        for h in s["hits"]:
            on.setdefault(h["ticker"], []).append((s["title"].replace(" (strength list)", "").replace(" (risk list)", ""), s["verdict"], s["key"]))
    out = []
    for tk in sorted(held):
        p = profiles.get(tk)
        if p is None:
            out.append({"ticker": tk, "missing": True, "attention": 1,
                        "comment": "Not on the AQEv2 stock list (under $2B, an ETF, or no recent price), so no chart reading this week."})
            continue
        if p.get("error"):
            out.append({**p, "attention": 1, "comment": f"Could not be read this week ({p['error']})."})
            continue
        sc = on.get(tk, [])
        keys = {k for _, _, k in sc}
        parts, att = [], 0
        st = p["stage"]
        trend = f"In a {p['stage_text']} for {p['stage_weeks']} week{'s' if p['stage_weeks'] != 1 else ''}"
        trend += (f", {abs(p['vs_200d']):.0f}% {'above' if p['vs_200d'] >= 0 else 'below'} its 200-day average"
                  if p["vs_200d"] is not None else "")
        trend += f", {abs(p['from_high']):.0f}% below its 3-year high." if p["from_high"] < -1 else ", at its 3-year high."
        parts.append(trend)
        if "floor_break" in keys:
            att = 3
            parts.append("Broke a long-held price floor this week. On our history most such breaks bounced rather than kept falling, "
                         "so this is a line to watch, not an automatic exit: a weekly close back above the floor repairs it.")
        elif p["floor_gap_watr"] is not None and p["floor_gap_watr"] <= 1.0:
            att = max(att, 2)
            parts.append(f"Sits {p['floor_gap_pct']:.1f}% above a floor at {p['floor']:,.2f} that held {p['floor_touches']} times: "
                         f"a weekly close below it is the line to watch.")
        elif p["floor"] is not None and p["floor_gap_pct"] <= 25:
            parts.append(f"Nearest price floor: {p['floor']:,.2f}, {p['floor_gap_pct']:.0f}% below the close.")
        else:
            parts.append("No price floor within 25% below the close.")
        if st == 4:
            att = max(att, 2)
        elif st == 3:
            att = max(att, 1)
        good = [n for n, v, _ in sc if v == "held" and n != "Floor broken"]
        other = [n for n, v, k in sc if v != "held" and k != "floor_break"]
        if good:
            parts.append(f"On {', '.join(good)}: a scan whose picks beat a random stock in both years measured.")
        if other:
            parts.append(f"Also on {', '.join(other)} (no proven edge on our history; context only).")
        if not sc:
            parts.append("On none of this week's chart scans.")
        out.append({**p, "attention": att, "scans": [n for n, _, _ in sc], "comment": " ".join(parts)})
    out.sort(key=lambda x: (-x["attention"], x["ticker"]))
    return out


def held_summary(cards):
    rd = [c for c in cards if not c.get("missing") and not c.get("error")]
    if not cards:
        return "The journal lists no held names this week."
    by = {k: [c["ticker"] for c in rd if c.get("stage") == k] for k in (1, 2, 3, 4)}
    s = (f"You hold {len(cards)} names (stock or options). {len(by[2])} are in a rising trend"
         f"{' (' + ', '.join(by[2]) + ')' if by[2] else ''}, {len(by[3])} topping"
         f"{' (' + ', '.join(by[3]) + ')' if by[3] else ''}, {len(by[4])} falling"
         f"{' (' + ', '.join(by[4]) + ')' if by[4] else ''} and {len(by[1])} basing"
         f"{' (' + ', '.join(by[1]) + ')' if by[1] else ''}.")
    a3 = [c["ticker"] for c in rd if c["attention"] == 3]
    a2 = [c["ticker"] for c in rd if c["attention"] == 2 and c.get("floor_gap_watr") is not None and c["floor_gap_watr"] <= 1.0]
    if a3:
        s += f" Needs a look first: {', '.join(a3)} broke a price floor this week."
    if a2:
        s += f" Close to a floor: {', '.join(a2)}."
    miss = [c["ticker"] for c in cards if c.get("missing")]
    if miss:
        s += f" Not on our stock list, so not read: {', '.join(miss)}."
    return s


def headline(doc):
    sc = doc["scans"]
    n_names = len({h["ticker"] for s in sc for h in s.get("hits", [])})
    held = [s for s in sc if s.get("verdict") == "held" and s.get("count")]
    risk = next((s for s in sc if s["key"] == "floor_break"), {})
    held_breaks = [h["ticker"] for h in risk.get("hits", []) if h.get("held")]
    parts = [f"{n_names} names across {sum(1 for s in sc if s.get('count'))} of {len(sc)} scans this week"]
    if held:
        parts.append(f"{len(held)} scan{'s' if len(held) > 1 else ''} whose past picks beat a random stock in both years "
                     f"({', '.join(s['title'].replace(' (strength list)', '').replace(' (risk list)', '').lower() for s in held)}) {'have' if len(held) > 1 else 'has'} "
                     f"{sum(s['count'] for s in held)} names")
    else:
        parts.append("no scan with names this week has past picks that beat a random stock in both years")
    lead = "; ".join(parts) + "."
    tail = []
    if held_breaks:
        tail.append(f"You hold {', '.join(held_breaks)}, which broke a price floor.")
    nf = doc.get("held_book", {}).get("near_floor") or []
    if nf:
        tail.append(f"{len(nf)} held name{'s are' if len(nf) > 1 else ' is'} within one weekly ATR of a floor "
                    f"({', '.join(x['ticker'] for x in nf)}).")
    return lead, " ".join(tail)


def run(force=False, fund_refresh=True, log=print):
    t0 = time.time()
    uni, bars, spy = load_panel()
    D = bars["date"].max()
    session = str(D.date())
    if not force and not due(session):
        log(f"chart scans: not due (last run covers {session}; the weekly run is on Friday's close)")
        return None
    log(f"chart scans: weekly run on {session}")
    rs, q = EN.strength_panels(bars[["ticker", "date", "close"]])
    fund, fst = FU.load(sorted(uni), refresh=fund_refresh, log=log)
    dj = {}
    try:
        dj = json.loads((AQ / "dist" / "data.json").read_text(encoding="utf-8"))
        jr = dj.get("journal") or {}
        held = {str(p.get("ticker") or p.get("symbol") or "").upper() for p in (jr.get("open_positions") or []) if isinstance(p, dict)}
        held |= {str(o.get("underlying") or "").upper() for o in (jr.get("option_positions") or []) if isinstance(o, dict)}
        held.discard("")  # held = stock positions plus the underlyings of option positions
        held_st = {"status": "OK" if jr.get("status") == "OK" else "UNAVAILABLE",
                   "reason": None if jr.get("status") == "OK" else (jr.get("reason") or "journal not in data.json"),
                   "as_of": jr.get("latest_date")}
    except Exception as e:  # noqa: BLE001
        held, held_st = set(), {"status": "UNAVAILABLE", "reason": f"data.json not read: {type(e).__name__}"}
    # themes: the same baskets and leading read as Where the money is (dist/data.json), else the basket file
    tmap = {}
    try:
        bk = (dj.get("themes") or {}).get("baskets") or []
    except Exception:  # noqa: BLE001
        bk = []
    if not bk:
        try:
            bk = json.loads((AQ / "data" / "theme_baskets.json").read_text(encoding="utf-8")).get("baskets") or []
            bk = bk.values() if isinstance(bk, dict) else bk
        except Exception:  # noqa: BLE001
            bk = []
    for x in bk:
        if not isinstance(x, dict):
            continue
        for m in x.get("members") or []:
            tmap.setdefault(m, []).append((x.get("display_name") or x.get("name"), bool(x.get("bullish"))))
    od = odds_doc()
    hits = {k: [] for k in EN.FUNCS}
    errors = {k: 0 for k in EN.FUNCS}
    err_eg = {}
    charts, near, profiles = {}, [], {}
    skipped = []
    for tk, T in contexts(bars, spy, rs, q, fund):
        if isinstance(T, Exception):
            skipped.append(f"{tk}: {type(T).__name__}")
            continue
        t = T.n - 1
        if pd.Timestamp(T.date[t]) != D:
            continue
        w = T.week_index(t)
        meta = uni.get(tk) or {}
        # held names are always read, whatever their price (the $5 floor applies to the scans only)
        if tk in held:
            try:
                nf = EN.near_floor(T, t, w)
                if nf:
                    near.append({"ticker": tk, "name": meta.get("name"), **nf})
            except Exception:  # noqa: BLE001
                pass
            try:
                profiles[tk] = held_profile(T, t, w, meta)
                ck = f"{tk}|W"
                if ck not in charts:
                    charts[ck] = chart(T, t, w, "W")
                pf = profiles[tk]
                dr = {"tf": "W", "series": [{"k": "s30w", "t": "30-week", "col": "var(--purple)"}], "levels": []}
                if pf.get("floor") is not None and pf.get("floor_gap_pct") is not None and pf["floor_gap_pct"] <= 25:
                    dr["levels"].append({"t": "Floor", "p": pf["floor"], "col": "var(--red)"})
                pf["chart"], pf["draw"] = ck, resolve_draw(T, t, w, dr, charts[ck])
            except Exception as e:  # noqa: BLE001
                profiles[tk] = {"ticker": tk, "name": meta.get("name"), "error": f"{type(e).__name__}: {e}"[:100]}
        if T.c[t] < S.MIN_PRICE:
            continue
        for k, f in EN.FUNCS.items():
            if k in ("value_low", "revenue_accel") and T.q is None:
                continue
            try:
                h = f(T, t, w)
            except Exception as e:  # noqa: BLE001
                errors[k] += 1
                err_eg.setdefault(k, f"{tk}: {type(e).__name__}: {e}"[:120])
                continue
            if not h:
                continue
            row = {"ticker": tk, "name": meta.get("name"), "sector": meta.get("gics_sector_name"),
                   "industry": meta.get("industry"), "close": round(float(T.c[t]), 2),
                   "held": tk in held, "reason": h["reason"], "detail": {kk: (vv if not isinstance(vv, float) else round(vv, 2))
                                                                         for kk, vv in h.get("detail", {}).items()},
                   "rs": None if not np.isfinite(T.rs_pct[t]) else round(float(T.rs_pct[t])),
                   "gain_3m": None if t < 63 else round(float(T.c[t] / T.c[t - 63] - 1) * 100, 1),
                   "themes": [n for n, _ in tmap.get(tk, [])], "theme_lead": any(b for _, b in tmap.get(tk, []))}
            for kk in ("status", "kind", "floor", "touches", "anchor_kind"):
                if kk in h:
                    row[kk] = h[kk]
            dr = h.get("draw")
            if dr and not h.get("list_only"):
                tf = dr.get("tf", "D")
                ck = f"{tk}|{tf}"
                if ck not in charts:
                    charts[ck] = chart(T, t, w, tf)
                row["chart"] = ck
                row["draw"] = resolve_draw(T, t, w, dr, charts[ck])
            hits[k].append(row)
    scans = []
    for key, title, tf, fam, what, measured in S.SCANS:
        rows = hits[key]
        if key in ("floor_break", "stage4_breakdown"):
            rows.sort(key=lambda r: (not r["held"], r["ticker"]))
        elif key in ("trend_template", "quarter_top10", "rs_new_high"):
            rows.sort(key=lambda r: -(r.get("rs") or 0))
        else:
            rows.sort(key=lambda r: (not r["held"], -(r.get("rs") or 0)))
        st, reason = "OK", None
        if key in ("value_low", "revenue_accel") and fst["status"] != "OK":
            st, reason = fst["status"], fst.get("reason")
        if errors[key]:
            st = "PARTIAL"
            reason = ((reason + "; ") if reason else "") + f"{errors[key]} stocks could not be read (e.g. {err_eg[key]})"
        o = (od or {}).get("scans", {}).get(key) or {}
        allod = (od or {}).get("scans", {})
        sub = {k2.split(":", 1)[1]: v for k2, v in sorted(allod.items()) if k2.startswith(key + ":")}
        alt = {k2.split("@", 1)[1]: v for k2, v in allod.items() if k2.startswith(key + "@")}
        scans.append({"key": key, "title": title, "tf": tf, "family": fam, "what": what, "count": len(rows),
                      "status": st, "reason": reason, "odds": o or None, "odds_by_status": sub or None,
                      "sub_title": S.SUB_TITLE.get(key), "odds_alt": alt or None, "lookback_why": S.LOOKBACK_WHY.get(key),
                      "verdict": o.get("verdict", "untested") if o else "untested", "note": S.READ_NOTE.get(key), "hits": rows})
    doc = {"status": "OK", "session": session, "run_at": datetime.now(SGT).strftime("%Y-%m-%d %H:%M SGT"),
           "week_of": session, "universe": f"{len(uni)} NYSE/Nasdaq stocks over $2B (AQEv2 feed)",
           "horizon": S.HORIZON, "rise": int(S.RISE * 100), "drop": int(S.DROP * 100),
           "base": (od or {}).get("base"), "measured": {k: (od or {}).get(k) for k in ("measured_at", "window", "dates", "cases", "years_judged")} if od else None,
           "odds_status": "OK" if od else "UNAVAILABLE",
           "odds_reason": None if od else "not measured yet: run aqev2/chart_scans/research/measure.py (about 15 minutes)",
           "fundamentals": fst, "held_book": {**held_st, "held": sorted(held), "near_floor": near},
           "verdicts": S.VERDICT, "limits": S.LIMITS, "scans": scans, "charts": charts,
           "skipped": skipped[:30]}
    doc["held_book"]["names"] = held_cards(held, profiles, scans, uni)
    doc["held_book"]["summary"] = held_summary(doc["held_book"]["names"])
    doc["headline"], doc["held_line"] = headline(doc)
    if any(s["status"] != "OK" for s in scans) or fst["status"] != "OK":
        doc["status"] = "PARTIAL"
        doc["reason"] = "; ".join(f"{s['title']}: {s['reason']}" for s in scans if s["status"] != "OK")
    doc["seconds"] = round(time.time() - t0, 1)
    OUT.write_text(json.dumps(doc, separators=(",", ":"), default=_js), encoding="utf-8")
    body = json.dumps(doc, separators=(",", ":"), default=_js)
    (AQ / "dist" / "chart_scans.js").write_text("window.AQE_CHARTSCAN=" + body.replace("</", "<\\/") + ";\n", encoding="utf-8")
    ARCH.mkdir(parents=True, exist_ok=True)
    arch = {k: v for k, v in doc.items() if k != "charts"}
    arch["scans"] = [{**s, "hits": [{kk: vv for kk, vv in h.items() if kk != "draw"} for h in s["hits"]]} for s in scans]
    (ARCH / f"{session}.json").write_text(json.dumps(arch, indent=1, default=_js), encoding="utf-8")
    return doc


if __name__ == "__main__":
    d = run(force="--force" in sys.argv, fund_refresh="--no-fund" not in sys.argv)
    if d:
        print(f"chart scans {d['session']}: {d['headline']} {d['held_line']} · {d['status']} · {d['seconds']}s")
        for s in d["scans"]:
            print(f"  {s['title']}: {s['count']} ({s['verdict']}){' · ' + s['reason'] if s['reason'] else ''}")
