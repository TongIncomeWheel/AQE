"""Builds the trigger book: dist/triggers.json + triggers.js (window.AQE_TRIGGERS), from the six sources.

    python aqev2/triggers/book.py

Runs after the desk build (it reads the Daily Scan, Entry Scanner, TrendScan, AIC archive and house view). Then checks every
trigger once against each stock's LAST CLOSE (PM 3 Dec: always re-check against the latest close, whatever the source's date),
so the page shows a reading even before the monitor has run. The monitor (monitor.py) refreshes it live.
AQE makes no decision and sets no size: these are readings and levels only.
"""
from __future__ import annotations

import json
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
from common import SGT, sgt_stamp  # noqa: E402

DIST = S.DIST


def _ref_charts() -> dict:
    """One chart per stock: the one with the newest last bar (an AIC-only name's chart can be a session older than the scan's)."""
    out = {}
    for f in ("scan.json", "entry_scanner.json", "aic.json"):
        p = DIST / f
        if p.exists():
            for t, ch in (json.loads(p.read_text(encoding="utf-8")).get("charts") or {}).items():
                if ch.get("d") and (t not in out or ch["d"][-1] > out[t]["d"][-1]):
                    out[t] = ch
    return out


def build(write: bool = True) -> dict:
    now = datetime.now(SGT)
    info: dict[str, dict] = {}
    items: list[dict] = []
    ctx_aic: dict = {}

    # the gate, the buy levels and the evidence (PM design, 4 Dec night): see funnel.py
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
    items = base + mk + ins

    scan_ctx = S.scan_context()
    charts = _ref_charts()
    sl_set = {s["t"]: s for s in sl if s.get("t")}
    stocks: dict[str, dict] = {}
    blocked: dict[str, list] = {}
    for it in items:
        if it["role"] == "block_text":
            blocked.setdefault(it["ticker"], []).append({"text": it["plain"], "source": it["source"]})

    # merge identical levels from different sources into one trigger with every source listed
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
        else:
            it["sources"], it["texts"] = [it.pop("source")], [it["plain"]]
            merged[it["id"]] = it
    trig = list(merged.values())

    from common import add_sessions
    for t in trig:
        t["active_from"] = add_sessions(t["session"], 1) if (t.get("session") and t["scope"] != "market") else None  # macro lines are standing levels
    for t in trig:
        if t["scope"] == "market":
            continue
        tk = t["ticker"]
        ref = _chart_ref(charts.get(tk))
        t["ref"] = {"prev_vol": ref.get("prev_vol"), "last_vol": ref.get("volume"), "close_date": ref.get("close_date"), "avg30_vol": ref.get("avg30_vol")}
        # a buy point the stock had already CLOSED ABOVE at the build is not a fresh breakout (PM, 4 Dec): never GO, never an alert, until it closes back under.
        # Undercut and rally levels are the exception: they are triggered by a live reclaim (check.evaluate).
        if (t["role"] == "acts" and t["kind"] in ("close_above", "price_above") and t.get("level") is not None and t.get("setup_family") != "unr"
                and ref.get("close") is not None and ref["close"] > t["level"]):
            t["through_at_build"] = {"close": ref["close"], "date": ref.get("close_date")}
        s = stocks.setdefault(tk, {"ticker": tk, "name": None, "sector": None, "sources": [], "ref": ref})
        for src in t["sources"]:
            tag = src.split(" (")[0].split(":")[0]
            tag = "AIC" if tag.startswith("AIC") else ("Daily Scan" if tag.startswith("Daily Scan") else tag)
            if tag not in s["sources"]:
                s["sources"].append(tag)
    for tk, s in stocks.items():
        c = ctx_aic.get(tk, {})
        d = scan_ctx.get(tk, {})
        e = next((i for i in es if i["ticker"] == tk), None)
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
        s["blocked_by"] = blocked.get(tk, [])
        s["shortlisted"] = tk in sl_set
        s["shortlist_why"] = (sl_set.get(tk) or {}).get("why")
        s["has_chart"] = tk in charts
        s["chart_date"] = (charts.get(tk) or {}).get("d", [None])[-1]
        s["fatal_challenges"] = [x for x in (c.get("challenges") or []) if str(x.get("severity", "")).lower() == "fatal"] if c else []
    # the four cards on Control: what each section contributes, its switches, and the names on the board it touches
    def _names(pred):
        return [{"t": tk, "name": s["name"], "via": pred(s)} for tk, s in sorted(stocks.items()) if pred(s)]
    def _cnt(fs, ns):
        for f in fs:
            f["count"] = sum(1 for n in ns if f["id"] in n["via"])
    ds_f = [{"id": "group", "label": "Strong group", "detail": "industry rank in the top 30%, or the Entry Scanner's groups layer says strong", "default": True},
            {"id": "theme", "label": "Strong theme", "detail": "in a leading theme (Theme leaders): " + ", ".join(themes), "default": True},
            {"id": "rs", "label": "RS leader", "detail": "RS rank in the top 20% (the Entry Scanner's leader layer when there is no RS rank)", "default": True},
            {"id": "rebound", "label": "Open rebounds lane", "detail": "Flush or Retrace set-ups. The open check is a skip filter only, never a buy signal: if it opens 2% or more above the prior close it is skipped for the day. "
             "A rebound name is GO only when it has a real buy level (an Entry Scanner set-up or a voice on ADVANCE) that is met and clean. Skips the gate.", "default": True},
            {"id": "lane_gate", "label": "Rebound names need the committee and the odds", "detail": "A rebound name is never GO while the committee is on HOLD or PASS, or while the scan's odds lean down "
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
            {"id": "comm", "label": "Evidence: committee conviction", "detail": "voices on ADVANCE or HOLD at conviction 4 or 5: one dot each, up to 3 (a PASS vote never counts)", "default": True}]
    ai_n = _names(lambda s: [x for x, ok in (("advance", s["exempt"]["advance"]), ("flip", "flip" in s.get("tags", {}).get("AIC", [])), ("comm", s["evidence"]["committee"] > 0)) if ok])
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
    # Undercut and rally (PM, 4 Dec: "you only need to watch those in the entry scanner and in strong sectors"; PM, 5 Dec: strong = the desk's ONE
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
    for tk, e in sl_set.items():  # a shortlisted name with no level in any source is named, loudly
        if tk not in stocks:
            stocks[tk] = {"ticker": tk, "name": e.get("name"), "sector": None, "sources": [], "shortlisted": True, "shortlist_why": e.get("why"),
                          "blocked_by": [], "has_chart": tk in charts, "ref": _chart_ref(charts.get(tk)), "aic": None, "scan": None, "entry": None,
                          "no_levels": "On your shortlist, but no module has a level for it yet, so nothing is watched."}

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
    status = {"items": items_at_build}
    old_ref = sorted(tk for tk, st_ in stocks.items() if (st_.get("ref") or {}).get("close_date") and st_["ref"]["close_date"] < book["session"])
    book["at_build"] = {"note": "Read against each stock's last close when the book was built. Index levels and manual checks are not read here."
                        + (f" {len(old_ref)} stocks only have a chart from an earlier session in the desk's files ({', '.join(old_ref[:8])}{'...' if len(old_ref) > 8 else ''}); they are read against that earlier close until the monitor runs." if old_ref else ""),
                        "stale_ref": old_ref,
                        "summary": check.summarise(book, status), "items": items_at_build}
    if write:
        (DIST / "triggers.json").write_text(json.dumps(book, indent=1, default=str), encoding="utf-8")
        (DIST / "triggers.js").write_text("window.AQE_TRIGGERS=" + json.dumps(book, default=str).replace("</", "<\\/") + ";\n", encoding="utf-8")
    return book


def _chart_ref(ch):
    return S._chart_ref(ch)


if __name__ == "__main__":
    b = build()
    s = b["at_build"]["summary"]
    print(f"{b['status']} · {len(b['stocks'])} stocks, {len(b['triggers'])} triggers · {s['headline']}")
    for k, v in b["sources"].items():
        print(f"  {k:18s} {v['status']:8s} {v.get('count', 0):4d} {v.get('reason') or ''}")
