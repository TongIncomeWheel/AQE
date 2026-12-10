"""AQEv2 -- the two-week consistency pilot (PM, 10 Dec 2026, while travelling 10-23 Dec).

The PM's words: "run daily updates and AIC, and arm everything that is in a strong Sector ... then run AIC and then arm the
trigger"; "we use these 2 weeks as consistency pilot for our daily system, our signal accuracy and our entry/trade management
trigger modules"; "strong sectors = where the money is flowing, same logic and lenses ... includes RS leaders in the identified
areas, where the trend is in different stages and legs to run"; "special watch daily in Gaming and Ad Tech and Cyber".

    python3 aqev2/pilot/watch.py list          after build.py: writes aqev2/dist/pilot_watch.json (the day's pilot watch list)
    python3 aqev2/pilot/watch.py arm OUT       after the final build: the armed set (shortlist + pilot list) -> OUT (armed.json shape)
    python3 aqev2/pilot/watch.py log STATUS    the day's pilot record -> aqev2/pilot/log/<session>.json (STATUS = triggers_status.json)

The list (one rule, written out in `rule` on the file):
  1. Strong sectors: the desk's ONE strong-sector test (market_v2.sector_funnel, the Where the money is lens), read from
     dist/data.json brief.sectors.strong_etfs. Nothing is re-decided here.
  2. In those sectors: every name a desk module gives a level (Daily Scan, Entry Scanner, TrendScan, AIC), and every RS leader:
     strength rank 80 or better, trend Rising or Basing (a trend with legs, or a base building), no more than 20% above its
     50-day (not stretched), within 25% of its 52-week high (room, and near leadership).
  3. Special watch (PM, 10 Dec): every stock of the Gambling, Gambling Online, Advertising Technology and Cyber Security
     theme baskets, whatever their sector.
  4. Names pinned by an agreed deal are left out (they cannot run); the list and reason are in config.json.
  The PM's own shortlist is always armed as well. AQE makes no decision and sets no size: these are levels to watch.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
DIST = ROOT / "aqev2" / "dist"
sys.path.insert(0, str(ROOT / "aqev2" / "triggers"))
import armed as AR  # noqa: E402

SGT = ZoneInfo("Asia/Singapore")
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
MODULE_TAGS = ("Daily Scan", "Entry Scanner", "TrendScan", "AIC")


def _load(name: str):
    p = DIST / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _tag(src: str) -> str:
    tag = src.split(" (")[0].split(":")[0]
    return "AIC" if tag.startswith("AIC") else ("Daily Scan" if tag.startswith("Daily Scan") else tag)


def build_list() -> dict:
    now = datetime.now(SGT)
    data, sq, trg = _load("data.json"), _load("sector_query.json"), _load("triggers.json")
    miss = [n for n, d in (("data.json", data), ("sector_query.json", sq), ("triggers.json", trg)) if d is None]
    if miss:
        out = {"status": "FAILED", "reason": f"missing {', '.join(miss)}: run the build first", "items": []}
        (DIST / "pilot_watch.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
        return out
    sec = (data.get("brief") or {}).get("sectors") or {}
    strong, etfs = sec.get("strong") or [], sec.get("strong_etfs") or []
    f = CFG["rs_leader"]
    skip = {t: why for t, why in CFG["deal_pinned"].items()}
    by_t: dict[str, dict] = {}
    member: dict[str, dict] = {}
    for s in sq.get("sectors", []):
        for m in s.get("members", []):
            member[m["ticker"]] = {**m, "etf": s["etf"], "sector": s["name"]}

    def add(t, group, why):
        if t in skip:
            return
        e = by_t.setdefault(t, {"t": t, "groups": [], "why": []})
        if group not in e["groups"]:
            e["groups"].append(group)
            e["why"].append(why)

    # 2a. RS leaders in the strong sectors
    for t, m in member.items():
        if m["etf"] not in etfs:
            continue
        if ((m.get("rs") or 0) >= f["rs_min"] and m.get("stage") in f["stages"]
                and m.get("vs_50d") is not None and m["vs_50d"] <= f["max_above_50d"]
                and m.get("from_high") is not None and m["from_high"] >= -f["max_below_high"]):
            add(t, f"Strong sector RS leader: {m['sector']}",
                f"{m['sector']} is a strong sector; RS {m['rs']}, trend {m['stage']}, {m['vs_50d']:+.1f}% from its 50-day, {m['from_high']:.1f}% from its high")
    # 2b. names a desk module gives a level, in a strong sector
    cands = (trg.get("candidates") or {}).get("names") or {}
    for t, v in cands.items():
        m = member.get(t)
        if not m or m["etf"] not in etfs or "std" in v:
            continue
        tags = sorted({_tag(z) for tr in v.get("triggers") or [] for z in tr.get("sources", [])} & set(MODULE_TAGS))
        if tags:
            add(t, f"Strong sector, desk module: {m['sector']}", f"{m['sector']} is a strong sector; levels from {', '.join(tags)}")
    # 3. the PM's special watch
    baskets = json.loads((ROOT / "aqev2" / "data" / "theme_baskets.json").read_text(encoding="utf-8"))["baskets"]
    for label, names in CFG["special_watch"].items():
        for b in names:
            for t in (baskets.get(b) or {}).get("constituents", []):
                add(t, f"Special watch: {label}", f"{label} special watch ({b} basket)")
    items = []
    for t, e in sorted(by_t.items()):
        m = member.get(t) or {}
        items.append({"t": t, "name": m.get("name"), "sector": m.get("sector"), "src": "Pilot: " + "; ".join(e["groups"]),
                      "groups": e["groups"], "why": ". ".join(e["why"]), "rs": m.get("rs"), "stage": m.get("stage"),
                      "in_price_file": t in member})
    counts = {}
    for it in items:
        for g in it["groups"]:
            k = g.split(":")[0]
            counts[k] = counts.get(k, 0) + 1
    out = {"status": "OK" if strong else "PARTIAL",
           "reason": None if strong else "no sector passes the desk's strong-sector test today: only the special watch is armed",
           "session": trg.get("session"), "built_at": now.strftime("%a %d %b %H:%M SGT"), "strong_sectors": strong, "strong_etfs": etfs,
           "rule": __doc__.split("The list (one rule, written out in `rule` on the file):")[1].strip(),
           "pilot": {k: CFG[k] for k in ("start", "end", "why")}, "excluded_deal_pinned": skip,
           "counts": {"names": len(items), **counts}, "items": items}
    (DIST / "pilot_watch.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def arm(out_path: str) -> dict:
    """Mirror of the page's trArmBuild (ARM ALERTS), headless: the shortlist plus the pilot list, armed on the book's candidates."""
    trg, sl, pw = _load("triggers.json"), _load("shortlist.json") or {}, _load("pilot_watch.json") or {}
    C = trg.get("candidates") or {"names": {}, "none": {}, "none_reasons": []}
    L, seen = [], set()
    for r in (sl.get("items") or []) + (pw.get("items") or []):
        if r.get("t") and r["t"] not in seen:
            seen.add(r["t"])
            L.append(r)
    names, none, by, lv = {}, {}, {}, 0
    for r in L:
        c = AR.cand_entry(C, r["t"])
        if c and c.get("triggers"):
            names[r["t"]] = {"stock": c["stock"], "triggers": c["triggers"], "from": r.get("src") or ""}
            lv += len(c["triggers"])
            for t in c["triggers"]:
                for k in {_tag(z) for z in t["sources"]}:
                    k = "Desk standard levels" if k.startswith("Desk standard levels") else k
                    by[k] = by.get(k, 0) + 1
        else:
            none[r["t"]] = "; ".join(C["none_reasons"][i] for i in (C.get("none") or {}).get(r["t"], [])) or \
                f"no module lists it in the {C.get('session') or trg.get('session')} data"
    now = datetime.now(SGT)
    a = {"version": 1, "armed_at": now.strftime("%a %d %b %H:%M SGT"), "armed_at_iso": now.astimezone(ZoneInfo("UTC")).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
         "session": C.get("session") or trg.get("session"), "book_built_at": trg.get("built_at"), "tickers": [r["t"] for r in L], "names": names, "none": none,
         "counts": {"names": len(names), "levels": lv, "by_module": by, "no_level": len(none)},
         "armed_by": "Pilot routine (watch.py arm): the PM's shortlist plus the pilot list, PM 10 Dec"}
    Path(out_path).write_text(json.dumps(a), encoding="utf-8")
    return a


def log(status_path: str) -> dict:
    """The day's pilot record: what was armed, what the monitor saw (every level change), the paper book, the AIC tally."""
    st = json.loads(Path(status_path).read_text(encoding="utf-8"))
    pw, aic, scan = _load("pilot_watch.json") or {}, _load("aic.json") or {}, _load("scan.json") or {}
    ses = st.get("settled_session") or st.get("session_date")
    ev = [e for e in st.get("log") or [] if e.get("session_date") == ses]
    moves: dict[str, int] = {}
    for e in ev:
        moves[e.get("to") or "?"] = moves.get(e.get("to") or "?", 0) + 1
    pilot = {it["t"] for it in pw.get("items") or []}
    rec = {"session": ses, "written_at": datetime.now(SGT).strftime("%a %d %b %H:%M SGT"),
           "daily_system": {"monitor_status": st.get("status"), "monitor_reason": st.get("reason"), "last_check": st.get("checked_at"),
                            "quotes_ok": st.get("quotes_ok"), "quotes_wanted": st.get("quotes_wanted"),
                            "book_built_at": st.get("book_built_at"), "scan_session": scan.get("session"), "aic_session": aic.get("session")},
           "armed": {k: (st.get("armed") or {}).get(k) for k in ("status", "reason", "armed_at", "names", "levels", "no_level")},
           "pilot_list": pw.get("counts"), "strong_sectors": pw.get("strong_sectors"),
           "level_changes": {"total": len(ev), "by_state": moves, "on_pilot_names": sum(1 for e in ev if e.get("ticker") in pilot), "events": ev},
           "summary": st.get("summary"), "paper": {k: (st.get("paper") or {}).get(k) for k in ("status", "headline", "summary", "trades")},
           "aic": {"session": aic.get("session"), "counts": aic.get("counts"), "sentence": aic.get("counts_sentence"),
                   "advance": [n["ticker"] for n in aic.get("names") or [] if n.get("verdict") == "ADVANCE"],
                   "hold_on_pilot_list": sorted(n["ticker"] for n in aic.get("names") or [] if n.get("verdict") == "HOLD" and n["ticker"] in pilot)}}
    d = HERE / "log"
    d.mkdir(exist_ok=True)
    (d / f"{ses}.json").write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    return rec


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        o = build_list()
        print(f"pilot list {o['status']} · {o.get('counts')} · strong: {o.get('strong_sectors')}" + (f" · {o['reason']}" if o.get("reason") else ""))
        sys.exit(0 if o["status"] != "FAILED" else 1)
    if cmd == "arm":
        a = arm(sys.argv[2])
        print(f"armed {a['counts']['names']} names, {a['counts']['levels']} levels {a['counts']['by_module']}; no level: {len(a['none'])} {sorted(a['none'])}")
    elif cmd == "log":
        r = log(sys.argv[2])
        print(f"pilot log {r['session']}: {r['level_changes']['total']} level changes {r['level_changes']['by_state']}")
    else:
        sys.exit(__doc__)
