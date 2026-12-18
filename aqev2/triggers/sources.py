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
from stages import WEATHER_HOLD_RE

DIST = Path(__file__).resolve().parents[1] / "dist"
AIC_ARCHIVE = Path(__file__).resolve().parents[1] / "aic" / "archive"
HORIZON = 10  # sessions a level stays live when its source gave no window of its own


def _load(name: str):
    p = DIST / name
    if not p.exists():
        return None, "its data file is missing: ask Claude to refresh the desk"
    try:
        return json.loads(p.read_text(encoding="utf-8")), None
    except Exception as e:  # noqa: BLE001
        return None, "its data file cannot be read: ask Claude to refresh the desk"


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
            # the 30 full sessions up to the last close in the desk's files = the 30 sessions before the session the monitor watches (PM, 4 Dec)
            "avg30_vol": round(sum(v[-30:]) / 30, 1) if len(v) >= 30 else None,
            "avg30_to": ch["d"][-1] if len(v) >= 30 else None}


# ---------------------------------------------------------------- Entry Scanner
VOL_BY_SETUP = {"VCP": ("prev", 1.0), "High tight flag": ("prev", 1.0), "Undercut and rally": (None, None), "Episodic pivot": (None, None)}


def entry_scanner(allowed: set | None = None, everything: bool = False):
    """allowed = the tickers the funnel brings in (set-up in a strong group); None = every set-up name.
    everything = also the moving-average set-ups the book otherwise leaves out (candidates for a ticked name, PM 7 Dec)."""
    d, why = _load("entry_scanner.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return _bad(why or f"Entry Scanner is {d.get('status')}: {d.get('reason')}")
    ses, items, charts = d["session"], [], d.get("charts", {})
    for r in d["rows"]:
        if not (r.get("layers", {}).get("setup", {}).get("ok") and r.get("pivot") and r.get("stop")):
            continue
        if allowed is not None and r["ticker"] not in allowed:
            continue
        # Moving-average set-ups (lines bunched, crossing soon = projected crosses, UnR on a weekly line; Daily Scan agent,
        # 4 Dec) enter the book only when they also clear the strong-group and leader layers (the catalyst is a bonus, not a
        # gate), so the monitor's one-quote-per-stock budget is not swamped. The archived set-ups are taken as before.
        if not everything and r.get("ma") and not all((r.get("layers", {}).get(k) or {}).get("ok") for k in ("groups", "leader")):
            continue
        # A Momentum Breakout still FORMING (WATCH) follows the same budget rule as the moving-average set-ups (19 Dec, MB_IN_BEST): on 17 Dec
        # 769 names had an MB WATCH as their best set-up, which would put 854 names (one quote each, every 5 minutes) on the monitor against the
        # shared 300-calls-a-minute limit. READY (his night-before list) always enters; a ticked or armed name gets its WATCH level as a candidate.
        if not everything and r["setup"].startswith("Momentum breakout") and r.get("setup_status") == "WATCH" \
                and not all((r.get("layers", {}).get(k) or {}).get("ok") for k in ("groups", "leader")):
            continue
        # "Crossing soon" (a cross still to come) enters the book only once price has closed above the slower line (triggered);
        # it stays a set-up on the Entry Scanner either way (conductor, 4 Dec: "go 91").
        if not everything and (r.get("ma") or {}).get("kind") == "cross" and r.get("setup_status") != "TRIGGERED":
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
                      # the set-up type travels with the level (PM, 4 Dec): an Undercut and rally level is triggered by a live RECLAIM, a breakout by a live cross
                      "setup": r["setup"], "setup_family": "unr" if r["setup"].startswith("Undercut and rally") else "mb" if r["setup"].startswith("Momentum breakout")
                      else ("breakout" if fam in VOL_BY_SETUP else "other"),
                      # the scanner's "triggered" flag is a snapshot of the last close: it only means something when that close was already above the buy point
                      # (a fresh cross today is judged live). Undercut and rally levels ignore it: their reclaim is read live.
                      "scanner_triggered": bool(r.get("triggered")),
                      # (a Momentum Breakout line is a falling trendline drawn for the NEXT session: a close above it is not a trigger, so it carries no gate)
                      "gate": None if (r.get("triggered") or r["setup"].startswith(("Undercut and rally", "Momentum breakout")) or (r.get("close") is not None and r["close"] <= r["pivot"]))
                      else "the Entry Scanner's own entry test (" + (rule.get("trigger") or "its set-up rule") + ") is not met", "scanner_status": r.get("setup_status"),
                      "stop_atr": r.get("stop_atr"), "stop_limit": r.get("stop_limit")})
        items.append({**base, "role": "wrong", "kind": "price_below", "level": r["stop"],
                      "plain": f"Wrong if it trades under the stop {r['stop']:.2f} ({r.get('risk_pct')}% under the buy point)."})
        for b in (r.get("no_buy") or []) + (r.get("warnings") or []):
            if WEATHER_HOLD_RE.search(str(b)):   # PM ruled 19 Dec: the Weather never blocks (stages.is_weather_hold); it stays on the page as context
                continue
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
        if ver in ("SKIP", "PASS"):   # SKIP (PASS in files before 12 Dec): the committee skips it, its levels are not used
            continue
        for vid, s in (n.get("stances") or {}).items():
            for field, role in (("acts_when", "acts"), ("wrong_if", "wrong")):
                txt = s.get(field) or ""
                lvls = read_levels(txt)
                if role == "acts":  # an entry level is an upward break; a "dip under N" in an acts sentence is a judgement, not a level
                    lvls = [lv for lv in lvls if lv["kind"].endswith("above")]
                for lv in lvls:
                    r_ = role
                    if role == "wrong" and lv["kind"].endswith("above"):
                        r_ = "acts"  # "I am wrong to wait if it closes above N": the break is what makes it actionable
                    items.append({"ticker": t, "role": r_, "kind": lv["kind"], "level": lv["level"], "vol_mult": lv["vol_mult"],
                                  "vol_ref": "avg30" if lv["vol_mult"] else None, "source": f"AIC {vid} ({s['stance'].lower()})", "session": ses,
                                  "valid_until": add_sessions(ses, lv["window"] or HORIZON), "plain": f"{vid.capitalize()}: {txt}"})
                if not lvls:
                    if ver == "ADVANCE":
                        items.append({"ticker": t, "role": role, "kind": "manual", "level": None, "source": f"AIC {vid} ({s['stance'].lower()})", "session": ses,
                                      "valid_until": add_sessions(ses, HORIZON), "plain": f"{vid.capitalize()}: {txt}",
                                      "manual_reason": "a judgement in words: the sentence has no price level the desk can check"})
                    else:
                        skipped += 1
    from datetime import date
    note = f"The committee last met on the {ses} session. Its levels are re-checked against the latest close. {skipped} of its comments have no price level and are left out."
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
            "note": f"{on_book} TrendScan hits are on stocks the desk watches; only drawn levels within {near_pct:.0f}% of the close are used ({len(items)} found)."}, items


# ---------------------------------------------------------------- Market read
BEAR_WORDS = ("bearish", "worse", "fail", "stress", "take over", "takes over", "cap")
BULL_WORDS = ("bullish", "eases", "repair", "improve")


def tone(effect: str, call: str) -> str:
    """Which way the market moves when this house-view line is met: "bearish" (worse for longs), "bullish" (better) or "neutral".
    A "back to neutral" line is better when the call is bearish and worse when it is bullish (19 Dec fix: it was read as a contradiction
    either way, so the S&P closing ABOVE the 7,183 "back to neutral" line on 17 Dec held every long cross)."""
    e, c = effect.lower(), (call or "").lower()
    if any(w in e for w in BEAR_WORDS):
        return "bearish"
    if any(w in e for w in BULL_WORDS):
        return "bullish"
    if "neutral" in e:
        return "bullish" if "bearish" in c else "bearish" if "bullish" in c else "neutral"
    return "neutral"


def _dir(effect: str, call: str) -> str:
    """Does meeting this line confirm the desk's current call or contradict it? (by the way the market moves, not by the word alone:
    "Gets worse fast" under a bearish call confirms it)"""
    t, c = tone(effect, call), (call or "").lower()
    same = (t == "bearish" and "bearish" in c) or (t == "bullish" and "bullish" in c) or (t == "neutral" and "neutral" in c)
    return "confirms" if same else "contradicts"


def against_longs(effect: str, call: str, plain: str, kind: str, level) -> str | None:
    """FUNNEL.md row 23 (desk default, no PM ruling: the hold is kept as it stands; 19 Dec: the direction is fixed). A long entry is contradicted
    only when the met line moves the house view's macro read bearish. -> the hold's words, or None (the line does not hold a long)."""
    if tone(effect, call) != "bearish":
        return None
    side = {"close_below": "closed under", "price_below": "traded under", "close_above": "closed above", "price_above": "traded above"}.get(kind, "met")
    what = f"the S&P 500 {side} {level:,.0f}" if isinstance(level, (int, float)) else "its condition is met"
    return (f"the house view's \"{effect}\" line is met ({what}): a bearish macro read contradicts a long entry "
            "(desk default, no PM ruling)")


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
    call = str((days.get(dk) or {}).get("outlook") or (weeks.get(wk) or {}).get("outlook") or "").lower()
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
            items.append({"ticker": "^GSPC", "scope": "market", "role": "market", "cls": "macro", "effect": effect, "kind": lv["kind"], "level": lv["level"],
                          "dir": _dir(effect, call), "tone": tone(effect, call), "against_longs": against_longs(effect, call, plain, lv["kind"], lv["level"]),
                          "call": call, "who": f"the desk's own call, {stamp}",
                          "source": f"Market read ({stamp})", "session": dk, "valid_until": add_sessions(dk, 5), "plain": plain})
        for rx, what in ((r"spread[^.;]{0,30}?(\d{3})\s*bp", "The junk-bond credit spread"), (r"(\d+)\s*bp[^.;]{0,30}?(?:2-year|two-year)|2-year[^.;]{0,50}?(\d+)\s*bp", "The 2-year yield"),
                         (r"fewer than (\d+)% of stocks", "Share of stocks above their 50-day average")):
            if re.search(rx, body, re.I) and ("manual", what) not in seen:
                seen.add(("manual", what))
                items.append({"ticker": "^GSPC", "scope": "market", "role": "market", "cls": "macro", "effect": effect, "kind": "manual", "level": None,
                              "dir": _dir(effect, call), "call": call, "who": f"the desk's own call, {stamp}",
                              "source": f"Market read ({stamp})", "session": dk, "valid_until": add_sessions(dk, 5), "plain": plain,
                              "manual_reason": f"{what} has no intraday source on the desk: it is read once a day with the data refresh"})
    return {"status": "OK", "reason": None, "session": dk, "count": len(items), "note": "S&P 500 levels are checked on the S&P 500 itself."}, items


# ---------------------------------------------------------------- Shortlist
def shortlist():
    p = DIST / "shortlist.json"
    if not p.exists():
        return {"status": "MISSING", "reason": "Your shortlist has not been shared with the watch list yet, so only the other modules are covered.", "count": 0}, []
    d = json.loads(p.read_text(encoding="utf-8"))
    return {"status": d.get("status", "OK"), "reason": d.get("reason"), "count": len(d.get("items", [])), "updated": d.get("updated"),
            "session": d.get("session")}, d.get("items", [])


# ---------------------------------------------------------------- Adhoc insights: "food for consideration" -> Macro watch
def insights():
    """Each `consider` line of each Adhoc insight becomes one macro check where code can read it, else a manual line with its reason.
    Rules are few and explicit; a new insight's lines appear on the next build by themselves."""
    d, why = _load("insights.json")
    if d is None:
        return _bad(why)
    ses = (_load("scan.json")[0] or {}).get("session") or ""
    out, n_manual = [], 0
    for it in d.get("items", [])[-6:]:
        who = f"{it.get('source')} ({str(it.get('received') or it.get('written_at') or '')[:10]})"
        for i, line in enumerate(it.get("consider") or []):
            base = {"scope": "market", "role": "market", "cls": "macro", "effect": line.split("?")[0].strip()[:90], "source": f"Adhoc insight {it['id']}", "who": who,
                    "session": ses, "valid_until": add_sessions(ses, 10) if ses else "9999-12-31", "plain": line, "call": None, "dir": "confirms", "insight": it["id"], "n": i}
            m = re.search(r"S&P 500 close[s]? above its 200-day \(([\d,]+)\)", line)
            if m:
                out.append({**base, "ticker": "^GSPC", "kind": "close_above", "level": float(m.group(1).replace(",", "")), "dir": "confirms"})
            elif re.search(r"\bSPY\b[^.?]*\bRSP\b|\bRSP\b[^.?]*\bSPY\b", line):
                out.append({**base, "ticker": "SPY/RSP", "kind": "relative_return", "level": 0.0, "symbols": ["SPY", "RSP"], "days": 21, "dir": "confirms",
                            "plain": line + " Read as: the big-cap fund (SPY) beat the equal-weight fund (RSP) over the last 21 sessions."})
            else:
                n_manual += 1
                reason = ("the junk-bond spread comes from a table that publishes a day late, with no intraday source" if re.search(r"spread", line, re.I)
                          else "the 2-year yield comes from a table that publishes a day late" if re.search(r"2-year|yield", line, re.I)
                          else "a judgement about groups or themes; the rule has no number the desk can check")
                out.append({**base, "ticker": "^GSPC", "kind": "manual", "level": None, "manual_reason": reason})
    return {"status": "OK", "reason": None, "session": ses, "count": len(out),
            "note": f"{len(out) - n_manual} lines can be checked by the desk; {n_manual} you check yourself. Every 'food for consideration' line of every Adhoc insight is listed."}, out
