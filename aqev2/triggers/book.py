"""Builds the trigger book: dist/triggers.json + triggers.js (window.AQE_TRIGGERS), from the six sources.

    python aqev2/triggers/book.py

Runs after the desk build (it reads the Daily Scan, Entry Scanner, TrendScan, AIC archive and house view). Then checks every
trigger once against each stock's LAST CLOSE (PM 3 Dec: always re-check against the latest close, whatever the source's date),
so the page shows a reading even before the monitor has run. The monitor (monitor.py) refreshes it live.
AQE makes no decision and sets no size: these are readings and levels only.
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check  # noqa: E402
import sources as S  # noqa: E402
import weather as W  # noqa: E402
import flag as F  # noqa: E402
import funnel as FN  # noqa: E402
import tier as T  # noqa: E402
import candidates as CD  # noqa: E402
import armed as AR  # noqa: E402
import paper as P  # noqa: E402
import held as HB  # noqa: E402
import stages as SG  # noqa: E402
import tactics as TC  # noqa: E402
from common import SGT, sgt_stamp  # noqa: E402

DIST = S.DIST


def build_execution_list(book: dict, fctx: dict, wx_close: dict) -> dict:
    """The Execution List (daily_scan/execution_list.build) from the Entry Scanner's rows, the money rule (stages.money_for), the levels
    (tactics.levels_for); written to dist/execution_list.json. The PM's shortlist is not a list source (PROCESS.md section 1, 19 Dec). The
    committee's ADVANCE names of a run on this session are on it as "Committee pick" with the acts levels this book carries for them (PM, 21 Dec).
    -> the list itself (the book carries it whole). LOUD when it fails."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "daily_scan"))
    import execution_list as EL  # noqa: PLC0415
    try:
        es_doc, why = S._load("entry_scanner.json")
        if not es_doc or es_doc.get("status") not in ("OK", "PARTIAL"):
            raise RuntimeError(why or f"the Entry Scanner is {(es_doc or {}).get('status')}")
        rows = es_doc.get("rows") or []
        ses = es_doc["session"]
        by = {r["ticker"]: r for r in rows}
        stocks = {s_["ticker"]: s_ for s_ in book.get("stocks") or []}
        for tk, v in ((book.get("candidates") or {}).get("names") or {}).items():
            stocks.setdefault(tk, v.get("stock") or {})
        # THE COMMITTEE PICKS (PM, 21 Dec 2026: "Bring in committees advance picks"): the committee file as it stands at this build, and the
        # "acts" levels this book already carries for a name (the levels the old arm took). execution_list.build checks the run's session.
        aic_doc, _aic_why = S._load("aic.json")
        cand = book.get("candidates") or {}

        def acts_of(tk):
            c = AR.cand_entry(cand, tk) if cand.get("names") else None
            return [t for t in (c or {}).get("triggers") or [] if t.get("role") == "acts"]
        want = sorted(set(by) | {n["ticker"] for n in (aic_doc or {}).get("names") or [] if n.get("verdict") == "ADVANCE" and n.get("ticker")})
        bars = TC.panel_bars(want, ses)

        def money_of(r):
            sec = fctx["sector_of"].get(r["ticker"]) or {}
            return SG.money_for(sec.get("etf"), fctx["themes_of"].get(r["ticker"]) or [], fctx["money"])

        def levels_of(tk, r, buy):
            return TC.levels_for(tk, bars.get(tk) or [], r, buy)

        # the desk's ONE Weather word (weather_one.py: RISK ON at 65%+, RISK OFF at 35% or fewer, NEUTRAL between), the book's own word
        bw = str((book.get("weather") or {}).get("word") or "").lower().replace("_", " ")
        word = bw or (lambda m: m.group(1).replace("-", " ") if m else "")(re.match(r"Weather: ([a-z -]+?),", wx_close.get("line") or ""))

        def reads_of(tk):
            s_ = stocks.get(tk) or {}
            a = s_.get("aic") or {}
            # the book's stock row carries only the modules it is ARMED from; the candidates carry every module that wrote a level for it. A
            # name is "on the Daily Scan" when either says so (21 Dec: GKOS, Daily Scan Watch 12, read "not on the Daily Scan" beside its level)
            src = " ".join(list(s_.get("sources") or []) + list((((cand.get("names") or {}).get(tk) or {}).get("stock") or {}).get("sources") or []))
            return {"weather": word or "not read",
                    "committee": (f"{a.get('verdict')} ({(a.get('counts') or {}).get('ADVANCE', 0)} of {a.get('voters') or 7} advance)" if a.get("verdict")
                                  else "not reviewed"),
                    "daily_scan": "on the Daily Scan" if "Daily Scan" in src else "not on the Daily Scan",
                    "trendscan": "on TrendScan" if "TrendScan" in src else "not on TrendScan"}
        held = {n["ticker"] for n in (book.get("held_book") or {}).get("names") or [] if n.get("ticker")}
        doc = EL.build(rows, ses, money_of, levels_of, reads_of=reads_of, held=held, committee=aic_doc, acts_of=acts_of)
    except Exception as exc:  # noqa: BLE001  (LOUD: the monitor's premarket check pushes an alarm on a list that is not built)
        doc = {"status": "MISSING", "reason": f"the Execution List could not be built ({type(exc).__name__}: {exc})", "session": book.get("session"),
               "names": [], "count": 0}
    EL.write(doc, DIST)
    return doc   # the whole list rides in the book too (triggers.js is in the desk's bundle): the Monitor reads it from there


def _ref_charts() -> dict:
    """One chart per stock: the one with the newest last bar (an AIC-only name's chart can be a session older than the scan's).
    TrendScan's daily charts ("TICKER|D") fill in for names no other module charts (a ticked TrendScan name, PM 7 Dec)."""
    out = {}
    for f in ("scan.json", "entry_scanner.json", "aic.json", "chart_scans.json"):
        p = DIST / f
        if p.exists():
            for t, ch in (json.loads(p.read_text(encoding="utf-8")).get("charts") or {}).items():
                if f == "chart_scans.json":
                    if not t.endswith("|D"):
                        continue
                    t = t[:-2]
                    if t in out:
                        continue
                if ch.get("d") and (t not in out or ch["d"][-1] > out[t]["d"][-1]):
                    out[t] = ch
    return out


def _merge(items: list) -> list:
    """Identical levels from different sources become ONE trigger listing every source and wording.
    `cand` (a candidate level a tick brought in, PM 7 Dec) stays True only if every source of the merged level is a candidate."""
    merged: dict[str, dict] = {}
    for it in items:
        if it["role"] == "block_text":
            continue
        it = dict(it)
        it.setdefault("scope", "stock")
        it["id"] = check.trigger_id(it)
        if it["id"] in merged:
            m = merged[it["id"]]
            if it["source"] not in m["sources"]:
                m["sources"].append(it["source"])
            if it["plain"] not in m["texts"]:
                m["texts"].append(it["plain"])
            m["valid_until"] = max(m["valid_until"], it["valid_until"])
            if it.get("who") and it["who"] not in (m.get("who") or ""):
                m["who"] = (m.get("who") + "; " if m.get("who") else "") + it["who"]
            m["session"] = min(m.get("session") or "9", it.get("session") or "9")
            m["gate"] = m.get("gate") or it.get("gate")
            m["vol_mult"] = m.get("vol_mult") or it.get("vol_mult")
            m["vol_ref"] = m.get("vol_ref") or it.get("vol_ref")
            if not (m.get("cand") and it.get("cand")):
                m.pop("cand", None)
        else:
            it["sources"], it["texts"] = [it.pop("source")], [it["plain"]]
            if not it.get("cand"):
                it.pop("cand", None)
            merged[it["id"]] = it
    return list(merged.values())


def _finish(t: dict, charts: dict) -> dict:
    """active_from, the reference bar, and 'already through at the build' (FUNNEL.md row 19: desk default, no PM ruling; a buy point the stock had
    already CLOSED ABOVE is not a fresh breakout: never GO, never an alert, until it closes back under; Undercut and rally levels are triggered by a
    live reclaim instead)."""
    from common import add_sessions
    t["active_from"] = add_sessions(t["session"], 1) if (t.get("session") and t["scope"] != "market") else None  # macro lines are standing levels
    if t["scope"] == "market":
        return t
    ref = _chart_ref(charts.get(t["ticker"]))
    t["ref"] = {"prev_vol": ref.get("prev_vol"), "last_vol": ref.get("volume"), "close_date": ref.get("close_date"), "avg30_vol": ref.get("avg30_vol")}
    # (a Momentum Breakout line is his falling trendline drawn for the NEXT session (PB 478): the last close was under that day's own line, or the
    # grader would read it TRIGGERED, so a close above the next session's value is not "already through")
    if (t["role"] == "acts" and t["kind"] in ("close_above", "price_above") and t.get("level") is not None and t.get("setup_family") not in ("unr", "mb")
            and ref.get("close") is not None and ref["close"] > t["level"]):
        t["through_at_build"] = {"close": ref["close"], "date": ref.get("close_date")}
    return t


def _src_tag(src: str) -> str:
    tag = src.split(" (")[0].split(":")[0]
    return "AIC" if tag.startswith("AIC") else ("Daily Scan" if tag.startswith("Daily Scan") else tag)


def build(write: bool = True) -> dict:
    now = datetime.now(SGT)
    info: dict[str, dict] = {}
    items: list[dict] = []
    ctx_aic: dict = {}

    # the gate, the buy levels and the evidence (desk default, no PM ruling; the PM said yes to the design on 4 Dec night: FUNNEL.md row 31): see funnel.py
    themes = FN.top_themes()
    scan_d, _ = S._load("scan.json")
    srows = {r["ticker"]: r for r in (scan_d or {}).get("rows", [])}
    mem = FN.sq_members()
    info["Entry Scanner"], es, es_rows = FN.entry_scanner()
    es_raw, _ = S._load("entry_scanner.json")
    strong_group = ((es_raw or {}).get("strong_group") or {}).get("tickers")   # the Entry Scanner's one desk-wide list (when it publishes it); the page falls back to the gate's own flag
    strong_sector = ((es_raw or {}).get("strong_sector") or {}).get("tickers")  # stocks in a strong sector: the desk's ONE strong-sector test (PM 5 Dec)
    info["AIC"], ai, aic_per = FN.aic()
    info["Daily Scan"], rb, rb_names, _ = FN.open_rebounds()
    info["TrendScan"], ts_ev = FN.trendscan_evidence(themes)
    ctx_aic = aic_per
    info["Today's shortlist"], sl = S.shortlist()
    base = es + ai + rb
    info["Market read"], mk = S.market_read()
    info["Adhoc insights"], ins = S.insights()
    info["Weather"], wx = W.build()
    # candidate levels for every name on every module (PM 7 Dec): watched only when the name is ticked (today's shortlist, below) or armed on the Monitor
    # the pilot watch list (aqev2/pilot/watch.py, PM 10 Dec) is armed by the pilot routine: its names need levels too
    pilot, _ = S._load("pilot_watch.json")
    cand = CD.build(extra=[s_["t"] for s_ in sl if s_.get("t")] + [p_["t"] for p_ in (pilot or {}).get("items") or []])   # a ticked name no module gives a level gets the desk's standard levels (PM, 7 Dec)
    sl_set = {s["t"]: s for s in sl if s.get("t")}
    sl_items = [{**it, "cand": True} for tk in sl_set for it in cand["items"].get(tk, [])]
    items = base + mk + ins + sl_items

    scan_ctx = S.scan_context()
    charts = _ref_charts()
    # a name no module charts gets its daily chart from the AQEv2 price file (PM 7 Dec: every stock on the Monitor has a chart and a last close).
    # STALE DATA (PM, 18 Dec): a module's chart that ends before the session (TrendScan's weekly chart file, an AIC run a session older) is replaced by
    # the price file's chart at the session close, so every name's reference (last close, 30-day volume) is the session's own. A name the price file
    # cannot bring to the session keeps its older chart and is NOT armed (stages.funnel_for: the data check), listed by name with its date.
    every = set(cand["items"]) | set(sl_set) | {it["ticker"] for it in items if it.get("ticker") and it.get("scope", "stock") != "market"}
    pc = refresh_charts(charts, every, cand["session"])
    stocks: dict[str, dict] = {}
    blocked: dict[str, list] = {}
    for it in items:
        if it["role"] == "block_text":
            blocked.setdefault(it["ticker"], []).append({"text": it["plain"], "source": it["source"]})
    for tk_, bl in (cand.get("es_blocked") or {}).items():   # (19 Dec) a ticked or armed name the book's own Entry Scanner lane leaves out carries the
        if not any(b["source"] == "Entry Scanner" for b in blocked.get(tk_, [])):   # scanner's no-buy too, so the book, the arm and the monitor
            blocked.setdefault(tk_, []).extend(bl)                                    # stop it at the same stage

    # merge identical levels from different sources into one trigger with every source listed
    trig = [_finish(t, charts) for t in _merge(items)]
    for t in trig:
        if t["scope"] == "market":
            continue
        tk = t["ticker"]
        s = stocks.setdefault(tk, {"ticker": tk, "name": None, "sector": None, "sources": [], "ref": _chart_ref(charts.get(tk))})
        for src in t["sources"]:
            tag = _src_tag(src)
            if tag not in s["sources"]:
                s["sources"].append(tag)
    try:   # the EMA 50 and daily range for the stretch at a cross, for every name the Entry Scanner read (its night stretch was read)
        _sb = TC.panel_bars([t for t in es_rows], cand["session"])
        sref = {t: TC.stretch_ref(_sb.get(t), es_rows.get(t)) for t in _sb}
    except Exception:  # noqa: BLE001  (no price file on this machine: no stretch at the cross, said so on the check)
        sref = {}

    def _fill(tk, s):
        c = ctx_aic.get(tk, {})
        d = scan_ctx.get(tk, {})
        e = next((i for i in es if i["ticker"] == tk), None) or (cand.get("es_entry") or {}).get(tk)
        s["name"] = c.get("name") or d.get("name") or (e or {}).get("name") or (sl_set.get(tk) or {}).get("name") or (ts_ev.get(tk) or {}).get("name")
        s["gate"] = FN.gate_for(srows.get(tk), es_rows.get(tk), mem.get(tk), themes, set(strong_group) if strong_group is not None else None, tk)
        s["evidence"] = FN.evidence_for(tk, srows.get(tk), aic_per, ts_ev)
        s["exempt"] = {"advance": (aic_per.get(tk) or {}).get("verdict") == "ADVANCE", "rebound": tk in rb_names}
        f_ = (aic_per.get(tk) or {}).get("flip") or {}
        s["tags"] = {k: v for k, v in (
            ("Entry Scanner", ["setup"] if e else []),
            ("AIC", (["advance"] if s["exempt"]["advance"] else []) + (["flip"] if (aic_per.get(tk) or {}).get("verdict") == "HOLD" and f_.get("need") == 1 else [])),
            ("Daily Scan", ["rebound"] if s["exempt"]["rebound"] else []),
            ("TrendScan", s["evidence"]["ts"])) if v}
        s["sector"] = c.get("sector") or d.get("sector") or (e or {}).get("sector")
        s["aic"] = {"verdict": c["verdict"], "strength": c.get("strength"), "counts": c.get("counts"), "voters": c.get("voters"),
                    "flip": c.get("flip"), "voices": c.get("voices")} if c else None
        s["scan"] = d or None
        s["entry"] = {"setup": e.get("plain", "").split(":")[0], "triggered": e.get("scanner_triggered"), "status": e.get("scanner_status"),
                      "stop_atr": e.get("stop_atr"), "stop_limit": e.get("stop_limit"),
                      "stop_ok": (e.get("stop_limit") is None or e.get("stop_atr") is None or e["stop_atr"] <= e["stop_limit"])} if e else None
        # the scanner's night stretch and "past the buy point" are a PREVIEW (coordinator 19 Dec, PB 986: "before the order exists, not
        # after the fill"): shown on the card, never a Set-up hold; the stretch is read at the cross on the EMA 50 (tier.stock_state)
        s["blocked_by"] = [b for b in blocked.get(tk, []) if not TC.is_preview(b["text"])]
        s["preview"] = [b for b in blocked.get(tk, []) if TC.is_preview(b["text"])]
        s["stretch_ref"] = sref.get(tk)
        s["shortlisted"] = tk in sl_set
        s["shortlist_why"] = (sl_set.get(tk) or {}).get("why")
        s["has_chart"] = tk in charts
        s["chart_date"] = (charts.get(tk) or {}).get("d", [None])[-1]
        s["fatal_challenges"] = [x for x in (c.get("challenges") or []) if str(x.get("severity", "")).lower() == "fatal"] if c else []
        return s
    for tk, s in stocks.items():
        _fill(tk, s)
    # THE FUNNEL (PM, 18 Dec): weather -> money -> set-up -> committee, and fresh data, read once per name at the close (stages.py)
    ses_now = max([v.get("session") or "" for v in info.values()] or [""]) or None
    fctx = SG.context(DIST)
    _w = wx or {}
    wx_close = SG.weather_read(_w.get("passed"), _w.get("known"), _w.get("word"))
    def _funnel(tk, s, trs):
        s["funnel"] = SG.funnel_for(s, trs, ses_now, wx_close, fctx["money"], fctx["sector_of"], fctx["themes_of"])
        s["funnel"]["read"] = SG.funnel_read(s, None, {"weather": wx_close})   # the ONE line at the close (FUNNEL.md: consistency); the trigger is read live
        return s
    by_tk: dict[str, list] = {}
    for t in trig:
        if t["scope"] != "market":
            by_tk.setdefault(t["ticker"], []).append(t)
    for tk, s in stocks.items():
        _funnel(tk, s, by_tk.get(tk, []))
    # the four cards on Control: what each section contributes, its switches, and the names on the board it touches
    def _names(pred):
        return [{"t": tk, "name": s["name"], "via": pred(s)} for tk, s in sorted(stocks.items()) if pred(s)]
    def _cnt(fs, ns):
        for f in fs:
            f["count"] = sum(1 for n in ns if f["id"] in n["via"])
    ds_f = [{"id": "group", "label": "Strong group", "detail": "a strong sector, leading theme or strong industry (the desk's one tests)", "default": True},
            {"id": "theme", "label": "Strong theme", "detail": "in a leading theme (Theme leaders): " + ", ".join(themes), "default": True},
            {"id": "rs", "label": "RS leader", "detail": "RS rank in the top 20% (the Entry Scanner's leader layer when there is no RS rank)", "default": True},
            {"id": "rebound", "label": "Open rebounds lane", "detail": "Flush or Retrace set-ups. The open check is a skip filter only, never a buy signal: if it opens 2% or more above the prior close it is skipped for the day. "
             "A rebound name is GO only when it has a real buy level (an Entry Scanner set-up or a voice on ADVANCE) that is met and clean. Skips the gate.", "default": True},
            {"id": "lane_gate", "label": "Rebound names need the committee and the odds", "detail": "A rebound name is never GO while the committee is on HOLD or SKIP, or while the scan's odds lean down "
             "(its chance of -10% is at least its chance of +15%). The tile says which.", "default": True},
            {"id": "odds", "label": "Evidence: odds leaning up", "detail": "the scan's chance of +15% beats its chance of -10%: one dot", "default": True}]
    ds_n = _names(lambda s: [x for x, ok in (("group", s["gate"]["group"]), ("theme", s["gate"]["theme"]), ("rs", s["gate"]["rs"]), ("rebound", s["exempt"]["rebound"]),
                                              ("lane_gate", bool(T.lane_block(s))),
                                              ("odds", bool((s["evidence"]["odds"] or {}).get("up")))) if ok])
    ts_f = [{"id": "avwap", "label": "First test of an anchored VWAP", "detail": "evidence: one dot when the name is also in a leading theme", "default": True},
            {"id": "tri_w", "label": "Triangle or wedge (weekly)", "detail": "evidence: one dot, leading theme only", "default": True},
            {"id": "stage2", "label": "Back into a rising trend (Stage 2)", "detail": "evidence: one dot, leading theme only", "default": True},
            {"id": "broke_up", "label": "Any pattern that broke up", "detail": "evidence: one dot, leading theme only", "default": True}]
    ts_n = _names(lambda s: s["evidence"]["ts"])
    es_f = [{"id": "setup", "label": "Set-ups are buy levels", "detail": "the Entry Scanner's buy point and stop, for every set-up that passes its own tests; the gate then decides if the name is watched", "default": True}]
    es_n = _names(lambda s: ["setup"] if "Entry Scanner" in s.get("tags", {}) else [])
    ai_f = [{"id": "advance", "label": "ADVANCE names", "detail": "the voices on ADVANCE give the acts-when levels; always watched, no gate", "default": True},
            {"id": "flip", "label": "Verdict flip badge", "detail": "what would move a name between ADVANCE and HOLD (ADVANCE needs 3 of 7 voices); a HOLD one vote short shows it only if it passes the gate", "default": True},
            {"id": "comm", "label": "Evidence: committee conviction", "detail": "voices on ADVANCE or HOLD at conviction 4 or 5: one dot each, up to 3 (a SKIP vote never counts)", "default": True}]
    ai_n = _names(lambda s: [x for x, ok in (("advance", s["exempt"]["advance"]), ("flip", "flip" in s.get("tags", {}).get("AIC", [])), ("comm", s["evidence"]["committee"] > 0)) if ok])
    # a ticked name is watched on its own module's levels (PM 7 Dec): each card lists the ticked names it gives levels to, with one switch
    cand_tags = {}
    for t in trig:
        if t.get("cand"):
            for src in t["sources"]:
                cand_tags.setdefault(_src_tag(src), set()).add(t["ticker"])
    for k, tks in cand_tags.items():   # the tile's module tag (DS / TS / ES / AIC) for a ticked name's own levels
        for tk in tks:
            tg = stocks[tk].setdefault("tags", {}).setdefault(k, [])
            if "armed" not in tg:
                tg.append("armed")
    for k, fs, ns in (("Daily Scan", ds_f, ds_n), ("TrendScan", ts_f, ts_n), ("Entry Scanner", es_f, es_n), ("AIC", ai_f, ai_n)):
        fs.append({"id": "armed", "label": "Your ticks: this module's own levels",
                   "detail": {"Daily Scan": "a name you tick or arm is watched on the scan's plan: the check line, the do-not-chase line, the stop and the +15% mark",
                              "TrendScan": "a name you tick or arm is watched on its triangle or wedge lines (forming: a close above the upper line acts, a close below the lower line is wrong; "
                                           "broke up: a close back below the upper line is wrong) and its drawn levels; lists with no drawn line give no level",
                              "Entry Scanner": "a name you tick or arm is watched on its set-up's buy point and stop; a Catalyst or daily-routine name with no set-up has no buy point",
                              "AIC": "a name you tick or arm is watched on its voices' own acts-when and wrong-if levels (ADVANCE and HOLD names)"}[k]
                   + ". The gate still holds GO for a name that does not pass it; the tile says so.", "default": True})
        have = {n["t"]: n for n in ns}
        for tk in sorted(cand_tags.get(k, ())):
            if tk in have:
                have[tk]["via"] = have[tk]["via"] + ["armed"]
            else:
                ns.append({"t": tk, "name": stocks[tk]["name"], "via": ["armed"]})
        ns.sort(key=lambda n: n["t"])
    for fs, ns in ((ds_f, ds_n), (ts_f, ts_n), (es_f, es_n), (ai_f, ai_n)):
        _cnt(fs, ns)
    def _sec(k, role, contributes, fs, ns, validity, note=None):
        i = info[k]
        return {"status": i["status"], "reason": i.get("reason"), "session": i.get("session"), "role": role, "contributes": contributes, "filters": fs, "names": ns, "count": len(ns), "validity": validity, "note": note}
    sec = {
        "Daily Scan": _sec("Daily Scan", "gate + evidence + lane", "The gate (strong group or leading theme, and RS leader), the odds evidence, and the Open rebounds lane. It sets no buy level except the lane's open check.", ds_f, ds_n,
                           "The open check is valid for the next session only and is made once, at the open; the gate and the evidence are read from the latest scan."),
        "TrendScan": _sec("TrendScan", "evidence", "Evidence only: a hit (AVWAP test, weekly triangle, Stage 2, broke up) in a leading theme adds a dot to a name that is already on the board. It adds no name and no level.", ts_f, ts_n,
                          "Read from the latest weekly scan; it carries no levels, so nothing expires."),
        "Entry Scanner": _sec("Entry Scanner", "buy levels", "Buy levels: each set-up's buy point and stop. A name must still pass the gate to be watched.", es_f, es_n,
                              f"A buy point and stop are valid for {FN.HORIZON} sessions from the scan; after that date they drop off the board."),
        "AIC": _sec("AIC", "buy levels + evidence", "Buy levels from the voices on ADVANCE (always watched), the flip badge, and conviction evidence. A HOLD name appears only if the Entry Scanner gives it a level and it passes the gate.", ai_f, ai_n,
                    f"A voice's level is valid for the window the voice names, otherwise {FN.HORIZON} sessions from the committee run; after that date it drops off the board."),
    }
    for k, v in sec.items():
        info[k]["count"] = v["count"]
    # Undercut and rally (FUNNEL.md row 27, Keep as part of row 5. PM, 4 Dec: "you only need to watch those in the entry scanner and in strong sectors"; PM, 5 Dec: strong = the desk's ONE
    # strong-sector test): an Entry Scanner UnR set-up is watched only when its stock is in a strong sector (the Entry Scanner's strong_sector list).
    # Those names skip the RS-leader requirement; the rest are kept in the book, marked "not watched", so Details can still list them with the reason.
    # No list published (an older Entry Scanner file): no UnR is watched, and the book says why (loud, never a silent fallback).
    ss_set = set(strong_sector) if strong_sector is not None else set()
    unr_note = None if strong_sector is not None else "The Entry Scanner file carries no strong-sector list, so no undercut-and-rally set-up is watched."
    for tk in sorted({t["ticker"] for t in trig if t.get("setup_family") == "unr" and t["role"] == "acts"}):
        st_ = stocks.get(tk) or {}
        strong = tk in ss_set
        if strong:
            st_.setdefault("exempt", {})["unr"] = True
            continue
        for t in trig:
            if t["ticker"] == tk and t["scope"] != "market" and all(z.startswith("Entry Scanner") for z in t["sources"]):
                t["unwatched"] = "Undercut and rally set-up not in a strong sector: not watched"
        st_["not_watched"] = ("Undercut and rally set-up, but the stock is not in a strong sector: not watched (PM, 4-5 Dec)"
                              if strong_sector is not None else unr_note)
    for tk, e in sl_set.items():  # a shortlisted name with no level in any source is named, loudly, with the reason from each module that lists it
        if tk not in stocks:
            stocks[tk] = _fill(tk, {"ticker": tk, "name": e.get("name"), "sector": None, "sources": [], "ref": _chart_ref(charts.get(tk))})
            stocks[tk]["name"] = stocks[tk]["name"] or e.get("name") or cand["names"].get(tk)
            stocks[tk]["no_levels"] = no_level_text(tk, e, cand)
            _funnel(tk, stocks[tk], [])

    # a scanner/book disagreement is said out loud
    for t in trig:
        if t["role"] == "acts" and t["kind"] == "close_above" and t.get("scanner_triggered") is False:
            ref = stocks[t["ticker"]].get("ref") or {}
            if ref.get("close") and ref["close"] > t["level"]:
                t["note"] = (f"The last close {ref['close']:.2f} is already above {t['level']:.2f}, yet the Entry Scanner still reads this set-up as not triggered "
                             f"(its rule asks for more than the close, see its entry rule). Both are shown; check the chart.")

    book = {"status": "OK", "reason": None, "built_at": sgt_stamp(now), "built_at_iso": now.isoformat(timespec="seconds"),
            "session": max([v.get("session") or "" for v in info.values()] or [""]), "sources": info,
            "market_note": None, "sections": sec, "strong_group": strong_group, "strong_sector": strong_sector, "unr_note": unr_note, "stocks": sorted(stocks.values(), key=lambda s: (not s.get("shortlisted"), s["ticker"])),
            "triggers": sorted(trig, key=lambda t: (t["scope"] != "market", t["ticker"], t["role"], t["level"] or 0)),
            "near_pct": check.NEAR_PCT, "holidays": sorted(__import__("common").HOLIDAYS),
            "rules": ["Every level comes from a module that already wrote it: the Market read, the scans, the committee or TrendScan.",
                      "A close-based level is only confirmed by the close; during the session it reads 'through it now: the close decides'.",
                      "Volume tests use the day's volume so far against a typical day's pattern: approximate until the close.",
                      "AQEv2 makes no decision and sets no size. The PM executes."]}
    def stock_of(tk, trs):
        """A compact stock record for a candidate name (the same fields the tile reads; no charts, no voices' full text)."""
        if tk in stocks:
            s_ = dict(stocks[tk])
        else:
            s_ = {"ticker": tk, "name": cand["names"].get(tk), "sector": None, "ref": _chart_ref(charts.get(tk))}
            _fill(tk, s_)
            s_["shortlisted"] = False
        s_["sources"] = sorted({_src_tag(z) for t in trs for z in t["sources"]})
        s_["tags"] = {k: list(v) for k, v in (s_.get("tags") or {}).items()}
        for k in s_["sources"]:
            if k in ("Daily Scan", "TrendScan", "Entry Scanner", "AIC", "Desk standard levels") and "armed" not in s_["tags"].setdefault(k, []):
                s_["tags"][k].append("armed")
        s_["name"] = s_.get("name") or cand["names"].get(tk)
        if s_.get("aic"):
            s_["aic"] = {k: v for k, v in s_["aic"].items() if k not in ("voices", "flip")}
        if s_.get("gate"):
            s_["gate"] = {k: v for k, v in s_["gate"].items() if k in ("group", "theme", "rs", "rs_rank", "themes")}
        for k in ("no_levels", "fatal_challenges", "shortlist_why", "shortlisted", "has_chart", "chart_date"):
            s_.pop(k, None)
        if all(t["sources"] == [CD.STD_SOURCE] for t in trs):
            # rebuilt from the stock when armed (armed.cand_entry / the page's trCandEntry): it never passes the set-up stage. Its money and committee
            # stages are kept (std_meta.parts), so the arm and the monitor stop it where the book does (19 Dec)
            _funnel(tk, s_, trs)
            s_["_parts"] = [x for x in s_["funnel"]["stages"] if x["stage"] in ("money", "committee")]
            s_.pop("funnel", None)
        else:
            _funnel(tk, s_, trs)
        return s_
    book["candidates"] = candidates_block(cand, stock_of, charts, book["built_at"])
    book["charts"] = {tk: pc[tk] for tk in sorted(stocks) if tk in pc}   # the page's chart for a name on the board that no module charts
    missing = [k for k, v in info.items() if v["status"] != "OK"]
    if missing:
        book["status"] = "PARTIAL"
        book["reason"] = "; ".join(f"{k}: {info[k]['reason']}" for k in missing)
    # reading at build: every trigger against each stock's last close
    quotes = {}
    for tk, s in stocks.items():
        r = s.get("ref") or {}
        if r.get("close") is not None:
            quotes[tk] = {"price": r["close"], "high": r["high"], "low": r["low"], "volume": r["volume"], "date": r.get("close_date"), "prev_close": r.get("prev_close")}
    ctx = {"phase": "closed", "session_date": book["session"], "frac": 1.0, "checked_at": book["built_at"]}
    # a trigger is valid through its own last date: judge against the date of the close it is read against
    items_at_build = {}
    for t in trig:
        q = quotes.get(t["ticker"]) if t["scope"] == "stock" else None
        if t["scope"] == "market":
            q = None
        r = (stocks.get(t["ticker"], {}).get("ref") or {}).get("close_date") or book["session"]
        items_at_build[t["id"]] = check.evaluate(t, q, {**ctx, "session_date": r})
    if wx:
        items_at_build.update(wx.pop("at_build_items"))
        book["weather"] = wx
    else:
        book["weather"] = None
    # the market flag card: the Market read's call + levels read against the build's numbers (S&P from FMP when reachable)
    try:
        hv = json.loads((DIST / "house_view.json").read_text(encoding="utf-8"))
        closes = F.fmp_closes()
        prev_flag = None
        try:
            prev_flag = json.loads((DIST / "triggers.json").read_text(encoding="utf-8")).get("flag")
        except Exception:  # noqa: BLE001
            pass
        nums = (book["weather"] or {}).get("nums") or {}
        book["flag"] = F.compute(hv["days"], closes, closes[-1][1] if closes else None, nums, baseline=(prev_flag or {}).get("baseline"), now_label=book["built_at"])
        if not closes:
            book["flag"]["sp_missing"] = "the S&P 500 price history could not be read at the last data refresh, so S&P levels and U-turns are not checked until the next price check"
    except Exception as exc:  # noqa: BLE001
        book["flag"] = {"status": "MISSING", "reason": f"the market card could not be built: {type(exc).__name__}: {exc}"}
    # the PM's paper book (PM, 8 Dec), marked on the last close the same way the monitor marks it on every check (paper.py: one function)
    pdoc_info = P.read_remote()
    try:
        book["paper"] = P.book_block(charts, stocks, book["built_at"], book["built_at_iso"], doc_info=pdoc_info)
    except Exception as exc:  # noqa: BLE001
        book["paper"] = {"status": "MISSING", "reason": f"The paper book could not be marked at the data refresh ({type(exc).__name__}: {exc}).", "trades": None, "marks": {}}
    # THE HELD BOOK (PM, 18 Dec): the management read of every held name on the last close; the monitor reads it live at every check
    try:
        book["held_book"] = HB.book_block(charts, book["paper"], pdoc_info[0], pdoc_info[1], HB.read_journal(), book["session"], book["built_at"],
                                          book["built_at_iso"], panel_charts=CD.panel_charts)
    except Exception as exc:  # noqa: BLE001
        book["held_book"] = {"status": "MISSING", "reason": f"The held book could not be read at the data refresh ({type(exc).__name__}: {exc}).",
                             "names": [], "alerts": [], "real_positions": None}
    status = {"items": items_at_build}
    # THE CLOSE READ (19 Dec): every name's funnel plus the holds a cross of its set-up would meet at the close (tier.close_read), so "able to GO"
    # means a cross WOULD be a GO, and the book, the arm and the monitor name the same stopping stage (stages.stopped_at)
    call = (book.get("flag") or {}).get("call") if (book.get("flag") or {}).get("status") == "OK" else None
    book_ids: dict[str, set] = {}
    for t in trig:
        book_ids.setdefault(t["ticker"], set()).add(t["id"])
    for tk, s_ in stocks.items():
        T.close_read(s_, by_tk.get(tk, []), call, wx=wx_close, unr_strong=ss_set if strong_sector is not None else set())
    for tk, v in book["candidates"]["names"].items():
        if "std" not in v:
            T.close_read(v["stock"], v["triggers"], call, book_ids=book_ids.get(tk, set()), all_cand=True, wx=wx_close,
                         unr_strong=ss_set if strong_sector is not None else set())
    # the funnel's book-level read (PM, 18 Dec): the money table at the close, the close's weather, the rule in words, and who passes it
    cs = [v["stock"] for v in book["candidates"]["names"].values() if "std" not in v]
    allf = {s_["ticker"]: s_.get("funnel") or {} for s_ in list(stocks.values()) + cs}
    stale_c = sorted({tk for tk, v in book["candidates"]["names"].items()
                      if ((v["stock"].get("ref") or {}).get("close_date") or "") < (book["session"] or "")})
    book["funnel_gate"] = {"status": "OK" if fctx["money"]["status"] == "OK" else "PARTIAL",
                           "reason": None if fctx["money"]["status"] == "OK" else f"Money stage: {fctx['money']['reason']}; no group can pass it, so nothing can be GO",
                           "money": fctx["money"], "weather": wx_close, "rule": SG.__doc__.split("\n\n", 1)[1].strip(),
                           "armed_names": sorted(tk for tk, f in allf.items() if f.get("can_go")),
                           "by_stage": {k: sorted(tk for tk, f in allf.items() if f.get("stopped_at") == k) for k in ("data", "money", "setup", "committee", "trigger")},
                           "spec": "aqev2/triggers/FUNNEL.md",
                           "stale": {tk: (book["candidates"]["names"][tk]["stock"].get("ref") or {}).get("close_date") for tk in stale_c}}
    book["gate_close"] = SG.close_ctx(book)
    # THE EXECUTION LIST (aqev2/PROCESS.md section 1): the only list, written here at the close (the Triggers step has every input) to
    # dist/execution_list.json. The trigger book above stays on the desk as reference levels; it feeds no push.
    book["execution_list"] = build_execution_list(book, fctx, wx_close)
    old_ref = sorted(tk for tk, st_ in stocks.items() if (st_.get("ref") or {}).get("close_date") and st_["ref"]["close_date"] < book["session"])
    book["at_build"] = {"note": "Read against each stock's last close when the book was built. Index levels and manual checks are not read here."
                        + (f" STALE DATA: {len(old_ref)} stock{'s' if len(old_ref) != 1 else ''} have no {book['session']} close in the price file or the desk's files "
                           f"({', '.join(old_ref)}); they are not armed (the funnel's data check) until a build brings them to the session." if old_ref else ""),
                        "stale_ref": old_ref,
                        "summary": check.summarise(book, status), "items": items_at_build}
    # live weather (PM, 17 Dec): the reference closes the monitor compares live prices with (breadth, 52-week highs and lows, 3-month gaps).
    # In triggers.json only: the monitor reads it there; the page does not need it, so triggers.js stays the same size.
    try:
        import live_market as LM
        book["live_ref"] = LM.build_ref(session=book["session"])
    except Exception as exc:  # noqa: BLE001
        book["live_ref"] = {"status": "MISSING", "reason": f"the live reference could not be built ({type(exc).__name__}: {exc}); the monitor reads no live breadth"}
    if write:
        (DIST / "triggers.json").write_text(json.dumps(book, indent=1, default=str), encoding="utf-8")
        page = {k: v for k, v in book.items() if k != "live_ref"}
        (DIST / "triggers.js").write_text("window.AQE_TRIGGERS=" + json.dumps(page, default=str).replace("</", "<\\/") + ";\n", encoding="utf-8")
        try:   # the betas behind the impact radius (PM, 12 Dec), refreshed with the book; the monitor reads them on every check
            import radius as RD
            RD.write_betas()
        except Exception as exc:  # noqa: BLE001
            print(f"betas not refreshed ({type(exc).__name__}: {exc}); the monitor keeps the last dist/betas.json")
    return book


def refresh_charts(charts: dict, tickers, session: str | None, panel_path=None) -> dict:
    """STALE DATA (PM, 18 Dec): every name's reference comes from the session's own close. A name no module charts, or whose module chart ends
    before `session` (TrendScan's weekly chart file, an older AIC run), gets the AQEv2 price file's chart up to and including the session.
    Updates `charts` in place; -> the price-file charts it used. A name the price file cannot bring to the session keeps what it had (and the
    funnel's data check then keeps it from being armed)."""
    need = [tk for tk in set(tickers) if tk and (tk not in charts or (session and ((charts[tk].get("d") or [""])[-1] or "") < session))]
    pc = CD.panel_charts(need, session, panel_path)
    pc = {tk: ch for tk, ch in pc.items() if tk not in charts or (ch.get("d") or [""])[-1] > ((charts[tk].get("d") or [""])[-1] or "")}
    charts.update(pc)
    return pc


def _chart_ref(ch):
    return S._chart_ref(ch)


def _day(iso):
    return T.day_short(iso) if iso else "an earlier session"


def no_level_text(tk: str, e: dict | None, cand: dict) -> str:
    """Why a ticked name has no level, in words, one reason per module that lists it (never a guess)."""
    rs = cand["none"].get(tk) or []
    txt = "On your shortlist, but no module has a level the desk can check, so nothing is watched"
    if rs:
        txt += ": " + "; ".join(rs)
    else:
        txt += f": no module lists it in the {_day(cand.get('session'))} data"
    if e and e.get("ses") and cand.get("session") and e["ses"] < cand["session"]:
        src = re.sub(r"\bTrigger book\b", "the Monitor", e.get("src") or "where from was not saved")
        txt += f". You ticked it on {_day(e['ses'])} ({src}); the {_day(cand['session'])} modules no longer give it a level"
    return txt + "."


def candidates_block(cand: dict, stock_of, charts: dict, built_at: str) -> dict:
    """Every module's levels for every name, compact (no charts): what ARM ALERTS on the Monitor arms. Watched only when armed."""
    names = {}
    std_meta = None
    std_order = {"close_above": 0, "price_below": 1, "close_below": 2}
    for tk, lst in sorted(cand["items"].items()):
        trs = [_finish(t, charts) for t in _merge([{**it, "cand": True} for it in lst])]
        st = stock_of(tk, trs)
        for t in trs:   # compact: ticker, scope, plain and ref are restored when the name is armed (armed.expand / the page's trArmExpand)
            for k in ("name", "sector", "scan_list", "scan_rank", "ticker", "scope", "plain", "ref", "cand"):
                t.pop(k, None)
        if all(t["sources"] == [CD.STD_SOURCE] for t in trs):
            # the desk's standard levels (about 1,100 names): three numbers and their ids; armed.cand_entry / the page's trCandEntry rebuild the levels
            trs.sort(key=lambda t: std_order[t["kind"]])
            t0 = trs[0]
            std_meta = std_meta or {"source": CD.STD_SOURCE, "session": t0["session"], "valid_until": t0["valid_until"], "active_from": t0.get("active_from"),
                                    "roles": [t["role"] for t in trs], "kinds": [t["kind"] for t in trs],
                                    "texts": [t["texts"][0].replace(f"{t['level']:.2f}", "{x}", 1) for t in trs]}
            for k, dv in AR.STD_STOCK_DEFAULTS.items():
                if st.get(k) == dv:
                    st.pop(k)
            fi = []
            for x in st.pop("_parts", None) or []:   # the money and committee stages, stored once each (std_meta.parts) and indexed per name
                parts = std_meta.setdefault("parts", [])
                if x not in parts:
                    parts.append(x)
                fi.append(parts.index(x))
            names[tk] = {"stock": st, "std": [[t["id"], t["level"]] for t in trs], "f": fi}
            continue
        names[tk] = {"stock": st, "triggers": sorted(trs, key=lambda t: (t["role"], t["level"] or 0))}
    reasons, none = [], {}
    for tk, rs in sorted(cand["none"].items()):
        idx = []
        for r in rs:
            if r not in reasons:
                reasons.append(r)
            idx.append(reasons.index(r))
        none[tk] = idx
    std_why = {}   # why each standard-level name has no module level (indexes into none_reasons)
    for tk, rs in sorted((cand.get("standard") or {}).items()):
        for r in rs:
            if r not in reasons:
                reasons.append(r)
        std_why[tk] = [reasons.index(r) for r in rs]
    counts = {}
    for v in names.values():
        for t in v.get("triggers") or []:
            for tag in {_src_tag(z) for z in t["sources"]}:
                counts[tag] = counts.get(tag, 0) + 1
    n_std = sum(1 for v in names.values() if "std" in v)
    if n_std:
        counts["Desk standard levels"] = 3 * n_std
    return {"session": cand.get("session"), "built_at": built_at, "status": cand["status"], "names": names, "none_reasons": reasons, "none": none, "std_meta": std_meta,
            "standard_why": std_why,
            "names_with_levels": len(names), "levels": sum(len(v.get("triggers") or v.get("std") or []) for v in names.values()), "levels_by_module": counts,
            "rule": "Candidate levels are watched only for names you tick (today's shortlist) or arm with ARM ALERTS. The gate still holds GO for a name that does not pass it."}


if __name__ == "__main__":
    b = build()
    s = b["at_build"]["summary"]
    print(f"{b['status']} · {len(b['stocks'])} stocks, {len(b['triggers'])} triggers · {s['headline']}")
    for k, v in b["sources"].items():
        print(f"  {k:18s} {v['status']:8s} {v.get('count', 0):4d} {v.get('reason') or ''}")
