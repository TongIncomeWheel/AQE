"""The funnel (PM spec, 4 Dec evening): which names each SECTION brings onto the board, and the levels they carry.

Four sections, each a card on Control (a section switch, a switch per filter, the names it brings) feeding the Monitor tiles:

  Daily Scan     names on the scan that are in a strong theme (top 8 themes), a strong group (top 8 industries; or the top 5 sectors, a
                 separate switch) or an RS leader (RS rank in the top 20%). Each name carries its trend-template levels.
  TrendScan      names in "First test of an anchored VWAP", "Triangle or wedge (weekly)", "Back into a rising trend (Stage 2)", or any
                 pattern that has broken up, ONLY when the name is in a top-8 theme. The hit's drawn line is the level.
  Entry Scanner  names with a set-up that sit in a strong group. Buy point and stop.
  AIC            every ADVANCE and HOLD name; the levels that would flip a verdict; any name where one voice voted ADVANCE;
                 any name where one voice's conviction is 4 or 5 of 5.

Everything is read from the files the desk already publishes; no level of our own. A missing file says so (status + reason).
Each reader returns (section, items). section = {status, reason, session, filters:[{id,label,detail,count,default}], names:[{t,name,via,...}]}.
"""
from __future__ import annotations

import json
from pathlib import Path

import sources as S
from common import add_sessions, read_levels

DIST = S.DIST
HORIZON = S.HORIZON
TT_HORIZON = 5          # sessions a trend-template line stays live: the averages move a little each day and the book is rebuilt daily
AIC_ADVANCE_NEEDS = 3   # ADVANCE needs at least 3 of 7 voices (PM, 2 Dec; see aic.json rules)
N_THEMES, N_INDUSTRIES, N_SECTORS, RS_TOP = 8, 8, 5, 0.80


def _bad(reason: str):
    return {"status": "MISSING", "reason": reason, "filters": [], "names": [], "count": 0}, []


def _mk(filters: list, names: dict, **extra) -> dict:
    cnt = {f["id"]: 0 for f in filters}
    for n in names.values():
        for v in n["via"]:
            if v in cnt:
                cnt[v] += 1
    for f in filters:
        f["count"] = cnt[f["id"]]
    return {"status": "OK", "reason": None, "filters": filters, "names": sorted(names.values(), key=lambda n: n["t"]), "count": len(names), **extra}


# ------------------------------------------------------------------ the ranks the filters use
def sq_members() -> tuple[dict, dict]:
    """ticker -> sector_query member (trend template result, themes), and ticker -> its SPDR sector name."""
    d, _ = S._load("sector_query.json")
    mem, sec = {}, {}
    for s in (d or {}).get("sectors", []):
        for m in s.get("members", []):
            mem[m["ticker"]] = m
            sec[m["ticker"]] = s["name"]
    return mem, sec


def top_themes(n: int = N_THEMES) -> list[str]:
    """The Theme leaders tab's rank score: 1-month strength plus this week's thrust (each 0-100)."""
    d, _ = S._load("data.json")
    b = ((d or {}).get("themes") or {}).get("baskets") or []
    b = sorted(b, key=lambda x: -((x.get("rs_1m") or 0) + (x.get("thrust") or 0)))
    return [x["name"] for x in b[:n]]


def top_industries(rows: list, n: int = N_INDUSTRIES) -> list[str]:
    """The scan's own industry rank (a percentile across all industries), best first, among the industries that have a name on the scan."""
    best = {}
    for r in rows:
        if r.get("industry") and r.get("industry_rank") is not None:
            best[r["industry"]] = r["industry_rank"]
    return [k for k, _ in sorted(best.items(), key=lambda kv: -kv[1])[:n]]


def top_sectors(n: int = N_SECTORS) -> list[str]:
    """The Entry Scanner's sector ranking (11 SPDR sectors by share of stocks above their 50-day); the top five are 'strong'."""
    d, _ = S._load("entry_scanner.json")
    return [x["name"] for x in sorted((d or {}).get("sectors", []), key=lambda x: x["rank"])[:n]]


# ------------------------------------------------------------------ Daily Scan
def _tt_items(t, ch, member, ses, name):
    """Trend-template levels: the 50-day and 200-day averages (from the stock's own chart) and 75% of its 52-week high (within 25%)."""
    out = []
    if not ch or not ch.get("c"):
        return out, "no chart in the scan files"
    close = ch["c"][-1]
    lines = []
    for lab, key in (("50-day average", "s50"), ("200-day average", "s200")):
        v = [x for x in (ch.get(key) or []) if x is not None]
        if v:
            lines.append((lab, v[-1]))
    fh = (member or {}).get("from_high")
    if fh is not None and fh > -99:
        lines.append(("75% of its 52-week high (the within-25% rule)", 0.75 * close / (1 + fh / 100)))
    for lab, p in lines:
        above = close >= p
        out.append({"ticker": t, "name": name, "role": "wrong" if above else "acts", "kind": "close_below" if above else "close_above",
                    "level": round(p, 2), "source": "Daily Scan trend template", "session": ses, "valid_until": add_sessions(ses, TT_HORIZON),
                    "plain": f"Trend template: {'wrong if it closes under' if above else 'acts when it closes back above'} its {lab} ({p:.2f}), as of the {ses} close."})
    return out, None


def daily_scan(themes: list[str], inds: list[str], secs: list[str]):
    d, why = S._load("scan.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return _bad(why or f"Daily Scan is {d.get('status')}: {d.get('reason')}")
    info, items = S.daily_scan()
    ses, charts = d["session"], d.get("charts") or {}
    mem, secof = sq_members()
    names, no_tt = {}, []
    for r in d.get("rows", []):
        t = r["ticker"]
        via = []
        if set((mem.get(t) or {}).get("themes") or []) & set(themes):
            via.append("theme")
        if r.get("industry") in inds:
            via.append("group")
        if secof.get(t) in secs:
            via.append("sector")
        if (r.get("rs_rank") or 0) >= RS_TOP:
            via.append("rs")
        if via:
            names[t] = {"t": t, "name": r.get("name"), "via": via, "industry": r.get("industry"), "rs_rank": r.get("rs_rank"),
                        "themes": [x for x in ((mem.get(t) or {}).get("themes") or []) if x in themes]}
            extra, miss = _tt_items(t, charts.get(t), mem.get(t), ses, r.get("name"))
            items += extra
            if miss:
                no_tt.append(t)
            m = mem.get(t)
            if m:
                names[t]["tt"] = {"checks": m.get("tt_checks"), "pass": m.get("tt_pass"), "missing": m.get("tt_missing")}
    filters = [
        {"id": "theme", "label": "Strong theme", "detail": f"in one of the top {len(themes)} themes: " + ", ".join(themes), "default": True},
        {"id": "group", "label": "Strong group", "detail": f"in one of the top {len(inds)} industries by industry rank: " + "; ".join(inds), "default": True},
        {"id": "sector", "label": "Strong sector instead of industry", "detail": f"in one of the top {len(secs)} sectors: " + ", ".join(secs), "default": False},
        {"id": "rs", "label": "RS leader", "detail": f"RS rank in the top {round((1 - RS_TOP) * 100)}% of the universe", "default": True}]
    sec = _mk(filters, names, session=ses, validity=f"A level is valid for the scan's own check window (usually 5 sessions) and the trend-template lines for {TT_HORIZON} sessions from the {ses} close; after its date it drops off the board.", note=("The 150-day average and the 52-week-low line are not in the scan's files, so the trend template carries the 50-day, "
                                                  "200-day and 52-week-high lines only." + (f" No chart for: {', '.join(no_tt)}." if no_tt else "")))
    sec["top"] = {"themes": themes, "industries": inds, "sectors": secs}
    return sec, items


# ------------------------------------------------------------------ TrendScan
TS_FILTERS = [("avwap", "First test of an anchored VWAP", "First test of an anchored VWAP"),
              ("tri_w", "Triangle or wedge (weekly)", "Triangle or wedge (weekly chart)"),
              ("stage2", "Back into a rising trend (Stage 2)", "Back into a rising trend (Stage 2)")]


def _drawn_levels(h: dict) -> list[tuple[str, float]]:
    """The hit's own drawn lines: horizontal levels, the end of each drawn line, or the last value of the 30-week average."""
    dr = h.get("draw") or {}
    out = [(lv.get("t") or "level", lv["p"]) for lv in dr.get("levels", []) if lv.get("p")]
    out += [(ln.get("t") or "line", ln["p1"]) for ln in dr.get("lines", []) if ln.get("p1")]
    if not out:
        for s in dr.get("series", []):
            if str(s.get("t", "")).startswith("30-week"):
                v = [x for x in s.get("v", []) if x is not None]
                if v:
                    out.append(("30-week average", v[-1]))
    return out


def trendscan(themes: list[str]):
    d, why = S._load("chart_scans.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return _bad(why or f"TrendScan is {d.get('status')}: {d.get('reason')}")
    ses, items, names = d["session"], [], {}
    until = add_sessions(ses, HORIZON)
    for sc in d["scans"]:
        fid = next((f for f, _, title in TS_FILTERS if sc["title"] == title), None)
        for h in sc.get("hits", []):
            via = ([fid] if fid else []) + (["broke_up"] if h.get("status") == "broke up" else [])
            if not via or not (set(h.get("themes") or []) & set(themes)):
                continue
            t = h["ticker"]
            n = names.setdefault(t, {"t": t, "name": h.get("name"), "via": [], "patterns": [], "themes": [x for x in (h.get("themes") or []) if x in themes]})
            for v in via:
                if v not in n["via"]:
                    n["via"].append(v)
            n["patterns"].append(sc["title"] + (f" ({h['status']})" if h.get("status") else ""))
            for lab, p in _drawn_levels(h):
                above = h["close"] >= p
                items.append({"ticker": t, "name": h.get("name"), "role": "wrong" if above else "acts", "kind": "close_below" if above else "close_above",
                              "level": round(p, 2), "source": f"TrendScan: {sc['title']}", "session": ses, "valid_until": until,
                              "plain": f"TrendScan drew {lab} at {p:.2f} on the {sc['tf'].lower()} chart ({sc['title']}"
                                       + (f", {h['status']}" if h.get("status") else "") + f"): {'wrong if it closes below' if above else 'acts when it closes back above'} it."})
    filters = [{"id": f, "label": lab, "detail": "TrendScan hit, and the name is in a top-8 theme", "default": True} for f, lab, _ in TS_FILTERS]
    filters.append({"id": "broke_up", "label": "Any pattern that broke up", "detail": "a triangle or wedge that has broken up, and the name is in a top-8 theme", "default": True})
    return _mk(filters, names, session=ses, validity=f"A drawn level is valid for {HORIZON} sessions from the {d['session']} scan; after its date it drops off the board.",
               note="Only names in a top-8 theme; the drawn level is the trigger, with no distance cut."), items


# ------------------------------------------------------------------ Entry Scanner
def entry_scanner():
    d, why = S._load("entry_scanner.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return _bad(why or f"Entry Scanner is {d.get('status')}: {d.get('reason')}")
    allowed, names = set(), {}
    for r in d["rows"]:
        if r.get("layers", {}).get("setup", {}).get("ok") and r.get("pivot") and r.get("stop") and r.get("side") == "strong":
            allowed.add(r["ticker"])
            names[r["ticker"]] = {"t": r["ticker"], "name": r.get("name"), "via": ["setup_strong"], "setup": r.get("setup"),
                                  "group": ((r.get("origin") or [{}])[0].get("label") or "")[:120]}
    info, items = S.entry_scanner(allowed)
    filters = [{"id": "setup_strong", "label": "Set-up in a strong group", "detail": "a tight coil, high tight flag, undercut-and-rally or episodic pivot, in one of the five strongest sectors or a strong theme", "default": True}]
    return _mk(filters, names, session=d["session"], validity=f"A buy point and stop are valid for {HORIZON} sessions from the {d['session']} scan; after its date they drop off the board."), items


# ------------------------------------------------------------------ AIC
def _voice_items(n, vid, s, ses, ver):
    out = []
    t = n["ticker"]
    for field, role in (("acts_when", "acts"), ("wrong_if", "wrong")):
        txt = s.get(field) or ""
        lvls = read_levels(txt)
        if role == "acts":
            lvls = [lv for lv in lvls if lv["kind"].endswith("above")]
        for lv in lvls:
            r_ = "acts" if (role == "wrong" and lv["kind"].endswith("above")) else role
            out.append({"ticker": t, "role": r_, "kind": lv["kind"], "level": lv["level"], "vol_mult": lv["vol_mult"], "vol_ref": "avg20" if lv["vol_mult"] else None,
                        "source": f"AIC {vid} ({s['stance'].lower()})", "session": ses, "valid_until": add_sessions(ses, lv["window"] or HORIZON), "plain": f"{vid.capitalize()}: {txt}"})
    return out


def _flip(n, ses):
    """What moves the verdict between ADVANCE and HOLD, from the voices' own words (no voice's words invented).
    HOLD or PASS: the voices not on ADVANCE, each with the upward level in its own acts_when, nearest first; the verdict needs 3 on ADVANCE.
    ADVANCE: the voices backing it, each with the downward level in its own wrong_if, nearest first; losing enough of them drops it to HOLD."""
    close, st = n.get("close"), n.get("stances") or {}
    adv = (n.get("counts") or {}).get("ADVANCE", 0)
    if not close:
        return None
    if n["verdict"] == "ADVANCE":
        c = []
        for vid, s in st.items():
            if s["stance"] != "ADVANCE":
                continue
            lv = [x for x in read_levels(s.get("wrong_if") or "") if x["kind"].endswith("below")]
            if lv:
                p = max(x["level"] for x in lv if x["level"] <= close * 1.0001) if any(x["level"] <= close * 1.0001 for x in lv) else None
                if p:
                    c.append({"voice": vid, "level": p, "text": s.get("wrong_if")})
        need = max(1, adv - AIC_ADVANCE_NEEDS + 1)
        c.sort(key=lambda x: -x["level"])
        return {"dir": "down", "need": need, "adv": adv, "voices": c, "level": c[need - 1]["level"] if len(c) >= need else None} if c else None
    c = []
    for vid, s in st.items():
        if s["stance"] == "ADVANCE":
            continue
        lv = [x for x in read_levels(s.get("acts_when") or "") if x["kind"].endswith("above")]
        if lv:
            p = min(x["level"] for x in lv)
            c.append({"voice": vid, "level": p, "text": s.get("acts_when")})
    need = max(1, AIC_ADVANCE_NEEDS - adv)
    c.sort(key=lambda x: abs(x["level"] / close - 1))
    return {"dir": "up", "need": need, "adv": adv, "voices": c, "level": c[need - 1]["level"] if len(c) >= need else None} if c else None


def aic():
    info, base = S.aic()
    if info.get("status") != "OK":
        return _bad(info.get("reason") or "AIC is not available")
    ctx = base.pop()["_ctx"] if base and "_ctx" in base[-1] else {}
    arch = sorted(S.AIC_ARCHIVE.glob("*.json"))
    d = json.loads(arch[-1].read_text(encoding="utf-8"))
    ses, items, names = d["session"], list(base), {}
    flips = 0
    for n in d["names"]:
        t, st = n["ticker"], n.get("stances") or {}
        advv = [v for v, s in st.items() if s["stance"] == "ADVANCE"]
        c45 = [v for v, s in st.items() if (s.get("conviction") or 0) >= 4 and s["stance"] in ("ADVANCE", "HOLD")]   # a PASS vote at conviction 4 does not count (PM, 4 Dec)
        via = []
        if n["verdict"] in ("ADVANCE", "HOLD"):
            via.append("adv_hold")
        if advv:
            via.append("any_adv")
        if c45:
            via.append("conv45")
        fl = _flip(n, ses)
        if fl:
            flips += 1
        ctx.setdefault(t, {})["flip"] = fl
        ctx[t]["voices"] = [{"id": v, "stance": s["stance"], "conviction": s.get("conviction"), "acts_when": s.get("acts_when"), "wrong_if": s.get("wrong_if")} for v, s in st.items()]
        if not via:
            continue
        names[t] = {"t": t, "name": n.get("name"), "via": via + (["flip"] if fl and "adv_hold" in via else []), "verdict": n["verdict"], "advance_voices": advv, "high_conviction": c45}
        if n["verdict"] == "PASS":   # a PASS name is on the board only for the voices that qualified it
            for vid in sorted(set(advv) | set(c45)):
                items += _voice_items(n, vid, st[vid], ses, n["verdict"])
    filters = [
        {"id": "adv_hold", "label": "Every ADVANCE and HOLD name", "detail": "the committee's final verdict is ADVANCE or HOLD; every voice's own levels", "default": True},
        {"id": "flip", "label": "Verdict flip levels", "detail": "what would move a name between ADVANCE and HOLD (ADVANCE needs 3 of 7 voices), from the voices' own words", "default": True},
        {"id": "any_adv", "label": "Any voice voted ADVANCE", "detail": "one voice on ADVANCE is enough, even at 1 of 7", "default": True},
        {"id": "conv45", "label": "Any voice at conviction 4 or 5", "detail": "at least one voice on ADVANCE or HOLD is 4 or 5 out of 5 sure (a PASS vote does not count)", "default": True}]
    sec = _mk(filters, names, session=ses, flip_names=flips, validity=f"A voice's level is valid for the window the voice names, otherwise {HORIZON} sessions from the {ses} committee run; after its date it drops off the board.")
    sec["_ctx"] = ctx
    return sec, items
