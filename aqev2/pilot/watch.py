"""AQEv2 -- the two-week consistency pilot (PM, 10 Dec 2026, while travelling 10-23 Dec).

The PM's words: "run daily updates and AIC, and arm everything that is in a strong Sector ... then run AIC and then arm the
trigger"; "we use these 2 weeks as consistency pilot for our daily system, our signal accuracy and our entry/trade management
trigger modules"; "strong sectors = where the money is flowing, same logic and lenses ... includes RS leaders in the identified
areas, where the trend is in different stages and legs to run"; "special watch daily in Gaming and Ad Tech and Cyber".

    python3 aqev2/pilot/watch.py list          after build.py: writes aqev2/dist/pilot_watch.json (the day's pilot watch list)
    python3 aqev2/pilot/watch.py arm           RETIRED 19 Dec (aqev2/PROCESS.md): says tonight's Execution List and its committee picks; arms nothing
    python3 aqev2/pilot/watch.py arm-old OUT   the retired arm, to read only: the shortlist + the pilot list + the committee's ADVANCE names -> OUT
    python3 aqev2/pilot/watch.py log STATUS    the day's pilot record -> aqev2/pilot/log/<session>.json (STATUS = triggers_status.json)

The list (one rule, written out in `rule` on the file):
  1. Sectors where the money is (PM, 18 Dec: the funnel's money stage, aqev2/triggers/stages.py, nothing re-decided here): a sector
     fund that is one of the 3 leading over the last 5 sessions on the short-term read (dist/leadership.json), or that passes the
     desk's ONE strong-sector test (dist/data.json brief.sectors.strong_etfs) while it is not fading as the money rotates (the weather
     is context only and narrows nothing: PM ruled 19 Dec, "Drop weather as block"). (17 Dec: Health Care passed the slow test while 10th of 11 on the day and fading over 5 days;
     every GO that day was Health Care.) A missing short-term read is LOUD and no sector passes on it.
  2. In those sectors: every name a desk module gives a level (Daily Scan, Entry Scanner, TrendScan, AIC), and every RS leader:
     strength rank 80 or better, trend Rising or Basing (a trend with legs, or a base building), no more than 20% above its
     50-day (not stretched), within 25% of its 52-week high (room, and near leadership).
  3. Special watch (PM, 10 Dec): every stock of the Gambling, Gambling Online, Advertising Technology and Cyber Security
     theme baskets, whatever their sector.
  4. Leadership pass (PM, 17 Dec): every name of the day's Leadership pass (dist/entry_scanner.json leadership_pass,
     daily_scan/leadership.py): the strong stocks (rising or basing stage, 12-month strength 80+, 6+ of 8 trend checks, ahead of
     the S&P 500 over 3 sessions) of the sector funds and theme baskets leading over the last 3 and 5 sessions, whatever the slow
     strong-sector test says. Their own group, so the trigger book gives them levels (an Entry Scanner set-up's, else the desk's
     standard levels) and the arm watches them. A GO on them needs an Entry Scanner set-up: standard levels are context only.
  5. Names pinned by an agreed deal are left out (they cannot run); the list and reason are in config.json.
  The PM's own shortlist is always armed as well. AQE makes no decision and sets no size: these are levels to watch.
  THE COMMITTEE'S ADVANCE NAMES (PM, 21 Dec 2026: "Bring in committees advance picks"): on the daily process they are on tonight's Execution
  List as "Committee pick" (daily_scan/execution_list.py; `arm` prints the list's committee line). The retired `arm-old` also adds them to
  its armed set, from a committee run on the book's own session only.
  ARMED = able to GO (PM, 18 Dec): a watched name is armed only when it passes the funnel at the close (money, a named set-up with its own
  stop, no committee skip majority, a last close from the book's session). The rest are watched as context and read WATCH on a cross,
  with the stage they failed; a stale name is listed with its date. The arm report gives both counts and every name.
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
import stages as SG  # noqa: E402
from check import trigger_id  # noqa: E402  (the book's own level id, so a topped-up level is the same level the book would write)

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
    strong = sec.get("strong") or []
    fg = trg.get("funnel_gate") or {}
    mt = fg.get("money") or SG.context(DIST)["money"]
    w = trg.get("weather") or {}
    wx = fg.get("weather") or SG.weather_read(w.get("passed"), w.get("known"), w.get("word"))
    money = {e: SG.money_for(e, [], mt, wx["risk_off"]) for e in (mt.get("etfs") or {})}
    etfs = sorted(e for e, m in money.items() if m["ok"])                         # the sectors where the money is (the funnel's money stage)
    held_back = {e: (money[e]["line"] if e in money else "Money: no short-term read for this sector, so it is held back (LOUD: the money read is missing)")
                 for e in (sec.get("strong_etfs") or []) if e not in etfs}   # strong on the slow test, held back by the money stage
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
        if ((m.get("rs") or 0) >= f["rs_min"] and m.get("stage") in f["stages"]   # rs_min 80: FUNNEL.md row 5; 20% above the 50-day: row 34; 25% under the high: row 35 (all desk defaults, no PM ruling)
                and m.get("vs_50d") is not None and m["vs_50d"] <= f["max_above_50d"]
                and m.get("from_high") is not None and m["from_high"] >= -f["max_below_high"]):
            add(t, f"Leading sector RS leader: {m['sector']}",
                f"{money[m['etf']]['line']}; RS {m['rs']}, trend {m['stage']}, {m['vs_50d']:+.1f}% from its 50-day, {m['from_high']:.1f}% from its high")
    # 2b. names a desk module gives a level, in a strong sector
    cands = (trg.get("candidates") or {}).get("names") or {}
    for t, v in cands.items():
        m = member.get(t)
        if not m or m["etf"] not in etfs or "std" in v:
            continue
        tags = sorted({_tag(z) for tr in v.get("triggers") or [] for z in tr.get("sources", [])} & set(MODULE_TAGS))
        if tags:
            add(t, f"Leading sector, desk module: {m['sector']}", f"{money[m['etf']]['line']}; levels from {', '.join(tags)}")
    # 3. the PM's special watch
    baskets = json.loads((ROOT / "aqev2" / "data" / "theme_baskets.json").read_text(encoding="utf-8"))["baskets"]
    for label, names in CFG["special_watch"].items():
        for b in names:
            for t in (baskets.get(b) or {}).get("constituents", []):
                add(t, f"Special watch: {label}", f"{label} special watch ({b} basket)")
    # 4. the Leadership pass (PM, 17 Dec): its own group; a missing, failed or stale pass is LOUD (status + reason), never silent
    lp = (_load("entry_scanner.json") or {}).get("leadership_pass")
    lp_note = None
    if not lp:
        lp_note = "the Leadership pass is not in dist/entry_scanner.json (run the build), so its group is empty today"
    elif lp.get("status") == "FAILED":
        lp_note = f"the Leadership pass failed, so its group is empty today: {lp.get('reason')}"
    elif trg.get("session") and lp.get("session") != trg.get("session"):
        lp_note = f"the Leadership pass is for {lp.get('session')}, not the {trg.get('session')} trigger book, so its group is empty today"
    else:
        for r in lp.get("rows") or []:
            g = ", ".join(x["name"] for x in r.get("groups") or [])
            add(r["ticker"], f"Leadership pass: {g}",
                f"{g} lead{'s' if len(r.get('groups') or []) == 1 else ''} over the last 3 and 5 sessions; levels from {(r.get('levels') or {}).get('source') or 'the trigger book'}")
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
    why = [x for x in (None if etfs else ("the short-term read is missing, so no sector can pass the money stage: " + str(mt.get("reason"))
                                          if mt.get("status") != "OK" else "no sector passes the money stage today: only the special watch and the Leadership pass are listed"),
                       lp_note) if x]
    out = {"status": "OK" if not why else "PARTIAL", "reason": "; ".join(why) or None,
           "leadership_pass": {"status": (lp or {}).get("status") or "MISSING", "reason": lp_note or (lp or {}).get("reason"),
                               "session": (lp or {}).get("session"), "leading_sectors": (lp or {}).get("leading_sectors"),
                               "leading_themes": (lp or {}).get("leading_themes"),
                               "names": sum(1 for it in by_t.values() if any(g.startswith("Leadership pass") for g in it["groups"]))},
           "session": trg.get("session"), "built_at": now.strftime("%a %d %b %H:%M SGT"), "strong_sectors": strong, "strong_etfs": sec.get("strong_etfs") or [],
           "money_etfs": etfs, "money_sectors": {e: money[e]["line"] for e in etfs}, "held_back": held_back, "weather": wx["line"],
           "money_status": mt.get("status"), "money_reason": mt.get("reason"),
           "rule": __doc__.split("The list (one rule, written out in `rule` on the file):")[1].strip(),
           "pilot": {k: CFG[k] for k in ("start", "end", "why")}, "excluded_deal_pinned": skip,
           "counts": {"names": len(items), **counts}, "items": items}
    (DIST / "pilot_watch.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def arm(out_path: str) -> dict:
    """Mirror of the page's trArmBuild (ARM ALERTS), headless: the shortlist, the pilot list and the committee's ADVANCE names, armed on the book's candidates."""
    trg, sl, pw = _load("triggers.json"), _load("shortlist.json") or {}, _load("pilot_watch.json") or {}
    C = trg.get("candidates") or {"names": {}, "none": {}, "none_reasons": []}
    L, seen = [], set()
    # The committee's ADVANCE names are always armed (PM, 21 Dec 2026: "Bring in committees advance picks"), only from a run on the
    # book's own session: an older run's picks are never armed, and the arm says so.
    aic = _load("aic.json") or {}
    book_ses = C.get("session") or trg.get("session")
    aic_fresh = bool(aic.get("session")) and aic.get("session") == book_ses
    adv = [{"t": n["ticker"], "src": "AIC advance"} for n in aic.get("names") or [] if n.get("verdict") == "ADVANCE"] if aic_fresh else []
    for r in (sl.get("items") or []) + (pw.get("items") or []) + adv:
        if r.get("t") and r["t"] not in seen:
            seen.add(r["t"])
            L.append(r)
    names, none, by, lv = {}, {}, {}, 0
    able, watch, stale, lv_able, stage_of = [], {}, {}, 0, {}
    lp_rows = {r["ticker"]: r for r in ((_load("entry_scanner.json") or {}).get("leadership_pass") or {}).get("rows") or []}
    topped = []
    # THE HELD BOOK (PM, 18 Dec): a held name is never read as an entry, so it is never counted as able to GO (its levels are still armed as context)
    hb = trg.get("held_book") or {}
    held = set(hb.get("tickers") or []) | {str(t.get("ticker", "")).upper() for t in ((trg.get("paper") or {}).get("trades") or []) if t.get("status", "open") == "open"}
    for r in L:
        c = AR.cand_entry(C, r["t"])
        if "Leadership pass" in (r.get("src") or "") and r["t"] in lp_rows:
            c = _leadership_topup(C, r["t"], c, lp_rows[r["t"]], topped)
        if c and c.get("triggers"):
            names[r["t"]] = {"stock": c["stock"], "triggers": c["triggers"], "from": r.get("src") or ""}
            lv += len(c["triggers"])
            f = c["stock"].get("funnel") or {}
            if r["t"] in held:
                watch[r["t"]] = "held: managed in the held book, never read as an entry"
            elif f.get("can_go", f.get("armed")):   # THE close read (tier.close_read): a cross of its set-up would be GO, every gate at the cross included
                able.append(r["t"])
                lv_able += len(c["triggers"])
            else:
                k = SG.stopped_at(f)   # the ONE stopping stage (the book and the monitor name the same)
                stage_of[r["t"]] = k
                watch[r["t"]] = SG.why_of(f) or "the funnel was not read for this name"
                if k == "data":
                    stale[r["t"]] = (c["stock"].get("ref") or {}).get("close_date")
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
         "counts": {"names": len(names), "levels": lv, "by_module": by, "no_level": len(none), "leadership_topped_up": topped,
                    "able_to_go": len(able), "levels_able_to_go": lv_able, "watch_only": len(watch), "stale": len(stale)},
         "funnel": {"rule": "Armed = able to GO: a cross of its set-up's buy point would be GO. It passes the funnel at the close (money, a named set-up "
                            "with its own stop, no committee skip majority, a last close from the book's session) AND no hold a cross would meet at the "
                            "close (the RS gate, the scanner's block, the stop-range limit, the rebound lane, a pullback while bearish: tier.static_holds). "
                            "The rest are watched as context: a cross reads WATCH or TESTING with the stage that stopped it (stages.stopped_at).",
                    "able_to_go": sorted(able), "watch_only": dict(sorted(watch.items())), "stale": dict(sorted(stale.items())),
                    "by_stage": {k: sorted(t for t, v in stage_of.items() if v == k) for k in SG.STAGE_ORDER if any(v == k for v in stage_of.values())},
                    "held": sorted(t for t in held if t in names)},
         "committee": {"status": "OK" if aic_fresh else "MISSING",
                       "reason": None if aic_fresh else f"no committee run on the book's session ({book_ses}); the last run is for {aic.get('session') or 'no session'}, so no ADVANCE name was added",
                       "session": aic.get("session"), "advance": [r["t"] for r in adv],
                       "armed": [r["t"] for r in adv if r["t"] in names], "no_level": [r["t"] for r in adv if r["t"] in none]},
         "armed_by": "Pilot routine (watch.py arm): the PM's shortlist, the pilot list (PM 10 Dec) and the committee's ADVANCE names (PM 21 Dec)"}
    Path(out_path).write_text(json.dumps(a), encoding="utf-8")
    return a


def _leadership_topup(C: dict, tk: str, c: dict | None, row: dict, topped: list) -> dict | None:
    """A Leadership pass name must be armed with a buy level (PM, 17 Dec). The book gives the desk's standard levels only to a name no module
    gives a level, so a name whose only module level is a wrong-if line (a TrendScan line already broken through, say) would be armed with no
    buy level. Then add the pass's own standard buy levels (the same numbers the book's standard_levels computes, in the book's own form and id)."""
    lv = row.get("levels") or {}
    m = C.get("std_meta")
    if lv.get("source") != "Desk standard levels" or not m or (c and any(t.get("role") == "acts" for t in c.get("triggers") or [])):
        return c
    have = {t["id"] for t in (c or {}).get("triggers") or []}
    add = []
    for i, (role, kind) in enumerate(zip(m["roles"], m["kinds"])):
        level = {"close_above": lv.get("breakout"), "price_below": lv.get("ma21"), "close_below": lv.get("stop")}.get(kind)
        if level is None:
            continue
        tid = trigger_id({"ticker": tk, "role": role, "kind": kind, "level": level})
        if tid not in have:
            add.append({"session": m["session"], "valid_until": m["valid_until"], "role": role, "kind": kind, "level": level, "id": tid,
                        "sources": [m["source"]], "texts": [m["texts"][i].replace("{x}", f"{level:.2f}")], "active_from": m["active_from"]})
    if not add:
        return c
    topped.append(tk)
    stock = (c or {}).get("stock") or {**json.loads(json.dumps(AR.STD_STOCK_DEFAULTS)), "ticker": tk, "name": row.get("name"), "sector": row.get("sector")}
    if not (c or {}).get("stock"):
        stock["funnel"] = SG.std_funnel(stock, m["session"])   # standard levels only: never past the set-up stage (no module read: no money stage)
    return {"stock": stock, "triggers": ((c or {}).get("triggers") or []) + add}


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
    if cmd == "arm":   # RETIRED 19 Dec (aqev2/PROCESS.md: "the morning arm step" left the push path): the monitor watches the Execution List
        el = json.loads((DIST / "execution_list.json").read_text(encoding="utf-8")) if (DIST / "execution_list.json").exists() else {}
        print("the arm step is retired (aqev2/PROCESS.md): nothing is armed. The monitor watches tonight's Execution List: "
              + (el.get("headline") or f"NOT BUILT ({el.get('reason') or 'dist/execution_list.json is missing'})"))
        # THE COMMITTEE PICKS (PM, 21 Dec 2026: "Bring in committees advance picks"): the list carries them as their own source; a run for
        # another session added nothing, and this routine says so and exits 2 so the notification carries it (LOUD)
        cm = el.get("committee") or {}
        if el.get("status") in ("OK", "PARTIAL"):
            print(cm.get("line") or "Committee picks: NOT READ (this list was built before the committee picks came in: rebuild it)")
        sys.exit(1 if el.get("status") not in ("OK", "PARTIAL") else 0 if cm.get("status") == "OK" else 2)
    if cmd == "arm-old":   # the retired arm, kept to read only (to retire with armed.py)
        a = arm(sys.argv[2])
        c_ = a["counts"]
        print(f"watched {c_['names']} names, {c_['levels']} levels {c_['by_module']}; no level: {len(a['none'])} {sorted(a['none'])}")
        print(f"ARMED (able to GO): {c_['able_to_go']} names, {c_['levels_able_to_go']} levels: {', '.join(a['funnel']['able_to_go']) or 'none'}")
        if a["funnel"].get("held"):
            print(f"held (managed, never read as an entry): {', '.join(a['funnel']['held'])}")
        k_ = a["committee"]
        print(f"committee ADVANCE: {', '.join(k_['advance']) or 'none'} · armed {', '.join(k_['armed']) or 'none'}" + (f" · NO LEVEL: {', '.join(k_['no_level'])}" if k_["no_level"] else "")
              if k_["status"] == "OK" else f"committee ADVANCE: MISSING ({k_['reason']})")
        print(f"watch only: {c_['watch_only']} names; STALE (not armed): {c_['stale']}" + (" " + ", ".join(f"{k} ({v})" for k, v in a["funnel"]["stale"].items()) if a["funnel"]["stale"] else ""))
    elif cmd == "log":
        r = log(sys.argv[2])
        print(f"pilot log {r['session']}: {r['level_changes']['total']} level changes {r['level_changes']['by_state']}")
    else:
        sys.exit(__doc__)
