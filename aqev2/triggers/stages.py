"""ONE FUNNEL before any GO (PM, 18 Dec 2026, after the 17 Dec session: "No setup, no funnel process from weather to money to triggers,
stale data. All wtf. Fix it!").

On 17 Dec seven or more names went GO, all Health Care (10th of the 11 sector funds that day and fading over 5 days), most gone in
30-40 minutes. Four of them (RVTY, MOH, MRVI, HAE) had no set-up at all: only the desk's standard levels. None had a committee ADVANCE.
This module is the funnel every name passes, in order, before it can be GO. Each stage reads something the desk already wrote; nothing
here invents a level or sets a size.

  1 Weather    the desk's Weather (live at every check while the market is open; the close in the book). CONTEXT ONLY (PM ruled 19 Dec:
               "Drop weather as block, that's always been the original ask"): it is said on every line and in every push and it holds
               nothing. The Entry Scanner's no-buy "the market reads risk off" is not a hold anywhere (is_weather_hold). A missing weather
               read is said, LOUD, and holds nothing.
  2 Money      Where the money is. The name's sector or one of its theme baskets leads on the short-term read (dist/leadership.json:
               the sector is one of the 3 leading over the last 5 sessions, or a theme basket is one of the leading themes), OR the sector
               passes the desk's long strong-sector test and is not fading while the money rotates (the weather does not narrow it: 19 Dec).
               Live, while the market is open: a sector in the bottom 3 of the 11 today and 1 point or more behind the S&P fails
               (review.sector_check, the same words), and a sector in the top 3 today and ahead of the S&P counts as leading now.
               A missing short-term read fails the stage, LOUD (no GO on a guess).
  3 Set-up     a NAMED set-up with its own stop: a Daily Scan Main plan (check line + the scan's stop), a Daily Scan Watch plan whose
               measured odds do not lean down (its chance of +15% beats its chance of -10%), an Entry Scanner set-up (buy point + stop),
               or a TrendScan triangle or wedge that is forming (close above the upper line, stop at the lower line). The desk's standard
               levels (20-day high, 21-day average, 50-day average) and a committee voice's level alone are context only: never a GO.
               A Leadership pass name counts only through its Entry Scanner set-up.
  4 Committee  the AIC: no SKIP majority. ADVANCE, HOLD or "not reviewed" is said plainly with the counts.
  5 Trigger    live, at the cross (tier.py): the set-up's own buy point crossed as it happens (intraday GO stays: PM, 18 Dec 00:18 SGT),
               not past the set-up's do-not-chase line. The stop and its distance are REPORTED ("stop 451.73, 3.1% away"), never a gate
               (FUNNEL.md row 16: the 8% limit was never the PM's). Volume is reported, never a gate (PM, 18 Dec 00:19 SGT: "Just report the volume").
  Data         a name whose last close on file is not the book's session is stale: never armed, listed with its date.

A name that passes stages 1-4 and its data is ARMED (able to GO). One that fails stays on the board, watched as context, and any cross of
its levels reads WATCH with the stage it failed; a named set-up crossing that fails a live check reads TESTING with the failed check.
The page runs the same rule (trFunnelHold in dist/index.html); tests/ui_parity.js keeps the two in step.

ONE LINE PER NAME (FUNNEL.md, "What gets built now": consistency): funnel_read() writes, for every name, the five stages in one order (Weather, Money,
Set-up, Committee, Trigger; Data first when the close is stale) and opens with the ONE stage that stopped it. The monitor (names[tk].funnel_read), the
book (stock.funnel.read, at the close), the GO review and the page (trFunnelRead) all show that same line. Row numbers in the comments are FUNNEL.md's.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIST = HERE.parents[0] / "dist"
THEMES = HERE.parents[0] / "data" / "theme_baskets.json"

STD = "Desk standard levels"
WEATHER_SHARE = 0.5      # FUNNEL.md row 1: the word only (half the weather signals good or better = not risk-off); context, never a hold (PM 19 Dec)
WEATHER_HOLD_RE = re.compile(r"(the )?market (reads )?risk[- ]off", re.I)   # the Entry Scanner's weather no-buy: context only (PM 19 Dec)


def is_weather_hold(text) -> bool:
    """A no-buy or hold that only reads the Weather ("the market reads risk off"). PM ruled 19 Dec: the Weather never blocks; it is dropped
    from every hold list (book, arm, Execution List, signals) and stays on the page as context."""
    return bool(WEATHER_HOLD_RE.search(str(text or "")))
LIVE_TOP = 3             # FUNNEL.md row 4: desk default, no PM ruling (the number 3): a sector fund in the top 3 of 11 today, ahead of the S&P, leads now
STAGE_WORD = {"weather": "Weather", "money": "Money", "setup": "Set-up", "committee": "Committee", "data": "Data", "trigger": "Trigger", "held": "Held"}
STAGE_ORDER = ("data", "weather", "money", "setup", "committee", "trigger")   # the funnel's order; the first stage that fails is the ONE that stopped the name
LEAD_NAME = {"Health Care": "Health Care", "Healthcare": "Health Care", "Communication Services": "Communication", "Consumer Discretionary": "Discretionary",
             "Consumer Staples": "Staples"}


def _ord(n) -> str:
    n = int(n)
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def _num(x) -> str:
    return "–" if x is None else f"{x:,.2f}"


def _day(iso) -> str:
    mon = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return f"{int(iso[8:10])} {mon[int(iso[5:7]) - 1]}" if iso and len(iso) >= 10 else (iso or "an unknown day")


def _load(p: Path):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


# ------------------------------------------------------------------ stage 1: weather
def weather_read(met, of, word=None, live=False, at=None) -> dict:
    """FUNNEL.md row 1 (PM ruled 19 Dec): the Weather is context only; it never stops or narrows anything.
    {met, of, risk_off, line}. Risk-off = fewer than half the signals good (or the Weather's own word says RISK OFF): the word, said. Missing: said."""
    if met is None or not of:
        return {"met": None, "of": None, "risk_off": None, "ok": True,
                "line": "Weather: not in hand at this check (context only: it never holds a name)"}
    off = (met / of) < WEATHER_SHARE or "OFF" in str(word or "").upper()
    return {"met": met, "of": of, "risk_off": off, "ok": True,
            "line": f"Weather: {'risk-off' if off else 'risk-on'}, {met} of {of} signals good" + (f" (live, {at})" if live and at else " (at the last close)" if not live else "")
                    + "; context only"}


# ------------------------------------------------------------------ stage 2: money (at the close)
def money_table(leadership: dict | None, strong_etfs, strong_status: str | None = "OK") -> dict:
    """FUNNEL.md rows 2 (the long strong-sector test, PM 5 Dec) and 3 (the short-term lead, PM merge of #224).
    The close's money read per sector fund: {status, reason, etfs: {ETF: {name, short_lead, long_ok, fading, rank_1d, rank_5d, rotation, text}},
    lead_themes, rotation}. A missing short-term read is LOUD and no sector passes on it."""
    L = leadership or {}
    if L.get("status") not in ("OK", "PARTIAL") or not isinstance(L.get("sectors"), list):
        why = L.get("reason") or "the short-term read from Where the money is (dist/leadership.json) is not on the desk"
        return {"status": "MISSING", "reason": why, "etfs": {}, "lead_themes": [], "rotation": {"flag": False, "text": None}, "as_of": L.get("as_of")}
    rot = L.get("rotation") or {}
    lead = set(L.get("leaders_short") or [])
    strong = set(strong_etfs or [])
    out = {}
    for r in L["sectors"]:
        e = r.get("etf")
        if not e:
            continue
        fading = r.get("rotation") == "fading" and bool(rot.get("flag"))
        bits = [f"{_ord(r['rank_1d'])} of 11 on the day" if r.get("rank_1d") else None, f"{_ord(r['rank_5d'])} over 5 days" if r.get("rank_5d") else None]
        out[e] = {"name": r.get("name") or e, "short_lead": r.get("name") in lead, "long_ok": e in strong and not fading, "strong": e in strong, "fading": fading,
                  "rank_1d": r.get("rank_1d"), "rank_5d": r.get("rank_5d"), "rotation": r.get("rotation"), "text": ", ".join(b for b in bits if b)}
    return {"status": "OK", "reason": None, "etfs": out, "lead_themes": list(L.get("leaders_short_themes") or []), "as_of": L.get("as_of"),
            "rotation": {"flag": bool(rot.get("flag")), "text": rot.get("text")}, "strong_status": strong_status}


def theme_members(path: Path | None = None) -> dict:
    """{ticker: [basket names]} from the desk's theme baskets."""
    d = _load(path or THEMES) or {}
    out: dict[str, list] = {}
    for name, b in (d.get("baskets") or {}).items():
        for t in b.get("constituents") or []:
            out.setdefault(t, []).append(name)
    return out


def money_for(etf: str | None, themes: list, mt: dict, risk_off=None) -> dict:
    """Stage 2 for one name at the close. -> {ok, short_lead, long_ok, etf, sector, themes, line}. `risk_off` is accepted and ignored: the
    Weather never narrows the money stage (PM ruled 19 Dec)."""
    if mt.get("status") != "OK":
        return {"ok": False, "short_lead": False, "long_ok": False, "etf": etf, "sector": None, "themes": [],
                "line": f"Money: the short-term read is missing ({mt.get('reason')}), so no group can be called leading: no GO on a guess"}
    r = (mt.get("etfs") or {}).get(etf) if etf else None
    lth = [t for t in themes if t in set(mt.get("lead_themes") or [])]
    name = (r or {}).get("name") or "its sector"
    short = bool(r and r["short_lead"]) or bool(lth)
    long_ok = bool(r and r["long_ok"])
    ok = short or long_ok
    head = f"Money: {name}" + (f" {r['text']}" if r and r.get("text") else "" if r else " (its sector fund is not known to the desk)")
    if r and r["short_lead"]:
        why = "one of the 3 sectors leading over the last 5 days" + (", moving up" if r.get("rotation") == "rising" else "")
    elif lth:
        why = f"in a leading theme ({', '.join(lth)})"
    elif long_ok:
        why = "strong on the long test and not fading"
    elif r and r.get("strong") and r.get("fading"):
        why = "strong on the long test, but fading while the money rotates"
    else:
        why = "not leading on the short-term read and not strong on the long test"
    return {"ok": ok, "short_lead": short, "long_ok": long_ok, "etf": etf, "sector": name, "themes": lth, "line": f"{head}: {why}"}


# ------------------------------------------------------------------ stage 3: set-ups
def _src_kind(src: str) -> str | None:
    """FUNNEL.md row 6 (Keep: only named set-ups count). Row 7: TrendScan counts ONLY a triangle or wedge: desk default, no PM ruling (his 4 Dec list
    also named Test of anchored VWAP, Stage 2 rising trend and Pattern broke up). Row 10: a committee voice's own level is never a set-up: desk
    default, no PM ruling."""
    if src == "Entry Scanner" or src.startswith("Entry Scanner"):
        return "es"
    if src.startswith("Daily Scan Main") or src.startswith("Daily Scan Watch"):
        return "ds"
    if src.startswith("TrendScan: Triangle or wedge"):
        return "ts"
    return None


def setups(s: dict, triggers: list) -> tuple[dict, list]:
    """The named set-ups on a name, each with its own stop. -> ({acts trigger id: {source, name, level, stop, stop_id, kind}}, notes on levels
    that are not set-ups, in words)."""
    out, notes = {}, []
    wrong = [t for t in triggers if t.get("role") == "wrong" and t.get("level") is not None]
    sc = s.get("scan") or {}
    for t in triggers:
        if t.get("role") != "acts" or t.get("level") is None or t.get("kind") == "open_gap":
            continue
        for src in t.get("sources") or []:
            k = _src_kind(src)
            if not k:
                continue
            if k == "ts" and t.get("kind") != "close_above":
                continue
            st = [w for w in wrong if src in (w.get("sources") or [])]
            if not st:
                notes.append(f"{src} gives {_num(t['level'])} but no stop of its own")
                continue
            if k == "ds" and src.startswith("Daily Scan Watch"):   # FUNNEL.md row 8: desk default, no PM ruling (+15% odds must beat -10%)
                r15, d10 = sc.get("rise15"), sc.get("drop10")
                if r15 is None or d10 is None or r15 <= d10:
                    notes.append(f"its Daily Scan Watch plan at {_num(t['level'])} has the scan's measured odds against it"
                                 + (f" ({r15}% for +15% against {d10}% for -10%)" if r15 is not None and d10 is not None else " (no odds on file)"))
                    continue
            stop = max(st, key=lambda w: w["level"])
            if stop["level"] >= t["level"]:   # FUNNEL.md row 11 (arithmetic: a stop above the buy is not a stop)
                notes.append(f"{src} gives a buy point {_num(t['level'])} with its stop {_num(stop['level'])} not under it")
                continue
            if k == "es":
                nm = "Entry Scanner " + (t.get("setup") or ((t.get("texts") or [""])[0].split(":")[0]) or "set-up").lower()
            elif k == "ds":
                nm = src.split(" #")[0] + (f" ({sc['setup'].lower()})" if sc.get("setup") else "")
            else:
                nm = "TrendScan " + src.split(": ", 1)[1].lower().replace("triangle or wedge", "triangle or wedge forming")
            out[t["id"]] = {"name": nm, "level": t["level"], "stop": stop["level"]}
            break
    return out, notes


# ------------------------------------------------------------------ stage 4: committee
def committee(s: dict) -> dict:
    """FUNNEL.md row 12: no AIC skip majority (4+ of 7 skip). Desk default, no PM ruling."""
    a = s.get("aic") or {}
    if not a.get("verdict"):
        return {"ok": True, "verdict": None, "line": "Committee: not reviewed by the AIC (no skip majority)"}
    c = a.get("counts") or {}
    adv, hold, skip = int(c.get("ADVANCE") or 0), int(c.get("HOLD") or 0), int(c.get("SKIP") or 0) + int(c.get("PASS") or 0)
    voters = int(a.get("voters") or (adv + hold + skip) or 7)
    v = "SKIP" if a["verdict"] == "PASS" else a["verdict"]
    ok = skip * 2 <= voters
    parts = ", ".join(f"{w} {n}" for w, n in sorted((("advance", adv), ("hold", hold), ("skip", skip)), key=lambda x: -x[1]) if n)
    return {"ok": ok, "verdict": v, "line": f"Committee: {v} ({parts or 'no votes on file'})" + ("" if ok else f": {skip} of {voters} voices skip it, a majority")}


# ------------------------------------------------------------------ the static funnel for one name
def funnel_for(s: dict, triggers: list, session: str | None, wx: dict, mt: dict, sector_of: dict, themes_of: dict) -> dict:
    """Stages 1-4 and the data check for one name, at the book's close. -> the stock's `funnel` block."""
    tk = s["ticker"]
    sec = sector_of.get(tk) or {}
    etf = sec.get("etf")
    money = money_for(etf, themes_of.get(tk) or [], mt, wx["risk_off"])
    su, notes = setups(s, triggers)
    cm = committee(s)
    ref = (s.get("ref") or {}).get("close_date")
    data_ok = bool(ref) and (not session or ref == session)   # FUNNEL.md row 13 (Keep: "stale data. All wtf", 17 Dec)
    if su:
        su_line = "Set-up: " + "; ".join(f"{v['name']}, buy {_num(v['level'])}, stop {_num(v['stop'])}" for v in su.values())
    else:
        std = any(STD in (x or "") for t in triggers for x in t.get("sources") or [])
        su_line = ("Set-up: none; " + ("only the desk's standard levels" if std and not notes else "; ".join(notes) if notes else "no module gives it a buy point with its own stop")
                   + ": its levels are context only, never a GO")
    stages = [{"stage": "money", "ok": money["ok"], "line": money["line"]},   # (the weather line is the check's own: said once, in the gate block)
              {"stage": "setup", "ok": bool(su), "line": su_line},
              {"stage": "committee", "ok": cm["ok"], "line": cm["line"]}]
    if not data_ok:
        stages.insert(0, {"stage": "data", "ok": False,
                          "line": (f"Data: its last close on file is {_day(ref)}, not the {_day(session)} session: stale, not armed" if ref
                                   else f"Data: no last close on file for the {_day(session)} session: not armed")})
    failed = next((x for x in stages if not x["ok"]), None)
    f = {"armed": failed is None, "failed": failed["stage"] if failed else None,
         "stages": stages, "setups": su, "etf": etf, "sector": money["sector"], "short_lead": money["short_lead"], "long_ok": money["long_ok"],
         "holds": []}   # (tier.static_holds fills the holds a cross would meet; then can_go and stopped_at are read again: tier.close_read)
    f["stopped_at"], f["can_go"] = stopped_at(f), failed is None
    return f


def why_of(f: dict | None) -> str | None:
    """The stopping stage's line (the page's trFunnelWhy): the first failed stage, or the first hold a cross would meet, in the funnel's order."""
    k = stopped_at(f) if f else None
    x = next((x["line"] for x in (f or {}).get("stages") or [] if not x["ok"] and x["stage"] == k), None)
    if x is None:
        x = next((f"{STAGE_WORD[h[0]]}: a cross would be held: {h[1]}" for h in (f or {}).get("holds") or [] if h[0] == k), None)
    return x or next((x["line"] for x in (f or {}).get("stages") or [] if not x["ok"]), None)


STD_LINE = "Set-up: none; only the desk's standard levels: its levels are context only, never a GO"


def std_funnel(stock: dict, session: str | None, parts: list | None = None) -> dict:
    """The funnel of a name with only the desk's standard levels (about 1,100 names, stored as three numbers in the book): it never passes the
    set-up stage, so it is rebuilt here instead of stored (armed.cand_entry; the page's trStdFunnel does the same). parts = its money and committee
    stages as the book read them (std_meta.parts by the name's `f` indexes), so the book, the arm and the monitor stop it at the SAME stage
    (19 Dec: the book stopped 23 such names at Money while the armed copy, which had no money read, stopped them at Set-up)."""
    ref = (stock.get("ref") or {}).get("close_date")
    pm = {x["stage"]: x for x in parts or []}
    stages = [x for x in (pm.get("money"), {"stage": "setup", "ok": False, "line": STD_LINE}, pm.get("committee")) if x]
    if not ref or (session and ref != session):
        stages.insert(0, {"stage": "data", "ok": False, "line": (f"Data: its last close on file is {_day(ref)}, not the {_day(session)} session: stale, not armed" if ref
                                                                 else f"Data: no last close on file for the {_day(session)} session: not armed")})
    m = pm.get("money") or {}
    f = {"armed": False, "failed": stages[0]["stage"], "stages": stages, "setups": {}, "etf": m.get("etf"), "sector": m.get("sector"),
         "short_lead": bool(m.get("short_lead")), "long_ok": bool(m.get("long_ok")), "holds": [], "can_go": False}
    f["stopped_at"] = stopped_at(f)
    return f


def stopped_at(f: dict | None) -> str | None:
    """THE stopping stage of a name at the close (19 Dec: ONE function; the book, the arm and the monitor all read it): the first stage, in the
    funnel's order, that fails at the close (`stages`) or that would hold a cross of its set-up's buy point (`holds`, tier.static_holds).
    None = able to GO: a cross of its set-up's buy point would be GO (the live checks at the cross still apply)."""
    if not f:
        return "data"
    bad = [x["stage"] for x in f.get("stages") or [] if not x["ok"]] + [h[0] for h in f.get("holds") or []]
    return min(bad, key=STAGE_ORDER.index) if bad else None


def context(book_dir: Path | None = None) -> dict:
    """What the book needs to run funnel_for on every name: weather at the close, the money table, sector and theme membership."""
    d = Path(book_dir or DIST)
    data = _load(d / "data.json") or {}
    sec = (data.get("brief") or {}).get("sectors") or {}
    lead = _load(d / "leadership.json")
    mt = money_table(lead, sec.get("strong_etfs"), "OK" if sec else "MISSING")
    sq = _load(d / "sector_query.json") or {}
    sector_of = {}
    for x in sq.get("sectors") or []:
        for m in x.get("members") or []:
            sector_of[m["ticker"]] = {"etf": x.get("etf"), "sector": x.get("name")}
    return {"money": mt, "sector_of": sector_of, "themes_of": theme_members(), "sq_status": "OK" if sector_of else "MISSING"}


# ------------------------------------------------------------------ the live read (monitor) and the close read (book)
def gate_ctx(weather: dict, sectors: dict | None, at: str | None, live: bool, money: dict | None = None) -> dict:
    """The live part of the funnel, said once per check: {status, live, at, weather {met, of, risk_off, line}, sectors {ETF: {leading_now, lagging, text, fail}}}.
    The page reads it from the status file (`gate`) and the monitor from memory, so both judge a cross on the same numbers."""
    return {"status": "OK", "live": live, "at": at, "weather": weather, "sectors": sectors or {},
            "money_status": (money or {}).get("status", "OK"), "money_reason": (money or {}).get("reason")}


def live_sectors(sr: dict) -> dict:
    """Per sector fund, from review.sector_read (today's live rank + the short-term read): leading now, lagging (the review's sector check fails)."""
    import review as RV
    out = {}

    def fail_of(etf, lv):
        """Why the sector lags, in a few words (the review's sector check decides; its own sentence is longer)."""
        sh = ((sr or {}).get("short") or {}).get(etf) or {}
        rot = ((sr or {}).get("rotation") or {}).get("flag")
        vs = (lv or {}).get("vs_spy_pts")
        bits = []
        if lv and lv.get("rank") and lv["rank"] > lv["of"] - RV.SECTOR_LIVE_LOW and vs is not None and vs <= -RV.SECTOR_LAG_PTS:
            bits.append(f"in the bottom {RV.SECTOR_LIVE_LOW} today, {abs(vs):.1f} points behind the S&P")
        if rot and sh.get("rotation") == "fading":
            bits.append("fading on the short-term read while the money rotates")
        elif rot and (sh.get("rank_3d") or 0) >= RV.SECTOR_SHORT_LOW:
            bits.append(f"{_ord(sh['rank_3d'])} of 11 over 3 days while the money rotates")
        return " and ".join(bits) or "no sector read at this check"

    for etf, lv in ((sr or {}).get("live") or {}).items():
        sc = RV.sector_check({"etf": etf, "sector": lv.get("name")}, sr)
        vs = lv.get("vs_spy_pts")
        out[etf] = {"rank": lv.get("rank"), "of": lv.get("of"), "chg": lv.get("chg_pct"), "vs_spy": vs, "name": lv.get("name"),
                    "leading_now": bool(lv.get("rank") and lv["rank"] <= LIVE_TOP and vs is not None and vs > 0),
                    "lagging": not sc["ok"], "fail": None if sc["ok"] else fail_of(etf, lv),
                    "text": f"{_ord(lv['rank'])} of {lv['of']} sector funds today ({'+' if (lv.get('chg_pct') or 0) >= 0 else ''}{lv.get('chg_pct')}%)" if lv.get("rank") else None}
    for etf, sh in ((sr or {}).get("short") or {}).items():   # no live quote for the fund: the short-term read alone (fading while rotating = lagging)
        if etf in out:
            continue
        sc = RV.sector_check({"etf": etf, "sector": sh.get("name")}, sr)
        out[etf] = {"rank": None, "of": None, "chg": None, "vs_spy": None, "name": sh.get("name"), "leading_now": False, "lagging": not sc["ok"],
                    "fail": None if sc["ok"] else fail_of(etf, None), "text": None}
    return out


def close_ctx(book: dict) -> dict:
    """The gate before the monitor's first check: the close's weather, no live sector rank (the close read decides)."""
    w = book.get("weather") or {}
    return gate_ctx(weather_read(w.get("passed"), w.get("known"), w.get("word")), {}, book.get("built_at"), False, (book.get("funnel_gate") or {}).get("money"))


def hold(s: dict, best: dict | None, ctx: dict | None) -> dict | None:
    """The funnel at the cross (tier.stock_state calls it when a buy level is through now). best = the level that crossed.
    -> None (the gate is off: an old book with no funnel) or {setup (the set-up crossed, or None), word ('Watch' | 'Testing' | None), why [plain],
    lines [one per stage], money_ok}. word None = every stage passes (the trigger's own checks still apply in tier.py)."""
    if ctx is None:
        return None
    f = s.get("funnel")
    wx = ctx.get("weather") or weather_read(None, None)
    if ctx.get("status") == "MISSING":
        line = f"Funnel: {ctx.get('reason') or 'not read at this check'}"
        return {"setup": None, "word": "Watch", "why": [line], "lines": [wx.get("line"), line], "money_ok": False,
                "fails": [("data", line)], "stage_lines": {"data": "Data: " + line, "weather": wx.get("line")}}
    if not f:
        line = "Funnel: not read for this name (the trigger book is older than the funnel rule): no GO until the book is rebuilt"
        return {"setup": None, "word": "Watch", "why": [line], "lines": [wx.get("line"), line], "money_ok": False,
                "fails": [("data", line)], "stage_lines": {"data": "Data: " + line, "weather": wx.get("line")}}
    su = (f.get("setups") or {}).get((best or {}).get("id")) if best else None
    st = {x["stage"]: x for x in f.get("stages") or []}
    sec = (ctx.get("sectors") or {}).get(f.get("etf")) or {}
    # stage 2, live: leading on the short-term read, or strong-and-not-fading, or leading today; never while lagging today (the weather: context only)
    base_ok = bool(f.get("short_lead")) or bool(f.get("long_ok"))
    if ctx.get("money_status") not in (None, "OK"):
        base_ok = False
    money_ok = (base_ok or bool(sec.get("leading_now"))) and not sec.get("lagging")
    mline = (st.get("money") or {}).get("line")
    if mline:   # (a name with only standard levels has no money read: it is context only whatever the money says)
        if sec.get("text"):
            mline += f"; live: {f.get('sector') or 'its sector'} {sec['text']}"
        if sec.get("lagging") and sec.get("fail"):
            mline += f"; lagging today: {sec['fail']}"
        elif not base_ok and sec.get("leading_now"):
            mline += "; it leads today, so it counts as leading now"
    suline = ("Set-up: " + f"{su['name']}, buy {_num(su['level'])}, stop {_num(su['stop'])}") if su else (st.get("setup") or {}).get("line")
    lines = [wx.get("line"), mline, suline, (st.get("committee") or {}).get("line")]
    if "data" in st:
        lines.insert(0, st["data"]["line"])
    # the failures in the funnel's own order (data, money, set-up, committee): the first is the reason. A named set-up held only by the live money
    # read is TESTING; anything else (no set-up, a committee skip majority, stale data) is WATCH
    fails = []
    if "data" in st:
        fails.append(("data", st["data"]["line"]))
    if "money" in st and not money_ok:
        fails.append(("money", mline))
    if not su:
        fails.append(("setup", f"crossed {_num((best or {}).get('level'))}, which is not one of its set-ups' buy points: context only, never a GO" if f.get("setups")
                      else (st.get("setup") or {}).get("line") or "Set-up: none: context only, never a GO"))
    if not (st.get("committee") or {}).get("ok", True):
        fails.append(("committee", st["committee"]["line"]))
    word = None if not fails else "Testing" if all(k == "money" for k, _ in fails) else "Watch"
    why = [fails[0][1]] if fails else []
    sl = {"weather": wx.get("line"), "money": mline, "setup": suline, "committee": (st.get("committee") or {}).get("line")}
    if "data" in st:
        sl["data"] = st["data"]["line"]
    return {"setup": su, "word": word, "why": why, "lines": [x for x in lines if x], "money_ok": money_ok, "fails": fails, "stage_lines": sl}


# ------------------------------------------------------------------ ONE LINE PER NAME (FUNNEL.md, "What gets built now": consistency)
def funnel_read(s: dict, res: dict | None, ctx: dict | None) -> dict:
    """The one funnel line for a name. -> {stopped_at: a STAGE_ORDER key or None (GO), line}.
    The line opens with the answer ("GO: every stage passes." or "Stopped at Money."), then the five stages in one order (Weather, Money, Set-up,
    Committee, Trigger; Data first when the close is stale). The stage named is the FIRST that fails, in that order.
    res = tier.stock_state's result for this check (None at the close: the trigger is not read until the first live check). A cross carries its
    failures tagged by stage (res["fails"]) and its stage lines (res["stage_lines"]); anything else reads the close's stages (s["funnel"]).
    Mirrors the page's trFunnelRead."""
    f = s.get("funnel")
    wx = (ctx or {}).get("weather") or weather_read(None, None)
    st = {x["stage"]: x for x in (f or {}).get("stages") or []}
    r = res or {}
    sl = r.get("stage_lines")
    rows = []   # [(stage, ok, line)] in the funnel's order
    if sl is not None:   # a cross: the funnel's own checks at the cross (stages.hold) and the trigger's, already tagged by stage
        bad = {k for k, _ in r.get("fails") or []}
        if sl.get("data"):
            rows.append(("data", False, sl["data"]))
        rows.append(("weather", True, sl.get("weather") or wx.get("line")))
        for k in ("money", "setup", "committee", "trigger"):
            if sl.get(k):
                rows.append((k, k not in bad, sl[k]))
    else:
        hd: dict = {}
        for k, x in (f or {}).get("holds") or []:   # holds a cross of its set-up would meet (tier.static_holds), on their own stage's row
            hd.setdefault(k, []).append(x)
        if not f:
            rows.append(("data", False, "Data: the funnel was not read for this name (the trigger book is older than the funnel rule): not armed"))
        elif "data" in st:
            rows.append(("data", False, st["data"]["line"]))
        rows.append(("weather", True, wx.get("line")))
        for k in ("money", "setup", "committee"):
            if k in st:
                rows.append((k, bool(st[k]["ok"]) and k not in hd, st[k]["line"] + ("; a cross would be held: " + "; ".join(hd[k]) if k in hd else "")))
        th = ("; a cross would be held: " + "; ".join(hd["trigger"])) if "trigger" in hd else ""
        if res is None:
            rows.append(("trigger", False, "Trigger: not read yet: the price is checked from the first live check of the session" + th))
        else:
            rows.append(("trigger", r.get("cls") == "green" and not th, "Trigger: " + (r.get("word") or "").lower() + (": " + r["reason"] if r.get("reason") else "") + th))
    stop = next((k for k, ok, _ in rows if not ok), None)
    if r.get("cls") == "green" and stop is None:
        head = "GO: every stage passes."
    elif stop is None:   # (a name the stages pass but that is not GO: the trigger has not happened)
        stop, head = "trigger", "Stopped at Trigger."
    else:
        head = f"Stopped at {STAGE_WORD[stop]}."
    # ONE STOPPING STAGE (19 Dec): the line names the first stage that stopped the name; a later stage that would also hold it goes in `also`,
    # never in the line (a later stage that passes stays in the line: its set-up, buy point and stop are facts the PM reads)
    i = next((n for n, (k, _, _) in enumerate(rows) if k == stop), len(rows))
    keep = [x for n, (_, ok, x) in enumerate(rows) if x and (n <= i or ok)]
    also = [x for n, (_, ok, x) in enumerate(rows) if x and n > i and not ok]
    return {"stopped_at": None if head.startswith("GO") else stop, "line": head + " " + " · ".join(keep), "also": also}


def held_read(sentence: str | None) -> dict:
    """A held name's line (FUNNEL.md row 29: never scored as an entry; the held book manages it)."""
    return {"stopped_at": "held", "line": "Held: managed in the held book, never scored as an entry. " + (sentence or "")}
