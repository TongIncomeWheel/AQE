"""Where the money is, live: each sector and theme measured during the US session against today's open, the last close
and last week's close, so the Triggers > Monitor page can say where money is going right now.

Two halves:

  build_ref()  runs inside the Build button (no network). Picks the groups to watch from the desk's own rankings and
               writes their reference closes to dist/money_live_ref.json (+ .js for the page).
                   python aqev2/money_live.py                       # build the reference from the current data
  run_live()   runs on GitHub every 5 minutes while the US market is open, right after the Triggers monitor. One FMP
               quote per symbol (the batch quote is not on the plan), paced at 4 a second.
                   python aqev2/money_live.py --ref aqev2/dist/money_live_ref.json --prev tdata/money_status.json --out tdata/money_status.json
               Outside market hours it prints why and writes nothing (--force checks anyway, for a dry run).

What is watched (picked at the last build):
  * the market: S&P 500 (SPY), Nasdaq 100 (QQQ), Russell 2000 (IWM);
  * all 11 SPDR sector funds, with the desk's rank: the share of each sector's stocks above their 50-day average
    (the same ranking as the Where the money is Summary); strong = passes the desk's ONE strong-sector test
    (market_v2.sector_funnel, PM 5 Dec), weak = bottom 5 on that ranking;
  * every leading theme (the Theme leaders flag: trending up and in the top 20% on 1-month strength) and the 5 weakest
    themes by the Where the money is score (1-month strength + this week's thrust,
    each 0 to 100, ties broken by the month's return): the same ranking as the Summary and Theme leaders charts.
    Each theme is followed through its 5 largest members by market value (equal weight); members off the stock list
    are ranked by dollar volume after those on it.

What each number means (output dist money_status.json; the page reads exactly these names):
  vs_open_pct        move since today's open (a theme = the average of its members' moves)
  vs_prev_close_pct  move on the day, against the last close (FMP's previousClose, else the build's last close)
  vs_week_pct        move against last week's final close
  live_rank          rank on the day (vs_prev_close_pct) among the same kind (sectors among 11, themes among 13)
  rank_move          the build-day rank among the watched groups minus live_rank: +2 = two places higher than at the close
  into / out_of      the 2 sectors and 2 themes up the most / down the most since the open, only if the move is 0.5% or more
  changes            each time a group enters or leaves into / out_of today (at most 50 kept)
A missing source is loud: status + reason, never an empty table. Readings only; no size, no decision.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "triggers"))
import monitor as M  # noqa: E402  (market_phase, load_holidays, _get: the same clock and FMP client as the Triggers monitor)
from common import NY, is_session, sgt_stamp  # noqa: E402

DIST = HERE / "dist"
DATA = HERE / "data"
REF_JSON = DIST / "money_live_ref.json"
REF_JS = DIST / "money_live_ref.js"

MARKET = [("SPY", "S&P 500"), ("QQQ", "Nasdaq 100"), ("IWM", "Russell 2000")]
SECTORS = {"XLK": "Technology", "XLF": "Financials", "XLV": "Health Care", "XLY": "Discretionary", "XLP": "Staples",
           "XLE": "Energy", "XLI": "Industrials", "XLB": "Materials", "XLU": "Utilities", "XLRE": "Real Estate",
           "XLC": "Communication"}
WEAK_THEMES, PER_THEME = 5, 5   # strong themes = every leading theme (the Theme leaders flag), not a top N
SIDE_N = 5            # sectors: bottom 5 weak (strong = the desk's strong-sector test, not a rank)
MOVE_MIN = 0.5        # into / out_of only when the move since the open is at least this many percent
INTO_N = 2            # top 2 / bottom 2 within sectors and within themes
CHANGES_MAX = 50
PACE_S = 0.25         # 4 calls a second, like the Triggers monitor
RANKING_WORDS = ("Sectors: ranked by the share of each sector's stocks above their 50-day average (the Where the money is "
                 "Summary ranking); strong = passes the desk's strong-sector test (half the stocks above the 50-day, the fund in a rising "
                 "trend with strength against the S&P 500 rising, top 5 of those), weak = the bottom 5. Themes: every leading theme (the Theme leaders flag) and the 5 weakest by the "
                 "Where the money is score, 1-month strength plus this week's thrust (each 0 to 100), as on the Summary and "
                 "Theme leaders; each followed through its 5 largest members, equal weight.")


def _js(obj: dict, var: str) -> str:
    return f"window.{var}=" + json.dumps(obj, separators=(",", ":")).replace("<", "\\u003c") + ";\n"


def _ord(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _last_session_before(d: date) -> date:
    d -= timedelta(days=1)
    while not is_session(d):
        d -= timedelta(days=1)
    return d


def _next_session(d: date) -> date:
    d += timedelta(days=1)
    while not is_session(d):
        d += timedelta(days=1)
    return d


def _monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


# ------------------------------------------------------------------ build time
def pick_groups(data: dict, universe: dict, has_price) -> tuple[list, list]:
    """-> (groups, problems). Ranks exactly as the page's money() does. has_price(sym) -> bool."""
    problems, groups = [], []
    for sym, name in MARKET:
        groups.append({"kind": "market", "name": name, "symbol": sym, "members": [sym], "build_rank": None, "build_of": None,
                       "build_side": None, "build_rank_watched": None})
    sec = (data.get("brief") or {}).get("sectors") or {}
    rows = [r for r in (sec.get("rows") or []) if r.get("etf") in SECTORS]
    if sec.get("status") != "OK" or not rows:
        problems.append(f"the sector table is not in this build ({sec.get('status') or 'missing'}), so sectors carry no rank")
        rows = [{"etf": e, "name": n} for e, n in SECTORS.items()]
    a50 = lambda r: ((r.get("breadth") or {}).get("above_50"))  # noqa: E731
    rows = sorted(rows, key=lambda r: (-(a50(r) if a50(r) is not None else -1), -(r.get("chg_1m") or 0)))
    n = len(rows)
    strong_e = set(sec.get("strong_etfs") or [])   # the desk's ONE strong-sector test (market_v2.sector_funnel, PM 5 Dec)
    if rows and sec.get("status") == "OK" and "strong_etfs" not in sec:
        problems.append("the strong-sector test is not in this build, so no sector is marked strong")
    for i, r in enumerate(rows, 1):
        ranked = a50(r) is not None
        side = None if not ranked else "strong" if r["etf"] in strong_e else "weak" if i > n - SIDE_N else "middle"
        groups.append({"kind": "sector", "name": r.get("name") or SECTORS[r["etf"]], "symbol": r["etf"], "members": [r["etf"]],
                       "build_rank": i if ranked else None, "build_of": n if ranked else None, "build_side": side,
                       "build_rank_watched": i if ranked else None,
                       "build_why": f"{a50(r):.0f}% of its stocks above their 50-day average" if ranked else None})
    for e, nm in SECTORS.items():
        if e not in {r["etf"] for r in rows}:
            groups.append({"kind": "sector", "name": nm, "symbol": e, "members": [e], "build_rank": None, "build_of": None,
                           "build_side": None, "build_rank_watched": None, "build_why": None})
    th = data.get("themes") or {}
    bs = [b for b in (th.get("baskets") or []) if b.get("rs_1m") is not None]
    if th.get("status") != "OK" or not bs:
        problems.append(f"the theme table is not in this build ({th.get('status') or 'missing'}), so no themes are watched")
        return groups, problems
    sc = lambda b: (b.get("rs_1m") or 0) + (b.get("thrust") or 0)  # noqa: E731
    bs = sorted(bs, key=lambda b: (-sc(b), -((b.get("ret_pct") or {}).get("1m") or 0)))
    # strong = the Theme leaders tab's own "leading" flag (PM 5-6 Dec: one definition, set upstream); weak = the bottom 5, never a leading one
    lead = [i for i, b in enumerate(bs) if b.get("leading")]
    rest = [i for i in range(len(bs)) if i not in set(lead)]
    picks = [(i + 1, "strong", bs[i]) for i in lead] + [(i + 1, "weak", bs[i]) for i in rest[-WEAK_THEMES:]]
    for w, (rank, side, b) in enumerate(picks, 1):
        dv = {r["ticker"]: (r.get("dv_m") or 0) for r in (b.get("leaders") or [])}
        cand = [m for m in (b.get("members") or []) if has_price(m)]
        cand.sort(key=lambda m: (m not in universe, -((universe.get(m) or {}).get("market_cap") or 0), -dv.get(m, 0)))
        mem = cand[:PER_THEME]
        if not mem:
            problems.append(f"{b.get('display_name') or b.get('name')}: none of its members has a price in the price file")
        nm = b.get("display_name") or b.get("name")
        if nm in {g["name"] for g in groups}:  # names are the keys of into / out_of: never let a theme share a sector's name
            nm += " (theme)"
        groups.append({"kind": "theme", "name": nm, "symbol": None, "members": mem,
                       "build_rank": rank, "build_of": len(bs), "build_side": side, "build_rank_watched": w,
                       "build_why": f"score {sc(b)} of 200 (1-month strength {b.get('rs_1m')}, thrust {b.get('thrust')}); "
                                    f"{len(b.get('members') or [])} names in the basket"})
    return groups, problems


def build_ref(data_path: Path = DIST / "data.json", panel_path: Path = DATA / "panel_daily.parquet",
              universe_path: Path | None = None, out_json: Path = REF_JSON, out_js: Path = REF_JS) -> dict:
    """Pick the groups and store each symbol's reference closes. Never raises: a problem is written as status + reason."""
    import pandas as pd
    universe_path = universe_path or Path(panel_path).parent / "universe.json"
    now = datetime.now(timezone.utc)
    ref = {"status": "OK", "reason": None, "built_at": sgt_stamp(now), "ranking": RANKING_WORDS, "groups": [], "symbols": {}}
    try:
        data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        ref.update(status="MISSING", reason=f"the desk data file could not be read ({type(exc).__name__}), so no groups are picked: press Build data & refresh")
        _write_ref(ref, out_json, out_js)
        return ref
    try:
        uni = json.loads(Path(universe_path).read_text(encoding="utf-8")).get("tickers") or {}
    except Exception:  # noqa: BLE001
        uni = {}
    want = {m for m, _ in MARKET} | set(SECTORS)
    for b in (data.get("themes") or {}).get("baskets") or []:
        want |= set(b.get("members") or [])
    try:
        panel = pd.read_parquet(panel_path, columns=["date", "ticker", "close"], filters=[("ticker", "in", sorted(want))])
    except Exception as exc:  # noqa: BLE001
        ref.update(status="MISSING", reason=f"the price file could not be read ({type(exc).__name__}), so there are no reference closes: press Build data & refresh")
        _write_ref(ref, out_json, out_js)
        return ref
    sys.path.insert(0, str(HERE))
    from sessions import cap  # never a part-day bar
    panel = cap(panel)
    panel["date"] = pd.to_datetime(panel["date"]).dt.date
    panel = panel.dropna(subset=["close"]).sort_values(["ticker", "date"])
    if panel.empty:
        ref.update(status="MISSING", reason="the price file holds none of the watched symbols: press Build data & refresh")
        _write_ref(ref, out_json, out_js)
        return ref
    ref_session = panel["date"].max()
    tail = {t: g.tail(12) for t, g in panel.groupby("ticker")}
    # a symbol counts only if it traded at the latest session (a stale or delisted name would distort its group)
    has_price = lambda s: s in tail and tail[s]["date"].iloc[-1] == ref_session  # noqa: E731
    groups, problems = pick_groups(data, uni, has_price)
    for_session = _next_session(ref_session)
    week_date = _last_session_before(_monday(for_session))
    syms = sorted({m for g in groups for m in g["members"]})
    for s in syms:
        if s not in tail:
            problems.append(f"{s} has no price in the price file")
            continue
        g = tail[s]
        wk = g[g["date"] <= week_date]
        ref["symbols"][s] = {"prev_close": round(float(g["close"].iloc[-1]), 4), "prev_date": g["date"].iloc[-1].isoformat(),
                             "week_close": round(float(wk["close"].iloc[-1]), 4) if len(wk) and wk["date"].iloc[-1] == week_date else None,
                             "week_date": week_date.isoformat(),
                             "closes": [[d.isoformat(), round(float(c), 4)] for d, c in zip(g["date"], g["close"])]}
    ref.update(ref_session=ref_session.isoformat(), session_date=for_session.isoformat(), week_close_date=week_date.isoformat(),
               groups=groups, calls_per_run=len(syms) + 1,
               counts={"market": 3, "sectors": sum(g["kind"] == "sector" for g in groups), "themes": sum(g["kind"] == "theme" for g in groups),
                       "symbols": len(syms)})
    if problems:
        ref.update(status="PARTIAL", reason="; ".join(problems)[:600])
    _write_ref(ref, out_json, out_js)
    return ref


def _write_ref(ref: dict, out_json: Path, out_js: Path) -> None:
    Path(out_json).write_text(json.dumps(ref, indent=1), encoding="utf-8")
    Path(out_js).write_text(_js(ref, "AQE_MONEY_REF"), encoding="utf-8")


# ------------------------------------------------------------------ market hours
def fmp_quote(sym: str) -> dict | None:
    r = M._get("quote?symbol=" + urllib.parse.quote(sym))
    time.sleep(PACE_S)
    return r[0] if isinstance(r, list) and r and isinstance(r[0], dict) else None


def fmp_aftermarket(sym: str) -> dict | None:
    r = M._get("aftermarket-quote?symbol=" + urllib.parse.quote(sym))
    time.sleep(PACE_S)
    return r[0] if isinstance(r, list) and r else None


def _ref_close(info: dict, before: date, must_be: date) -> float | None:
    """The reference close dated on `must_be` (the last session before `before`), or None if the reference is older."""
    rows = [(d, c) for d, c in (info or {}).get("closes") or [] if d < before.isoformat()]
    if rows and rows[-1][0] == must_be.isoformat():
        return rows[-1][1]
    return None


def _pct(a, b):
    return round((a / b - 1) * 100, 2) if (a is not None and b not in (None, 0)) else None


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 2) if xs else None


def _sgn(v: float) -> str:
    return "flat" if abs(v) < 0.05 else f"up {abs(v):.1f}%" if v > 0 else f"down {abs(v):.1f}%"


def _names(xs: list[str]) -> str:
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def _state(name: str, into: list, out_of: list) -> str:
    return "into" if name in into else "out of" if name in out_of else "middle"


def run_live(ref_path: Path, out_path: Path, prev_path: Path | None = None, force: bool = False, now: datetime | None = None,
             holidays: dict | None = None, quote=fmp_quote, pm_quote=fmp_aftermarket) -> dict | None:
    now = now or datetime.now(timezone.utc)
    ph = M.market_phase(now, M.load_holidays() if holidays is None else holidays)
    pre = ph["phase"] == "premarket"   # 08:00-09:30 ET: sectors and themes against the last close, from the bid/ask mid (no open yet)
    if ph["phase"] not in ("open", "premarket") and not force:
        print(f"skip: {ph.get('why') or 'the market has closed for the day'}")
        return None
    session = date.fromisoformat(ph["session_date"])
    checked = sgt_stamp(now)
    out = {"status": "OK", "reason": None, "checked_at": checked, "checked_at_iso": now.isoformat(timespec="seconds"),
           "session_date": ph["session_date"], "ref_session": None, "phase": ph["phase"], "forced": bool(force and ph["phase"] not in ("open", "premarket")),
           "headline": None, "groups": [], "into": [], "out_of": [], "changes": []}
    try:
        prev = json.loads(Path(prev_path).read_text(encoding="utf-8")) if prev_path and Path(prev_path).exists() else {}
    except Exception:  # noqa: BLE001
        prev = {}
    try:
        ref = json.loads(Path(ref_path).read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        ref = {"status": "MISSING", "reason": f"the reference file could not be read ({type(exc).__name__})"}
    if ref.get("status") == "MISSING" or not ref.get("groups"):
        out.update(status="MISSING", headline="Where the money is cannot be read live today.",
                   reason=f"No groups to watch: {ref.get('reason') or 'the reference file is empty'}. Rebuild the desk (Build data & refresh) so the money reference is written.")
        Path(out_path).write_text(json.dumps(out, indent=1), encoding="utf-8")
        return out
    out["ref_session"] = ref.get("ref_session")
    prev_day = _last_session_before(session)
    week_day = _last_session_before(_monday(session))
    syms = sorted({m for g in ref["groups"] for m in g["members"]})
    px, missing, stale = {}, [], []
    for s in syms:
        if pre:
            r = M.premarket_price(pm_quote(s), now)
            if not r["reliable"]:
                missing.append(s)
                continue
            info = ref["symbols"].get(s) or {}
            px[s] = {"price": r["mid"], "vs_open": None, "vs_prev": _pct(r["mid"], _ref_close(info, session, prev_day)), "vs_week": _pct(r["mid"], _ref_close(info, _monday(session), week_day))}
            continue
        q = quote(s)
        price = (q or {}).get("price")
        if not q or price in (None, 0):
            missing.append(s)
            continue
        qd = datetime.fromtimestamp(q["timestamp"], NY).date().isoformat() if q.get("timestamp") else None
        if qd and qd != ph["session_date"] and not force:
            stale.append(s)
            continue
        info = ref["symbols"].get(s) or {}
        pc = q.get("previousClose") or _ref_close(info, session, prev_day)
        wk = _ref_close(info, _monday(session), week_day)
        op = q.get("open") or None
        px[s] = {"price": price, "vs_open": _pct(price, op), "vs_prev": _pct(price, pc), "vs_week": _pct(price, wk)}
    groups = []
    for g in ref["groups"]:
        got = [px[m] for m in g["members"] if m in px]
        row = {"kind": g["kind"], "name": g["name"], "symbol": g.get("symbol"), "members": g["members"], "priced": len(got), "of": len(g["members"]),
               "vs_open_pct": None, "vs_prev_close_pct": None, "vs_week_pct": None, "build_rank": g.get("build_rank"),
               "build_of": g.get("build_of"), "build_side": g.get("build_side"), "build_rank_watched": g.get("build_rank_watched"),
               "live_rank": None, "live_of": None, "rank_move": None, "note": None}
        if g.get("symbol") and got:
            row["price"] = got[0]["price"]
        if g["members"] and len(got) >= math.ceil(len(g["members"]) / 2):
            row.update(vs_open_pct=_mean(x["vs_open"] for x in got), vs_prev_close_pct=_mean(x["vs_prev"] for x in got),
                       vs_week_pct=_mean(x["vs_week"] for x in got))
            if len(got) < len(g["members"]):
                row["note"] = f"{len(got)} of {len(g['members'])} members priced: {', '.join(m for m in g['members'] if m not in px)} had no live price"
        else:
            row["note"] = f"no reading: {len(got)} of {len(g['members'])} members had a live price"
        groups.append(row)
    for kind in ("market", "sector", "theme"):
        ks = [r for r in groups if r["kind"] == kind]
        ok = sorted([r for r in ks if r["vs_prev_close_pct"] is not None], key=lambda r: -r["vs_prev_close_pct"])
        for i, r in enumerate(ok, 1):
            r["live_rank"], r["live_of"] = i, len(ks)
            if r.get("build_rank_watched") is not None:
                r["rank_move"] = r["build_rank_watched"] - i
    into, out_of, open_rank = [], [], {}
    mk = "vs_prev_close_pct" if pre else "vs_open_pct"   # premarket there is no open: movers are read against the last close
    for kind in ("sector", "theme"):
        ks = sorted([r for r in groups if r["kind"] == kind and r[mk] is not None], key=lambda r: -r[mk])
        for i, r in enumerate(ks, 1):
            open_rank[r["name"]] = (i, len([x for x in groups if x["kind"] == kind]), kind)
        into += [r["name"] for r in ks[:INTO_N] if r[mk] >= MOVE_MIN]
        out_of += [r["name"] for r in ks[::-1][:INTO_N] if r[mk] <= -MOVE_MIN and r["name"] not in into]
    by = {r["name"]: r for r in groups}
    # changes: only when a group enters or leaves into / out_of; today's only, newest last, at most 50
    same_day = prev.get("session_date") == ph["session_date"]
    p_into, p_out = (prev.get("into") or [], prev.get("out_of") or []) if same_day else ([], [])
    changes = list(prev.get("changes") or []) if same_day else []
    for r in groups:
        if r["kind"] == "market":
            continue
        a, b = _state(r["name"], p_into, p_out), _state(r["name"], into, out_of)
        if a == b:
            continue
        rk = open_rank.get(r["name"])
        since = "in the premarket" if pre else "since the open"
        where = f", now {_ord(rk[0])} of {rk[1]} {rk[2]}s" if rk else ""  # the move already says "since the open" / "in the premarket"
        mv = f"{_sgn(r[mk])} {since}" if r[mk] is not None else "no live price"
        why = mv + where + ("" if b != "middle" else "; back inside the 0.5% band or no longer among the two biggest movers")
        changes.append({"at": checked, "name": r["name"], "kind": r["kind"], "from": a, "to": b, "why": why})
    out.update(groups=groups, into=into, out_of=out_of, changes=changes[-CHANGES_MAX:],
               quotes_ok=len(px), quotes_wanted=len(syms), quotes_missing=missing, quotes_stale=stale, calls=len(syms) + 1,
               ranking=ref.get("ranking"))
    out["headline"] = headline(by, into, out_of, out["forced"], pre)
    if pre:
        out["premarket"] = True   # the page's third column reads "Premarket" (vs last close) instead of "Since the open"
    bad = missing + stale
    if bad:
        out["status"] = "MISSING" if len(bad) > 0.5 * len(syms) else "PARTIAL"
        out["reason"] = (f"{len(bad)} of {len(syms)} symbols had no live price ({', '.join(bad)[:300]}); "
                         + ("too many to read the groups." if out["status"] == "MISSING" else "their groups are read from the members that did."))
    if ref.get("status") == "PARTIAL":
        out["reason"] = ((out["reason"] + " ") if out["reason"] else "") + f"At the build: {ref.get('reason')}"
        out["status"] = "PARTIAL" if out["status"] == "OK" else out["status"]
    if ref.get("ref_session") and ref["ref_session"] != prev_day.isoformat():
        out["ref_stale"] = (f"The groups were picked at the {ref['ref_session']} close; the desk has not been rebuilt since, "
                            f"so the build ranks are older than yesterday's close.")
    Path(out_path).write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def headline(by: dict, into: list, out_of: list, forced: bool = False, pre: bool = False) -> str:
    """One plain sentence, answer first: where money is going since the open, then any turn, then the market on the day."""
    spy = (by.get("S&P 500") or {}).get("vs_prev_close_pct")
    mkt = (f"The S&P 500 is indicated {_sgn(spy)} in the premarket." if pre else f"The S&P 500 is {_sgn(spy)} on the day.") if spy is not None else "The S&P 500 has no live price."
    since = "in the premarket" if pre else "since the open"
    mv = lambda n: f"{n} ({_sgn(by[n]['vs_prev_close_pct' if pre else 'vs_open_pct'])})"  # noqa: E731
    be = lambda xs: "is" if len(xs) == 1 else "are"  # noqa: E731
    if into and out_of:
        s = f"Money is going into {_names([mv(n) for n in into])} {since}; {_names([mv(n) for n in out_of])} {be(out_of)} being sold."
    elif into:
        s = f"Money is going into {_names([mv(n) for n in into])} {since}; nothing is being sold hard (no group down 0.5% or more)."
    elif out_of:
        s = f"{_names([mv(n) for n in out_of])} {be(out_of)} being sold {since}; no group is up 0.5% or more."
    else:
        s = f"No sector or watched theme has moved 0.5% either way {since}."
    up_weak = [n for n in into if by[n].get("build_side") == "weak"]
    down_strong = [n for n in out_of if by[n].get("build_side") == "strong"]
    if up_weak:
        s += f" A turn: {_names(up_weak)} {'was' if len(up_weak) == 1 else 'were'} among the weakest at the last close."
    if down_strong:
        s += f" A turn: {_names(down_strong)} {'was' if len(down_strong) == 1 else 'were'} among the strongest at the last close."
    s += " " + mkt
    return ("Dry run outside market hours (last prices, not live): " + s) if forced else s


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--ref", default=str(REF_JSON))
    ap.add_argument("--out", help="live mode: write the money status here (without it, build the reference)")
    ap.add_argument("--prev", default=None)
    ap.add_argument("--force", action="store_true", help="live mode: check even if the market is closed (dry run)")
    ap.add_argument("--data", default=str(DIST / "data.json"))
    ap.add_argument("--panel", default=str(DATA / "panel_daily.parquet"))
    a = ap.parse_args()
    if a.out:
        s = run_live(Path(a.ref), Path(a.out), Path(a.prev or a.out), a.force)
        if s:
            print(f"{s['status']} · {s['checked_at']} · prices {s.get('quotes_ok', 0)}/{s.get('quotes_wanted', 0)} · {s['headline']}")
            if s["status"] == "MISSING":
                sys.exit(1)
    else:
        r = build_ref(Path(a.data), Path(a.panel))
        c = r.get("counts") or {}
        print(f"money_live_ref {r['status']} · {r.get('ref_session')} close · {c.get('sectors', 0)} sectors, {c.get('themes', 0)} themes, "
              f"{c.get('symbols', 0)} symbols ({r.get('calls_per_run', 0)} calls a run)" + (f" · {r['reason']}" if r.get("reason") else ""))
        if r["status"] == "MISSING":
            sys.exit(1)
