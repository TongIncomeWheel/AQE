"""The gate, the buy levels and the evidence (desk default, no PM ruling: the conductor's design, which the PM said yes to on 4 Dec night, FUNNEL.md row 31). Read from the files the desk already publishes; no level of our own.

  GATE      is not a source. A name is watched only if it is in a strong group (a strong sector, leading theme or strong industry: the desk's
            one tests, via the Entry Scanner's desk-wide list) OR in a leading theme, AND it is an RS leader (RS rank in the top 20%; the Entry Scanner's leader layer when no
            RS rank exists). The committee's ADVANCE names and the Daily Scan's "Open rebounds" lane skip the gate.
  BUY LEVELS come from ONE place: the Entry Scanner's set-ups (buy point, stop) and the committee's ADVANCE acts_when (the voices on ADVANCE).
  LANE      "Open rebounds": Daily Scan set-ups that start with Flush or Retrace, checked once at the open, SKIP if the open is 2% or more
            above the prior close.
  EVIDENCE  ranks, never adds a name: Daily Scan odds leaning up (rise15 > drop10) + committee voices on ADVANCE or HOLD at conviction 4 or 5
            (never a SKIP vote) + a TrendScan hit (AVWAP test, weekly triangle, Stage 2 re-entry, broke up) in a leading theme. Dots on the tile.

Each reader returns data for the book (see book.py). A missing file says so (status + reason); nothing is guessed.
"""
from __future__ import annotations

import json

import sources as S
from common import add_sessions, read_levels

HORIZON = S.HORIZON
AIC_ADVANCE_NEEDS = 3   # ADVANCE needs at least 3 of 7 voices (FUNNEL.md row 32: the PM set the bar at 3 of 7 on 2 Dec, recorded in the AIC memory; see aic.json rules)
RS_TOP, OPEN_GAP_PCT = 0.80, 2.0   # FUNNEL.md row 5 (RS cut-off 80) and row 26 (the +2% open skip): desk defaults, no PM ruling
COMMITTEE_DOTS_MAX = 3
OPEN_SETUPS = ("Flush", "Retrace")


# ------------------------------------------------------------------ the ranks the gate uses
def sq_members() -> dict:
    d, _ = S._load("sector_query.json")
    return {m["ticker"]: m for s in (d or {}).get("sectors", []) for m in s.get("members", [])}


def top_themes() -> list[str]:
    """The LEADING themes: the Theme leaders tab's own flag (trending up, 1-month strength in the top 20%). PM 6 Dec: one definition,
    set upstream; no top-N cut here. Ordered by the tab's rank score (1-month strength plus this week's thrust)."""
    d, _ = S._load("data.json")
    b = [x for x in (((d or {}).get("themes") or {}).get("baskets") or []) if x.get("leading")]
    return [x["name"] for x in sorted(b, key=lambda x: -((x.get("rs_1m") or 0) + (x.get("thrust") or 0)))]


def strong_industries() -> set[str]:
    """The desk's ONE strong-industry test (data.json stock_industries.strong, PM 6 Dec); empty when the build lacks it."""
    d, _ = S._load("data.json")
    return set(((d or {}).get("stock_industries") or {}).get("strong") or [])


def gate_for(scan_row, es_row, member, themes: list[str], strong: set | None = None, ticker: str | None = None) -> dict:
    """The three tests, each with the number that decided it. The page applies the PM's switches to these.
    One definition across the desk (conductor, 4 Dec): the finest desk-wide measure comes first and the coarse scan rank last.
      strong group: the Entry Scanner's desk-wide list (`strong_group.tickers`) when it is published, else the scan row's own flag, else industry rank / groups layer.
      RS leader:    the scan row's rs_leader / rs_pct (when the Daily Scan publishes them), else the sector table's RS (desk-wide), else the Entry Scanner's RS rank,
                    else the scan's own (coarse) rs_rank, else the Entry Scanner's leader layer."""
    ir = (scan_row or {}).get("industry_rank")
    layer = ((es_row or {}).get("layers") or {})
    es_strong = bool(layer.get("groups", {}).get("ok"))
    if strong is not None and ticker is not None:
        grp, grp_src = ticker in strong, "the desk-wide strong-group list"
    elif scan_row and "strong_group" in scan_row:
        grp, grp_src = bool(scan_row["strong_group"]), "the scan's strong-group flag"
    else:
        ind_ = (scan_row or {}).get("industry") or (member or {}).get("industry")
        grp, grp_src = (ind_ in strong_industries()) or es_strong, "the desk's strong-industry test or the Entry Scanner's groups layer"
    th = [x for x in ((member or {}).get("themes") or []) if x in themes]
    pct = lambda v: v / (100.0 if v > 1 else 1.0)
    rs_v, rs_src, rs = None, None, None
    if scan_row and scan_row.get("rs_leader") is not None:
        rs, rs_src = bool(scan_row["rs_leader"]), "the scan's RS leader flag"
        if scan_row.get("rs_pct") is not None:
            rs_v = pct(scan_row["rs_pct"])
    elif scan_row and scan_row.get("rs_pct") is not None:
        rs_v, rs_src = pct(scan_row["rs_pct"]), "the scan's RS percentile"
    elif member and member.get("rs") is not None:
        rs_v, rs_src = member["rs"] / 100.0, "the sector table's RS rank (desk-wide)"
    elif es_row and es_row.get("rs_rank") is not None:
        rs_v, rs_src = pct(es_row["rs_rank"]), "the Entry Scanner's RS rank"
    elif scan_row and scan_row.get("rs_rank") is not None:
        rs_v, rs_src = scan_row["rs_rank"], "the scan's own RS rank (coarse)"
    if rs is None:
        if rs_v is not None:
            rs = rs_v >= RS_TOP
        elif layer.get("leader", {}).get("ok"):
            rs, rs_src = True, "the Entry Scanner's leader layer (no RS rank)"
        else:
            rs = False
    return {"group": grp, "group_src": grp_src, "theme": bool(th), "rs": rs, "industry_rank": ir, "es_group": es_strong, "themes": th, "rs_rank": rs_v, "rs_src": rs_src,
            "industry": (scan_row or {}).get("industry") or (member or {}).get("industry")}


# ------------------------------------------------------------------ buy levels: the Entry Scanner's set-ups
def entry_scanner():
    d, why = S._load("entry_scanner.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return {"status": "MISSING", "reason": why or f"Entry Scanner is {d.get('status')}: {d.get('reason')}"}, [], {}
    _, items = S.entry_scanner(None)
    return {"status": "OK", "reason": None, "session": d["session"]}, items, {r["ticker"]: r for r in d["rows"]}


# ------------------------------------------------------------------ buy levels: the committee's ADVANCE names
def _flip(n):
    """What moves the verdict between ADVANCE and HOLD, from the voices' own words (no voice's words invented).
    HOLD or SKIP: the voices not on ADVANCE, each with the upward level in its own acts_when, nearest first; the verdict needs 3 on ADVANCE.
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
            lv = [x["level"] for x in read_levels(s.get("wrong_if") or "") if x["kind"].endswith("below") and x["level"] <= close * 1.0001]
            if lv:
                c.append({"voice": vid, "level": max(lv), "text": s.get("wrong_if")})
        need = max(1, adv - AIC_ADVANCE_NEEDS + 1)
        c.sort(key=lambda x: -x["level"])
        return {"dir": "down", "need": need, "adv": adv, "voices": c, "level": c[need - 1]["level"] if len(c) >= need else None} if c else None
    c = []
    for vid, s in st.items():
        if s["stance"] == "ADVANCE":
            continue
        lv = [x["level"] for x in read_levels(s.get("acts_when") or "") if x["kind"].endswith("above")]
        if lv:
            c.append({"voice": vid, "level": min(lv), "text": s.get("acts_when")})
    need = max(1, AIC_ADVANCE_NEEDS - adv)
    c.sort(key=lambda x: abs(x["level"] / close - 1))
    return {"dir": "up", "need": need, "adv": adv, "voices": c, "level": c[need - 1]["level"] if len(c) >= need else None} if c else None


def aic():
    """-> (info, items, per). items = the ADVANCE names' levels, from the voices on ADVANCE only.
    per[t] = verdict, flip, voices, the voices at conviction 4 or 5 (ADVANCE or HOLD stance, never SKIP)."""
    info, base = S.aic()
    if info.get("status") != "OK":
        return {"status": "MISSING", "reason": info.get("reason") or "AIC is not available"}, [], {}
    ctx = base.pop()["_ctx"] if base and "_ctx" in base[-1] else {}
    arch = sorted(S.AIC_ARCHIVE.glob("*.json"))
    d = json.loads(arch[-1].read_text(encoding="utf-8"))
    per = {}
    adv_names = {n["ticker"] for n in d["names"] if n["verdict"] == "ADVANCE"}
    for n in d["names"]:
        st = n.get("stances") or {}
        c = ctx.get(n["ticker"]) or {}
        per[n["ticker"]] = {"verdict": n["verdict"], "flip": _flip(n), "name": n.get("name"), "close": n.get("close"),
                            "conviction_voices": [v for v, s in st.items() if (s.get("conviction") or 0) >= 4 and s["stance"] in ("ADVANCE", "HOLD")],
                            "advance_voices": [v for v, s in st.items() if s["stance"] == "ADVANCE"],
                            "voices": [{"id": v, "stance": s["stance"], "conviction": s.get("conviction"), "acts_when": s.get("acts_when"), "wrong_if": s.get("wrong_if")} for v, s in st.items()],
                            "strength": c.get("strength"), "counts": c.get("counts"), "voters": c.get("voters"), "sector": c.get("sector"), "challenges": c.get("challenges")}
    items = [i for i in base if i["ticker"] in adv_names and "(advance)" in i.get("source", "")]
    return {"status": "OK", "reason": None, "session": d["session"]}, items, per


# ------------------------------------------------------------------ lane: Open rebounds
def open_rebounds():
    d, why = S._load("scan.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return {"status": "MISSING", "reason": why or f"Daily Scan is {d.get('status')}: {d.get('reason')}"}, [], {}, {}
    ses = d["session"]
    plans = {p["ticker"]: p for p in d.get("playbook", {}).get("plans", [])}
    rows = {r["ticker"]: r for r in d.get("rows", [])}
    items, names = [], {}
    nxt = add_sessions(ses, 1)
    for t, r in rows.items():
        if not str(r.get("setup", "")).startswith(OPEN_SETUPS):
            continue
        p = plans.get(t) or {}
        close = r.get("close")
        skip = p.get("skip_above") or (round(close * (1 + OPEN_GAP_PCT / 100), 2) if close else None)
        if not skip:
            continue
        base = {"ticker": t, "name": r.get("name"), "source": f"Daily Scan open rebound ({r['setup']})", "session": ses}
        items.append({**base, "role": "acts", "kind": "open_gap", "level": round(skip, 2), "valid_until": nxt,
                      "plain": f"Open rebound ({r['setup']}): skip if it opens over {skip:.2f}, {OPEN_GAP_PCT:.0f}% above the prior close. Checked once at the open. "
                               "This is a skip filter only, never a buy signal: the name is GO only on a real buy level (Entry Scanner or a voice on ADVANCE)."})
        if p.get("stop_if_open_at_close"):
            items.append({**base, "role": "wrong", "kind": "price_below", "level": p["stop_if_open_at_close"], "valid_until": add_sessions(ses, 20),
                          "plain": f"Wrong if it trades under the scan's stop {p['stop_if_open_at_close']:.2f}."})
        names[t] = {"t": t, "name": r.get("name"), "via": ["rebound"], "setup": r["setup"], "skip_above": round(skip, 2)}
    return {"status": "OK", "reason": None, "session": ses}, items, names, rows


# ------------------------------------------------------------------ evidence
def trendscan_evidence(themes: list[str]):
    """ticker -> the TrendScan patterns that ranked it (AVWAP test, weekly triangle, Stage 2 re-entry, any break up), only in a leading theme."""
    d, why = S._load("chart_scans.json")
    if d is None or d.get("status") not in ("OK", "PARTIAL"):
        return {"status": "MISSING", "reason": why or f"TrendScan is {d.get('status')}: {d.get('reason')}"}, {}
    titles = {"First test of an anchored VWAP": "avwap", "Triangle or wedge (weekly chart)": "tri_w", "Back into a rising trend (Stage 2)": "stage2"}
    ev: dict[str, dict] = {}
    for sc in d["scans"]:
        fid = titles.get(sc["title"])
        for h in sc.get("hits", []):
            via = ([fid] if fid else []) + (["broke_up"] if h.get("status") == "broke up" else [])
            th = [x for x in (h.get("themes") or []) if x in themes]
            if via and th:
                e = ev.setdefault(h["ticker"], {"via": [], "patterns": [], "themes": th, "name": h.get("name")})
                e["via"] += [v for v in via if v not in e["via"]]
                e["patterns"].append(sc["title"] + (f" ({h['status']})" if h.get("status") else ""))
    return {"status": "OK", "reason": None, "session": d["session"]}, ev


def evidence_for(t: str, scan_row, aic_per, ts_ev) -> dict:
    up = None
    if scan_row and scan_row.get("rise15") is not None and scan_row.get("drop10") is not None:
        up = {"up": scan_row["rise15"] > scan_row["drop10"], "rise15": scan_row["rise15"], "drop10": scan_row["drop10"]}
    conv = (aic_per.get(t) or {}).get("conviction_voices") or []
    ts = ts_ev.get(t) or {}
    return {"odds": up, "committee": len(conv), "committee_voices": conv, "ts": ts.get("via") or [], "ts_patterns": ts.get("patterns") or [], "ts_themes": ts.get("themes") or []}
