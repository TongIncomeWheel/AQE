"""The tile rule in Python: GO / READY / BROKEN / waiting for one stock, from its levels and their states.

The desk page runs the SAME rule in JavaScript (`trStock` in dist/index.html); `tests/ui_parity.js` feeds both the same book and status and compares the
words, levels, stops and reasons name by name, so they cannot drift apart. The monitor uses this copy to remember WHEN each name changed tier and WHY
(`names[ticker].changes` in triggers_status.json), because only the monitor sees every 30-minute check.

Defaults the monitor assumes (it has no access to the PM's switches): every module on except the Adhoc insights, every stock covered, no level muted.
"""
from __future__ import annotations

GO_STOP_CAP = 8.0       # percent of the price the nearest stop may be below (PM, 4 Dec night)
EXTENDED_PCT = 3.0      # percent past the buy level before a name counts as extended
DEFAULT_ON = {"Daily Scan", "TrendScan", "Entry Scanner", "AIC", "Weather", "Market read"}
FIRM = ("Entry Scanner", "Daily Scan")


def tag(src: str) -> str:
    for k in ("Entry Scanner", "Daily Scan", "AIC", "TrendScan", "Market read"):
        if src.startswith(k):
            return k
    return "Adhoc insights"


def num(x, d: int = 2) -> str:
    return "–" if x is None else f"{x:,.{d}f}"


def watched(t: dict, it: dict) -> bool:
    """Is this level being watched? (the same test as trWatch, with the monitor's defaults)"""
    if t["kind"] in ("manual", "static"):
        return False
    if t.get("scope") != "market" and it.get("state") == "EXPIRED":   # (the page drops expired stock levels, not the macro lines)
        return False
    return any(tag(s) in DEFAULT_ON for s in t["sources"])


def macro_contradicts(book_triggers: list, items: dict) -> bool:
    return any(t.get("cls") == "macro" and t.get("dir") == "contradicts" and (items.get(t["id"]) or {}).get("state") == "MET" and watched(t, items.get(t["id"]) or {})
               for t in book_triggers)


def stock_state(s: dict, rows: list, items: dict, mac: bool, live: bool = True) -> dict:
    """-> {cls, rank, word, reason, lvl, kind, stop, px, d, until, gap, checks}. Mirrors trStock line by line."""
    W = [(t, items.get(t["id"]) or {"state": "NO_QUOTE", "label": "No price: not checked"}) for t in rows]
    on = [(t, it) for t, it in W if watched(t, it)]
    if not on:
        return {"cls": "off", "rank": 5, "word": "Not watched", "reason": "no level in any source", "acts": 0}
    A = [(t, it) for t, it in on if t["role"] == "acts"]
    inv = [(t, it) for t, it in on if t["role"] == "wrong" and it["state"] == "MET"]
    metA = [(t, it) for t, it in A if it["state"] == "MET"]
    chase = [(t, it) for t, it in on if t["role"] == "block" and it["state"] == "MET"]
    near = [(t, it) for t, it in A if it["state"] == "NEAR"]
    aw = [(t, it) for t, it in A if it["state"] == "AWAITING_CLOSE"]
    pa = [(t, it) for t, it in A if it["state"] == "PARTIAL"]
    nextA = sorted([(t, it) for t, it in A if it.get("dist_pct") is not None and it["dist_pct"] > 0], key=lambda x: x[1]["dist_pct"])
    nextA = nextA[0] if nextA else None
    if inv:
        t, it = inv[0]
        return {"cls": "red", "rank": 4, "word": "Invalidated", "reason": f"price hit {num(t['level'])}, a wrong-if level", "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until")}
    og = [(t, it) for t, it in A if t["kind"] == "open_gap" and it["state"] != "MET"]
    oa = [(t, it) for t, it in A if t["kind"] != "open_gap"]
    if not metA and og:
        t, it = og[0]
        if it["state"] == "SKIPPED" and not oa:
            return {"cls": "grey", "rank": 5, "word": "Skipped", "reason": f"opened {str(it['gap_pct']) + '%' if it.get('gap_pct') is not None else 'too far'} above the prior close: skip"}
        if it["state"] == "NOT_YET":
            return {"cls": "amber", "rank": 1, "word": "Open check", "reason": f"checked once at the open: skip if it opens over {num(t['level'])}", "d": 0, "lvl": t["level"], "kind": "open_gap",
                    "px": (s.get("ref") or {}).get("close"), "until": t.get("valid_until")}
    if metA:
        why = []
        px = metA[0][1].get("price") if metA[0][1].get("price") is not None else (s.get("ref") or {}).get("close")
        def ext_of(a):
            t = a[0]
            return (px - t["level"]) / t["level"] * 100 if px and t.get("level") else None
        best_t, best_it = min(metA, key=lambda a: (ext_of(a) if ext_of(a) is not None else 99))
        best_ext = ext_of((best_t, best_it))
        cands = [(t, it) for t, it in on if t["role"] == "wrong" and t.get("level") is not None and (px is None or t["level"] < px)]
        pref = [(t, it) for t, it in cands if any(z.startswith(FIRM) for z in t["sources"])]
        pool = pref or cands
        stop = max(t["level"] for t, _ in pool) if pool else None
        risk = (px - stop) / px * 100 if stop is not None and px else None
        checks: dict = {}
        closing = best_t["kind"].startswith("close_")
        side = "above" if best_t["kind"].endswith("above") else "under"
        if best_t["kind"] == "open_gap":
            checks["level"] = {"ok": True, "text": f"opened {'+' if (best_it.get('gap_pct') or 0) > 0 else ''}{best_it.get('gap_pct')}% inside the 2% limit"}
        else:
            checks["level"] = {"ok": True, "text": f"{'closed' if closing else 'traded'} {side} {num(best_t['level'])}"}
        if best_t.get("vol_mult"):
            checks["volume"] = {"ok": True, "text": f"volume {best_it.get('vol_ratio')}× normal (needs {best_t['vol_mult']}×)" if best_it.get("vol_ratio") is not None else "volume test passed"}
        else:
            checks["volume"] = {"ok": True, "text": "no volume test on this level"}
        if not live:
            why.append("met at the last close; waiting for the first price check")
        firm = any(any(z.startswith(FIRM) or (z.startswith("AIC") and "(advance)" in z) for z in t["sources"]) for t, _ in metA)
        clean = []
        if not firm:
            why.append("only a voice that is holding named this level; no scanner or advancing voice has met one")
            clean.append("no scanner or advancing voice has met a level")
        if chase:
            why.append(f"met, but past the scan's do-not-chase line {num(chase[0][0]['level'])}")
            clean.append(f"past the scan's do-not-chase line {num(chase[0][0]['level'])}")
        extended = best_ext is not None and best_ext > EXTENDED_PCT
        if extended:
            why.append(f"already {best_ext:.1f}% above {num(best_t['level'])}: extended")
        checks["extension"] = {"ok": not extended, "text": (f"{best_ext:.1f}% past the level" + (": extended" if extended else "")) if best_ext is not None else "no price to measure"}
        blocked = s.get("blocked_by") or []
        if blocked:
            txt = blocked[0]["text"]
            txt = txt[len("Entry Scanner: "):] if txt.startswith("Entry Scanner: ") else txt
            txt = txt[:-1] if txt.endswith(".") else txt
            why.append("blocked: " + txt)
            clean.append("blocked: " + txt)
        ent = s.get("entry")
        stop_bad = None
        if ent and ent.get("stop_ok") is False:
            stop_bad = f"stop is {ent.get('stop_atr')} daily ranges away, over the {ent.get('stop_limit')} limit"
            why.append(stop_bad)
        if stop is None:
            why.append("no stop level under the price")
            checks["stop"] = {"ok": False, "text": "no stop level under the price"}
        elif risk > GO_STOP_CAP:
            why.append(f"nearest stop {num(stop)} is {risk:.0f}% below: too wide (the cap is 8%)")
            checks["stop"] = {"ok": False, "text": f"stop {risk:.1f}% away: over the 8% cap"}
        else:
            checks["stop"] = {"ok": stop_bad is None, "text": f"stop {risk:.1f}% away" + (f"; {stop_bad}" if stop_bad else "")}
        if mac:
            why.append("the macro backdrop contradicts the view")
        checks["market"] = {"ok": not mac, "text": "the macro backdrop contradicts the view" if mac else "the macro backdrop does not contradict the view"}
        checks["live"] = {"ok": bool(live), "text": "read from a live price check" if live else "the last close only: no price check yet"}
        checks["clean"] = {"ok": not clean, "text": "; ".join(clean) if clean else "a scanner or advancing voice named the level; nothing blocks it"}
        base = {"acts": len(metA), "lvl": best_t["level"], "kind": best_t["kind"], "stop": stop, "px": px, "until": best_t.get("valid_until"), "checks": checks,
                "closing": closing, "vol_ratio": best_it.get("vol_ratio"), "ext": best_ext, "risk": risk}
        if why:
            return {"cls": "amber", "rank": 1, "word": "Met, not clean", "reason": why[0], "d": 0, **base}
        return {"cls": "green", "rank": 0, "word": "ACT", "reason": "every condition is met", "gap": best_it.get("gap_pct"), **base}
    if aw:
        t, it = aw[0]
        return {"cls": "amber", "rank": 1, "word": "Close decides", "reason": f"through {num(t['level'])} now; the close decides", "d": 0, "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until")}
    if pa:
        t, it = pa[0]
        return {"cls": "amber", "rank": 1, "word": "Volume short", "reason": f"through {num(t['level'])}; volume is short", "d": 0, "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until")}
    if near:
        t, it = near[0]
        return {"cls": "near", "rank": 2, "word": "Near", "reason": f"{it['dist_pct']:.1f}% under {num(t['level'])}", "d": it["dist_pct"], "lvl": t["level"], "kind": t["kind"], "px": it.get("price"), "until": t.get("valid_until")}
    return {"cls": "grey", "rank": 3, "word": "Not yet", "reason": (f"next level {num(nextA[0]['level'])}, {nextA[1]['dist_pct']:.1f}% away" if nextA else "no acts-when level near"),
            "d": nextA[1]["dist_pct"] if nextA else None}


def tier_of(res: dict) -> str:
    """go / ready / broken / waiting (the page's trTierOf)."""
    if res["cls"] == "green":
        return "go"
    if res["cls"] == "red":
        return "broken"
    if res["cls"] == "near" or res["word"] in ("Close decides", "Volume short", "Open check"):
        return "ready"
    return "waiting"


def why_line(res: dict, tier: str) -> str:
    """One plain line for the log: why the name sits in this tier now."""
    if tier == "go":
        c = res.get("checks") or {}
        bits = [(c.get("level") or {}).get("text")]
        if res.get("vol_ratio") is not None:
            bits.append(f"volume {res['vol_ratio']}× normal")
        if res.get("ext") is not None:
            bits.append(f"{res['ext']:.1f}% past the level")
        if res.get("risk") is not None:
            bits.append(f"stop {res['risk']:.1f}% away")
        return ", ".join(b for b in bits if b)
    return res.get("reason") or ""


def compute_names(book: dict, items: dict, prev_names: dict, checked: str, now_iso: str, session_date: str, live: bool = True) -> dict:
    """names[ticker] = {tier, word, since, changes:[{from,to,at,at_iso,session_date,price,reason,checks}]}. History is carried across runs (newest last, 30 kept)."""
    by: dict[str, list] = {}
    for t in book["triggers"]:
        if t["scope"] != "market":
            by.setdefault(t["ticker"], []).append(t)
    mac = macro_contradicts([t for t in book["triggers"] if t["scope"] == "market"], items)
    out = {}
    for s in book["stocks"]:
        tk = s["ticker"]
        res = stock_state(s, by.get(tk, []), items, mac, live)
        tier = tier_of(res) if res["cls"] != "off" else "off"
        prev = (prev_names or {}).get(tk) or {}
        changes = list(prev.get("changes") or [])
        rec = {"tier": tier, "word": res["word"], "since": prev.get("since") or now_iso}
        if prev.get("tier") and prev["tier"] != tier and tier != "off" and prev["tier"] != "off":
            changes.append({"from": prev["tier"], "to": tier, "at": checked, "at_iso": now_iso, "session_date": session_date, "price": res.get("px"),
                            "level": res.get("lvl"), "reason": why_line(res, tier), "word": res["word"], "checks": res.get("checks") or {}})
            rec["since"] = now_iso
        rec["changes"] = changes[-30:]
        out[tk] = rec
    return out
