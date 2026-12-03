"""The six sources, each read from the files the desk already publishes. A source that cannot be read says so
(status + reason); it is never an empty list that reads as "nothing today".

Every reader returns (info, items). info = {status, reason, session, count, note}.
An item = {ticker, role, kind, level, plain, source, valid_until, vol_mult, vol_ref, ...}
roles: acts (what makes it actionable), wrong (what makes it wrong), block (a reason not to chase), target (a mark to watch).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from common import add_sessions, read_levels

DIST = Path(__file__).resolve().parents[1] / "dist"
AIC_ARCHIVE = Path(__file__).resolve().parents[1] / "aic" / "archive"
HORIZON = 10  # sessions a level stays live when its source gave no window of its own


def _load(name: str):
    p = DIST / name
    if not p.exists():
        return None, f"{name} is missing"
    try:
        return json.loads(p.read_text(encoding="utf-8")), None
    except Exception as e:  # noqa: BLE001
        return None, f"{name} cannot be read ({e})"


def _bad(reason: str) -> tuple[dict, list]:
    return {"status": "MISSING", "reason": reason, "count": 0}, []


def _chart_ref(ch: dict | None) -> dict:
    """Reference volumes and last close from a stock's chart in the desk's own files."""
    if not ch or not ch.get("c"):
        return {}
    v = [x for x in ch.get("v", []) if x is not None]
    return {"close": ch["c"][-1], "close_date": ch["d"][-1], "prev_close": ch["c"][-2] if len(ch["c"]) > 1 else None,
            "high": ch["h"][-1], "low": ch["l"][-1], "volume": v[-1] if v else None,
            "prev_vol": v[-2] if len(v) > 1 else None,
            "avg20_vol": (sum(v[-21:-1]) / len(v[-21:-1])) if len(v) > 5 else None}


# ---------------------------------------------------------------- Entry Scanner
VOL_BY_SETUP = {"VCP": ("prev", 1.0), "High tight flag": ("prev", 1.0), "Undercut and rally": (None, None), "Episodic pivot": (None, None)}


def entry_scanner():
    d, why = _load("entry_scanner.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return _bad(why or f"Entry Scanner is {d.get('status')}: {d.get('reason')}")
    ses, items, charts = d["session"], [], d.get("charts", {})
    for r in d["rows"]:
        if not (r.get("layers", {}).get("setup", {}).get("ok") and r.get("pivot") and r.get("stop")):
            continue
        fam = next((k for k in VOL_BY_SETUP if r["setup"].startswith(k)), None)
        vref, vm = VOL_BY_SETUP.get(fam, (None, None))
        rule = (d.get("entry_rules") or {}).get(fam, {})
        until = add_sessions(ses, HORIZON)
        base = {"ticker": r["ticker"], "name": r.get("name"), "sector": r.get("sector"), "source": "Entry Scanner",
                "valid_until": until, "session": ses}
        items.append({**base, "role": "acts", "kind": "close_above", "level": r["pivot"], "vol_mult": vm, "vol_ref": vref,
                      "plain": f"{r['setup']}: a close above the buy point {r['pivot']:.2f}" + (f" ({rule.get('trigger')})" if rule.get("trigger") else "")
                      + (f"; {rule.get('volume') if str(rule.get('volume')).startswith('volume') else 'volume ' + str(rule.get('volume'))}" if rule.get("volume") else "") + ".",
                      "scanner_triggered": bool(r.get("triggered")), "scanner_status": r.get("setup_status")})
        items.append({**base, "role": "wrong", "kind": "price_below", "level": r["stop"],
                      "plain": f"Wrong if it trades under the stop {r['stop']:.2f} ({r.get('risk_pct')}% under the buy point)."})
        for b in (r.get("no_buy") or []) + (r.get("warnings") or []):
            items.append({**base, "role": "block_text", "kind": "static", "level": None, "plain": f"Entry Scanner: {b}."})
    n = len({i["ticker"] for i in items})
    return {"status": "OK", "reason": None, "session": ses, "count": n}, items


# ---------------------------------------------------------------- Daily Scan
def daily_scan():
    d, why = _load("scan.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return _bad(why or f"Daily Scan is {d.get('status')}: {d.get('reason')}")
    ses, items = d["session"], []
    for p in d.get("playbook", {}).get("plans", []):
        t = p["ticker"]
        base = {"ticker": t, "source": f"Daily Scan {p['list']} #{p['rank']}", "session": ses, "scan_list": p["list"], "scan_rank": p["rank"]}
        for lv in read_levels(p.get("check_by") or ""):
            w = lv["window"] or 5
            items.append({**base, "role": "acts", "kind": lv["kind"], "level": lv["level"], "valid_until": add_sessions(ses, w),
                          "plain": f"The scan's own check: {p['check_by']}."})
        if p.get("skip_above"):
            items.append({**base, "role": "block", "kind": "price_above", "level": p["skip_above"], "valid_until": add_sessions(ses, 1),
                          "plain": f"Do not chase: the scan says skip the entry if it opens above {p['skip_above']:.2f}."})
        if p.get("stop_if_open_at_close"):
            items.append({**base, "role": "wrong", "kind": "price_below", "level": p["stop_if_open_at_close"],
                          "valid_until": add_sessions(ses, 20),
                          "plain": f"Wrong if it trades under the scan's stop {p['stop_if_open_at_close']:.2f}."})
        if p.get("plus15"):
            items.append({**base, "role": "target", "kind": "price_above", "level": p["plus15"], "valid_until": add_sessions(ses, 20),
                          "plain": f"The scan's +15% mark {p['plus15']:.2f} (the ladder's target within 20 sessions)."})
    return {"status": "OK", "reason": None, "session": ses, "count": len({i['ticker'] for i in items})}, items


def scan_context() -> dict:
    d, _ = _load("scan.json")
    out = {}
    if d:
        for r in d.get("rows", []):
            out[r["ticker"]] = {"list": r["list"], "rank": r["rank"], "setup": r["setup"], "rise15": r["rise15"], "drop10": r["drop10"], "sector": r.get("sector"), "name": r.get("name")}
    return out


# ---------------------------------------------------------------- AIC
def aic():
    arch = sorted(AIC_ARCHIVE.glob("*.json"))
    if not arch:
        return _bad("no AIC run has been archived yet")
    d = json.loads(arch[-1].read_text(encoding="utf-8"))
    if d.get("status") != "OK":
        return _bad(f"the last AIC run is {d.get('status')}: {d.get('reason')}")
    ses, items, ctx, skipped = d["session"], [], {}, 0
    for n in d["names"]:
        t, ver = n["ticker"], n["verdict"]
        ctx[t] = {"verdict": ver, "strength": n.get("strength"), "counts": n.get("counts"), "voters": n.get("voters"), "name": n.get("name"),
                  "sector": n.get("sector"), "challenges": [c for c in (n.get("challenges") or [])]}
        if ver == "PASS":
            continue
        for vid, s in (n.get("stances") or {}).items():
            for field, role in (("acts_when", "acts"), ("wrong_if", "wrong")):
                txt = s.get(field) or ""
                lvls = read_levels(txt)
                for lv in lvls:
                    r_ = role
                    if role == "wrong" and lv["kind"].endswith("above"):
                        r_ = "acts"  # "I am wrong to wait if it closes above N": the break is what makes it actionable
                    items.append({"ticker": t, "role": r_, "kind": lv["kind"], "level": lv["level"], "vol_mult": lv["vol_mult"],
                                  "vol_ref": "avg20" if lv["vol_mult"] else None, "source": f"AIC {vid} ({s['stance'].lower()})", "session": ses,
                                  "valid_until": add_sessions(ses, lv["window"] or HORIZON), "plain": f"{vid.capitalize()}: {txt}"})
                if not lvls:
                    if ver == "ADVANCE":
                        items.append({"ticker": t, "role": role, "kind": "manual", "level": None, "source": f"AIC {vid} ({s['stance'].lower()})", "session": ses,
                                      "valid_until": add_sessions(ses, HORIZON), "plain": f"{vid.capitalize()}: {txt}",
                                      "manual_reason": "a judgement in words: the sentence has no price level code can check"})
                    else:
                        skipped += 1
    from datetime import date
    note = f"The committee reviewed the {ses} session; levels are re-checked against the latest close. {skipped} judgement sentences on hold names have no level and are not turned into records."
    return {"status": "OK", "reason": None, "session": ses, "count": len(ctx), "note": note}, items + [{"_ctx": ctx}]


# ---------------------------------------------------------------- TrendScan
def trendscan(focus: set[str], near_pct: float = 12.0):
    d, why = _load("chart_scans.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return _bad(why or f"TrendScan is {d.get('status')}: {d.get('reason')}")
    ses, items = d.get("week_of") or d["session"], []
    until = add_sessions(d["session"], HORIZON)
    for sc in d["scans"]:
        for h in sc.get("hits", []):
            t = h["ticker"]
            if t not in focus:
                continue
            for lv in (h.get("draw") or {}).get("levels", []):
                p = lv.get("p")
                if not p or not h.get("close") or abs(p / h["close"] - 1) * 100 > near_pct:
                    continue
                above = h["close"] >= p
                items.append({"ticker": t, "role": "wrong" if above else "acts", "kind": "close_below" if above else "close_above", "level": round(p, 2),
                              "source": f"TrendScan: {sc['title']}", "session": d["session"], "valid_until": until,
                              "plain": f"TrendScan drew {lv.get('t')} at {p:.2f} on the {sc['tf'].lower()} chart ({sc['title']}): " + (f"{'a close below' if above else 'a close back above'} it."
                                       )})
    on_book = sum(1 for sc in d["scans"] for h in sc.get("hits", []) if h["ticker"] in focus)
    return {"status": "OK", "reason": None, "session": d["session"], "count": len({i['ticker'] for i in items}),
            "note": f"{on_book} TrendScan hits are on book stocks; only drawn levels within {near_pct:.0f}% of the close become triggers ({len(items)} found)."}, items


# ---------------------------------------------------------------- Market read
BOLD = re.compile(r"^\*\*([^*]+?):?\*\*:?\s*(.*)$")


def market_read():
    d, why = _load("house_view.json")
    if d is None:
        return _bad(why)
    days, weeks = d.get("days") or {}, d.get("weeks") or {}
    if not days and not weeks:
        return _bad("house_view.json holds no day or week")
    dk = sorted(days)[-1] if days else None
    wk = sorted(weeks)[-1] if weeks else None
    lines = []
    if dk:
        lines += [(dk, x) for x in days[dk].get("wrong_if", [])]
    if wk:
        lines += [(wk, x) for x in weeks[wk].get("wrong_if", []) if all(x[:40] not in y for _, y in lines)]
    items, seen = [], set()
    for stamp, raw in lines:
        m = BOLD.match(raw.strip())
        effect, body = (m.group(1), m.group(2)) if m else ("Market read", raw)
        plain = re.sub(r"\*\*", "", f"{effect}: {body}").strip()
        got = read_levels(body)
        for lv in got:
            if lv["level"] < 1000:
                continue
            key = (lv["kind"], lv["level"])
            if key in seen:
                continue
            seen.add(key)
            items.append({"ticker": "^GSPC", "scope": "market", "role": "market", "effect": effect, "kind": lv["kind"], "level": lv["level"],
                          "source": f"Market read ({stamp})", "session": dk, "valid_until": add_sessions(dk, 5), "plain": plain})
        for rx, what in ((r"spread[^.;]{0,30}?(\d{3})\s*bp", "The junk-bond credit spread"), (r"(\d+)\s*bp[^.;]{0,30}?(?:2-year|two-year)|2-year[^.;]{0,50}?(\d+)\s*bp", "The 2-year yield"),
                         (r"fewer than (\d+)% of stocks", "Share of stocks above their 50-day average")):
            if re.search(rx, body, re.I) and ("manual", what) not in seen:
                seen.add(("manual", what))
                items.append({"ticker": "^GSPC", "scope": "market", "role": "market", "effect": effect, "kind": "manual", "level": None,
                              "source": f"Market read ({stamp})", "session": dk, "valid_until": add_sessions(dk, 5), "plain": plain,
                              "manual_reason": f"{what} has no intraday source on the desk: it reads once a day with the build"})
    return {"status": "OK", "reason": None, "session": dk, "count": len(items), "note": "Index levels are checked on the S&P 500 (^GSPC)."}, items


# ---------------------------------------------------------------- Shortlist
def shortlist():
    p = DIST / "shortlist.json"
    if not p.exists():
        return {"status": "MISSING", "reason": "dist/shortlist.json is missing: the shortlist has not been copied from the desk's database yet. "
                "Until then the book covers the committee, Entry Scanner and Daily Scan names only.", "count": 0}, []
    d = json.loads(p.read_text(encoding="utf-8"))
    return {"status": d.get("status", "OK"), "reason": d.get("reason"), "count": len(d.get("items", [])), "updated": d.get("updated"),
            "session": d.get("session")}, d.get("items", [])
