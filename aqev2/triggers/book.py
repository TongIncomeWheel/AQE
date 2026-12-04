"""Builds the trigger book: dist/triggers.json + triggers.js (window.AQE_TRIGGERS), from the six sources.

    python aqev2/triggers/book.py

Runs after the desk build (it reads the Daily Scan, Entry Scanner, TrendScan, AIC archive and house view). Then checks every
trigger once against each stock's LAST CLOSE (PM 3 Dec: always re-check against the latest close, whatever the source's date),
so the page shows a reading even before the 30-minute monitor has run. The monitor (monitor.py) refreshes it live.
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

    # the four sections (PM, 4 Dec evening): each brings names in through filters, and each name carries the section's levels
    themes = FN.top_themes()
    sec: dict[str, dict] = {}
    scan_rows, _ = S._load("scan.json")
    srows = (scan_rows or {}).get("rows", [])
    sec["Daily Scan"], ds = FN.daily_scan(themes, FN.top_industries(srows), FN.top_sectors())
    sec["TrendScan"], ts = FN.trendscan(themes)
    sec["Entry Scanner"], es = FN.entry_scanner()
    sec["AIC"], ai = FN.aic()
    ctx_aic = sec["AIC"].pop("_ctx", {})
    for k, v in sec.items():
        info[k] = {"status": v["status"], "reason": v["reason"], "session": v.get("session"), "count": v["count"], "note": v.get("note")}
    info["Today's shortlist"], sl = S.shortlist()
    base = es + ds + ai
    info["Market read"], mk = S.market_read()
    info["Adhoc insights"], ins = S.insights()
    info["Weather"], wx = W.build()
    items = base + ts + mk + ins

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
        t["ref"] = {k: ref.get(k) for k in ("prev_vol", "avg20_vol")}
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
        s["name"] = c.get("name") or d.get("name") or (e or {}).get("name") or (sl_set.get(tk) or {}).get("name") or next((n.get("name") for v in sec.values() for n in v["names"] if n["t"] == tk and n.get("name")), None)
        s["tags"] = {k: n["via"] for k, v in sec.items() for n in v["names"] if n["t"] == tk}
        s["tt"] = next((n.get("tt") for n in sec["Daily Scan"]["names"] if n["t"] == tk and n.get("tt")), None)
        s["why_in"] = {k: {x: n[x] for x in n if x not in ("t", "name", "via")} for k, v in sec.items() for n in v["names"] if n["t"] == tk}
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
    # a section's name list keeps only names that ended up with at least one level to watch; the rest are counted, not hidden
    for k, v in sec.items():
        kept = [n for n in v["names"] if n["t"] in stocks]
        v["no_level"] = [n["t"] for n in v["names"] if n["t"] not in stocks]
        v["names"] = kept
        v["count"] = len(kept)
        for f in v["filters"]:
            f["count"] = sum(1 for n in kept if f["id"] in n["via"])
        info[k]["count"] = len(kept)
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
            "market_note": None, "sections": sec, "stocks": sorted(stocks.values(), key=lambda s: (not s.get("shortlisted"), s["ticker"])),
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
            quotes[tk] = {"price": r["close"], "high": r["high"], "low": r["low"], "volume": r["volume"], "date": r.get("close_date")}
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
