"""COMMITTEE PICKS on the Execution List (PM, 21 Dec 2026: "Bring in committees advance picks"; aqev2/PROCESS.md section 1).
What happened: on the 18 Dec close the committee advanced GKOS and GD (3 of 7 voices each) and neither was watched: the list was built
only from his rules (money, a set-up, clear of the no-buy list). Now:
  - a committee ADVANCE name, from a run on the list's own session, is on the list as its own source ("Committee pick"), without the money
    test or one of his set-ups; a run for another session adds nothing and the list says so (status + reason: LOUD)
  - its levels are the "acts" levels the trigger book already carries: one not closed through is a break, one already closed through is a
    support for a take-back; a pick with no such level is listed with the reason and cannot GO (nothing is invented)
  - the same check and the same three tests decide a GO on both tactics; the push says it is a committee pick, the count, and what the
    desk's own rules read for it, in words, under 200 characters
  - a name on the list by his rules that the committee also advanced is ONE row: his set-up governs, the line adds the count
  - a held name stays out of entries; the GO record keeps the source
Made-up rows, bars and clock; no network. Run: python -m pytest aqev2/triggers/tests -q"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0]))
sys.path.insert(0, str(HERE.parents[1] / "daily_scan"))
import execution_list as EL  # noqa: E402
import go_record as GR  # noqa: E402
import monitor  # noqa: E402
import tactics as TC  # noqa: E402

SES = "2026-12-18"       # the close the list is built at
NEXT = "2026-12-21"      # the session it is watched in (a Monday)
ROWS = [
    # HIS: a leader in a leading group with his Momentum Breakout READY: on the list by his rules
    {"ticker": "HIS", "name": "His Co", "sector": "Tech", "close": 99.0, "dollar_vol_m": 1500.0, "no_buy": [], "layers": {"leader": {"ok": True}},
     "momentum_breakout": {"status": "READY", "pivot": 100.0, "atr": 3.0, "checks": []}},
    # OUT: the committee advanced it; money is not in its group, no set-up of his, and one no-buy line
    {"ticker": "OUT", "name": "Outside Co", "sector": "Health", "close": 267.19, "dollar_vol_m": 346.0,
     "no_buy": ["late in the run: base #4 (a fourth base or later)", "the market reads risk-off"], "layers": {"leader": {"ok": True}},
     "momentum_breakout": {"status": "WATCH", "pivot": 274.82, "atr": 11.57}},
    # THR: the committee advanced it after it closed through its buy point; not a leader, money not in its group
    {"ticker": "THR", "name": "Through Co", "sector": "Industry", "close": 367.42, "dollar_vol_m": 430.0, "no_buy": [],
     "layers": {"leader": {"ok": False, "why": "strength 75/63/66 on 1/3/6 months (needs 80+ on all three)"}},
     "setup": "Lines bunched", "setup_status": "TRIGGERED", "pivot": 362.03},
    # NOL: advanced, but no voice or module wrote a level with a price
    {"ticker": "NOL", "name": "No Level Co", "sector": "Health", "close": 50.0, "no_buy": [], "layers": {"leader": {"ok": True}}},
    # BOTH: on the list by his rules AND a committee ADVANCE
    {"ticker": "BOTH", "name": "Both Co", "sector": "Tech", "close": 49.5, "dollar_vol_m": 2000.0, "no_buy": [], "layers": {"leader": {"ok": True}},
     "momentum_breakout": {"status": "READY", "pivot": 50.0, "atr": 1.0, "checks": []}},
]
ACTS = {
    "OUT": [{"role": "acts", "kind": "close_above", "level": 267.72, "sources": ["Daily Scan Watch #12", "AIC minervini (advance)", "AIC raschke (advance)"],
             "texts": ["Minervini: A close above 267.72 on volume above normal, then 276.33, the 20-day high."]},
            {"role": "acts", "kind": "close_above", "level": 276.33, "sources": ["AIC livermore (hold)"], "texts": ["Livermore: A close above 276.33."]},
            {"role": "acts", "kind": "close_above", "level": 262.0, "sources": ["Desk standard levels (no set-up on the chart)"], "texts": ["desk"]},   # the desk's own: never a pick's level
            {"role": "acts", "kind": "manual", "level": None, "sources": ["AIC seow (advance)"], "texts": ["a judgement in words"]}],
    "THR": [{"role": "acts", "kind": "close_above", "level": 362.03, "sources": ["Entry Scanner"], "texts": ["Lines bunched: a close above the buy point 362.03."]},
            {"role": "acts", "kind": "close_above", "level": 380.51, "sources": ["TrendScan: Triangle or wedge (daily chart)"], "texts": ["TrendScan: a close above the upper line, 380.51."]},
            {"role": "acts", "kind": "close_above", "level": 382.46, "sources": ["AIC livermore (hold)", "AIC elder-lens (advance)"], "texts": ["Elder-lens: a close above 382.46 would confirm."]}],
    "NOL": [{"role": "acts", "kind": "manual", "level": None, "sources": ["AIC wyckoff (advance)"], "texts": ["It holds its range on any dip."]}],
    "BOTH": [{"role": "acts", "kind": "close_above", "level": 55.0, "sources": ["AIC oneil (advance)"], "texts": ["Oneil: a close above 55."]}],
}
RNG = {"OUT": 11.57, "THR": 7.34, "NOL": 1.0}


def _aic(session=SES, extra=()):
    n = lambda tk, adv, hold, skip, verdict="ADVANCE": {"ticker": tk, "name": tk + " Co", "sector": "S", "close": 10.0, "verdict": verdict,   # noqa: E731
                                                         "counts": {"ADVANCE": adv, "HOLD": hold, "SKIP": skip}, "voters": 7, "strength": "Narrow"}
    return {"status": "OK", "session": session, "run_at": "2026-12-21 18:14 SGT", "voters": 7,
            "names": [n("OUT", 3, 4, 0), n("THR", 3, 3, 1), n("NOL", 4, 3, 0), n("BOTH", 5, 2, 0), n("HIS", 0, 7, 0, "HOLD"), *extra]}


def _money(r):
    ok = r["ticker"] in ("HIS", "BOTH")
    return {"ok": ok, "line": "Money: Tech 1st over 5 days: one of the 3 sectors leading" if ok else "Money: its sector is 10th over 5 days: not leading"}


def _lv(tk, r, buy):
    if tk == "NOBARS":
        return None
    return {"breaks": [{"name": "the flag line", "level": buy or 10.5, "cite": "PB 478"}], "supports": [{"name": "yesterday's low", "level": 9.0}],
            "range": RNG.get(tk) or (r.get("momentum_breakout") or {}).get("atr") or 1.0, "ema50": {"OUT": 250.0, "THR": 361.8}.get(tk, 48.0 if tk == "BOTH" else 95.0),
            "yc": r.get("close"), "avg_vol": 1e6}


def _build(aic="default", held=(), rows=ROWS, acts=ACTS):
    return EL.build(rows, SES, _money, _lv, held=held, committee=_aic() if aic == "default" else aic, acts_of=lambda tk: acts.get(tk))


def _row(doc, tk):
    return next(n for n in doc["names"] if n["ticker"] == tk)


def _bars(ohlc, start=(9, 30), day=NEXT):
    t0 = datetime.fromisoformat(day).replace(hour=start[0], minute=start[1], tzinfo=TC.NY)
    return [{"t": t0 + timedelta(minutes=5 * i), "o": o, "h": h, "l": lo, "c": c, "v": 1000.0} for i, (o, h, lo, c) in enumerate(ohlc)]


# ------------------------------------------------------------------------------------------------------------------- the list
def test_a_committee_pick_outside_a_leading_group_is_on_the_list_as_its_own_source():
    doc = _build()
    assert [n["ticker"] for n in doc["names"]] == ["BOTH", "HIS", "NOL", "OUT", "THR"]      # his rules first, then the picks
    assert doc["his_count"] == 2 and doc["committee_count"] == 3 and doc["count"] == 5
    o = _row(doc, "OUT")
    assert o["source"] == "Committee pick" and o["on_his_rules"] is False and o["setup"]["name"] == "Committee pick" and o["setup"]["status"] == "3 of 7"
    assert o["committee_pick"]["text"] == "Committee pick, 3 of 7" and (o["committee_pick"]["advance"], o["committee_pick"]["hold"], o["committee_pick"]["voters"]) == (3, 4, 7)
    # what the desk's own rules read for it, in words (the Weather line of the no-buy list is never a reason: PM 19 Dec)
    assert o["committee_pick"]["desk_short"] == ["money is not in its group", "no set-up by his rules", "late in the run: base #4"]
    assert "money is not in its group" in o["why_on"] and "no set-up by his rules" in o["why_on"] and "risk-off" not in o["why_on"]
    assert o["why_on"].startswith("Committee pick, 3 of 7: 3 of 7 committee voices advanced it on the 18 Dec close (4 hold, 0 skip).")
    assert _row(doc, "HIS")["source"] == "His rules" and _row(doc, "HIS")["committee_pick"] is None
    assert "plus 3 committee picks (NOL, OUT, THR: advanced by the committee, not on it by his rules)" in doc["headline"]
    assert doc["headline"].startswith("2 names on tonight's Execution List by his rules: BOTH, HIS")
    cm = doc["committee"]
    assert cm["advance"] == ["BOTH", "NOL", "OUT", "THR"] and cm["on_list"] == ["NOL", "OUT", "THR"] and cm["also_his"] == ["BOTH"]
    assert cm["line"].startswith("Committee picks: 3 on the list (NOL (4 of 7, no level: cannot GO), OUT (3 of 7), THR (3 of 7)); BOTH already on it by his rules.")


def test_a_picks_levels_are_the_acts_levels_already_written_never_the_desks_own():
    doc = _build()
    o, t = _row(doc, "OUT"), _row(doc, "THR")
    # every acts level not yet closed through is a break level; the desk's standard level and the sentence with no price are not levels
    assert [(b["name"], b["level"], b["buy"]) for b in o["breaks"]] == [("the committee's level", 267.72, 267.72), ("the committee's level", 276.33, 276.33)]
    assert o["supports"] == [] and o["tactics"] == ["break"] and o["line"] == 267.72 and o["buy"] is None and o["no_level"] is None
    assert "AIC minervini (advance)" in o["breaks"][0]["cite"] and "Desk standard" not in json.dumps(o)
    # the buy point the close is already through is a support for a take-back; the next acts levels are breaks
    assert [(s["name"], s["level"]) for s in t["supports"]] == [("the Entry Scanner's buy point", 362.03)] and "already through it" in t["supports"][0]["cite"]
    assert [(b["name"], b["level"]) for b in t["breaks"]] == [("the TrendScan line", 380.51), ("the committee's level", 382.46)]
    assert t["tactics"] == ["break", "take-back"] and t["line"] == 380.51
    assert t["committee_pick"]["desk_short"] == ["money is not in its group", "not a leader"]      # it HAS a set-up of his: that is not said
    # none of the desk's own supports (yesterday's low, the lines) ride on a pick
    assert not any(s["name"] == "yesterday's low" for n in (o, t) for s in n["supports"])


def test_a_run_for_another_session_adds_nothing_and_is_loud(tmp_path, monkeypatch):
    doc = _build(aic=_aic(session="2026-12-17"))
    assert [n["ticker"] for n in doc["names"]] == ["BOTH", "HIS"] and doc["committee_count"] == 0
    assert all(n["committee_pick"] is None for n in doc["names"])                          # the old run's count is not said on his rows either
    cm = doc["committee"]
    assert cm["status"] == "STALE" and cm["advance"] == [] and cm["run_session"] == "2026-12-17"
    assert cm["reason"] == "the last committee run is for the 17 Dec close, not this list's 18 Dec close, so no committee pick was added"
    assert cm["line"].startswith("Committee picks: none added. The last committee run is for the 17 Dec close")
    for bad, word in ((None, "was not read"), ({"status": "FAILED", "reason": "2 voices timed out", "session": SES, "names": []}, "reads FAILED (2 voices timed out)")):
        d = _build(aic=bad)
        assert d["committee"]["status"] == "MISSING" and word in d["committee"]["reason"] and d["committee_count"] == 0
    # a run on the session that advanced no name is not a fault: it is said, in a sentence
    d = EL.build(ROWS, SES, _money, _lv, committee={**_aic(), "names": []}, acts_of=lambda tk: None)
    assert d["committee"]["status"] == "OK" and d["committee"]["line"] == "Committee picks: none. The committee run on the 18 Dec close advanced no name."
    # the monitor: the list block, the health and the ONE premarket push all say it
    st = _monitor(tmp_path, monkeypatch, doc, PRE)
    ex = st["execution_list"]
    assert ex["committee"]["status"] == "STALE" and "17 Dec close" in ex["committee"]["reason"]
    assert st["health"]["committee_picks"]["status"] == "STALE" and st["status"] == "PARTIAL" and "17 Dec close" in st["reason"]
    push = st["pushes"]["items"][0]
    assert push["kind"] == "premarket" and "no committee picks: the last run is for the 17 Dec close" in push["text"] and len(push["text"]) < 200


def test_a_pick_with_no_level_is_listed_with_the_reason_and_cannot_go(tmp_path, monkeypatch):
    doc = _build()
    n = _row(doc, "NOL")
    assert n["source"] == "Committee pick" and n["breaks"] == [] and n["supports"] == [] and n["tactics"] == [] and n["line"] is None
    assert n["no_level"] == "the trigger book carries no level the desk can check for it (no voice or module wrote one with a price)"
    assert n["tactics_why"].startswith("cannot GO: the trigger book carries no level")
    assert doc["committee"]["status"] == "PARTIAL" and doc["committee"]["reason"].startswith("NOL is listed but cannot GO:")
    assert doc["committee"]["no_level"] == [{"ticker": "NOL", "reason": n["no_level"]}]
    # the check: whatever the bars do, it gives no signal
    assert TC.read(n, _bars([(50, 60, 49, 59), (59, 70, 58, 69)]), NEXT) == []
    # no daily bars in the price file: listed, cannot GO (no daily range or 50-day line to test a fill against)
    d2 = EL.build(ROWS + [{"ticker": "NOBARS", "close": 20.0, "layers": {"leader": {"ok": True}}}], SES, _money, _lv,
                  committee=_aic(extra=[{"ticker": "NOBARS", "verdict": "ADVANCE", "counts": {"ADVANCE": 3, "HOLD": 4, "SKIP": 0}, "voters": 7}]),
                  acts_of=lambda tk: [{"role": "acts", "kind": "close_above", "level": 21.0, "sources": ["AIC oneil (advance)"], "texts": ["x"]}] if tk == "NOBARS" else ACTS.get(tk))
    nb = _row(d2, "NOBARS")
    assert nb["no_level"].startswith("no daily bars for it in the price file") and nb["breaks"] == [] and nb["tactics"] == []
    # the monitor does not check it (no 5-minute call for it), names it, and reads no premarket line for it
    st = _monitor(tmp_path, monkeypatch, doc, OPEN)
    assert st["signals"]["no_level"] == ["NOL"] and st["signals"]["watching"] == 4
    assert not any(c.startswith("historical-chart/5min?symbol=NOL&") for c in st["_calls"]) and any(c.startswith("historical-chart/5min?symbol=OUT&") for c in st["_calls"])
    exn = {x["ticker"]: x for x in st["execution_list"]["names"]}
    assert exn["NOL"]["premarket"]["state"] == "no level" and exn["NOL"]["premarket"]["line"].startswith("cannot GO:")
    assert st["health"]["committee_picks"]["status"] == "PARTIAL" and "NOL is listed but cannot GO" in st["health"]["committee_picks"]["reason"]


def test_a_name_on_the_list_both_ways_is_one_row_and_his_set_up_governs():
    doc = _build()
    assert [n["ticker"] for n in doc["names"]].count("BOTH") == 1
    b = _row(doc, "BOTH")
    assert b["source"] == "His rules" and b["on_his_rules"] and b["setup"]["name"] == "Momentum breakout" and b["tactics"] == ["break"] and b["buy"] == 50.0
    assert [x["level"] for x in b["breaks"]] == [50.0]                                       # his levels: the committee's 55.0 is not added
    assert b["committee_pick"]["text"] == "Committee pick, 5 of 7" and b["why_on"].endswith("also a committee pick, 5 of 7 voices advanced it")
    sig = TC.read(b, _bars([(49.5, 50.2, 49.4, 49.9), (49.9, 50.6, 49.8, 50.4)]), NEXT, weather="neutral")
    assert len(sig) == 1 and sig[0]["go"] and sig[0]["source"] == "His rules" and sig[0]["pick"]["also"]
    assert sig[0]["text"] == "BOTH through the flag line 50.00 (09:40 ET). GO at 50.00, stop 49.40 (1.2%, 0.6 of a day's range). Also a committee pick, 5 of 7. Now 50.40. Weather neutral."
    assert sig[0]["tests"][2]["text"].startswith("0.0% past the buy point 50.00")            # his ONE buy point, as before


def test_a_held_pick_stays_out_of_entries():
    doc = _build(held={"OUT"})
    o = _row(doc, "OUT")
    assert o["held"] and o["held_why"] == EL.HELD_WHY and doc["names"][-1]["ticker"] == "OUT" and doc["held_on_list"] == ["OUT"]
    assert doc["committee_count"] == 2 and doc["count"] == 4 and doc["committee"]["held"] == ["OUT"] and "OUT held, not an entry" in doc["committee"]["line"]
    blk = EL.status_block(doc, NEXT, {})
    assert "OUT" not in [n["ticker"] for n in blk["names"]]                                   # no premarket read, as for any held name


# ------------------------------------------------------------------------------------------------------------- the check and the push
def test_a_break_goes_on_a_pick_through_the_same_three_tests():
    o = _row(_build(), "OUT")
    # 09:30 opens under the level and dips; 09:35 closes above 267.72: stop = the day's low 264.60 (0.27 of a range), stretch 1.5, 0% past the level
    sig = TC.read(o, _bars([(267.0, 267.6, 264.6, 267.3), (267.3, 268.4, 267.2, 268.1)]), NEXT, weather="neutral")
    assert [(s["tactic"], s["level"], s["go"]) for s in sig] == [("break", 267.72, True)]
    s = sig[0]
    assert s["source"] == "Committee pick" and s["pick"] == {"text": "Committee pick, 3 of 7", "reads": ["money is not in its group", "no set-up by his rules", "late in the run: base #4"], "also": False}
    assert [t["test"] for t in s["tests"]] == ["stop", "stretch", "chase"] and all(t["ok"] for t in s["tests"])
    assert s["price"] == 267.72 and s["stop"] == 264.6 and s["tests"][2]["text"].startswith("0.0% past the buy point 267.72")
    # the same level with the day's low more than one daily range under it: held, with the one reason, not pushed
    far = TC.read(o, _bars([(267.0, 267.6, 250.0, 267.3), (267.3, 268.4, 267.2, 268.1)]), NEXT)
    assert not far[0]["go"] and not far[0]["pushed"] and far[0]["reason"].startswith("stop 250.00, 1.53 daily ranges under 267.72 (more than one, PB 985)")
    # stretched: 4 or more daily ranges above the 50-day line at the level
    hot = TC.read({**o, "ema50": 220.0}, _bars([(267.0, 267.6, 265.1, 267.3), (267.3, 268.4, 267.2, 268.1)]), NEXT)
    assert not hot[0]["go"] and "daily ranges above the 50-day" in hot[0]["reason"]
    # the second level is its own level and its own push, measured against itself (one GO per level per session)
    two = TC.read(o, _bars([(267.0, 267.6, 265.1, 267.3), (267.3, 268.4, 267.2, 268.1), (268.1, 277.0, 268.0, 276.8), (276.8, 277.0, 267.0, 267.5), (267.5, 277.2, 267.4, 276.9)]), NEXT)
    assert [(x["level"], x["go"], x["repeat"]) for x in two] == [(267.72, True, False), (276.33, True, False), (267.72, False, True), (276.33, False, True)]
    assert two[1]["tests"][2]["text"].startswith("0.0% past the buy point 276.33")


def test_a_take_back_goes_on_a_pick_through_the_same_three_tests():
    t = _row(_build(), "THR")
    # opens 364, undercuts the buy point 362.03 (low 360.90), then a candle closes back above it and above VWAP: tested at that candle's close
    bars = _bars([(364.0, 364.5, 361.5, 361.8), (361.8, 362.0, 360.9, 361.2), (361.2, 363.6, 361.1, 363.4)])
    sig = TC.read(t, bars, NEXT, weather="neutral")
    assert [(s["tactic"], s["level"], s["go"]) for s in sig] == [("take-back", 362.03, True)]
    s = sig[0]
    assert s["price"] == 363.4 and s["stop"] == 360.9 and s["source"] == "Committee pick" and s["level_name"] == "the Entry Scanner's buy point"
    assert all(x["ok"] for x in s["tests"]) and s["tests"][2]["text"].startswith("0.4% past the buy point 362.03")
    # a take-back whose candle closes more than 5% past that buy point is held: not chased (PB 979)
    chased = TC.read({**t, "range": 30.0}, _bars([(364.0, 364.5, 361.5, 361.8), (361.8, 381.0, 361.7, 380.6)]), NEXT)
    tb = next(x for x in chased if x["tactic"] == "take-back")
    assert not tb["go"] and tb["reason"].startswith("5.1% past the buy point 362.03 (more than 5%, PB 979)")
    # the break levels above stay breaks: 380.51 tested at 380.51, against itself
    brk = TC.read(t, _bars([(379.0, 380.0, 377.0, 379.5), (379.5, 381.0, 379.4, 380.8)]), NEXT)
    assert [(x["tactic"], x["level"], x["go"]) for x in brk] == [("break", 380.51, True)] and brk[0]["tests"][2]["value"] == 0.0


def test_the_push_says_committee_pick_the_count_and_the_desks_read_in_words_under_200_characters():
    doc = _build()
    o, t = _row(doc, "OUT"), _row(doc, "THR")
    s = TC.read(t, _bars([(364.0, 364.5, 361.5, 361.8), (361.8, 362.0, 360.9, 361.2), (361.2, 363.6, 361.1, 363.4)]), NEXT, weather="neutral")[0]
    assert s["text"] == ("THR back above the scanner's buy point 362.03 (09:45 ET). GO at 363.40, stop 360.90 (0.7%, 0.3 of a day's range). "
                         "Committee pick, 3 of 7: money is not in its group; not a leader. Weather neutral.")
    assert len(s["text"]) < 200
    # three reasons do not fit beside the rest: the reasons shorten to the first one and how many more; the pick and the count stay
    g = TC.read(o, _bars([(267.0, 267.6, 263.1, 267.3), (267.3, 268.4, 267.2, 268.1)]), NEXT, weather="neutral")[0]
    assert g["text"] == ("OUT through the committee's level 267.72 (09:40 ET). GO at 267.72, stop 263.10 (1.7%, 0.4 of a day's range). "
                         "Committee pick, 3 of 7: money is not in its group, 2 more. Now 268.10. Weather neutral.")
    # a limit passed at the price now is kept ahead of the reasons (PROCESS.md section 4); the pick and the count still stay
    lim = TC.text({**s, "tactic": "break", "level": 380.51, "level_name": "the TrendScan line", "price": 380.51, "now_limit": "stretch", "price_now": 395.0})
    assert lim.endswith("Committee pick, 3 of 7. Now 395.00, past his stretch limit. Weather neutral.") and len(lim) < 200
    assert "Committee pick, 3 of 7" in g["text"] and "money is not in its group" in g["text"] and len(g["text"]) < 200
    assert not any(code in g["text"] for code in ("ADVANCE", "AIC", "STALE", "no_buy", "PB "))                 # words, no codes
    # whatever is added (a long level name, a limit passed at the price now), the push stays under 200 and still says the pick and the count
    for nm in ("the committee's level", "the level from a module with a very long name indeed"):
        for w in ("neutral", "risk off at the 18 Dec close", None):
            for lim, now in ((None, 268.1), ("stretch", 299.0), ("chase", 282.0)):
                x = {**g, "level_name": nm, "weather": w, "now_limit": lim, "price_now": now}
                txt = TC.text(x)
                assert len(txt) < 200 and "Committee pick, 3 of 7" in txt, txt
    # a signal on a pick that is not pushed says the same head, its one reason and that it is a committee pick
    far = TC.read(o, _bars([(267.0, 267.6, 250.0, 267.3), (267.3, 268.4, 267.2, 268.1)]), NEXT)[0]
    assert far["text"].startswith("OUT through the committee's level 267.72 (09:40 ET). Held: stop 250.00, 1.53 daily ranges under 267.72.") and "Committee pick, 3 of 7" in far["text"]


# ------------------------------------------------------------------------------------------------------------------- the monitor
PRE = datetime(2026, 12, 21, 13, 5, tzinfo=timezone.utc)      # 08:05 New York
OPEN = datetime(2026, 12, 21, 14, 46, tzinfo=timezone.utc)    # 09:46 New York: the 09:30, 09:35 and 09:40 candles are finished
SETTLE = datetime(2026, 12, 21, 21, 10, tzinfo=timezone.utc)  # 16:10 New York
REG = {"OUT": [("09:30", 267.0, 267.6, 265.1, 267.3), ("09:35", 267.3, 268.4, 267.2, 268.1), ("09:40", 268.1, 268.6, 267.9, 268.3)],
       "THR": [("09:30", 364.0, 364.5, 361.5, 361.8), ("09:35", 361.8, 362.0, 360.9, 361.2), ("09:40", 361.2, 363.6, 361.1, 363.4)],
       "HIS": [("09:30", 99.0, 99.5, 98.9, 99.2), ("09:35", 99.2, 99.6, 99.0, 99.4), ("09:40", 99.4, 99.8, 99.3, 99.6)],
       "BOTH": [("09:30", 49.5, 49.8, 49.4, 49.6), ("09:35", 49.6, 49.9, 49.5, 49.7), ("09:40", 49.7, 49.9, 49.6, 49.8)]}


def _monitor(tmp_path, monkeypatch, doc, now, prev=None):
    calls = []

    def fake_get(path, tries=3):
        calls.append(path)
        sym = path.split("symbol=")[-1].split("&")[0]
        if path.startswith("historical-chart/5min") and "extended=true" in path:
            return [{"date": f"{NEXT} 08:00:00", "open": 1, "high": 1, "low": 1, "close": {"OUT": 268.0, "THR": 366.0, "HIS": 99.5, "BOTH": 49.9}.get(sym, 1.0), "volume": 10}]
        if path.startswith("historical-chart/5min"):
            return [{"date": f"{NEXT} {t}:00", "open": o, "high": h, "low": lo, "close": c, "volume": 1000} for t, o, h, lo, c in reversed(REG.get(sym, []))]
        if path.startswith("historical-price-eod/full"):
            return [{"date": NEXT, "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5, "volume": 1}]
        return None
    monkeypatch.setattr(monitor, "_get", fake_get)
    monkeypatch.setattr(monitor, "load_holidays", lambda: {})
    monkeypatch.setattr(monitor.time, "sleep", lambda s: None)
    bp, pp, op, lp = tmp_path / "book.json", tmp_path / "prev.json", tmp_path / "out.json", tmp_path / "execution_list.json"
    bp.write_text(json.dumps({"built_at": "t", "session": SES, "stocks": [], "triggers": []}))
    lp.write_text(json.dumps(doc))
    (tmp_path / "paper.json").write_text(json.dumps({"version": 1, "trades": []}))
    if prev is not None:
        pp.write_text(json.dumps({k: v for k, v in prev.items() if k != "_calls"}))
    elif pp.exists():
        pp.unlink()
    st = monitor.run(bp, pp, op, False, now=now, paper_path=tmp_path / "paper.json", list_path=lp, reference=False)
    st["_calls"] = calls
    return st


def test_the_monitor_pushes_a_go_on_a_pick_once_and_the_record_keeps_the_source(tmp_path, monkeypatch):
    doc = _build()
    st = _monitor(tmp_path, monkeypatch, doc, PRE)
    ex = st["execution_list"]
    by = {n["ticker"]: n for n in ex["names"]}
    assert by["OUT"]["source"] == "Committee pick" and by["OUT"]["committee_pick"] == "Committee pick, 3 of 7" and by["HIS"]["source"] == "His rules"
    assert by["OUT"]["premarket"]["state"] == "confirmed" and by["THR"]["premarket"]["state"] == "not yet" and ex["committee_count"] == 3
    assert st["pushes"]["items"][0]["text"].startswith("Tonight's Execution List: 5 names (1 through the line premarket).")
    st = _monitor(tmp_path, monkeypatch, doc, OPEN, prev=st)
    go = {x["ticker"]: x for x in st["signals"]["items"] if x["go"]}
    assert set(go) == {"OUT", "THR"} and go["OUT"]["tactic"] == "break" and go["THR"]["tactic"] == "take-back"
    ps = [p for p in st["pushes"]["items"] if p["kind"] == "go"]
    assert sorted(p["ticker"] for p in ps) == ["OUT", "THR"] and all(len(p["text"]) < 200 and "Committee pick, 3 of 7" in p["text"] for p in ps)
    assert [p["id"] for p in ps if p["ticker"] == "OUT"] == [f"sig-OUT-{NEXT}-break-267.72"]
    again = _monitor(tmp_path, monkeypatch, doc, OPEN.replace(minute=51), prev=st)
    assert again["pushes"]["new"] == []                                                       # one push per level
    st = _monitor(tmp_path, monkeypatch, doc, SETTLE, prev=again)
    rec = st["go_record"]
    assert {e["ticker"]: (e["source"], e["committee"]) for e in rec["entries"]} == {"OUT": ("Committee pick", "Committee pick, 3 of 7"), "THR": ("Committee pick", "Committee pick, 3 of 7")}
    assert all(e["close"]["status"] == "OK" for e in rec["entries"])                          # scored like any GO
    bs = rec["summary"]["by_source"]
    assert bs["Committee pick"]["count"] == 2 and bs["His rules"]["count"] == 0 and bs["Committee pick"]["close"]["scored"] == 2
    assert "Committee picks: 2 of the 2" in rec["line"]


def test_the_record_compares_the_two_sources_and_reads_an_old_entry_as_his_rules():
    old = {"id": "a", "ticker": "AAA", "session": "2026-12-17", "tactic": "break", "level": 10.0, "entry": 10.0, "stop": 9.0,
           "close": {"status": "OK", "price": 10.5, "stop_hit": False, "r": 0.5}, "s5": None, "s10": None, "s20": None}      # written before 21 Dec: no source
    pick = GR.entry_of({"id": "b", "ticker": "OUT", "session": NEXT, "tactic": "break", "level": 267.72, "price": 267.72, "price_bar": 268.1, "stop": 265.1,
                        "source": "Committee pick", "pick": {"text": "Committee pick, 3 of 7"}})
    pick["close"] = {"status": "OK", "price": 271.1, "stop_hit": False, "r": 1.0}
    s = GR.summary([old, pick])
    assert s["by_source"]["His rules"]["count"] == 1 and s["by_source"]["His rules"]["close"]["avg_r"] == 0.5
    assert s["by_source"]["Committee pick"]["count"] == 1 and s["by_source"]["Committee pick"]["close"]["avg_r"] == 1.0
    assert s["line"].endswith("Committee picks: 1 of the 2; at the close 0 of 1 hit the stop, average +1.00R (his rules: +0.50R on 1).")
    assert GR.summary([old])["line"] == "1 GO so far; at the close 0 of 1 hit the stop, 1 were up, average +0.50R."   # unchanged with no pick


# ------------------------------------------------------------------------------------------------- the committed list (the 18 Dec close)
def test_the_committed_list_for_the_18_dec_close_carries_gkos_and_gd_as_committee_picks():
    """The proof case: GKOS and GD, 3 of 7 each, with the levels the old arm took. Skipped once the desk has moved on to a later close."""
    import pytest
    p = HERE.parents[1] / "dist" / "execution_list.json"
    doc = json.loads(p.read_text()) if p.exists() else {}
    if doc.get("session") != "2026-12-18" or "committee" not in doc:
        pytest.skip("the committed list is not the 18 Dec close built with the committee picks")
    by = {n["ticker"]: n for n in doc["names"]}
    assert doc["committee"]["status"] == "OK" and doc["committee"]["on_list"] == ["GD", "GKOS"] and doc["his_count"] == 18 and doc["committee_count"] == 2
    gk, gd = by["GKOS"], by["GD"]
    assert gk["source"] == gd["source"] == "Committee pick" and gk["committee_pick"]["text"] == gd["committee_pick"]["text"] == "Committee pick, 3 of 7"
    assert [b["level"] for b in gk["breaks"]] == [267.72, 274.82, 276.33] and gk["supports"] == [] and gk["tactics"] == ["break"]
    assert [s["level"] for s in gd["supports"]] == [362.03] and [b["level"] for b in gd["breaks"]] == [380.51, 382.46] and gd["tactics"] == ["break", "take-back"]
    assert gk["committee_pick"]["desk_short"] == ["money is not in its group", "no set-up by his rules", "late in the run: base #4"]
    assert gd["committee_pick"]["desk_short"] == ["money is not in its group", "not a leader"]
    # the reads beside a row agree with the levels on it: GKOS is Daily Scan Watch 12, GD's 380.51 is a TrendScan line (the candidates say so)
    assert gk["reads"]["daily_scan"] == "on the Daily Scan" and gd["reads"]["trendscan"] == "on TrendScan" and by["RBRK"]["reads"]["daily_scan"] == "on the Daily Scan"
    assert [n["ticker"] for n in doc["names"] if n["source"] == "His rules" and not n["held"]] == \
        ["AVPT", "SONO", "ATEN", "BIP", "CACI", "CDW", "CHKP", "CVLT", "DUOL", "IOT", "NTSK", "PANW", "PI", "RBRK", "S", "SAIL", "SHOP", "ZS"]
