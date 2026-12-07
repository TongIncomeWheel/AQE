"""Candidate levels for EVERY name on every module (PM, 7 Dec: "a name I tick is watched on its own module's levels"; "ARM ALERTS").

A candidate level is a level a module already wrote for a stock. It is NOT watched by itself: it is watched only when the PM ticks the
name (today's shortlist at the build) or presses ARM ALERTS on the Monitor (the page writes the armed set to `armed.json` on the
branch `triggers-data`, which the 5-minute monitor reads). The funnel lanes (gated Entry Scanner set-ups, the committee's ADVANCE
names, the open rebounds) keep their own behaviour in book.py; this module only adds what a tick asks for.

  Daily Scan     the plan's own levels (Main + Watch): the check line ("a close above X within N sessions"), the skip-above line
                 (do not chase), the stop, the +15% mark. Exactly what `sources.daily_scan()` builds.
  TrendScan      triangle or wedge (daily or weekly chart), read at the line's value on the latest bar (it slopes):
                   forming   -> acts on a close above the upper line; wrong on a close below the lower line
                   broke up  -> wrong on a close back below the upper line (the break failing); no fresh buy level (already through)
                   broke down-> no level (TrendScan gives no buy level on a break down)
                 downtrend line broken -> wrong on a close back below the line (already through, like "broke up")
                 a drawn horizontal level (anchored VWAP, 50-week, band top, floor, divergence low) within 12% of the close: the
                 existing rule (under the close = wrong on a close below; over it = acts on a close back above)
                 every other TrendScan list draws no line: no level, and the reason says so.
  Entry Scanner  every set-up with a buy point and a stop (including the moving-average ones); a Catalyst-list or daily-routine
                 name with no set-up has no buy point, and the reason says so.
  AIC            each voice's own acts_when / wrong_if levels on ADVANCE and HOLD names (only phrasings the desk can read).

Never invents a level: a name with none gets `none` reasons in words, one per module that lists it.
"""
from __future__ import annotations

import sources as S
from common import add_sessions

NEAR_DRAWN_PCT = 12.0   # the existing TrendScan rule for a drawn horizontal level


def _line(h: dict, which: str):
    """(value at the latest bar, drawn) for the triangle's Upper / Lower line; the detail field when there is no drawn line."""
    for ln in (h.get("draw") or {}).get("lines") or []:
        if ln.get("t") == which and ln.get("p1") is not None:
            return float(ln["p1"]), True
    v = (h.get("detail") or {}).get(f"{which} line")
    return (float(v), False) if isinstance(v, (int, float)) else (None, False)


def trendscan_levels(d: dict) -> tuple[dict, dict]:
    """-> (items by ticker, reasons by ticker for hits that give no level)."""
    ses = d["session"]
    until = add_sessions(ses, S.HORIZON)
    items: dict[str, list] = {}
    none: dict[str, list] = {}
    for sc in d.get("scans", []):
        title, tf = sc["title"], str(sc.get("tf") or "").lower() or "daily"
        for h in sc.get("hits", []):
            t = h["ticker"]
            base = {"ticker": t, "name": h.get("name"), "source": f"TrendScan: {title}", "session": ses, "valid_until": until}
            got = []
            if title.startswith("Triangle or wedge"):
                kind = h.get("kind") or (h.get("detail") or {}).get("Pattern") or "Triangle"
                st = h.get("status") or (h.get("detail") or {}).get("Status")
                up, _ = _line(h, "Upper")
                lo, _ = _line(h, "Lower")
                what = f"{kind.lower()} on the {tf} chart"
                slope = "the line slopes, so this level moves a little each session; read at its value on the latest bar"
                if st == "forming" and up is not None:
                    got.append({**base, "role": "acts", "kind": "close_above", "level": round(up, 2),
                                "plain": f"TrendScan, {what} (forming): acts on a close above the upper line, {up:.2f} ({slope})."})
                    if lo is not None:
                        got.append({**base, "role": "wrong", "kind": "close_below", "level": round(lo, 2),
                                    "plain": f"TrendScan, {what} (forming): wrong on a close below the lower line, {lo:.2f} ({slope})."})
                elif st == "broke up" and up is not None:
                    got.append({**base, "role": "wrong", "kind": "close_below", "level": round(up, 2),
                                "plain": f"TrendScan, {what} (broke up): wrong on a close back below the upper line, {up:.2f}: the break failing ({slope}). "
                                         "No fresh buy level: the price is already through."})
                elif st == "broke down":
                    none.setdefault(t, []).append(f"TrendScan: the {what} broke down, so it gives no buy level")
                    continue
            elif title.startswith("Downtrend line broken"):
                ln = next((x for x in (h.get("draw") or {}).get("lines") or [] if x.get("p1") is not None), None)
                v = float(ln["p1"]) if ln else (h.get("detail") or {}).get("Line today")
                if isinstance(v, (int, float)):
                    got.append({**base, "role": "wrong", "kind": "close_below", "level": round(float(v), 2),
                                "plain": f"TrendScan, downtrend line broken on the {tf} chart: wrong on a close back below the line, {float(v):.2f} "
                                         "(the line slopes, so this level moves a little each session; read at its value on the latest bar). No fresh buy level: already through."})
            for lv in (h.get("draw") or {}).get("levels") or []:
                p = lv.get("p")
                if not p or not h.get("close") or abs(p / h["close"] - 1) * 100 > NEAR_DRAWN_PCT:
                    continue
                above = h["close"] >= p
                got.append({**base, "role": "wrong" if above else "acts", "kind": "close_below" if above else "close_above", "level": round(p, 2),
                            "plain": f"TrendScan drew {lv.get('t')} at {p:.2f} on the {tf} chart ({title}): " + ("a close below it." if above else "a close back above it.")})
            if got:
                items.setdefault(t, []).extend(got)
            else:
                short = title.split(" (")[0]
                none.setdefault(t, []).append(f"TrendScan: its {short[0].lower() + short[1:]} list draws no line" if not (h.get("draw") or {}).get("levels")
                                              else f"TrendScan: its {short[0].lower() + short[1:]} line is more than {NEAR_DRAWN_PCT:.0f}% from the close")
    return items, none


def build() -> dict:
    """-> {"session", "items": {ticker: [items]}, "none": {ticker: [reasons]}, "names": {ticker: name}, "status": {module: info}}"""
    items: dict[str, list] = {}
    none: dict[str, list] = {}
    names: dict[str, str] = {}
    status: dict[str, dict] = {}
    sessions = []

    def add(t, lst):
        items.setdefault(t, []).extend(lst)

    # Daily Scan: the plans
    info, it = S.daily_scan()
    status["Daily Scan"] = info
    if info.get("status") == "OK":
        sessions.append(info["session"])
        for x in it:
            add(x["ticker"], [x])
        scan, _ = S._load("scan.json")
        for r in (scan or {}).get("rows", []):
            names.setdefault(r["ticker"], r.get("name"))
            if r["ticker"] not in items:
                none.setdefault(r["ticker"], []).append("Daily Scan: no plan with a level for it")
    # TrendScan
    cs, why = S._load("chart_scans.json")
    if cs is None or cs.get("status") not in ("OK", "PARTIAL"):
        status["TrendScan"] = {"status": "MISSING", "reason": why or f"TrendScan is {(cs or {}).get('status')}"}
    else:
        status["TrendScan"] = {"status": "OK", "reason": None, "session": cs["session"]}
        sessions.append(cs["session"])
        ti, tn = trendscan_levels(cs)
        for t, lst in ti.items():
            add(t, lst)
        for t, rs in tn.items():
            none.setdefault(t, []).extend(rs)
        for sc in cs.get("scans", []):
            for h in sc.get("hits", []):
                names.setdefault(h["ticker"], h.get("name"))
    # Entry Scanner (every set-up with a buy point and a stop, the moving-average ones included)
    info, it = S.entry_scanner(None, everything=True)
    status["Entry Scanner"] = info
    if info.get("status") == "OK":
        sessions.append(info["session"])
        have = set()
        for x in it:
            if x["role"] == "block_text":
                continue
            add(x["ticker"], [x])
            have.add(x["ticker"])
        es, _ = S._load("entry_scanner.json")
        rows = {}
        for r in (((es or {}).get("weekend_scan") or {}).get("rows") or []) + (es or {}).get("rows", []):
            rows[r["ticker"]] = r   # one row per stock: the Entry Scanner's own row wins over the daily-routine copy
        for r in rows.values():
            names.setdefault(r["ticker"], r.get("name"))
            if r["ticker"] in have:
                continue
            msg = ("Entry Scanner: no set-up on its chart, so no buy point" if not r.get("setup")
                   else f"Entry Scanner: the {r['setup']} set-up has no buy point and stop yet")
            if r.get("catalyst") and not r.get("setup"):
                msg += " (a catalyst is a bonus, not a level)"
            if msg not in none.get(r["ticker"], []):
                none.setdefault(r["ticker"], []).append(msg)
    # AIC: the voices' own levels on ADVANCE and HOLD names
    info, it = S.aic()
    status["AIC"] = {k: v for k, v in info.items() if k != "note"}
    if info.get("status") == "OK":
        sessions.append(info["session"])
        ctx = it.pop()["_ctx"] if it and "_ctx" in it[-1] else {}
        have = set()
        for x in it:
            if x["kind"] == "manual":
                continue
            add(x["ticker"], [x])
            have.add(x["ticker"])
        for t, c in ctx.items():
            names.setdefault(t, c.get("name"))
            if t in have:
                continue
            n = (c.get("counts") or {}).get("ADVANCE")
            none.setdefault(t, []).append(f"AIC: the committee passed ({n} of {c.get('voters') or 7} on advance), so its voices' levels are not used"
                                          if c["verdict"] == "PASS" else "AIC: none of its voices wrote a price level the desk can read")
    for t in items:
        none.pop(t, None)
    return {"session": max(sessions) if sessions else None, "items": items, "none": none, "names": names, "status": status}
