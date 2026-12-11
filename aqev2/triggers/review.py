"""The GO review (PM, 12 Dec 2026: "Trigger is push to review for action").

A GO is a price trigger, nothing more. Every GO the monitor shows gets a review block that puts it in the desk's context, so the PM sees
on one line whether it is worth his time:

  grade      ACTION-READY when every check passes; REVIEW otherwise (it goes to review, it is never called an entry)
  checks     conviction (the committee or the scan's own odds), market (weather or the desk's call), volume (prorated pace),
             book (not held already, sector and total open risk inside the caps), source (desk standard levels alone never qualify)
  market     weather signals good of all, the desk call, the S&P against its 50- and 200-day, the nearest market line
  book       held already?, the sector's open paper risk now and after a half-R entry, the whole book's open risk now and after
  history    how many times the name went GO in the last 3 sessions, and repeat flips today (one signal, not several)

Readings and arithmetic only: AQE makes no decision and sets no size. The caps below are the desk's defaults for the PM to change.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
SECTOR_FILE = HERE.parents[0] / "dist" / "sector_query.json"

STANDARD = "Desk standard levels"
CONVICTION_ADVANCE = 3      # a LIVE committee sitting on the GO, today: at least 3 of its 7 voices ADVANCE (or its verdict is ADVANCE)
WEATHER_SHARE = 0.5         # the market: at least half the weather signals good, or a desk call that is not bearish
VOLUME_PACE = 1.0           # volume at or above its normal pace for the time of day (the close asks 1.5x on most breakouts)
SECTOR_CAP_R = 2.0          # open paper risk in one sector after the entry (PM may change)
BOOK_CAP_R = 6.0            # open paper risk in the whole book after the entry (PM may change)
ENTRY_R = 0.5               # the PM's entry size while volume has not confirmed: half R
BEARISH = ("MILDLY BEARISH", "BEARISH")
STOP_NEAR_PCT = 1.5         # a held name this close above its stop is flagged in the book
SECTOR_WORD = {"Health Care": "Healthcare", "Consumer Staples": "Staples", "Consumer Discretionary": "Discretionary"}


def sector_map(path: Path | None = None) -> dict:
    """{ticker: {sector, etf, rank, of, move_rank, move_of, chg_1d, assessment}} from the sector drill-down.
    rank = the desk's strength order of the 11 sector funds (trend, breadth, month); move_rank = the order of today's fund move."""
    try:
        q = json.loads(Path(path or SECTOR_FILE).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}
    secs = q.get("sectors") or []
    moves = sorted(((s.get("fund") or {}).get("chg_1d"), s.get("etf")) for s in secs if (s.get("fund") or {}).get("chg_1d") is not None)
    mrank = {etf: i for i, (_, etf) in enumerate(sorted(moves, key=lambda m: -m[0]), 1)}
    out = {}
    for i, s in enumerate(secs, 1):
        for m in s.get("members") or []:
            out[m["ticker"]] = {"sector": SECTOR_WORD.get(s.get("name"), s.get("name")), "etf": s.get("etf"), "rank": i, "of": len(secs),
                                "assessment": s.get("assessment"), "industry": m.get("industry"),
                                "move_rank": mrank.get(s.get("etf")), "move_of": len(mrank), "chg_1d": (s.get("fund") or {}).get("chg_1d")}
    return out


def last_sessions(session_date: str, n: int, holidays=()) -> list:
    d, out = date.fromisoformat(session_date), []
    while len(out) < n:
        if d.weekday() < 5 and d.isoformat() not in holidays:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out


def history(rec: dict, session_date: str, holidays=()) -> dict:
    """GO count over the last 3 sessions (today included): the times it turned GO, the sessions it was GO at any check (a GO carried over
    from the day before counts), and today's repeat flips, from the name's change history."""
    s3 = last_sessions(session_date, 3, holidays)
    chg = list((rec or {}).get("changes") or [])
    to_go = [c for c in chg if c.get("to") == "go"]
    n3 = [c for c in to_go if c.get("session_date") in s3]
    days, start = set(), None
    for c in chg:
        if c.get("to") == "go":
            start = c.get("session_date")
        elif c.get("from") == "go":   # a GO that began before the history kept still counts on the day it ended
            end = c.get("session_date") or session_date
            days |= {d for d in s3 if (start or end) <= d <= end}
            start = None
    if (rec or {}).get("tier") == "go":
        days |= {d for d in s3 if d >= (start or session_date)}
    today = [c for c in to_go if c.get("session_date") == session_date]
    return {"go_3s": len(n3), "go_days_3s": len(days), "go_today": len(today), "repeat_today": max(0, len(today) - 1)}


def _fmt_r(x: float) -> str:
    return f"{x:.2f}R"


def book_risk(paper: dict | None, sectors: dict) -> dict:
    """Open paper risk by sector and in all, from the monitor's paper block (risk at entry: shares x entry-to-stop)."""
    p = paper or {}
    marks = p.get("marks") or {}
    held, by_sec, total = {}, {}, 0.0
    for t in p.get("trades") or []:
        if t.get("status", "open") != "open":
            continue
        m = marks.get(t.get("id")) or {}
        r = m.get("risk_r") or 0.0
        tk = str(t.get("ticker", "")).upper()
        sec = (sectors.get(tk) or {}).get("sector") or "Unknown sector"
        held.setdefault(tk, []).append({"id": t.get("id"), "pnl_r": m.get("pnl_r"), "risk_r": r})
        by_sec[sec] = by_sec.get(sec, 0.0) + r
        total += r
    tot = (p.get("summary") or {}).get("open_risk_r")
    return {"held": held, "by_sector": {k: round(v, 2) for k, v in by_sec.items()}, "total": round(tot if tot is not None else total, 2),
            "pnl_r": (p.get("summary") or {}).get("open_pnl_r"), "headline": p.get("headline")}


def market_block(weather: dict | None, flag: dict | None) -> dict:
    w, f = weather or {}, flag or {}
    mas, sp = f.get("mas") or {}, f.get("sp_now")
    out = {"weather_met": w.get("met"), "weather_of": w.get("of"), "call": f.get("call"), "call_word": f.get("word"),
           "sp": sp, "sp_vs_50d_pct": round((sp / mas["ma50"] - 1) * 100, 1) if sp and mas.get("ma50") else None,
           "sp_vs_200d_pct": round((sp / mas["ma200"] - 1) * 100, 1) if sp and mas.get("ma200") else None,
           "nearest": (f.get("nearest") or {}).get("text")}
    bits = []
    if out["weather_met"] is not None and out["weather_of"]:
        bits.append(f"weather {out['weather_met']} of {out['weather_of']} signals good")
    if out["call_word"]:
        bits.append(f"the desk calls the market {out['call_word'].lower()}")
    if out["sp_vs_50d_pct"] is not None:
        bits.append(f"S&P {sp:,.0f} is {abs(out['sp_vs_50d_pct']):.1f}% {'above' if out['sp_vs_50d_pct'] >= 0 else 'below'} its 50-day and "
                    f"{abs(out['sp_vs_200d_pct']):.1f}% {'above' if out['sp_vs_200d_pct'] >= 0 else 'below'} its 200-day")
    if out["nearest"]:
        bits.append("nearest line: " + out["nearest"].rstrip("."))
    out["line"] = "; ".join(bits) + "." if bits else "Market context not in hand at this check."
    return out


def review_one(tk: str, s: dict, rec: dict, vol: dict | None, mk: dict, bk: dict, sec: dict | None, hist: dict, live: dict | None = None,
               session_date: str | None = None) -> dict:
    sources = list(s.get("sources") or [])
    standard_only = bool(sources) and all(x == STANDARD for x in sources)
    morning = s.get("aic") or {}
    lv = live if (live and live.get("verdict") and (not session_date or live.get("session_date") == session_date)) else None
    aic = lv or morning
    cnt = aic.get("counts") or {}
    adv, voters = int(cnt.get("ADVANCE") or 0), int(aic.get("voters") or sum(int(v or 0) for v in cnt.values()) or 0)
    odds = (s.get("scan") or {}) if (s.get("scan") or {}).get("rise15") is not None else ((s.get("evidence") or {}).get("odds") or {})
    r15, d10 = odds.get("rise15"), odds.get("drop10")
    checks = {}
    # conviction (PM, 12 Dec 02:25: "The committee has to review as of newest market info, not just rely on old premarket reads"):
    # only a LIVE committee sitting on this GO, today, can pass it; the morning read is shown, labelled stale
    vword = lambda a: ("advances it" if a.get("verdict") == "ADVANCE" else "holds it" if a.get("verdict") == "HOLD" else "passes on it")  # noqa: E731
    if lv:
        conv_txt = [f"the live committee ({lv.get('at') or 'today'}) {vword(lv)} ({adv} of {voters} advance)"]
    elif morning:
        mc = morning.get("counts") or {}
        conv_txt = [f"no live committee read yet; the morning read (last close, stale) {vword(morning)} ({int(mc.get('ADVANCE') or 0)} of "
                    f"{int(morning.get('voters') or sum(int(v or 0) for v in mc.values()) or 0)} advance)"]
    else:
        conv_txt = ["no committee has reviewed it, morning or live"]
    if r15 is not None and d10 is not None:
        conv_txt.append(f"the scan's odds are {r15}% for +15% against {d10}% for -10%")
    conv_ok = bool(lv) and (lv.get("verdict") == "ADVANCE" or adv >= CONVICTION_ADVANCE)
    checks["conviction"] = {"ok": conv_ok, "text": "; ".join(conv_txt)}
    # market
    wm, wo, call = mk.get("weather_met"), mk.get("weather_of"), (mk.get("call") or "").upper()
    mk_ok = bool((wm is not None and wo and wm / wo >= WEATHER_SHARE) or (call and call not in BEARISH))
    checks["market"] = {"ok": mk_ok, "text": (f"weather {wm} of {wo} good" if wm is not None and wo else "weather not in hand") +
                        (f", the desk call {mk.get('call_word', '').lower()}" if mk.get("call_word") else "")}
    # volume
    pace = (vol or {}).get("pace")
    checks["volume"] = {"ok": pace is not None and pace >= VOLUME_PACE,
                        "text": f"volume {pace:.1f}x its normal pace for the time of day" if pace is not None else "volume pace not in hand"}
    # book
    sname = (sec or {}).get("sector") or "Unknown sector"
    sec_now = bk["by_sector"].get(sname, 0.0)
    held = bk["held"].get(tk)
    book_txt = [f"{sname} carries {_fmt_r(sec_now)} of open paper risk ({_fmt_r(sec_now + ENTRY_R)} after a half-R entry; cap {_fmt_r(SECTOR_CAP_R)})",
                f"the book {_fmt_r(bk['total'])} ({_fmt_r(bk['total'] + ENTRY_R)} after; cap {_fmt_r(BOOK_CAP_R)})"]
    if held:
        book_txt.insert(0, f"already in the paper book ({len(held)} trade{'s' if len(held) > 1 else ''}"
                        + (f", {held[0]['pnl_r']:+.2f}R" if held[0].get("pnl_r") is not None else "") + "): an add, not a new entry")
    book_ok = (not held) and sec_now + ENTRY_R <= SECTOR_CAP_R + 1e-9 and bk["total"] + ENTRY_R <= BOOK_CAP_R + 1e-9
    checks["book"] = {"ok": book_ok, "text": "; ".join(book_txt)}
    checks["source"] = {"ok": not standard_only, "text": ("only desk standard levels behind it: no scan, committee or chart set-up" if standard_only
                                                          else "more than standard levels: named by " + ", ".join(x for x in sources if x != STANDARD))}
    fails = [k for k, v in checks.items() if not v["ok"]]
    grade = "ACTION-READY" if not fails else "REVIEW"
    short = {"conviction": (f"the live committee {'holds' if aic.get('verdict') == 'HOLD' else 'passes on'} it ({adv} of {voters} advance)" if lv
                            else checks["conviction"]["text"].split("; the scan")[0])
                           + (f", and the scan's odds lean down ({r15}% for +15% against {d10}% for -10%)" if r15 is not None and d10 is not None and r15 <= d10 else ""),
             "market": "the market is against it (" + (f"{wm} of {wo} weather signals good" if wm is not None and wo else "weather not in hand")
                       + (f", called {mk.get('call_word', '').lower()}" if mk.get("call_word") else "") + ")",
             "volume": (f"volume is light ({pace:.1f}x normal for the time of day)" if pace is not None else "volume is not in hand"),
             "book": "; ".join(([f"it is already in the paper book ({held[0]['pnl_r']:+.2f}R)" if held[0].get("pnl_r") is not None else "it is already in the paper book"] if held else [])
                               + ([f"{sname} already carries {_fmt_r(sec_now)} of open risk against its {_fmt_r(SECTOR_CAP_R)} cap"] if sec_now + ENTRY_R > SECTOR_CAP_R + 1e-9 else [])
                               + ([f"the book would be at {_fmt_r(bk['total'] + ENTRY_R)} against its {_fmt_r(BOOK_CAP_R)} cap"] if bk["total"] + ENTRY_R > BOOK_CAP_R + 1e-9 else [])),
             "source": "only desk standard levels are behind it (no scan, committee or chart set-up)"}
    if grade == "ACTION-READY":
        line = (f"{tk} is action-ready: {checks['conviction']['text']}, {checks['volume']['text']}, and {sname} stays at "
                f"{_fmt_r(sec_now + ENTRY_R)} of open risk after a half-R entry.")
    else:
        parts = [short[k] for k in fails if k != "market"]   # the market is the same for every GO: said once, at the top
        line = (f"{tk} goes to review: " + (", ".join(parts[:-1]) + ", and " + parts[-1] if len(parts) > 1 else parts[0]) + "."
                if parts else f"{tk} goes to review only because of the market; its own checks pass.")
    if hist["go_days_3s"] > 1 or hist["go_3s"] > 1:
        line += (f" It has been GO on {hist['go_days_3s']} of the last 3 sessions" + (f" (it turned GO {hist['go_3s']} times)" if hist["go_3s"] > hist["go_days_3s"] else "")
                 + (f"; today's {hist['repeat_today'] + 1} flips count as one signal." if hist["repeat_today"] else "."))
    return {"ticker": tk, "grade": grade, "fails": fails, "checks": checks, "line": line,
            "sector": sname, "sector_etf": (sec or {}).get("etf"), "sector_rank": (sec or {}).get("rank"), "sector_of": (sec or {}).get("of"),
            "sector_move_rank": (sec or {}).get("move_rank"), "sector_move_of": (sec or {}).get("move_of"), "sector_chg_1d": (sec or {}).get("chg_1d"),
            "sector_assessment": (sec or {}).get("assessment"), "industry": (sec or {}).get("industry") or (s.get("gate") or {}).get("industry"),
            "committee": ({"verdict": aic.get("verdict"), "advance": adv, "voters": voters, "read": "live" if lv else "morning (stale)",
                           "at": (lv or {}).get("at")} if aic else None),
            "odds": {"rise15": r15, "drop10": d10} if r15 is not None else None, "sources": sources, "standard_only": standard_only,
            "held": held or None, "sector_r": round(sec_now, 2), "sector_r_after": round(sec_now + ENTRY_R, 2),
            "book_r": bk["total"], "book_r_after": round(bk["total"] + ENTRY_R, 2), "history": hist,
            "stale": bool((rec or {}).get("stale"))}


def book_watch(paper: dict | None, live: dict | None, session_date: str) -> dict:
    """Held names that need a look: a live committee PASS today, or a price within STOP_NEAR_PCT above the stop."""
    p, reads = paper or {}, (live or {}).get("reads") or {}
    marks, flags, watch = p.get("marks") or {}, {}, []
    for t in p.get("trades") or []:
        if t.get("status", "open") != "open":
            continue
        tk, m, fl = str(t.get("ticker", "")).upper(), marks.get(t.get("id")) or {}, []
        lr = reads.get(tk) or {}
        if lr.get("verdict") == "PASS" and lr.get("session_date") in (None, session_date):
            c = lr.get("counts") or {}
            fl.append(f"the live committee passes on it ({int(c.get('PASS') or 0)} of {int(lr.get('voters') or sum(int(v or 0) for v in c.values()))})")
        sd = m.get("stop_dist_pct")
        if m.get("stop_state") not in (None, "OK"):
            fl.append(f"its stop {t.get('stop')} is {str(m.get('stop_state')).lower()} at {m.get('price')}: the close is recorded only on the PM's word")
        elif sd is not None and sd <= STOP_NEAR_PCT:
            fl.append(f"it is {sd:.1f}% above its stop {t.get('stop')}")
        if fl:
            flags[t.get("id")] = fl
            watch.append(f"{tk}: {' and '.join(fl)}")
    return {"flags": flags, "line": ("Held names to look at: " + "; ".join(watch) + ".") if watch else ""}


def quotes_note(ok: int | None, wanted: int | None, missing=(), stale=()) -> str:
    """One sentence for the card header when a few prices are missing, so PARTIAL is said once, not on every line."""
    missing, stale = list(missing or []), list(stale or [])
    if not (missing or stale):
        return ""
    bits = ([f"{', '.join(missing)} had no price"] if missing else []) + ([f"{', '.join(stale)} had only an earlier day's price"] if stale else [])
    return (f"Prices: {ok} of {wanted} live this check; " if ok is not None and wanted else "Prices: ") + " and ".join(bits) + \
        " (their levels show 'No price'; a GO keeps its last reading, flagged stale)."


def block(book: dict, names: dict, vols: dict, paper: dict | None, weather: dict | None, flag: dict | None, session_date: str,
          sectors: dict | None = None, live: dict | None = None, quotes: dict | None = None) -> dict:
    """The status file's `review` block: one review per GO name, the market line (said once), the book line, and the answer first.
    live = the live committee sittings on GOs (aic_live.json on triggers-data): {reads: {TK: {verdict, counts, voters, at, at_iso, session_date}}}.
    quotes = {ok, wanted, missing, stale} from the monitor, for the one-line price note."""
    sectors = sectors if sectors is not None else sector_map()
    st = {s["ticker"]: s for s in book.get("stocks", [])}
    hol = tuple(book.get("holidays") or ())
    mk = market_block(weather, flag)
    bk = book_risk(paper, sectors)
    gos = sorted(tk for tk, v in (names or {}).items() if (v or {}).get("tier") == "go")
    rev = {tk: review_one(tk, st.get(tk) or {}, names.get(tk) or {}, (vols or {}).get(tk), mk, bk, sectors.get(tk), history(names.get(tk), session_date, hol),
                          ((live or {}).get("reads") or {}).get(tk), session_date)
           for tk in gos}
    deck = sorted(tk for tk, v in (names or {}).items() if (v or {}).get("tier") == "ready")
    pre = {}
    for tk in deck:   # the same checks on the READY names, so the terminal shows what would hold each one back if it triggered now
        v = review_one(tk, st.get(tk) or {}, names.get(tk) or {}, (vols or {}).get(tk), mk, bk, sectors.get(tk), history(names.get(tk), session_date, hol),
                       ((live or {}).get("reads") or {}).get(tk), session_date)
        pre[tk] = {"would_be": v["grade"], "fails": v["fails"], "committee": v["committee"], "sector": v["sector"], "held": bool(v["held"]),
                   "sector_rank": v["sector_rank"], "sector_move_rank": v["sector_move_rank"]}
    ready = [t for t in gos if rev[t]["grade"] == "ACTION-READY"]
    by_sec: dict = {}
    for t in gos:
        by_sec[rev[t]["sector"]] = by_sec.get(rev[t]["sector"], 0) + 1
    top = max(by_sec.items(), key=lambda kv: kv[1]) if by_sec else None
    head = (f"{len(gos)} GO: {len(ready)} action-ready" + (f" ({', '.join(ready)})" if ready else "") + f", {len(gos) - len(ready)} for review"
            if gos else "No GO at this check")
    if top and len(gos) > 1 and top[1] / len(gos) >= 0.6:
        head += f"; {top[1]} of {len(gos)} are {top[0]}"
    mfail = [t for t in gos if "market" in rev[t]["fails"]]
    mk["check"] = {"ok": not mfail, "fails_for": len(mfail),
                   "text": (rev[gos[0]]["checks"]["market"]["text"] if gos else "")}
    if gos and len(mfail) == len(gos):
        head += "; the market check fails for " + ("all of them" if len(gos) > 1 else "it")
    sug = (paper or {}).get("summary") or {}
    bw = book_watch(paper, live, session_date)
    book_line = ((paper or {}).get("headline") or "Paper book not in hand at this check.") + (" " + bw["line"] if bw["line"] else "")
    q = quotes or {}
    return {"headline": head + ".", "market": mk, "book": {**bk, "line": book_line, "trail": sug.get("trail") or [], "watch": bw},
            "quotes_note": quotes_note(q.get("ok"), q.get("wanted"), q.get("missing"), q.get("stale")),
            "names": rev, "action_ready": ready, "by_sector": by_sec, "on_deck": pre,
            "live_committee": {"reads": sorted(t for t in gos if (rev[t].get("committee") or {}).get("read") == "live"),
                               "missing": sorted(t for t in gos if (rev[t].get("committee") or {}).get("read") != "live"),
                               "source": (live or {}).get("source") or "aic_live.json on triggers-data (absent: no live sitting yet)"},
            "rules": {"conviction_advance": CONVICTION_ADVANCE, "weather_share": WEATHER_SHARE, "volume_pace": VOLUME_PACE,
                      "sector_cap_r": SECTOR_CAP_R, "book_cap_r": BOOK_CAP_R, "entry_r": ENTRY_R,
                      "text": ("ACTION-READY needs all five: a LIVE committee sitting today advances it (3 of 7 or more; the morning read is shown but never enough); weather half good "
                               "or a desk call that is not bearish; volume at or above its normal pace for the time of day; not held already and the "
                               "sector and book stay inside their caps after a half-R entry; and more than desk standard levels behind it. "
                               "Sector rank: the desk's strength order of the 11 sector funds, with today's move order beside it. "
                               "Anything else goes to review. Readings only: no decision, no size.")}}
